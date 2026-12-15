import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from pilot import SCHEMA, connect, create_pilot, init_db
import billing

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"pilot.sqlite3"
        init_db(self.path)
        with closing(connect(self.path)) as db, db:
            h=generate_password_hash("sample only long pass")
            db.executemany("INSERT INTO users(email,role,pw_hash) VALUES (?,?,?)",
              [(n+"@example.test",r,h) for n,r in (("t1","trainer"),("t2","trainer"),("l1","learner"),("l2","learner"))])
        self.app=create_pilot(self.path,"s"*48,secure=False)
        self.app.testing=True
        self.t1,self.t2,self.l1,self.l2=[self.login(x) for x in ("t1","t2","l1","l2")]

    def post(self,c,path,**data):
        with c.session_transaction() as s: data["csrf"]=s["csrf"]
        return c.post(path,data=data)

    def login(self,name):
        c=self.app.test_client()
        c.get("/")
        self.assertEqual(self.post(c,"/login",email=name+"@example.test",password="sample only long pass").status_code,303)
        return c

    def batch(self,trainer,learner,name,cid):
        self.assertEqual(self.post(trainer,"/cohorts",name=name).status_code,303)
        self.assertEqual(self.post(trainer,f"/cohorts/{cid}/enroll",email=learner+"@example.test").status_code,303)
        self.assertEqual(self.post(trainer,f"/cohorts/{cid}/assign",case="timing",lang="en").status_code,303)

    def test_privacy_screen_before_storage(self):
        self.batch(self.t1, "l1", "Demo", 1)
        with patch("pilot.review") as provider:
            self.assertEqual(self.post(self.l1, "/assignments/1", body="Email me at demo@example.test").status_code,422)
            provider.assert_not_called()
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 0)

    def test_full_flow_isolation_and_fallback(self):
        self.batch(self.t1,"l1","Private Alpha",1)
        self.batch(self.t2,"l2","Private Beta",2)
        self.assertEqual(self.l2.get("/assignments/1").status_code,404)
        self.assertEqual(self.post(self.l2,"/assignments/1",body="Not my case").status_code,404)
        self.assertEqual(self.t2.get("/trainer/assignments/1").status_code,404)
        self.assertEqual(self.l1.get("/trainer/assignments/1").status_code,403)
        self.assertEqual(self.l1.post("/assignments/1",data={"body":"Missing CSRF"}).status_code,403)
        self.assertEqual(self.post(self.l1,"/assignments/1",body="You will receive your refund today.").status_code,303)
        self.assertIn(b'Clause 3',self.l1.get("/assignments/1").data)
        self.assertEqual(self.post(self.l1,"/assignments/1",body="We will send your photo for verification.").status_code,303)
        self.assertEqual(self.post(self.t2,"/trainer/submissions/2/review",score="3",feedback="No access").status_code,404)
        self.assertEqual(self.post(self.t1,"/trainer/submissions/2/review",score="3",feedback="Good next step").status_code,303)
        data=self.l1.get("/assignments/1").data
        for marker in (b"Version 1",b"Version 2",b"Good next step",b"3/3",b"You will receive your refund today."):
            self.assertIn(marker,data)
        self.assertNotIn(b"Private Alpha",self.l2.get("/").data)
        with closing(connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM submissions").fetchone()[0],2)

    def test_revocation_and_login_throttle(self):
        token_cookie = self.t1.get_cookie("karmolab_pilot_v1")
        self.assertIsNotNone(token_cookie)
        self.assertEqual(self.post(self.t1,"/logout").status_code,303)
        self.t1.set_cookie("karmolab_pilot_v1",token_cookie.value)
        self.assertNotIn(b"Trainer dashboard",self.t1.get("/").data)
        c=self.app.test_client()
        c.get("/")
        for _ in range(8):
            self.assertEqual(self.post(c,"/login",email="unused@example.test",password="bad").status_code,401)
        self.assertEqual(self.post(c,"/login",email="unused@example.test",password="bad").status_code,429)
        with closing(connect(self.path)) as db, db:
            self.assertFalse(any("@" in r[0] for r in db.execute("SELECT subject_hash FROM login_limits")))

    def test_bangla_ui_persists_across_login(self):
        c=self.app.test_client()
        c.get("/")
        self.assertEqual(self.post(c,"/language",locale="bn").status_code,303)
        self.assertIn("প্রশিক্ষণ ওয়ার্কস্পেস", c.get("/").get_data(as_text=True))
        self.assertEqual(self.post(c,"/login",email="t1@example.test",password="sample only long pass").status_code,303)
        self.assertIn("ট্রেইনার ড্যাশবোর্ড", c.get("/").get_data(as_text=True))

    def test_csrf_login_and_database_guard(self):
        c=self.app.test_client()
        self.assertEqual(c.post("/login",data={"email":"t1@example.test","password":"sample only long pass"}).status_code,403)
        other=Path(self.tmp.name)/"other.sqlite3"
        other.touch()
        with self.assertRaisesRegex(RuntimeError,"non-pilot"):
            create_pilot(other,"s"*48)
        with self.assertRaises(FileExistsError):
            init_db(self.path)

    def test_followup_from_first_reply_is_idempotent_and_private(self):
        self.batch(self.t1,"l1","Batch",1)
        self.assertEqual(self.post(self.t1,"/cohorts/1/enroll",email="l2@example.test").status_code,303)
        self.assertEqual(self.post(self.l1,"/assignments/1/follow-up").status_code,409)
        self.post(self.l1,"/assignments/1",body="You will receive your refund today.")
        self.post(self.l1,"/assignments/1",body="You will receive your refund today.")
        self.assertNotIn(b"Version 2",self.l1.get("/assignments/1").data)
        self.post(self.l1,"/assignments/1",body="I can't guarantee a refund today. I will send this for verification.")
        followup = self.post(self.l1,"/assignments/1/follow-up")
        self.assertEqual(followup.status_code,303)
        self.assertEqual(self.post(self.l1,"/assignments/1/follow-up").location,followup.location)
        self.assertIn(b"Approval still pending",self.l1.get(followup.location).data)
        self.assertEqual(self.l2.get(followup.location).status_code,404)
        self.assertNotIn(followup.location, self.l2.get("/").get_data(as_text=True))

    def test_paid_transition_and_direct_request_gating(self):
        self.app=create_pilot(self.path,"s"*48,secure=False,enable_billing=True)
        self.t1,self.l1=self.login("t1"),self.login("l1")
        self.batch(self.t1,"l1","Trial batch",1)
        self.assertEqual(self.l1.get("/subscription").status_code,403)
        self.assertIn(b"Trial active", self.t1.get("/subscription").data)
        self.post(self.l1,"/assignments/1",body="You will receive your refund today.")
        with closing(connect(self.path)) as connection:
            end=connection.execute("SELECT ends_at FROM trial_accounts").fetchone()[0]
        with patch("pilot.time.time",return_value=end):
            # Renew session after advancing the test clock past the free trial.
            self.t1,self.l1=self.login("t1"),self.login("l1")
            self.assertEqual(self.post(self.t1,"/cohorts",name="Expired").status_code,403)
            self.assertIn(b"Clause 3", self.l1.get("/assignments/1").data)
            self.assertEqual(self.post(self.l1,"/assignments/1",body="A new draft").status_code,403)
            self.assertEqual(self.post(self.t1,"/trainer/submissions/1/review",score="2",feedback="Feedback").status_code,403)
            for _ in range(2):
                self.assertEqual(self.post(self.t1,"/subscription").status_code,303)
            with closing(connect(self.path)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM subscription_invoices").fetchone()[0],1)
                first=billing.record_payment(connection,1,"test-invoice-only",end)
                self.assertEqual(billing.record_payment(connection,1,"TEST-INVOICE-ONLY",end), first)
                self.assertEqual(first,end+30*billing.DAY)
            self.assertIn(b"Subscription active",self.t1.get("/subscription").data)
            self.assertEqual(self.post(self.l1,"/assignments/1",body="Send evidence for verification").status_code,303)

    def test_migrate_existing_schema_before_starting_trial(self):
        db_path = Path(self.tmp.name)/"old.db"
        db_path.touch()
        with closing(connect(db_path)) as connection:
            connection.executescript(SCHEMA.read_text())
            with connection:
                connection.execute("INSERT INTO users(email,role,pw_hash) VALUES ('old@example.test','trainer','test')")
        create_pilot(db_path,"s"*48,secure=False,enable_billing=True)
        with closing(connect(db_path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0],3)
            self.assertEqual(connection.execute("SELECT email FROM users").fetchone()[0],"old@example.test")

if __name__=="__main__":
    unittest.main()
