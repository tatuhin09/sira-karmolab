CREATE TABLE IF NOT EXISTS trial_accounts (
    trainer_id INTEGER PRIMARY KEY REFERENCES users(id),
    ends_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS subscription_invoices (
    id INTEGER PRIMARY KEY,
    trainer_id INTEGER NOT NULL REFERENCES users(id),
    requested_at INTEGER NOT NULL,
    amount_bdt INTEGER NOT NULL CHECK (amount_bdt > 0),
    payment_reference TEXT UNIQUE COLLATE NOCASE,
    starts_at INTEGER,
    ends_at INTEGER,
    CHECK ((payment_reference IS NULL AND starts_at IS NULL AND ends_at IS NULL)
        OR (payment_reference IS NOT NULL AND starts_at IS NOT NULL AND ends_at > starts_at))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pending_invoice
    ON subscription_invoices(trainer_id) WHERE payment_reference IS NULL;
CREATE INDEX IF NOT EXISTS invoices_per_trainer ON subscription_invoices(trainer_id, ends_at);
CREATE TABLE IF NOT EXISTS practice_followups (
    assignment_id INTEGER PRIMARY KEY REFERENCES assignments(id),
    source_assignment_id INTEGER NOT NULL REFERENCES assignments(id),
    learner_id INTEGER NOT NULL REFERENCES users(id),
    UNIQUE(source_assignment_id, learner_id)
);
PRAGMA user_version=3;
