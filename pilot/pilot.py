"""Invite-only, separate Karmolab pilot. Never mount the public demo database."""
import hashlib, hmac, json, os, re, secrets, sqlite3, tempfile, time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
import click
from review_rules import private_text
from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from assessment import CASES, POLICY, assess
from ai_review import review
import billing
from pilot_copy import CASE_TITLES, HELP, UI

PILOT_ID = 1263356994
SCHEMA = Path(__file__).with_name("pilot_schema.sql")
UPGRADE = Path(__file__).with_name("pilot_v3.sql")
VERIFICATION_UPGRADE = Path(__file__).with_name("pilot_v4.sql")
SCHEMA_VERSION = 3
VERIFICATION_SCHEMA_VERSION = 4
SUPPORTED_SCHEMA_VERSIONS = (2, SCHEMA_VERSION, VERIFICATION_SCHEMA_VERSION)
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(24))
ROLES = ("trainer", "learner")
SESSION_TTL = 8 * 60 * 60
LOGIN_WINDOW = 15 * 60
BN = {"Policy guidance sent to AI":"এআইকে দেওয়া নীতির নির্দেশিকা","Private pilot":"ব্যক্তিগত পাইলট","Sign out":"লগআউট","Training workspace":"প্রশিক্ষণ ওয়ার্কস্পেস","Invite-only pilot. Use fictional customer data.":"আমন্ত্রণভিত্তিক পাইলট। কাল্পনিক গ্রাহকের তথ্য ব্যবহার করুন।","Sign in":"লগইন","Email":"ইমেইল","Password":"পাসওয়ার্ড","Trainer dashboard":"ট্রেইনার ড্যাশবোর্ড","Your cohorts":"আপনার ব্যাচ","No cohorts yet.":"এখনও কোনো ব্যাচ নেই।","Cohort name":"ব্যাচের নাম","Create cohort":"ব্যাচ তৈরি করুন","Learners":"ট্রেইনিরা","No learners yet.":"এখনও কোনো ট্রেইনি নেই।","Existing learner email":"নিবন্ধিত ট্রেইনির ইমেইল","Enroll learner":"ট্রেইনি যোগ করুন","Assignments":"দেওয়া কেস","No cases assigned.":"এখনও কোনো কেস দেওয়া হয়নি।","Case":"কেস","Case language":"কেসের ভাষা","Assign case":"কেস দিন","Learner dashboard":"ট্রেইনি ড্যাশবোর্ড","Your assignments":"আপনার কেস","No assignments yet.":"এখনও কোনো কেস পাননি।","Practice":"অনুশীলন","Customer complaint":"গ্রাহকের অভিযোগ","Write your reply":"আপনার উত্তর লিখুন","Revise your reply":"আপনার উত্তর সংশোধন করুন","Save reply":"উত্তর জমা দিন","Save revision":"সংশোধিত উত্তর জমা দিন","Version history":"উত্তরের ইতিহাস","Version":"সংস্করণ","Trainer review":"ট্রেইনারের মূল্যায়ন","No replies yet.":"এখনও কোনো উত্তর নেই।","Score out of 3":"৩-এর মধ্যে নম্বর","Trainer feedback":"ট্রেইনারের মতামত","Save review":"মূল্যায়ন সেভ করুন","Practice observations":"অনুশীলনের ফিডব্যাক","Trainer makes the final decision":"চূড়ান্ত সিদ্ধান্ত ট্রেইনারের","No specific cue detected; this is not a pass.":"নির্দিষ্ট ভুল শনাক্ত হয়নি; এটি পাসের সিদ্ধান্ত নয়।","Clause":"ধারা","Invalid credentials":"ইমেইল বা পাসওয়ার্ড সঠিক নয়","Too many sign-in attempts. Try again later.":"অনেকবার চেষ্টা হয়েছে। কিছুক্ষণ পর আবার চেষ্টা করুন।"}

def connect(path, mode="rw"):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=" + mode, uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db(path, *, use_wal=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    with closing(connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL" if use_wal else "PRAGMA journal_mode=DELETE")
        db.executescript("BEGIN;\n" + SCHEMA.read_text() + "\n" + UPGRADE.read_text() + "\nCOMMIT;")

def apply_migration(connection, path):
    statement = ""
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            connection.execute(statement)
            statement = ""
    if statement.strip():
        raise RuntimeError("Incomplete pilot database migration")


def prepare_db(db_path, *, verification_enabled=False):
    with closing(connect(db_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if connection.execute("PRAGMA application_id").fetchone()[0] != PILOT_ID or version not in SUPPORTED_SCHEMA_VERSIONS:
            raise RuntimeError("Refusing a non-pilot database or unsupported schema")
        if version == 2:
            apply_migration(connection, UPGRADE)
        if verification_enabled:
            if version != VERIFICATION_SCHEMA_VERSION:
                apply_migration(connection, VERIFICATION_UPGRADE)
            from verification import load_catalog
            load_catalog(connection)


def create_pilot(db_path, secret_key, *, secure=True, enable_ai=False, enable_billing=False,
                 ai_config=None, showcase_until=None, verification_enabled=None):
    if not isinstance(secret_key, str) or len(secret_key) < 32:
        raise ValueError("Set a separate pilot session secret of at least 32 characters")
    if verification_enabled is None:
        verification_enabled = os.getenv("MISTAKE_VERIFICATION_ENABLED", "") == "1"
    prepare_db(db_path, verification_enabled=verification_enabled)
    if enable_ai and not secure:
        raise ValueError("AI pilot requires secure deployment configuration")
    app = Flask(__name__, template_folder="pilot_templates")
    assessment_lock = Lock()
    app.config.update(SECRET_KEY=secret_key, SESSION_COOKIE_NAME="karmolab_pilot_v1",
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=secure,
                      SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=16000,
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
                      MISTAKE_VERIFICATION_ENABLED=verification_enabled)

    def db():
        if "pilot_db" not in g:
            g.pilot_db = connect(db_path)
        return g.pilot_db

    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("pilot_db", None)
        if conn is not None:
            conn.close()

    @app.before_request
    def protect():
        g.viewer = None
        raw = session.get("login_token")
        if isinstance(raw, str) and 40 <= len(raw) <= 100:
            digest = hashlib.sha256(raw.encode()).hexdigest()
            g.viewer = db().execute("""SELECT u.id,u.email,u.role FROM account_sessions s
                JOIN users u ON u.id=s.user_id
                WHERE s.token_hash=? AND s.expires_at>? AND u.active=1""",
                (digest,int(time.time()))).fetchone()
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            want, got = session.get("csrf"), request.form.get("csrf", "")
            if not want or not hmac.compare_digest(want.encode(), got.encode()):
                abort(403)

    @app.after_request
    def response_headers(response):
        response.headers.update({"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
          "Referrer-Policy":"no-referrer", "Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"})
        return response

    def require(role=None):
        if g.viewer is None:
            abort(401)
        if role is not None and g.viewer["role"] != role:
            abort(403)
        return g.viewer["id"]

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    def view(page, **data):
        locale = session.get("locale","en")
        translate = (lambda value: UI.get(value, BN.get(value, value))) if locale == "bn" else (lambda value:value)
        state = data.pop("access", None)
        if state is None and enable_billing and g.viewer is not None and g.viewer["role"] == "trainer":
            state = plan_for(g.viewer["id"])
        return render_template("pilot.html", page=page, csrf=csrf_token(), viewer=g.viewer,
                               cases=CASES, policy=POLICY, locale=locale, tr=translate, access=state,
                               guide=HELP[page][locale], case_titles=CASE_TITLES,
                               route=request.path, billing_enabled=enable_billing, billing_plan=billing, **data)

    def plan_for(trainer_id):
        if not enable_billing:
            return None
        now = int(time.time())
        state = billing.access(db(), trainer_id, now)
        if not state["can_write"] and showcase_until and now < showcase_until:
            account = db().execute("SELECT email FROM users WHERE id=? AND role='trainer'", (trainer_id,)).fetchone()
            if account and account["email"] == "trainer@example.test":
                state.update(status="showcase",can_write=True,
                             until=datetime.fromtimestamp(showcase_until,billing.WORKSPACE_TIMEZONE))
        return state

    def check_access(trainer_id):
        state = plan_for(trainer_id)
        if state and not state["can_write"]:
            return view("locked", access=state), 403
        return None

    @app.post("/language")
    def language():
        value=request.form.get("locale")
        if value not in ("bn","en"):
            abort(400)
        session["locale"]=value
        paths = {"/", url_for("subscription")}
        page = request.form.get("page", "")
        if page not in paths and not re.fullmatch(r"/(?:cohorts|assignments|trainer/assignments)/[0-9]+", page):
            page = url_for("home")
        return redirect(page,code=303)

    def text_field(key, limit):
        v = request.form.get(key, "").strip()
        if not v or len(v) > limit:
            abort(400)
        if key in {"body", "feedback", "name"} and private_text(v):
            abort(422, "Remove contact details, long numbers or codes. Use fictional data. ব্যক্তিগত তথ্য বা গোপন কোড সরিয়ে আবার চেষ্টা করুন।")
        return v

    def trainer_cohort(cid, uid):
        c = db().execute("SELECT id,name FROM cohorts WHERE id=? AND trainer_id=?", (cid,uid)).fetchone()
        if c is None:
            abort(404)
        return c

    def learner_assignment(aid, uid):
        a = db().execute("""SELECT a.id,a.cohort_id,a.case_key,a.lang,c.name,c.trainer_id,
            f.source_assignment_id FROM assignments a
            JOIN enrollments e ON e.cohort_id=a.cohort_id JOIN cohorts c ON c.id=a.cohort_id
            LEFT JOIN practice_followups f ON f.assignment_id=a.id
            WHERE a.id=? AND e.learner_id=? AND (f.learner_id IS NULL OR f.learner_id=e.learner_id)""", (aid,uid)).fetchone()
        if a is None:
            abort(404)
        return a

    @app.get("/")
    def home():
        if g.viewer is None:
            return view("login")
        uid = g.viewer["id"]
        if g.viewer["role"] == "trainer":
            rows = db().execute("SELECT id,name FROM cohorts WHERE trainer_id=? ORDER BY id", (uid,)).fetchall()
            return view("trainer", rows=rows)
        rows = db().execute("""SELECT a.id,a.case_key,c.name,f.source_assignment_id FROM assignments a
            JOIN cohorts c ON c.id=a.cohort_id JOIN enrollments e ON e.cohort_id=c.id
            LEFT JOIN practice_followups f ON f.assignment_id=a.id
            WHERE e.learner_id=? AND (f.learner_id IS NULL OR f.learner_id=e.learner_id) ORDER BY a.id""", (uid,)).fetchall()
        return view("learner", rows=rows)

    def revoke_current():
        token = session.get("login_token")
        if isinstance(token,str):
            with db():
                db().execute("DELETE FROM account_sessions WHERE token_hash=?",
                             (hashlib.sha256(token.encode()).hexdigest(),))

    def allow_login(email):
        # Store keyed digests rather than IP addresses or email addresses.
        now = int(time.time())
        window = now - now % LOGIN_WINDOW
        ip = request.remote_addr or "unknown"
        subjects = [(f"ip:{ip}",30),(f"pair:{ip}:{email.lower()}",8)]
        conn = db()
        with conn:
            conn.execute("DELETE FROM login_limits WHERE window_start<?",(window-LOGIN_WINDOW,))
            allowed = True
            for subject,limit in subjects:
                digest = hmac.new(secret_key.encode(),subject.encode(),hashlib.sha256).hexdigest()
                conn.execute("""INSERT INTO login_limits(subject_hash,window_start,attempts) VALUES (?,?,1)
                    ON CONFLICT(subject_hash,window_start) DO UPDATE SET attempts=MIN(attempts+1,?)""",
                    (digest,window,limit+1))
                row = conn.execute("SELECT attempts FROM login_limits WHERE subject_hash=? AND window_start=?",
                                   (digest,window)).fetchone()
                if row["attempts"] > limit:
                    allowed = False
        return allowed

    @app.post("/login")
    def login():
        email = text_field("email", 254)
        password = request.form.get("password", "")
        if not 1 <= len(password) <= 256:
            abort(400)
        if not allow_login(email):
            return view("login",error="Too many sign-in attempts. Try again later."), 429
        row = db().execute("SELECT id,pw_hash,active FROM users WHERE email=?", (email,)).fetchone()
        valid = check_password_hash(row["pw_hash"] if row else DUMMY_HASH, password)
        if not valid or not row or not row["active"]:
            return view("login", error="Invalid credentials"), 401
        revoke_current()
        token = secrets.token_urlsafe(48)
        now = int(time.time())
        with db():
            db().execute("DELETE FROM account_sessions WHERE expires_at<=?",(now,))
            db().execute("INSERT INTO account_sessions(token_hash,user_id,expires_at) VALUES (?,?,?)",
                         (hashlib.sha256(token.encode()).hexdigest(),row["id"],now+SESSION_TTL))
        locale = session.get("locale","en")
        session.clear()
        session["locale"] = locale
        session.permanent = True
        session["login_token"] = token
        csrf_token()
        return redirect(url_for("home"), code=303)

    @app.post("/logout")
    def logout():
        revoke_current()
        session.clear()
        return redirect(url_for("home"), code=303)

    @app.post("/cohorts")
    def create_cohort():
        uid = require("trainer")
        if blocked := check_access(uid):
            return blocked
        with db():
            cid = db().execute("INSERT INTO cohorts(name,trainer_id) VALUES (?,?)",
                               (text_field("name",100),uid)).lastrowid
        return redirect(url_for("cohort_page",cid=cid), code=303)

    @app.get("/cohorts/<int:cid>")
    def cohort_page(cid):
        uid = require("trainer")
        c = trainer_cohort(cid,uid)
        rows = db().execute("""SELECT a.id,a.case_key,a.lang,f.source_assignment_id FROM assignments a
            LEFT JOIN practice_followups f ON f.assignment_id=a.id WHERE a.cohort_id=? ORDER BY a.id""", (cid,)).fetchall()
        members = db().execute("""SELECT u.email FROM enrollments e JOIN users u ON u.id=e.learner_id
            WHERE e.cohort_id=? ORDER BY u.email""", (cid,)).fetchall()
        return view("cohort", cohort=c, rows=rows, members=members)

    @app.post("/cohorts/<int:cid>/enroll")
    def enroll(cid):
        uid = require("trainer")
        trainer_cohort(cid,uid)
        if blocked := check_access(uid):
            return blocked
        connection = db()
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT id FROM users WHERE email=? AND role='learner' AND active=1",
                               (text_field("email",254),)).fetchone()
            if row is None:
                abort(404)
            seats = {seat[0] for seat in connection.execute("""SELECT DISTINCT e.learner_id FROM enrollments e
                JOIN cohorts c ON c.id=e.cohort_id JOIN users u ON u.id=e.learner_id
                WHERE c.trainer_id=? AND u.active=1""", (uid,))}
            if enable_billing and row["id"] not in seats and len(seats) >= billing.SEATS:
                abort(409, "This plan supports 25 active learners")
            connection.execute("INSERT OR IGNORE INTO enrollments(cohort_id,learner_id) VALUES (?,?)",(cid,row["id"]))
        return redirect(url_for("cohort_page",cid=cid), code=303)

    @app.post("/cohorts/<int:cid>/assign")
    def assign(cid):
        uid = require("trainer")
        trainer_cohort(cid,uid)
        if blocked := check_access(uid):
            return blocked
        key, lang = request.form.get("case"),request.form.get("lang")
        if key not in CASES or lang not in ("bn","en"):
            abort(400)
        with db():
            db().execute("INSERT INTO assignments(cohort_id,case_key,lang) VALUES (?,?,?)",(cid,key,lang))
        return redirect(url_for("cohort_page",cid=cid), code=303)

    def check_verification_pause(uid):
        if verification_enabled:
            from verification import active_test, active_practice
            if active_test(db(), uid) or active_practice(db(), uid, int(time.time())):
                abort(409, "Ordinary practice is paused during an active study session.")

    @app.get("/assignments/<int:aid>")
    def learner_page(aid):
        uid = require("learner")
        check_verification_pause(uid)
        a = learner_assignment(aid,uid)
        rows = db().execute("""SELECT s.id,s.version,s.body,s.assessment,r.score,r.feedback
            FROM submissions s LEFT JOIN reviews r ON r.submission_id=s.id
            WHERE s.assignment_id=? AND s.learner_id=? ORDER BY s.version DESC""",(aid,uid)).fetchall()
        followup = db().execute("SELECT assignment_id FROM practice_followups WHERE source_assignment_id=? AND learner_id=?",
                                (aid,uid)).fetchone()
        return view("assignment", assignment=a, access=plan_for(a["trainer_id"]), followup=followup,
                    rows=[dict(r, result=json.loads(r["assessment"])) for r in rows])

    @app.post("/assignments/<int:aid>")
    def submit(aid):
        uid = require("learner")
        check_verification_pause(uid)
        a = learner_assignment(aid,uid)
        if blocked := check_access(a["trainer_id"]):
            return blocked
        body = text_field("body",1500)
        connection = db()
        with assessment_lock:
            last = connection.execute("""SELECT version,body FROM submissions WHERE assignment_id=? AND learner_id=?
                ORDER BY version DESC LIMIT 1""", (aid,uid)).fetchone()
            if last and last["body"] == body:
                return redirect(url_for("learner_page",aid=aid), code=303)
            result = (review(body,a["case_key"],Path(db_path).with_name("pilot-ai-budget.sqlite3"),config=ai_config)
                      if enable_ai else assess(body,a["case_key"]))
            with connection:
                inserted = connection.execute("""INSERT INTO submissions(assignment_id,learner_id,version,body,assessment)
                    SELECT a.id,e.learner_id,COALESCE((SELECT MAX(s.version) FROM submissions s
                        WHERE s.assignment_id=a.id AND s.learner_id=e.learner_id),0)+1,?,?
                    FROM assignments a JOIN enrollments e ON e.cohort_id=a.cohort_id
                    WHERE a.id=? AND e.learner_id=?""",(body,json.dumps(result,ensure_ascii=False),aid,uid))
                if verification_enabled and inserted.rowcount:
                    from verification import record_assessment
                    record_assessment(connection, a["trainer_id"], uid, inserted.lastrowid, a["case_key"], result)
        return redirect(url_for("learner_page",aid=aid), code=303)

    @app.post("/assignments/<int:aid>/follow-up")
    def open_followup(aid):
        uid = require("learner")
        check_verification_pause(uid)
        assignment = learner_assignment(aid,uid)
        if assignment["source_assignment_id"] is not None:
            abort(404)
        if blocked := check_access(assignment["trainer_id"]):
            return blocked
        connection = db()
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            latest = connection.execute("""SELECT version,assessment FROM submissions WHERE assignment_id=? AND learner_id=?
                ORDER BY version DESC LIMIT 1""", (aid,uid)).fetchone()
            if not latest or latest["version"] < 2:
                abort(409)
            existing = connection.execute("SELECT assignment_id FROM practice_followups WHERE source_assignment_id=? AND learner_id=?",
                                          (aid,uid)).fetchone()
            if existing:
                destination = existing["assignment_id"]
            else:
                # Keep the first learning signal even after the learner fixes it in the revision.
                first = connection.execute("SELECT assessment FROM submissions WHERE assignment_id=? AND learner_id=? AND version=1",
                                           (aid,uid)).fetchone()
                suggested = json.loads(first["assessment"])["next_case"]
                if suggested == assignment["case_key"] or suggested not in CASES:
                    suggested = next(key for key in CASES if key != assignment["case_key"])
                destination = connection.execute("INSERT INTO assignments(cohort_id,case_key,lang) VALUES (?,?,?)",
                                                 (assignment["cohort_id"],suggested,assignment["lang"])).lastrowid
                connection.execute("INSERT INTO practice_followups VALUES (?,?,?)",(destination,aid,uid))
        return redirect(url_for("learner_page",aid=destination), code=303)

    @app.get("/trainer/assignments/<int:aid>")
    def trainer_page(aid):
        uid = require("trainer")
        a = db().execute("""SELECT a.id,a.case_key,c.name FROM assignments a JOIN cohorts c ON c.id=a.cohort_id
                            WHERE a.id=? AND c.trainer_id=?""",(aid,uid)).fetchone()
        if a is None:
            abort(404)
        rows = db().execute("""SELECT s.id,s.version,s.body,s.assessment,u.email,r.feedback,r.score
            FROM submissions s JOIN assignments a ON a.id=s.assignment_id
            JOIN cohorts c ON c.id=a.cohort_id JOIN users u ON u.id=s.learner_id
            LEFT JOIN reviews r ON r.submission_id=s.id AND r.reviewer_id=?
            WHERE a.id=? AND c.trainer_id=? ORDER BY u.email,s.version DESC""",(uid,aid,uid)).fetchall()
        reviews = [dict(r,result=json.loads(r["assessment"])) for r in rows]
        latest = {row["email"]: row for row in reversed(reviews)}
        return view("review",assignment=a,rows=reviews,submitted=len(latest),
                    reviewed=sum(row["score"] is not None for row in latest.values()))

    @app.post("/trainer/submissions/<int:sid>/review")
    def write_review(sid):
        uid = require("trainer")
        score = request.form.get("score")
        if score not in ("0","1","2","3"):
            abort(400)
        note = text_field("feedback",1500)
        row = db().execute("""SELECT a.id FROM submissions s JOIN assignments a ON a.id=s.assignment_id
                JOIN cohorts c ON c.id=a.cohort_id WHERE s.id=? AND c.trainer_id=?""",(sid,uid)).fetchone()
        if row is None:
            abort(404)
        if blocked := check_access(uid):
            return blocked
        with db():
            db().execute("""INSERT INTO reviews(submission_id,reviewer_id,score,feedback) VALUES (?,?,?,?)
                ON CONFLICT(submission_id,reviewer_id) DO UPDATE SET score=excluded.score,feedback=excluded.feedback""",
                (sid,uid,int(score),note))
        return redirect(url_for("trainer_page",aid=row["id"]), code=303)

    @app.route("/subscription",methods=("GET","POST"))
    def subscription():
        uid = require("trainer")
        if not enable_billing:
            abort(404)
        if request.method == "POST":
            plan_for(uid)
            billing.request_invoice(db(),uid,int(time.time()))
            return redirect(url_for("subscription"),code=303)
        invoices = db().execute("""SELECT id,amount_bdt,payment_reference FROM subscription_invoices
            WHERE trainer_id=? ORDER BY id DESC""",(uid,)).fetchall()
        return view("subscription", invoices=invoices)

    if verification_enabled:
        from verification_routes import register
        register(app, db=db, require=require, csrf_token=csrf_token,
                 check_access=check_access, trainer_cohort=trainer_cohort)
    return app

@click.group()
def main():
    pass

@main.command("init")
@click.argument("path", type=click.Path(path_type=Path))
def initialize(path):
    init_db(path)
    click.echo("Created a separate pilot database.")

@main.command("add-user")
@click.argument("path", type=click.Path(path_type=Path,exists=True))
@click.argument("role", type=click.Choice(ROLES))
@click.argument("email")
@click.password_option(confirmation_prompt=True)
def add_user(path,role,email,password):
    if len(password)<12 or len(password)>256 or "@" not in email or len(email)>254:
        raise click.ClickException("Use an email and a password of 12–256 characters")
    prepare_db(path)
    with closing(connect(path)) as connection, connection:
        connection.execute("INSERT INTO users(email,role,pw_hash) VALUES (?,?,?)",
                           (email.strip(),role,generate_password_hash(password)))
    click.echo("Account created.")


@main.command("pending-invoices")
@click.argument("path", type=click.Path(path_type=Path,exists=True))
def pending_invoices(path):
    """List outstanding subscription requests for the workspace operator."""
    prepare_db(path)
    with closing(connect(path)) as connection:
        for invoice in connection.execute("""SELECT i.id,u.email,i.amount_bdt FROM subscription_invoices i
                JOIN users u ON u.id=i.trainer_id WHERE payment_reference IS NULL ORDER BY i.id"""):
            click.echo(f"{invoice['id']}\t{invoice['email']}\tBDT {invoice['amount_bdt']}")


@main.command("activate-invoice")
@click.argument("path", type=click.Path(path_type=Path,exists=True))
@click.argument("invoice_id", type=click.IntRange(min=1))
@click.option("--reference", prompt="Confirmed payment reference")
def activate_invoice(path, invoice_id, reference):
    """Unlock or renew 30 days after the operator verifies settled payment."""
    reference = reference.strip()
    if not 1 <= len(reference) <= 100:
        raise click.ClickException("Use a payment reference between 1 and 100 characters")
    prepare_db(path)
    try:
        with closing(connect(path)) as connection:
            billing.record_payment(connection,invoice_id,reference,int(time.time()))
    except (ValueError, sqlite3.IntegrityError) as exc:
        raise click.ClickException("Invoice or payment reference cannot be applied") from exc
    click.echo("Payment verified and access scheduled.")

@main.command("serve-local")
@click.argument("path", type=click.Path(path_type=Path,exists=True))
@click.option("--port", default=8777)
@click.option("--billing/--no-billing", default=True)
def serve_local(path,port,billing):
    create_pilot(path,secrets.token_urlsafe(48),secure=False,enable_billing=billing).run(host="127.0.0.1",port=port,debug=False)

@main.command("preview")
@click.option("--port",default=8777)
def preview(port):
    """Start a disposable, loopback-only demo with two fictional accounts."""
    with tempfile.TemporaryDirectory(prefix="karmolab-pilot-") as tmp:
        path=Path(tmp)/"pilot.sqlite3"
        init_db(path)
        with closing(connect(path)) as db, db:
            for addr,role in (("trainer@example.test","trainer"),("learner@example.test","learner")):
                password=secrets.token_urlsafe(15)
                db.execute("INSERT INTO users(email,role,pw_hash) VALUES (?,?,?)",
                           (addr,role,generate_password_hash(password)))
                click.echo(f"{addr}   password: {password}")
        click.echo("Temporary local preview; Ctrl+C closes it and removes the test database.")
        create_pilot(path,secrets.token_urlsafe(48),secure=False,enable_billing=True).run(host="127.0.0.1",port=port,debug=False)

if __name__=="__main__":
    main()
