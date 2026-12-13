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

## Mistake-targeted verification study

Use the separate trainer workspace with `MISTAKE_VERIFICATION_ENABLED=1`.
The flag defaults to off. With it on, startup upgrades a compatible database to
v4 atomically. Take a backup before opening an existing pilot database with the
flag enabled. A v4 database remains readable with verification turned off.

Run a local rehearsal with fictional accounts.

```sh
MISTAKE_VERIFICATION_ENABLED=1 python pilot.py preview
```

1. Sign in as the trainer and open a cohort. Enroll the learner and open
   **Verification study**. Create draft pairs. The trainer reviews A and B
   side by side, checks controls, then approves the saved draft.
2. Select the focus rule and dataset kind. Use `SIMULATED` for a rehearsal.
   The checked-in pairs are visible in source control, so a `REAL` study
   requires trainer-written fresh drafts based on the same rubric. Approve
   separate baseline and final drafts.
3. Confirm participation via a trainer override or existing feedback evidence.
   The repeat-photo signal comes from a repeat finding tied to clause 1, an
   existing photo and a quote mentioning the photo. Confidence is a preliminary
   cue, not an estimated probability. Trainer overrides take precedence.
4. Sign in as the learner and open **My tests**. Submit the baseline. There
   is no model call, feedback or answer key during the attempt. The trainer
   blind-scores **completed** tests. The score form keeps policy error and
   communication separate. The scorer sees case, reply and rubric, without
   learner identity, allocation, phase, or system label. The learner receives
   scored feedback after submitting the final test.
5. Open practice. The service allocates the learner when baseline scoring is complete,
   balancing the two groups inside each baseline-error stratum with seeded
   tie-breaks. Both arms have two cases and a five-minute window, and use the
   same local feedback implementation. The targeted exercises isolate the focus
   rule. The standard exercises use the existing general-intake and timing cases.
   When the window ends, the learner can start the final. Unanswered practice
   exercises count as incomplete practice.
6. Open **Results and CSV** for descriptive errors per scored A/B reply,
   participant counts, practice completions and the number allocated. The optional third case is a
   secondary control. The trainer can independently label eligible practice
   replies for exact agreement and Cohen's kappa with the recorded SIRA labels.
   With no matching labels or undefined kappa, the report gives counts and
   leaves the unavailable measure blank.

The draft concerns a **usable** damage image. A blank or blurry image follows
the separate clearer-photo guidance in the repository. Case C uses a usable
image already supplied in a previous message. A second draft rule comes from
`policy_sources/verification.md`: send ready evidence into review, or give
an update if the case is already under review. The existing hints do not
reliably tag that distinction, so that draft uses trainer labels only. The
source pack specifies no separate refund-versus-replacement deadline policy. No real participant data, performance result,
or statistical claim is generated by the feature.

A/B order is recorded and balanced within each phase. Prompt fingerprints
are reserved when an attempt is created. Existing practice, saved feedback and
previous verification exposures are excluded. This detects repeat prompts in
the workspace. Trainers still need to use fresh scenarios and keep the test
materials private. The study manages its own practice timing and does not
measure reading or practice outside Karmolab. Cohort ownership supplies the
primary scorer in this version. An independent second scorer can be added
without changing the answer records.
