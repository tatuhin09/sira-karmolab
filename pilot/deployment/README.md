# Separate, invite-only HTTPS pilot

The existing Azure pilot uses the startup wrapper in
`deployment/azure_preview.py` and `deployment/start-azure-preview.sh`. For
a clean pilot package, run this from the repository root after committing
the source you intend to deploy.

```bash
git archive --format=zip --output=/tmp/karmolab-pilot.zip HEAD:pilot
```

Deploy to a separate Azure App Service with Python build automation and
private persistent storage. Use the following startup command with this
archive layout.

```sh
env PYTHONPATH=deployment:$PYTHONPATH sh deployment/start-azure-preview.sh
```

Paste the command as a single line into App Service. If using Azure CLI, pass the whole line in single quotes to `--startup-file` so the remote shell expands `$PYTHONPATH`. The archive keeps the startup script and preview module in `deployment/`. A root-level script path will fail, and a nested quoted `sh -c` can be parsed incorrectly by Oryx.

After deployment, require both an HTTP 200 with `{"status":"ok"}` from `/healthz` and a working workspace page at `/`. If the app fails to start, check Startup Logs, the command and the App Service plan limits before restarting. Repeated worker exits can temporarily disable the free workspace. A successful package upload does not guarantee a running app.

The workspace keeps fictional demo state in `/home/karmolab-pilot` by
default. This deployment runs one worker and uses a rollback journal on
the shared volume. Put the host, database path, session secret and the
two fictional account password hashes in private App Service settings.
The Azure wrapper reads `KARMOLAB_PREVIEW_TRAINER_HASH` and
`KARMOLAB_PREVIEW_LEARNER_HASH`. Generate your own hashes with Werkzeug
and keep them private.

Set `KARMOLAB_PILOT_BILLING=1` to enable invoices and the trainer-team
trial. The optional `KARMOLAB_SHOWCASE_UNTIL` accepts a time-zone-aware
ISO timestamp and extends access only for the seeded fictional trainer.
Showcase access does not record a payment.

For AI reviews, this deployment can set `KARMOLAB_GEMINI_FALLBACK_MODEL` to
an alternate Gemini model, for example `gemini-3.6-flash`. The app attempts it
once after an eligible transient provider error, within the same daily cap.

For the verification study, take a private SQLite snapshot before setting
`MISTAKE_VERIFICATION_ENABLED=1`. Startup migrates the trainer database to v4.
Check `/healthz`, the trainer’s cohort study page and the learner’s **My tests**
link after startup. Deploy a build with v4 support before enabling the setting.
You may disable the feature on that build and keep using the v4 database.

For an invoice, run `python pilot.py pending-invoices DB_PATH` as the workspace
operator. After checking settled payment outside the app, run
`python pilot.py activate-invoice DB_PATH INVOICE_ID` and enter the unique
confirmed payment reference when prompted. The same reference and invoice
are safe to replay. The paid 30-day period follows any remaining trial or plan
time. There is no card handling or automatic charge. Existing records remain
readable after access expires.

This is for one small pilot on one host and one private persistent disk. Do not point it at the old public demo, share its runtime directory, or mount the pilot database under a publicly served path. No account, credentials, data files, or backups should be part of a release bundle.

1. Under an unprivileged service account, install requirements in a clean virtual environment. Keep the app source read-only to the service account and grant it access only to its own private data directory.
2. Set KARMOLAB_PILOT_HOST to the exact pilot hostname, KARMOLAB_PILOT_DB to the absolute path of a fresh database on the persistent disk, and KARMOLAB_PILOT_SECRET to a stable random secret of at least 32 characters, injected by a secret manager. Leave KARMOLAB_AI_ENABLED=0 for the first deployment. Run python pilot.py init and add-user using the private path and the documented CLI. Do not put any passwords on a command line or in the repository.
3. Run gunicorn -c pilot_gunicorn.py 'pilot_wsgi:from_env()' from the artifact root. The Gunicorn backend is loopback-only. Use exactly one reverse proxy directly in front of it. Follow the TLS example below once you have a dedicated hostname and certificate. A hosted gateway with other topology needs its own review; do not reuse the forwarded-header assumptions blindly.
4. From a separate device, check HTTPS and /healthz, both roles, revision/review and isolation, rate limiting across clients, and a restart with the persistent disk before inviting anyone. /healthz indicates the process initialized with a verified pilot database; it is not a live dependency probe. Collect fictional cases only until there's an approved privacy and retention plan.
5. Back up regularly with python pilot_backup.py backup DB_PATH NEW_BACKUP_PATH, and store encrypted copies in restricted storage. For a drill, use python pilot_backup.py restore BACKUP_PATH NEW_DB_PATH; never restore over the running database. A restore invalidates old sessions. Stop the service, switch its configured path to the verified restore, and restart. AI-budget counters are separate; keep AI disabled on a recovered instance until the counters/budget are reviewed.

## Single-proxy Nginx example

Illustrative only; replace hostname and certificate paths. The proxy sets these headers itself rather than trusting client-provided values.

    server {
        listen 443 ssl;
        server_name pilot.example.test;
        ssl_certificate /path/to/fullchain.pem;
        ssl_certificate_key /path/to/privkey.pem;
        client_max_body_size 16k;
        location / {
            proxy_pass http://127.0.0.1:8778;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto https;
        }
    }
