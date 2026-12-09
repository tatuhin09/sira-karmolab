# Karmolab Trainer Workspace

This invite-only pilot supports authenticated trainers and learners, cohorts, assignments, reply versions, a learner-specific follow-up, and manual trainer review. It includes screen guides in Bangla and English. The workspace can use Gemini for provisional observations when configured, with an explicitly labelled rule fallback. The trainer supplies the final score and comment.

## Local preview

Activate the virtual environment created in the [repository setup](../README.md#run-the-source). The commands below run from the `pilot/` directory. Both applications use the same pinned requirements.

```bash
python pilot.py preview
```

Open `http://127.0.0.1:8777`. The terminal displays one temporary trainer account and one temporary learner account. Use separate browser profiles for the two roles. Create a cohort, add the learner, and assign a case. In the learner session, submit a reply and a revision, then open the follow-up. In the trainer session, open the assignment to review a saved version.

The preview uses a temporary SQLite database, local cues and a generated session secret. Stop the server with Ctrl+C. The completion of trainer review depends on the submitted reply versions, not on Gemini availability.

## Persistent local workspace

Run the following once for a new workspace. The username in each example is fictional. The provisioning command prompts privately for a password of at least twelve characters.

```bash
python pilot.py init pilot-data/pilot.sqlite3
python pilot.py add-user pilot-data/pilot.sqlite3 trainer trainer@example.test
python pilot.py add-user pilot-data/pilot.sqlite3 learner learner@example.test
python pilot.py serve-local pilot-data/pilot.sqlite3
```

On startup, the app upgrades a compatible pilot database from schema version 2 to version 3. The workspace keeps immutable reply versions, separate learner follow-up assignments, trainer reviews, and subscription records. Save a backup before upgrading a workspace that holds records you need to retain. Use a different database for the [public practice app](../docs/ARCHITECTURE.md).

## Trial and subscription

A trainer's 14-day trial starts on the first workspace visit. The BDT 8,000 plan lasts 30 days and covers up to 25 active learners per trainer. When access expires, the existing records remain readable and new workspace actions pause. A trainer can request an invoice from **Subscription**.

An operator checks the payment in the chosen invoicing channel and enters a unique payment reference using the normal CLI. The activation starts after any remaining trial or paid period. Repeating the same confirmed invoice and payment reference safely returns the existing result.

```bash
python pilot.py pending-invoices pilot-data/pilot.sqlite3
python pilot.py activate-invoice pilot-data/pilot.sqlite3 INVOICE_ID
```

`INVOICE_ID` is the ID displayed by the first command. The app records confirmed invoices. Payment collection and recurring charges are handled outside the application.

## Tests and deployment

```bash
python -m unittest discover -s tests -v
node --check static/guide.js
python pilot_tls_smoke.py
PYTHONPATH=. python evaluation/run_refund_cases.py
```

The TLS smoke test requires OpenSSL and opens an HTTPS proxy on loopback with a temporary test certificate. See the [HTTPS deployment guide](deployment/README.md) for the isolated Gunicorn server, configuration, and backup/restore. The hosted workspace uses fictional cases.
