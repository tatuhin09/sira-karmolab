"""HTTP endpoints for the flag-gated verification study."""
import csv
import io
import json
from review_rules import private_text
import secrets
import sqlite3
import time

from flask import Blueprint, Response, abort, jsonify, redirect, render_template, request, session, url_for

import verification as v
from assessment import CASES, POLICY, assess


def register(app, *, db, require, csrf_token, check_access, trainer_cohort):
    routes = Blueprint("verification", __name__)

    def page(screen, **data):
        return render_template("verification.html", screen=screen, csrf=csrf_token(),
                               locale=session.get("locale", "en"), **data)

    def back(endpoint, **values):
        return redirect(url_for(f"verification.{endpoint}", **values), code=303)

    def field(name, limit=1500):
        value = request.form.get(name, "").strip()
        if not value or len(value) > limit:
            abort(400)
        if (name in {"body", "notes"} or name.startswith("prompt_")) and private_text(value):
            abort(422, "Remove contact details or codes. ব্যক্তিগত তথ্য বা গোপন কোড সরিয়ে আবার চেষ্টা করুন।")
        return value

    def owned_study(cid, trainer):
        trainer_cohort(cid, trainer)
        return db().execute("""SELECT s.*,c.trainer_id,m.config,m.title FROM verification_studies s
            JOIN cohorts c ON c.id=s.cohort_id JOIN misconceptions m ON m.id=s.misconception_id
            WHERE s.cohort_id=?""", (cid,)).fetchone()

    def enrolled_study(cid, trainee):
        study = db().execute("""SELECT s.*,c.trainer_id,m.config FROM verification_studies s
            JOIN cohorts c ON c.id=s.cohort_id JOIN enrollments e ON e.cohort_id=c.id
            JOIN misconceptions m ON m.id=s.misconception_id
            WHERE c.id=? AND e.learner_id=?""", (cid, trainee)).fetchone()
        if study is None:
            abort(404)
        return study

    @routes.get("/verification")
    def learner_list():
        uid = require("learner")
        rows = db().execute("""SELECT c.id,c.name FROM verification_studies s JOIN cohorts c ON c.id=s.cohort_id
            JOIN enrollments e ON e.cohort_id=c.id WHERE e.learner_id=? ORDER BY c.id""", (uid,)).fetchall()
        return page("learner_list", rows=rows)

    @routes.get("/trainer/verification/<int:cid>")
    def trainer(cid):
        uid = require("trainer")
        study = owned_study(cid, uid)
        pairs = db().execute("""SELECT p.id,p.status,a.pool,m.title FROM case_pairs p
            JOIN verification_cases a ON a.id=p.case_a_id JOIN misconceptions m ON m.id=p.misconception_id
            WHERE p.trainer_id=? ORDER BY p.id""", (uid,)).fetchall()
        bank = db().execute("SELECT id,title FROM misconceptions ORDER BY id").fetchall()
        members = db().execute("""SELECT u.id,u.email FROM users u JOIN enrollments e ON e.learner_id=u.id
            WHERE e.cohort_id=? ORDER BY u.id""", (cid,)).fetchall()
        approvals = [row for row in pairs if row["status"] == "approved"]
        needs = []
        samples = []
        if study:
            for member in members:
                for phase, pool in (("baseline", "baseline"), ("final", "verification")):
                    exists = db().execute("""SELECT 1 FROM verification_attempts
                        WHERE cohort_id=? AND trainee_id=? AND phase=?""", (cid, member["id"], phase)).fetchone()
                    if exists is None and v.select_verification_pair(
                            db(), member["id"], study["misconception_id"], trainer_id=uid, pool=pool,
                            allow_seed=study["data_kind"] == "SIMULATED") is None:
                        needs.append((member["email"], phase))
            samples = db().execute("""SELECT s.id,s.body,s.learner_id,u.email FROM submissions s
                JOIN assignments a ON a.id=s.assignment_id JOIN users u ON u.id=s.learner_id
                JOIN misconception_events m ON m.evidence_ref=s.id AND m.source='system'
                WHERE a.cohort_id=? AND m.misconception_id=? AND m.trainer_id=?
                ORDER BY s.id DESC LIMIT 30""", (cid, study["misconception_id"], uid)).fetchall()
        return page("trainer", cid=cid, study=study, pairs=pairs, banks=bank, members=members,
                    needs=needs, samples=samples, approvals=len(approvals))

    @routes.post("/trainer/verification/<int:cid>/seed")
    def seed(cid):
        uid = require("trainer")
        trainer_cohort(cid, uid)
        if blocked := check_access(uid):
            return blocked
        conn = db()
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            v.seed_drafts(conn, uid)
        return back("trainer", cid=cid)

    @routes.route("/trainer/verification/<int:cid>/pairs/<int:pid>", methods=("GET", "POST"))
    def pair(cid, pid):
        uid = require("trainer")
        trainer_cohort(cid, uid)
        conn = db()
        if request.method == "GET":
            row = conn.execute("SELECT * FROM case_pairs WHERE id=? AND trainer_id=?", (pid, uid)).fetchone()
            if row is None:
                abort(404)
            cases = [dict(case, wrong=json.loads(case["wrong_actions"])) for case in v.pair_cases(conn, row)]
            return page("pair", cid=cid, pair=row, cases=cases)
        if blocked := check_access(uid):
            return blocked
        decision = field("decision", 10)
        notes = field("notes", 1500)
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT * FROM case_pairs WHERE id=? AND trainer_id=?", (pid, uid)).fetchone()
                if row is None:
                    abort(404)
                prompts = [field(f"prompt_{i}") for i, _ in enumerate(v.pair_cases(conn, row), 1)] if decision == "edit" else []
                if decision == "approved":
                    displayed = v.pair_cases(conn, row)
                    if request.form.get("controls") != "confirmed":
                        abort(400, "Confirm the case controls before approving.")
                    if any(request.form.get(f"prompt_{i}", "").strip() != case["prompt"]
                           for i, case in enumerate(displayed, 1)):
                        abort(409, "Save edits before approving.")
                v.review_pair(conn, row, uid, decision, notes, prompts)
        except (ValueError, sqlite3.IntegrityError):
            abort(409, "This revision or decision cannot be applied.")
        return back("trainer", cid=cid)

    @routes.post("/trainer/verification/<int:cid>/pairs/<int:pid>/new-draft")
    def new_draft(cid, pid):
        uid = require("trainer")
        trainer_cohort(cid, uid)
        if blocked := check_access(uid):
            return blocked
        conn = db()
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                base = conn.execute("SELECT * FROM case_pairs WHERE id=? AND trainer_id=?", (pid, uid)).fetchone()
                if base is None:
                    abort(404)
                cases = v.pair_cases(conn, base)
                prompts = [field(f"prompt_{i}") for i in range(1, len(cases) + 1)]
                new_id = v.new_draft(conn, base, cases, prompts, field("notes"))
        except (ValueError, sqlite3.IntegrityError):
            abort(409, "Use fresh distinct prompts for every case.")
        return back("pair", cid=cid, pid=new_id)

    @routes.post("/trainer/verification/<int:cid>/start")
    def start(cid):
        uid = require("trainer")
        trainer_cohort(cid, uid)
        if blocked := check_access(uid):
            return blocked
        kind, mid = field("data_kind", 9), field("misconception", 12)
        if kind not in {"REAL", "SIMULATED"} or not mid.isdecimal():
            abort(400)
        with db():
            if db().execute("SELECT 1 FROM misconceptions WHERE id=?", (mid,)).fetchone() is None:
                abort(400)
            db().execute("""INSERT OR IGNORE INTO verification_studies
                (cohort_id,misconception_id,seed,practice_seconds,data_kind) VALUES (?,?,?,300,?)""",
                (cid, int(mid), secrets.token_hex(16), kind))
        return back("trainer", cid=cid)

    @routes.post("/trainer/verification/<int:cid>/label")
    def label(cid):
        uid = require("trainer")
        study = owned_study(cid, uid)
        if study is None:
            abort(404)
        if blocked := check_access(uid):
            return blocked
        trainee, present = field("trainee", 12), field("present", 1)
        evidence = request.form.get("evidence", "").strip()
        if private_text(evidence):
            abort(422, "Use a fictional reference.")
        if not trainee.isdecimal() or present not in {"0", "1"} or (evidence and not evidence.isdecimal()):
            abort(400)
        if db().execute("SELECT 1 FROM enrollments WHERE cohort_id=? AND learner_id=?", (cid, trainee)).fetchone() is None:
            abort(404)
        if evidence and db().execute("""SELECT 1 FROM submissions s JOIN assignments a ON a.id=s.assignment_id
            WHERE s.id=? AND s.learner_id=? AND a.cohort_id=?""", (evidence, trainee, cid)).fetchone() is None:
            abort(404)
        with db():
            db().execute("""INSERT INTO misconception_events
                (trainee_id,trainer_id,misconception_id,source,present,confidence,evidence_ref)
                VALUES (?,?,?,'trainer',?,1,?)
                ON CONFLICT(trainer_id,misconception_id,source,evidence_ref) DO UPDATE SET
                  present=excluded.present,detected_at=CURRENT_TIMESTAMP""",
                (int(trainee), uid, study["misconception_id"], int(present), int(evidence) if evidence else None))
        return back("trainer", cid=cid)

    @routes.get("/verification/<int:cid>")
    def learner(cid):
        uid = require("learner")
        study = enrolled_study(cid, uid)
        signal = v.learner_signal(db(), study["trainer_id"], uid, study["misconception_id"])
        return page("learner", cid=cid, eligible=bool(signal and signal["present"]), kind=study["data_kind"])

    @routes.post("/verification/<int:cid>/<phase>/start")
    def begin(cid, phase):
        uid = require("learner")
        study = enrolled_study(cid, uid)
        if phase not in ("baseline", "final"):
            abort(404)
        if blocked := check_access(study["trainer_id"]):
            return blocked
        conn = db()
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute("""SELECT id FROM verification_attempts
                WHERE cohort_id=? AND trainee_id=? AND phase=?""", (cid, uid, phase)).fetchone()
            if previous:
                return back("test", attempt=previous["id"])
            if v.active_test(conn, uid):
                abort(409, "Finish the current verification test.")
            now = int(time.time())
            if v.active_practice(conn, uid, now):
                abort(409, "Finish the current practice session.")
            if phase == "final":
                practice = conn.execute("SELECT 1 FROM study_practice WHERE cohort_id=? AND trainee_id=?",
                                        (cid, uid)).fetchone()
                if practice is None:
                    abort(409, "Finish the scheduled practice before starting the final test.")
            else:
                eligible = v.learner_signal(conn, study["trainer_id"], uid, study["misconception_id"])
                if not eligible or not eligible["present"]:
                    abort(409, "Ask your trainer to confirm participation.")
            attempt = v.open_attempt(conn, study, uid, phase)
        if attempt is None:
            return page("needs", cid=cid, kind=study["data_kind"]), 409
        return back("test", attempt=attempt)

    def own_attempt(attempt, trainee):
        row = db().execute("""SELECT a.id,a.cohort_id,c.trainer_id,s.data_kind FROM verification_attempts a
            JOIN cohorts c ON c.id=a.cohort_id JOIN verification_studies s ON s.cohort_id=c.id
            JOIN enrollments e ON e.cohort_id=c.id AND e.learner_id=a.trainee_id
            WHERE a.id=? AND a.trainee_id=?""", (attempt, trainee)).fetchone()
        if row is None:
            abort(404)
        return row

    @routes.route("/verification/test/<attempt>", methods=("GET", "POST"))
    def test(attempt):
        uid = require("learner")
        row = own_attempt(attempt, uid)
        conn = db()
        if request.method == "POST":
            if blocked := check_access(row["trainer_id"]):
                return blocked
            item, answer = field("item", 32), field("body")
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                next_item = conn.execute("""SELECT id FROM verification_items WHERE attempt_id=?
                    AND answer IS NULL ORDER BY position LIMIT 1""", (attempt,)).fetchone()
                if next_item is None or next_item["id"] != item:
                    saved = conn.execute("SELECT answer FROM verification_items WHERE id=? AND attempt_id=?",
                                         (item, attempt)).fetchone()
                    if saved is None or saved["answer"] != answer:
                        abort(409)
                else:
                    conn.execute("UPDATE verification_items SET answer=?,answered_at=CURRENT_TIMESTAMP WHERE id=?",
                                 (answer, item))
            return back("test", attempt=attempt)
        item = conn.execute("""SELECT i.id,i.position,c.prompt FROM verification_items i
            JOIN verification_cases c ON c.id=i.case_id WHERE i.attempt_id=?
            AND i.answer IS NULL ORDER BY i.position LIMIT 1""", (attempt,)).fetchone()
        scores = []
        if item is None and not v.active_test(conn, uid):
            final_submitted = conn.execute("""SELECT 1 FROM verification_attempts a
                WHERE a.cohort_id=? AND a.trainee_id=? AND a.phase='final'""",
                (row["cohort_id"], uid)).fetchone()
            if final_submitted:
                scored = conn.execute("""SELECT i.answer,c.prompt,c.expected_action,s.policy_error,s.communication_score,s.notes
                    FROM verification_items i JOIN verification_cases c ON c.id=i.case_id
                    LEFT JOIN verification_scores s ON s.item_id=i.id AND s.scorer_id=?
                    WHERE i.attempt_id=? ORDER BY i.position""", (row["trainer_id"], attempt)).fetchall()
                if scored and all(score["policy_error"] is not None for score in scored):
                    scores = scored
        return page("test", cid=row["cohort_id"], kind=row["data_kind"],
                    attempt=attempt, item=item, scores=scores)

    @routes.post("/verification/test/<attempt>/hint")
    def hint(attempt):
        own_attempt(attempt, require("learner"))
        return jsonify(error="HINTS_DISABLED_DURING_VERIFICATION"), 403

    @routes.route("/verification/<int:cid>/practice", methods=("GET", "POST"))
    def practice(cid):
        uid = require("learner")
        study = enrolled_study(cid, uid)
        conn = db()
        interval = conn.execute("SELECT * FROM study_practice WHERE cohort_id=? AND trainee_id=?",
                                (cid, uid)).fetchone()
        if v.active_test(conn, uid):
            abort(409, "Practice is paused until the current test is submitted.")
        now = int(time.time())
        if request.method == "POST":
            if blocked := check_access(study["trainer_id"]):
                return blocked
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                now = int(time.time())
                if v.active_test(conn, uid):
                    abort(409, "Practice is paused until the current test is submitted.")
                if request.form.get("start") == "1":
                    if v.active_practice(conn, uid, now, excluding_cohort=cid):
                        abort(409, "Finish the current practice session.")
                    if v.ensure_practice(conn, study, uid, now) is None:
                        abort(409, "Wait for blind baseline scoring before starting practice.")
                else:
                    interval = conn.execute(
                        "SELECT ends_at FROM study_practice WHERE cohort_id=? AND trainee_id=?",
                        (cid, uid)).fetchone()
                    if interval is None or now >= interval["ends_at"]:
                        abort(409, "The practice window ended.")
                    current = conn.execute("""SELECT * FROM study_practice_items WHERE cohort_id=?
                        AND trainee_id=? AND answer IS NULL ORDER BY position LIMIT 1""", (cid, uid)).fetchone()
                    if current is None or field("position", 3) != str(current["position"]):
                        abort(409)
                    answer = field("body")
                    signal = assess(answer, current["case_key"])
                    conn.execute("""UPDATE study_practice_items SET answer=?,assessment=?,answered_at=CURRENT_TIMESTAMP
                        WHERE cohort_id=? AND trainee_id=? AND position=?""",
                        (answer, json.dumps(signal["findings"], ensure_ascii=False), cid, uid, current["position"]))
            return back("practice", cid=cid)
        rows = conn.execute("""SELECT * FROM study_practice_items WHERE cohort_id=? AND trainee_id=?
                            ORDER BY position""", (cid, uid)).fetchall()
        current = next((r for r in rows if r["answer"] is None), None)
        completed = [json.loads(r["assessment"]) for r in rows if r["assessment"] is not None]
        # This study's approved test materials are Bangla, so keep practice in the same language.
        return page("practice", cid=cid, interval=interval, current=current, findings=completed, policy=POLICY,
                    expires=max(0, interval["ends_at"] - now) if interval else None, kind=study["data_kind"],
                    prompt=CASES[current["case_key"]]["message"]["bn"] if current else None)

    def blind_items(cid, scorer):
        # Do not supply identity, group, phase, tags, or model output to the scoring renderer/API.
        return db().execute("""SELECT i.id,c.prompt,i.answer,c.expected_action,c.wrong_actions,c.rubric_id
            FROM verification_items i JOIN verification_cases c ON c.id=i.case_id
            JOIN verification_attempts a ON a.id=i.attempt_id
            WHERE a.cohort_id=? AND i.answer IS NOT NULL AND NOT EXISTS
            (SELECT 1 FROM verification_items pending WHERE pending.attempt_id=a.id AND pending.answer IS NULL)
            AND NOT EXISTS(SELECT 1 FROM verification_scores s WHERE s.item_id=i.id AND s.scorer_id=?)
            ORDER BY i.id""", (cid, scorer)).fetchall()

    @routes.get("/trainer/verification/<int:cid>/scoring")
    def scoring(cid):
        uid = require("trainer")
        study = owned_study(cid, uid)
        if study is None:
            abort(404)
        items = [dict(item, wrong=json.loads(item["wrong_actions"])) for item in blind_items(cid, uid)]
        if request.accept_mimetypes.best == "application/json":
            return jsonify(data_kind=study["data_kind"], items=items)
        return page("scoring", cid=cid, items=items, kind=study["data_kind"])

    @routes.post("/trainer/verification/<int:cid>/scoring")
    def save_score(cid):
        uid = require("trainer")
        study = owned_study(cid, uid)
        if study is None:
            abort(404)
        if blocked := check_access(uid):
            return blocked
        item = field("item", 32)
        error, communication = field("policy_error", 1), field("communication", 1)
        notes = field("notes")
        if error not in {"0", "1"} or communication not in {"0", "1", "2", "3"}:
            abort(400)
        with db():
            db().execute("BEGIN IMMEDIATE")
            row = next((r for r in blind_items(cid, uid) if r["id"] == item), None)
            if row is None:
                abort(404)
            reason = request.form.get("error_code") or None
            if reason is not None and (error == "0" or reason not in {
                    entry["code"] for entry in json.loads(row["wrong_actions"])
            }):
                abort(400)
            db().execute("""INSERT INTO verification_scores
                (item_id,scorer_id,policy_error,communication_score,error_code,notes)
                VALUES (?,?,?,?,?,?)""", (item, uid, int(error), int(communication), reason, notes))
            baseline = db().execute("""SELECT a.trainee_id FROM verification_attempts a
                JOIN verification_items scored ON scored.attempt_id=a.id
                WHERE scored.id=? AND a.phase='baseline' AND NOT EXISTS (
                    SELECT 1 FROM verification_items i WHERE i.attempt_id=a.id AND NOT EXISTS (
                        SELECT 1 FROM verification_scores s WHERE s.item_id=i.id AND s.scorer_id=?
                    )
                )""", (item, uid)).fetchone()
            if baseline is not None:
                v.assign_group(db(), study, baseline["trainee_id"])
        return back("scoring", cid=cid)

    @routes.get("/trainer/verification/<int:cid>/report")
    def report(cid):
        uid = require("trainer")
        study = owned_study(cid, uid)
        if study is None:
            abort(404)
        rows, agreement = v.scorecard(db(), study), v.label_agreement(db(), study)
        for row in rows:
            row["policy_error_rate"] = (
                row["errors"] / row["answers_scored"] if row["answers_scored"] else None
            )
        if request.args.get("format") == "csv":
            out = io.StringIO(newline="")
            writer = csv.DictWriter(out, ("data_kind", "group", "phase", "assigned", "practice_completed", "n", "errors",
                                         "answers_scored", "policy_error_rate", "agreement_n",
                                         "agreement_matches", "agreement_rate", "kappa"))
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row, agreement_n=agreement["n"],
                                     agreement_matches=agreement["matches"],
                                     agreement_rate=agreement["agreement"], kappa=agreement["kappa"]))
            return Response(out.getvalue(), mimetype="text/csv",
                            headers={"Content-Disposition": "attachment; filename=karmolab-verification.csv"})
        return page("report", cid=cid, rows=rows, agreement=agreement, kind=study["data_kind"])

    app.register_blueprint(routes)
