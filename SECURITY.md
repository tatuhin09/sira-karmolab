# Security and data handling

Use fictional customer cases on both Azure demos. Keep account credentials, hosting secrets, provider keys, databases, backups, and invoice references in private operator storage.

## Public practice demo

The public demo is a session-scoped Flask application. Secure cookies, host/origin validation, and a fixed static asset directory define its public boundary. Trainer-review controls demonstrate the workflow inside that browser session. The public demo does not authenticate trainer identity or issue a certification.

## Trainer workspace

The invitation-only pilot checks role, cohort and assignment access before serving learner work or accepting a trainer review. It uses revocable sessions, CSRF protection for form writes, sign-in throttling, and an exact allowed host behind an HTTPS reverse proxy. Its data store and model budget are separate from the public demo.

The example deployment is sized for a single small workspace. Review access boundaries, backups, storage location, retention and deletion, and provider terms before accepting institutional or sensitive data. The application does not encrypt SQLite records itself. See the screening boundary below.

## AI and billing

When AI is enabled, the feedback provider receives the learner response and bounded scenario and policy context. API keys stay on the server. Structured output and evidence checks validate the returned form and references. The trainer must still assess semantic correctness.

The pilot requests and records invoices. The operator verifies payment outside the application before activating access. Keep operational payment references private.

## Reporting

Use the repository owner's GitHub profile contact options to report a security issue. Omit credentials and private user data from public issue reports.

## Fictional practice, privacy and retention

The public and pilot applications run separately on Azure App Service in Malaysia West. This hosting region does not guarantee Google processing locality. Use team-authored cases only. A partner must authorize use of its own materials before onboarding. Never submit customer tickets, sensitive data or real payment details.

- The server screens practice text before storage and model calls. It rejects common email patterns, long numeric sequences (including Bengali digits) and labelled numeric PINs and OTPs. It does not detect every identifier or anonymize free-form names. The pilot also screens trainer comments, case drafts and study answers. Account login and enrollment addresses are separate from practice text.
- In public **My practice**, confirm deletion to remove replies, reviews and revisions for this browser session from the live application database. Session expiry alone does not erase data. Existing backups, provider logs, other sessions, rate counters and the private pilot are outside this action.
- No automatic purge is enabled. Pilot data requests go to the operating trainer, who must verify the requester, isolate the affected cohort and consult the data owner. Before any real pilot, document the lawful basis, consent, provider terms, location, retention period, deletion procedures including backups, and an escalation contact. Decline collection until these are agreed and tested.
- The model never controls billing, certification or a hiring decision. Trainers inspect evidence and can disagree. Report language-specific misses separately from transport failures. A small paired test cannot establish fairness.
