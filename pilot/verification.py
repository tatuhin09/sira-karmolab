"""Data and state transitions for the private trainer verification study."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from uuid import uuid4

from assessment import CASES, POLICY_VERSION

SEED_DIRECTORY = Path(__file__).parent
PARTS = ("a", "b", "c")


def fingerprint(prompt):
    text = " ".join(unicodedata.normalize("NFKC", prompt).casefold().split())
    return hashlib.sha256(text.encode()).hexdigest()


def remember_case(db, trainee, text):
    db.execute("INSERT OR IGNORE INTO verification_cases_seen VALUES (?,?)",
               (trainee, fingerprint(text)))


def load_catalog(db):
    seeds = []
    for path in sorted(SEED_DIRECTORY.glob("verification*_seed.json")):
        seed = json.loads(path.read_text(encoding="utf-8"))
        if seed["policy_id"] != POLICY_VERSION:
            raise RuntimeError("Verification seed requires review for this policy version")
        db.execute("""INSERT OR IGNORE INTO misconceptions(policy_id,code,title,rule_text,config)
                      VALUES (?,?,?,?,?)""", (seed["policy_id"], seed["code"], seed["title"],
                                                seed["rule_text"], json.dumps(seed["config"])))
        seeds.append(seed)
    return seeds


def seed_drafts(db, trainer):
    for seed in load_catalog(db):
        seed_pairs(db, trainer, seed)


def seed_pairs(db, trainer, seed):
    misconception = db.execute("SELECT id FROM misconceptions WHERE code=?", (seed["code"],)).fetchone()[0]
    for item in seed["pairs"]:
        if db.execute("SELECT 1 FROM case_pairs WHERE trainer_id=? AND seed_key=?",
                      (trainer, item["key"])).fetchone():
            continue
        ids = {}
        for part in PARTS:
            if part not in item:
                continue
            rubric = seed["rubric"]["b" if part == "b" else "a"]
            prompt = item[part]
            ids[part] = db.execute("""INSERT INTO verification_cases
                (trainer_id,pool,prompt,fingerprint,evidence_state,expected_action,wrong_actions,rubric_id)
                VALUES (?,?,?,?,?,?,?,?)""", (trainer, item["pool"], prompt, fingerprint(prompt),
                rubric["evidence_state"], rubric["expected_action"],
                json.dumps(rubric["wrong_actions"], ensure_ascii=False),
                seed["config"]["rubric_id"])).lastrowid
        db.execute("""INSERT INTO case_pairs(trainer_id,misconception_id,case_a_id,case_b_id,
                   case_c_id,control_notes,seed_key) VALUES (?,?,?,?,?,?,?)""",
                   (trainer, misconception, ids["a"], ids["b"], ids.get("c"), item["control_notes"], item["key"]))


def pair_cases(db, pair):
    return [db.execute("SELECT * FROM verification_cases WHERE id=? AND trainer_id=?",
                       (pair[f"case_{part}_id"], pair["trainer_id"])).fetchone()
            for part in PARTS if pair[f"case_{part}_id"] is not None]


def review_pair(db, pair, trainer, decision, notes, prompts):
    if pair["status"] != "draft":
        raise ValueError("Only a draft can be edited or reviewed.")
    cases = pair_cases(db, pair)
    if not all(cases):
        raise ValueError("Each case must belong to this trainer.")
    if decision == "edit":
        digests = [fingerprint(prompt) for prompt in prompts]
        if len(set(digests)) != len(cases) or len(prompts) != len(cases):
            raise ValueError("Cases must have different prompts.")
        for case, prompt, digest in zip(cases, prompts, digests, strict=True):
            db.execute("UPDATE verification_cases SET prompt=?,fingerprint=? WHERE id=?",
                       (prompt, digest, case["id"]))
        db.execute("UPDATE case_pairs SET control_notes=? WHERE id=?", (notes, pair["id"]))
        return
    if decision == "approved":
        if not notes or len({(c["pool"], c["rubric_id"]) for c in cases}) != 1:
            raise ValueError("Approval requires controls and a shared pool and rubric.")
        if cases[0]["expected_action"] == cases[1]["expected_action"]:
            raise ValueError("Approval requires opposite actions.")
    elif decision != "rejected":
        raise ValueError("Invalid decision.")
    db.execute("""UPDATE case_pairs SET status=?,control_notes=?,
                  approved_by=CASE WHEN ?='approved' THEN ? END,
                  approved_at=CASE WHEN ?='approved' THEN CURRENT_TIMESTAMP END WHERE id=?""",
               (decision, notes, decision, trainer, decision, pair["id"]))


def new_draft(db, pair, cases, prompts, notes):
    if not all(cases):
        raise ValueError("Missing source cases.")
    ids = []
    for case, prompt in zip(cases, prompts, strict=True):
        ids.append(db.execute("""INSERT INTO verification_cases
            (trainer_id,pool,prompt,fingerprint,evidence_state,expected_action,wrong_actions,rubric_id)
            VALUES (?,?,?,?,?,?,?,?)""", (pair["trainer_id"], case["pool"], prompt, fingerprint(prompt),
            case["evidence_state"], case["expected_action"], case["wrong_actions"], case["rubric_id"])).lastrowid)
    return db.execute("""INSERT INTO case_pairs
        (trainer_id,misconception_id,case_a_id,case_b_id,case_c_id,control_notes)
        VALUES (?,?,?,?,?,?)""", (pair["trainer_id"], pair["misconception_id"], ids[0], ids[1],
                                  ids[2] if len(ids) == 3 else None, notes)).lastrowid


def record_assessment(db, trainer, trainee, submission_id, case_key, result):
    message = CASES[case_key]["message"]
    for prompt in message.values():
        remember_case(db, trainee, prompt)
    for prompt in result.get("next_message", {}).values():
        remember_case(db, trainee, prompt)
    for row in db.execute("SELECT id,config FROM misconceptions WHERE policy_id=?", (POLICY_VERSION,)):
        config = json.loads(row["config"])
        if "kind" not in config:
            continue
        finding = any(
            cue["kind"] == config["kind"] and cue["clause"] == config["clause"]
            and re.search(config["terms"], cue.get("quote", ""), re.IGNORECASE)
            for cue in result["findings"]
        )
        if config["evidence"] not in CASES[case_key]["provided"]:
            continue
        # The finding is a review signal, regardless of provider. No extra model request.
        db.execute("""INSERT OR IGNORE INTO misconception_events
            (trainee_id,trainer_id,misconception_id,source,present,confidence,evidence_ref)
            VALUES (?,?,?,'system',?,?,?)""",
            (trainee, trainer, row["id"], int(finding), 0.6 if finding else 0.5, submission_id))


def learner_signal(db, trainer, trainee, misconception):
    return db.execute("""SELECT present FROM misconception_events
        WHERE trainer_id=? AND trainee_id=? AND misconception_id=?
        ORDER BY (source='trainer' AND evidence_ref IS NULL) DESC, (source='trainer') DESC,detected_at DESC,id DESC LIMIT 1""", (trainer, trainee, misconception)).fetchone()


def select_verification_pair(db, trainee_id, misconception_id, *, trainer_id, pool, allow_seed=True):
    """Return the first approved pair whose prompts are fresh for this learner."""
    existing_prompts = {fingerprint(prompt) for case in CASES.values()
                        for prompt in case["message"].values()}
    seen = existing_prompts | {r[0] for r in db.execute(
        "SELECT fingerprint FROM verification_cases_seen WHERE trainee_id=?", (trainee_id,))}
    # Older assessments can expose a follow-up in feedback before it is opened.
    for row in db.execute("SELECT assessment FROM submissions WHERE learner_id=?", (trainee_id,)):
        for prompt in json.loads(row["assessment"]).get("next_message", {}).values():
            seen.add(fingerprint(prompt))
    pairs = db.execute("""SELECT p.* FROM case_pairs p JOIN verification_cases a ON a.id=p.case_a_id
        WHERE p.trainer_id=? AND p.misconception_id=? AND a.pool=? AND p.status='approved'
        AND (? OR p.seed_key IS NULL) ORDER BY p.id""",
        (trainer_id, misconception_id, pool, allow_seed))
    for pair in pairs:
        cases = pair_cases(db, pair)
        if all(c and c["pool"] == pool and c["fingerprint"] not in seen for c in cases):
            return pair, cases
    return None


def balanced_choice(counts, seed, key):
    smallest = min(counts.values())
    choices = sorted(name for name, count in counts.items() if count == smallest)
    digest = hashlib.sha256(f"{seed}:{key}".encode()).digest()
    return choices[int.from_bytes(digest, "big") % len(choices)]


def active_test(db, trainee):
    return db.execute("""SELECT 1 FROM verification_attempts a
         JOIN verification_items i ON i.attempt_id=a.id
         WHERE a.trainee_id=? AND i.answer IS NULL LIMIT 1""", (trainee,)).fetchone() is not None


def active_practice(db, trainee, now, *, excluding_cohort=None):
    return db.execute("""SELECT 1 FROM study_practice WHERE trainee_id=? AND ends_at>?
                         AND (? IS NULL OR cohort_id<>?) LIMIT 1""",
                      (trainee, now, excluding_cohort, excluding_cohort)).fetchone() is not None


def open_attempt(db, study, trainee, phase):
    cohort = study["cohort_id"]
    existing = db.execute("""SELECT id FROM verification_attempts
        WHERE cohort_id=? AND trainee_id=? AND phase=?""", (cohort, trainee, phase)).fetchone()
    if existing:
        return existing["id"]
    selection = select_verification_pair(
        db, trainee, study["misconception_id"], trainer_id=study["trainer_id"],
        pool="baseline" if phase == "baseline" else "verification",
        allow_seed=study["data_kind"] == "SIMULATED")
    if selection is None:
        return None
    pair, cases = selection
    counts = dict(A_first=0, B_first=0)
    for row in db.execute("""SELECT case_order,count(*) AS n FROM verification_attempts
                          WHERE cohort_id=? AND phase=? GROUP BY case_order""", (cohort, phase)):
        counts[row["case_order"]] = row["n"]
    order = balanced_choice(counts, study["seed"], f"{phase}:{trainee}")
    attempt = uuid4().hex
    db.execute("""INSERT INTO verification_attempts(id,cohort_id,trainee_id,pair_id,case_order,phase)
                  VALUES (?,?,?,?,?,?)""", (attempt, cohort, trainee, pair["id"], order, phase))
    if order == "B_first":
        cases[0], cases[1] = cases[1], cases[0]
    for position, case in enumerate(cases, 1):
        remember_case(db, trainee, case["prompt"])
        db.execute("INSERT INTO verification_items(id,attempt_id,case_id,position) VALUES (?,?,?,?)",
                   (uuid4().hex, attempt, case["id"], position))
    return attempt


def assign_group(db, study, trainee):
    cid = study["cohort_id"]
    existing = db.execute("SELECT study_group FROM experiment_groups WHERE cohort_id=? AND trainee_id=?",
                          (cid, trainee)).fetchone()
    if existing:
        return existing["study_group"]
    scores = db.execute("""SELECT s.policy_error FROM verification_attempts a
        JOIN verification_items i ON i.attempt_id=a.id
        JOIN verification_scores s ON s.item_id=i.id
        WHERE a.cohort_id=? AND a.trainee_id=? AND a.phase='baseline'
          AND i.position<=2 AND s.scorer_id=?""", (cid, trainee, study["trainer_id"])).fetchall()
    if len(scores) != 2:
        return None
    strata = str(sum(r["policy_error"] for r in scores))
    counts = dict(targeted=0, standard=0)
    for row in db.execute("""SELECT study_group,count(*) AS n FROM experiment_groups WHERE cohort_id=?
                          AND strata=? GROUP BY study_group""", (cid, strata)):
        counts[row["study_group"]] = row["n"]
    arm = balanced_choice(counts, study["seed"], f"allocation:{trainee}")
    db.execute("""INSERT INTO experiment_groups(cohort_id,trainee_id,study_group,strata) VALUES (?,?,?,?)""",
               (cid, trainee, arm, strata))
    return arm


def ensure_practice(db, study, trainee, now):
    cid = study["cohort_id"]
    row = db.execute("SELECT * FROM study_practice WHERE cohort_id=? AND trainee_id=?", (cid, trainee)).fetchone()
    if row is not None:
        return row
    arm = assign_group(db, study, trainee)
    if arm is None:
        return None
    config = json.loads(study["config"])
    if len(config["targeted"]) != len(config["standard"]) or not config[arm] or not set(config[arm]) <= CASES.keys():
        raise ValueError("Invalid practice plan.")
    db.execute("INSERT INTO study_practice VALUES (?,?,?,?)", (cid, trainee, now, now + study["practice_seconds"]))
    db.executemany("""INSERT INTO study_practice_items(cohort_id,trainee_id,position,case_key)
                      VALUES (?,?,?,?)""", ((cid, trainee, n, key) for n, key in enumerate(config[arm], 1)))
    return db.execute("SELECT * FROM study_practice WHERE cohort_id=? AND trainee_id=?", (cid, trainee)).fetchone()


def scorecard(db, study):
    rows = db.execute("""SELECT g.trainee_id,g.study_group,
        EXISTS(SELECT 1 FROM study_practice p WHERE p.cohort_id=g.cohort_id AND p.trainee_id=g.trainee_id
            AND NOT EXISTS(SELECT 1 FROM study_practice_items i
                WHERE i.cohort_id=p.cohort_id AND i.trainee_id=p.trainee_id AND i.answer IS NULL)) AS practice_completed
        FROM experiment_groups g
        WHERE g.cohort_id=?""", (study["cohort_id"],)).fetchall()
    results = {(arm, phase): {"assigned": 0, "practice_completed": 0, "n": 0, "errors": 0, "answers_scored": 0}
               for arm in ("targeted", "standard") for phase in ("baseline", "final")}
    for row in rows:
        for phase in ("baseline", "final"):
            counts = results[(row["study_group"], phase)]
            counts["assigned"] += 1
            counts["practice_completed"] += row["practice_completed"]
            scored = db.execute("""SELECT s.policy_error FROM verification_attempts a
                JOIN verification_items i ON i.attempt_id=a.id
                JOIN verification_scores s ON s.item_id=i.id
                WHERE a.cohort_id=? AND a.trainee_id=? AND a.phase=? AND i.position<=2 AND s.scorer_id=?""",
                (study["cohort_id"], row["trainee_id"], phase, study["trainer_id"])).fetchall()
            if len(scored) == 2:
                counts["n"] += 1
                counts["errors"] += sum(r["policy_error"] for r in scored)
                counts["answers_scored"] += 2
    return [{"data_kind": study["data_kind"], "group": arm, "phase": phase, **counts}
            for (arm, phase), counts in results.items()]


def label_agreement(db, study):
    counts = {(system, trainer): 0 for system in (0, 1) for trainer in (0, 1)}
    for row in db.execute("""SELECT system.present AS model, trainer.present AS human FROM misconception_events trainer
        JOIN misconception_events system ON system.evidence_ref=trainer.evidence_ref
          AND system.misconception_id=trainer.misconception_id AND system.trainer_id=trainer.trainer_id
          AND system.trainee_id=trainer.trainee_id AND system.source='system'
        JOIN submissions submitted ON submitted.id=trainer.evidence_ref
        JOIN assignments assignment ON assignment.id=submitted.assignment_id
        WHERE assignment.cohort_id=? AND trainer.trainer_id=? AND trainer.misconception_id=?
          AND trainer.source='trainer'""",
        (study["cohort_id"], study["trainer_id"], study["misconception_id"])):
        counts[(row["model"], row["human"])] += 1
    n = sum(counts.values())
    matches = counts[(0, 0)] + counts[(1, 1)]
    agreement = matches / n if n else None
    chance = sum(sum(counts[(label, h)] for h in (0, 1)) *
                 sum(counts[(m, label)] for m in (0, 1)) for label in (0, 1)) / n**2 if n else None
    return {"n": n, "matches": matches, "agreement": agreement,
            "kappa": (agreement - chance) / (1 - chance) if chance is not None and chance < 1 else None}
