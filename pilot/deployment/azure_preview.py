"""Isolated Azure workspace for fictional accounts and demo records."""
import ipaddress
import os
from contextlib import closing
from pathlib import Path

from pilot import init_db, connect, prepare_db
from pilot_wsgi import build_app


class NormalizeForwardedAddress:
    def __init__(self, app):
        self.app = app

    def __call__(self, env, start):
        # The App Service edge is the last forwarder. Ignore client-supplied
        # earlier values and any optional source port.
        addr = env.get("HTTP_X_FORWARDED_FOR", "").rsplit(",", 1)[-1].strip()
        try:
            addr = str(ipaddress.ip_address(addr))
        except ValueError:
            try:
                if addr.startswith("[") and "]:" in addr:
                    addr = str(ipaddress.ip_address(addr[1:addr.index("]")]))
                elif addr.count(":") == 1 and addr.rsplit(":", 1)[1].isdigit():
                    addr = str(ipaddress.ip_address(addr.split(":")[0]))
                else:
                    addr = "unknown"
            except ValueError:
                addr = "unknown"
        env["HTTP_X_FORWARDED_FOR"] = addr
        return self.app(env, start)


def from_env():
    db_path = Path(os.environ.get("KARMOLAB_PILOT_DB", "/home/karmolab-pilot/fictional-only.sqlite3"))
    if not db_path.is_absolute():
        raise ValueError("Set an absolute path for isolated demo storage")
    db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not db_path.exists():
        # App Service can mount /home from a network share. Use SQLite's
        # rollback journal and a single worker for the fictional preview.
        init_db(db_path, use_wal=False)
    prepare_db(db_path)
    with closing(connect(db_path)) as db, db:
        for role in ("trainer", "learner"):
            password_hash = os.environ["KARMOLAB_PREVIEW_" + role.upper() + "_HASH"]
            if not password_hash.startswith("scrypt:") or len(password_hash) < 60:
                raise ValueError("Invalid fictional account hash configuration")
            db.execute("INSERT OR IGNORE INTO users(email,role,pw_hash) VALUES (?,?,?)",
                       (role + "@example.test", role, password_hash))
    cfg = {**os.environ, "KARMOLAB_PILOT_DB": str(db_path)}
    app = build_app(cfg)
    app.wsgi_app = NormalizeForwardedAddress(app.wsgi_app)
    return app
