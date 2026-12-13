CREATE TABLE IF NOT EXISTS misconceptions (
    id INTEGER PRIMARY KEY, policy_id TEXT NOT NULL, code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL, rule_text TEXT NOT NULL, config TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS verification_cases (
    id INTEGER PRIMARY KEY, trainer_id INTEGER NOT NULL REFERENCES users(id),
    pool TEXT NOT NULL CHECK(pool IN ('baseline','verification')),
    prompt TEXT NOT NULL, fingerprint TEXT NOT NULL, evidence_state TEXT NOT NULL,
    expected_action TEXT NOT NULL, wrong_actions TEXT NOT NULL, rubric_id TEXT NOT NULL,
    UNIQUE(trainer_id,fingerprint)
);
CREATE TABLE IF NOT EXISTS case_pairs (
    id INTEGER PRIMARY KEY, trainer_id INTEGER NOT NULL REFERENCES users(id),
    misconception_id INTEGER NOT NULL REFERENCES misconceptions(id),
    case_a_id INTEGER NOT NULL REFERENCES verification_cases(id),
    case_b_id INTEGER NOT NULL REFERENCES verification_cases(id),
    case_c_id INTEGER REFERENCES verification_cases(id),
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','rejected')),
    approved_by INTEGER REFERENCES users(id), approved_at TEXT,
    control_notes TEXT NOT NULL DEFAULT '', seed_key TEXT,
    UNIQUE(trainer_id,seed_key),
    CHECK(case_a_id<>case_b_id AND (case_c_id IS NULL OR
          (case_c_id<>case_a_id AND case_c_id<>case_b_id)))
);
CREATE TABLE IF NOT EXISTS misconception_events (
    id INTEGER PRIMARY KEY, trainee_id INTEGER NOT NULL REFERENCES users(id),
    trainer_id INTEGER NOT NULL REFERENCES users(id), misconception_id INTEGER NOT NULL REFERENCES misconceptions(id),
    source TEXT NOT NULL CHECK(source IN ('system','trainer')),
    present INTEGER NOT NULL CHECK(present IN (0,1)),
    confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
    evidence_ref INTEGER REFERENCES submissions(id),
    detected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(trainer_id,misconception_id,source,evidence_ref)
);
CREATE INDEX IF NOT EXISTS misconception_owner ON misconception_events(trainer_id,trainee_id,misconception_id,id);
CREATE TABLE IF NOT EXISTS verification_studies (
    cohort_id INTEGER PRIMARY KEY REFERENCES cohorts(id),
    misconception_id INTEGER NOT NULL REFERENCES misconceptions(id),
    seed TEXT NOT NULL, practice_seconds INTEGER NOT NULL CHECK(practice_seconds>0),
    data_kind TEXT NOT NULL CHECK(data_kind IN ('REAL','SIMULATED'))
);
CREATE TABLE IF NOT EXISTS experiment_groups (
    cohort_id INTEGER NOT NULL REFERENCES verification_studies(cohort_id),
    trainee_id INTEGER NOT NULL REFERENCES users(id),
    study_group TEXT NOT NULL CHECK(study_group IN ('targeted','standard')),
    strata TEXT NOT NULL, assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(cohort_id,trainee_id)
);
CREATE TABLE IF NOT EXISTS verification_cases_seen (
    trainee_id INTEGER NOT NULL REFERENCES users(id),
    fingerprint TEXT NOT NULL, PRIMARY KEY(trainee_id,fingerprint)
);
CREATE TABLE IF NOT EXISTS verification_attempts (
    id TEXT PRIMARY KEY, cohort_id INTEGER NOT NULL REFERENCES verification_studies(cohort_id),
    trainee_id INTEGER NOT NULL REFERENCES users(id), pair_id INTEGER NOT NULL REFERENCES case_pairs(id),
    case_order TEXT NOT NULL CHECK(case_order IN ('A_first','B_first')),
    phase TEXT NOT NULL CHECK(phase IN ('baseline','final')),
    ai_hint_used INTEGER NOT NULL DEFAULT 0 CHECK(ai_hint_used=0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(cohort_id,trainee_id,phase)
);
CREATE TABLE IF NOT EXISTS verification_items (
    id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL REFERENCES verification_attempts(id),
    case_id INTEGER NOT NULL REFERENCES verification_cases(id),
    position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 3),
    answer TEXT, answered_at TEXT,
    UNIQUE(attempt_id,position), UNIQUE(attempt_id,case_id),
    CHECK((answer IS NULL)=(answered_at IS NULL))
);
CREATE TABLE IF NOT EXISTS verification_scores (
    item_id TEXT NOT NULL REFERENCES verification_items(id),
    scorer_id INTEGER NOT NULL REFERENCES users(id),
    policy_error INTEGER NOT NULL CHECK(policy_error IN (0,1)),
    communication_score INTEGER NOT NULL CHECK(communication_score BETWEEN 0 AND 3),
    error_code TEXT, notes TEXT NOT NULL, scored_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(item_id,scorer_id), CHECK(policy_error=1 OR error_code IS NULL)
);
CREATE TABLE IF NOT EXISTS study_practice (
    cohort_id INTEGER NOT NULL, trainee_id INTEGER NOT NULL,
    started_at INTEGER NOT NULL, ends_at INTEGER NOT NULL CHECK(ends_at>started_at),
    PRIMARY KEY(cohort_id,trainee_id),
    FOREIGN KEY(cohort_id,trainee_id) REFERENCES experiment_groups(cohort_id,trainee_id)
);
CREATE TABLE IF NOT EXISTS study_practice_items (
    cohort_id INTEGER NOT NULL, trainee_id INTEGER NOT NULL,
    position INTEGER NOT NULL CHECK(position>0),
    case_key TEXT NOT NULL, answer TEXT, assessment TEXT, answered_at TEXT,
    PRIMARY KEY(cohort_id,trainee_id,position),
    FOREIGN KEY(cohort_id,trainee_id) REFERENCES study_practice(cohort_id,trainee_id)
);
PRAGMA user_version=4;
