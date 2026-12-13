import csv
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from werkzeug.security import generate_password_hash

import verification as verification
from assessment import assess
from pilot import connect, create_pilot, init_db
from pilot_backup import snapshot


class VerificationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "pilot.sqlite3"
        init_db(self.path)
        with closing(connect(self.path)) as db, db:
            hashed = generate_password_hash("fixture password only")
            db.executemany("INSERT INTO users(email,role,pw_hash) VALUES (?,?,?)", (
                ("trainer@example.test", "trainer", hashed),
                ("other@example.test", "trainer", hashed),
                ("learner@example.test", "learner", hashed),
            ))
            db.execute("INSERT INTO cohorts(id,name,trainer_id) VALUES (1,'Study cohort',1)")
            db.execute("INSERT INTO enrollments VALUES (1,3)")
        self.app = create_pilot(self.path, "fixture-only" * 5, secure=False, verification_enabled=True)
        self.app.testing = True
        self.trainer, self.other, self.learner = [self.login(name) for name in ("trainer", "other", "learner")]

    def login(self, name, app=None):
        client = (app or self.app).test_client()
        client.get("/")
        self.assertEqual(self.post(client, "/login", email=f"{name}@example.test",
                                   password="fixture password only").status_code, 303)
        return client

    def post(self, client, path, **fields):
        with client.session_transaction() as current:
            fields["csrf"] = current["csrf"]
        return client.post(path, data=fields)

    def seed_study(self, kind="SIMULATED", approve=False):
        base = "/trainer/verification/1"
        self.assertEqual(self.post(self.trainer, base + "/seed").status_code, 303)
        self.assertEqual(self.post(self.trainer, base + "/start", data_kind=kind,
                                   misconception="1").status_code, 303)
        self.assertEqual(self.post(self.trainer, base + "/label", trainee="3", present="1").status_code, 303)
        if approve:
            self.approve(1)
            self.approve(2)

    def approve(self, pair, client=None):
        with closing(connect(self.path)) as db:
            row = db.execute("SELECT * FROM case_pairs WHERE id=?", (pair,)).fetchone()
            prompts = {f"prompt_{n}": case["prompt"] for n, case in enumerate(verification.pair_cases(db, row), 1)}
        self.assertEqual(self.post(client or self.trainer, f"/trainer/verification/1/pairs/{pair}",
                                   decision="approved", notes="Controls checked", controls="confirmed",
                                   **prompts).status_code, 303)

    def next_item(self, attempt):
        with closing(connect(self.path)) as db:
            return db.execute("""SELECT id FROM verification_items WHERE attempt_id=?
                AND answer IS NULL ORDER BY position LIMIT 1""", (attempt,)).fetchone()[0]

    def test_flag_off_keeps_legacy_routes_and_schema(self):
        old_path = self.path.with_name("off.sqlite3")
        init_db(old_path)
        app = create_pilot(old_path, "fixture-only" * 5, secure=False, verification_enabled=False)
        self.assertEqual(app.test_client().get("/verification").status_code, 404)
        self.assertNotIn(b"My tests", app.test_client().get("/").data)
        with closing(connect(old_path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT count(*) FROM enrollments").fetchone()[0], 1)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        # Switching off a migrated database can still read the ordinary workspace.
        again = create_pilot(self.path, "fixture-only" * 5, secure=False, verification_enabled=False)
        learner = self.login("learner", again)
        self.assertEqual(learner.get("/").status_code, 200)
        self.assertNotIn(b"My tests", learner.get("/").data)

    def test_schema_v4_backup_and_restore_retains_drafts(self):
        self.seed_study()
        saved, restored = self.path.with_name("backup.db"), self.path.with_name("restored.db")
        snapshot(self.path, saved)
        snapshot(saved, restored, restore=True)
        with closing(connect(restored)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT count(*) FROM case_pairs WHERE status='draft'").fetchone()[0], 4)
            self.assertEqual(db.execute("SELECT count(*) FROM account_sessions").fetchone()[0], 0)

    def test_drafts_seen_pairs_and_practice_catalog(self):
        self.seed_study()
        path = "/verification/1/baseline/start"
        self.assertEqual(self.post(self.learner, path).status_code, 409)
        with closing(connect(self.path)) as db:
            pair = db.execute("SELECT * FROM case_pairs WHERE id=1").fetchone()
            prompts = {f"prompt_{n}": case["prompt"]
                       for n, case in enumerate(verification.pair_cases(db, pair), 1)}
        self.assertEqual(self.post(self.trainer, "/trainer/verification/1/pairs/1",
                                   decision="approved", notes="Incomplete review", **prompts).status_code, 400)
        self.assertIn(b"Needs trainer approval", self.trainer.get("/trainer/verification/1").data)
        self.approve(1)
        with closing(connect(self.path)) as db, db:
            row = db.execute("SELECT * FROM case_pairs WHERE id=1").fetchone()
            cases = verification.pair_cases(db, row)
            self.assertIsNotNone(verification.select_verification_pair(db, 3, 1, trainer_id=1, pool="baseline"))
            verification.remember_case(db, 3, cases[0]["prompt"])
        self.assertEqual(self.post(self.learner, path).status_code, 409)
        self.assertEqual(self.post(self.trainer, "/cohorts/1/assign", case="photo-final-bn-v1", lang="bn").status_code, 400)
        with self.assertRaises(ValueError):
            assess("A practice answer", "photo-final-bn-v1")

    def test_real_arm_requires_fresh_trainer_authored_drafts(self):
        self.seed_study(kind="REAL", approve=True)
        self.assertEqual(self.post(self.learner, "/verification/1/baseline/start").status_code, 409)
        result = self.post(self.trainer, "/trainer/verification/1/pairs/1/new-draft",
                           prompt_1="অর্ডার ৮২৪। ছবিতে ফাটল স্পষ্ট। পরের কাজ কী?",
                           prompt_2="অর্ডার ৮২৫। ছবি এখনো পাঠাইনি। পরের কাজ কী?", notes="Reviewed variants")
        self.assertEqual(result.status_code, 303)
        pair = int(result.location.rsplit("/", 1)[-1])
        self.assertEqual(self.post(self.learner, "/verification/1/baseline/start").status_code, 409)
        self.approve(pair)
        self.assertEqual(self.post(self.learner, "/verification/1/baseline/start").status_code, 303)

    def test_hint_feedback_blinding_scoring_and_csv(self):
        self.seed_study(approve=True)
        started = self.post(self.learner, "/verification/1/baseline/start")
        self.assertEqual(started.status_code, 303)
        path = started.location
        attempt = path.rsplit("/", 1)[-1]
        self.assertEqual(self.post(self.learner, path + "/hint").status_code, 403)
        self.assertEqual(self.other.get(path).status_code, 403)
        self.assertEqual(self.learner.get("/verification/1/practice").status_code, 409)
        self.assertEqual(self.other.get("/trainer/verification/1/scoring").status_code, 404)
        route = "/trainer/verification/1/scoring"
        self.assertEqual(self.trainer.get(route, headers={"Accept": "application/json"}).json["items"], [])
        self.assertNotIn(b"expected_action", self.learner.get(path).data)
        first_item = self.next_item(attempt)
        self.assertEqual(self.post(self.learner, path, item=first_item, body="Original answer").status_code, 303)
        self.assertEqual(self.post(self.learner, path, item=first_item, body="Changed answer").status_code, 409)
        self.assertEqual(self.post(self.learner, path, item=first_item, body="Original answer").status_code, 303)
        self.assertNotIn(b"Trainer feedback", self.learner.get(path).data)
        self.assertEqual(self.trainer.get(route, headers={"Accept": "application/json"}).json["items"], [])
        second_item = self.next_item(attempt)
        self.assertEqual(self.post(self.learner, path, item=second_item, body="A second answer").status_code, 303)
        self.assertNotIn(b"Expected action", self.learner.get(path).data)
        blind = self.trainer.get(route, headers={"Accept": "application/json"}).json
        self.assertEqual(blind["data_kind"], "SIMULATED")
        self.assertEqual(len(blind["items"]), 2)
        self.assertEqual(set(blind["items"][0]),
                         {"id", "prompt", "answer", "expected_action", "wrong_actions", "wrong", "rubric_id"})
        self.assertEqual(self.post(self.trainer, route, item=first_item, policy_error="1",
                                   error_code="not-in-the-rubric", communication="3", notes="Example").status_code, 400)
        for item in blind["items"]:
            self.assertEqual(self.post(self.trainer, route, item=item["id"], policy_error="0",
                                       communication="3", notes="Trainer feedback on completed attempt").status_code, 303)
        self.assertNotIn(b"Trainer feedback on completed attempt", self.learner.get(path).data)
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM experiment_groups").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM study_practice").fetchone()[0], 0)

        practice = "/verification/1/practice"
        self.assertEqual(self.post(self.learner, practice, start="1").status_code, 303)
        self.assertEqual(self.post(self.learner, practice, start="1").status_code, 303)
        self.assertEqual(self.post(self.learner, practice, position="1", body="Check the case").status_code, 303)
        self.assertEqual(self.post(self.learner, "/verification/1/final/start").status_code, 409)
        with closing(connect(self.path)) as db, db:
            ended = int(time.time()) - 1
            db.execute("UPDATE study_practice SET started_at=?,ends_at=?", (ended - 300, ended))
        self.assertIn(b"Start final test", self.learner.get(practice).data)
        self.assertEqual(self.post(self.learner, practice, position="2", body="Late answer").status_code, 409)
        final = self.post(self.learner, "/verification/1/final/start")
        self.assertEqual(final.status_code, 303)
        self.assertNotIn(b"Trainer feedback on completed attempt", self.learner.get(path).data)
        final_id = final.location.rsplit("/", 1)[-1]
        for _ in range(3):
            self.assertEqual(self.post(self.learner, final.location, item=self.next_item(final_id),
                                       body="Fictional final response").status_code, 303)
        self.assertIn(b"Trainer feedback on completed attempt", self.learner.get(path).data)
        with closing(connect(self.path)) as db:
            rows = db.execute("SELECT phase,ai_hint_used FROM verification_attempts ORDER BY phase").fetchall()
            self.assertEqual([tuple(r) for r in rows], [("baseline", 0), ("final", 0)])
            self.assertEqual(db.execute("SELECT count(*) FROM verification_items").fetchone()[0], 5)
        report = self.trainer.get("/trainer/verification/1/report?format=csv")
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"SIMULATED", report.data)
        self.assertNotIn(b"learner@example.test", report.data)
        allocated = [row for row in csv.DictReader(report.text.splitlines()) if row["assigned"] == "1"]
        self.assertEqual([row["practice_completed"] for row in allocated], ["0", "0"])

    def test_seeded_counterbalance_and_detector_evidence(self):
        self.seed_study(approve=True)
        with closing(connect(self.path)) as db, db:
            study = db.execute("""SELECT s.*,1 AS trainer_id FROM verification_studies s WHERE s.cohort_id=1""").fetchone()
            for number in range(12):
                learner = db.execute("INSERT INTO users(email,role,pw_hash) VALUES (?,'learner','fixture')",
                                     (f"fictional{number}@example.test",)).lastrowid
                verification.open_attempt(db, study, learner, "baseline")
            db.execute("UPDATE verification_items SET answer='fixture', answered_at=CURRENT_TIMESTAMP")
            db.execute("""INSERT INTO verification_scores(item_id,scorer_id,policy_error,communication_score,notes)
                          SELECT id,1,0,2,'fixture' FROM verification_items""")
            trainees = [r[0] for r in db.execute("SELECT trainee_id FROM verification_attempts ORDER BY trainee_id")]
            arms = [verification.assign_group(db, study, trainee) for trainee in trainees]
            self.assertEqual(arms.count("targeted"), 6)
            self.assertEqual(arms.count("standard"), 6)
            self.assertEqual(verification.assign_group(db, study, trainees[0]), arms[0])
            counts = dict(db.execute("SELECT case_order,count(*) FROM verification_attempts GROUP BY case_order"))
            self.assertEqual(counts, {"A_first": 6, "B_first": 6})
            self.assertEqual(verification.balanced_choice({"A": 1, "B": 1}, "seed", "round"),
                             verification.balanced_choice({"B": 1, "A": 1}, "seed", "round"))
            aid = db.execute("INSERT INTO assignments(cohort_id,case_key,lang) VALUES (1,'transfer','en')").lastrowid
            for version, body in enumerate(("Please send the photo.", "Please send the order number."), 1):
                signal = assess(body, "transfer")
                sid = db.execute("""INSERT INTO submissions(assignment_id,learner_id,version,body,assessment)
                    VALUES (?,3,?,?, '{}')""", (aid, version, body)).lastrowid
                verification.record_assessment(db, 1, 3, sid, "transfer", signal)
            self.assertEqual([r[0] for r in db.execute(
                "SELECT present FROM misconception_events WHERE source='system' ORDER BY id")], [1, 0])
