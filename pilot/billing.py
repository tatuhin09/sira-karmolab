"""Team subscriptions paid by invoice. Only an operator can record paid access."""
from datetime import datetime
from zoneinfo import ZoneInfo

DAY = 24 * 60 * 60
TRIAL_DAYS = 14
PLAN_DAYS = 30
PRICE_BDT = 8000
SEATS = 25
WORKSPACE_TIMEZONE = ZoneInfo("Asia/Dhaka")


def access(db, trainer_id, now):
    trial = db.execute("SELECT ends_at FROM trial_accounts WHERE trainer_id=?", (trainer_id,)).fetchone()
    if trial is None:
        # The first visit starts the trial. Refreshing or changing devices cannot reset it.
        with db:
            db.execute("INSERT OR IGNORE INTO trial_accounts VALUES (?,?)", (trainer_id, now + TRIAL_DAYS * DAY))
        trial = db.execute("SELECT ends_at FROM trial_accounts WHERE trainer_id=?", (trainer_id,)).fetchone()
    paid, scheduled = db.execute("""SELECT MAX(CASE WHEN starts_at<=? THEN ends_at END),
        MAX(CASE WHEN starts_at>? THEN ends_at END) FROM subscription_invoices WHERE trainer_id=?""",
        (now, now, trainer_id)).fetchone()
    paid = paid or 0
    pending = db.execute("SELECT id FROM subscription_invoices WHERE trainer_id=? AND payment_reference IS NULL",
                         (trainer_id,)).fetchone()
    end = max(trial[0], paid)
    return {
        "status": "paid" if paid > now else "trial" if trial[0] > now else "expired",
        "can_write": end > now,
        "until": datetime.fromtimestamp(end, WORKSPACE_TIMEZONE),
        "scheduled_until": datetime.fromtimestamp(scheduled, WORKSPACE_TIMEZONE) if scheduled else None,
        "pending": pending[0] if pending else None,
    }


def request_invoice(db, trainer_id, now):
    with db:
        db.execute("""INSERT OR IGNORE INTO subscription_invoices
            (trainer_id,requested_at,amount_bdt) VALUES (?,?,?)""", (trainer_id, now, PRICE_BDT))


def record_payment(db, invoice_id, reference, now):
    """Idempotent payment confirmation and 30-day entitlement extension."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("SELECT * FROM subscription_invoices WHERE id=?", (invoice_id,)).fetchone()
        if current is None:
            raise ValueError("Invoice does not exist")
        if current["payment_reference"]:
            if current["payment_reference"].casefold() != reference.casefold():
                raise ValueError("Invoice is already marked paid")
            return current["ends_at"]
        trainer_id = current["trainer_id"]
        previous_end = db.execute("SELECT MAX(ends_at) FROM subscription_invoices WHERE trainer_id=?",
                                  (trainer_id,)).fetchone()[0] or 0
        trial = db.execute("SELECT ends_at FROM trial_accounts WHERE trainer_id=?", (trainer_id,)).fetchone()
        start = max(now, previous_end, trial[0] if trial else 0)
        end = start + PLAN_DAYS * DAY
        db.execute("UPDATE subscription_invoices SET payment_reference=?, starts_at=?, ends_at=? WHERE id=?",
                   (reference, start, end, invoice_id))
        return end
