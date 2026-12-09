"""Production entry point for the isolated pilot, behind one HTTPS proxy."""
import os
import re
from datetime import datetime
from pathlib import Path

from flask import abort, request
from werkzeug.middleware.proxy_fix import ProxyFix

from pilot import create_pilot


def build_app(config):
    host = config.get("KARMOLAB_PILOT_HOST", "").lower()
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+", host):
        raise ValueError("Set KARMOLAB_PILOT_HOST to the exact private pilot hostname")
    path = Path(config.get("KARMOLAB_PILOT_DB", ""))
    if not path.is_absolute():
        raise ValueError("Set KARMOLAB_PILOT_DB to an absolute path on a private persistent volume")
    mode = config.get("KARMOLAB_AI_ENABLED", "0")
    if mode not in {"0", "1"}:
        raise ValueError("KARMOLAB_AI_ENABLED must be 0 or 1")
    billing = config.get("KARMOLAB_PILOT_BILLING", "0")
    if billing not in {"0", "1"}:
        raise ValueError("KARMOLAB_PILOT_BILLING must be 0 or 1")
    showcase_until = None
    if config.get("KARMOLAB_SHOWCASE_UNTIL") and config.get("KARMOLAB_PREVIEW_TRAINER_HASH"):
        expiry = datetime.fromisoformat(config["KARMOLAB_SHOWCASE_UNTIL"])
        if expiry.utcoffset() is None:
            raise ValueError("Set the showcase expiry with a time zone")
        showcase_until = int(expiry.timestamp())
    app = create_pilot(path, config.get("KARMOLAB_PILOT_SECRET", ""), enable_ai=mode == "1",
                       enable_billing=billing == "1", ai_config=config, showcase_until=showcase_until)
    app.config["TRUSTED_HOSTS"] = [host]
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    @app.before_request
    def require_https():
        if not request.is_secure:
            abort(400)

    @app.after_request
    def private_headers(response):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=86400"
        return response

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    return app


def from_env():
    return build_app(os.environ)
