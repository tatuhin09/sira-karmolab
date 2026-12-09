# Security and data handling

Use fictional customer cases on both Azure demos. Keep account credentials, hosting secrets, provider keys, databases, backups, and invoice references in private operator storage.

## Public practice demo

The public demo is a session-scoped Flask application. Secure cookies, host/origin validation, and a fixed static asset directory define its public boundary. Trainer-review controls demonstrate the workflow inside that browser session. The public demo does not authenticate trainer identity or issue a certification.

## Trainer workspace

The invitation-only pilot checks role, cohort and assignment access before serving learner work or accepting a trainer review. It uses revocable sessions, CSRF protection for form writes, sign-in throttling, and an exact allowed host behind an HTTPS reverse proxy. Its data store and model budget are separate from the public demo.

The example deployment is sized for a single small workspace. Review access boundaries, backups, storage location, retention and deletion, and provider terms before accepting institutional or sensitive data. The application does not encrypt SQLite records itself or automatically redact personal data.

## AI and billing

When AI is enabled, the feedback provider receives the learner response and bounded scenario and policy context. API keys stay on the server. Structured output and evidence checks validate the returned form and references. The trainer must still assess semantic correctness.

The pilot requests and records invoices. The operator verifies payment outside the application before activating access. Keep operational payment references private.

## Reporting

Use the repository owner's GitHub profile contact options to report a security issue. Omit credentials and private user data from public issue reports.
