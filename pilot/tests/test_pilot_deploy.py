import os
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from ai_review import review
from pilot import connect, init_db
from pilot_backup import snapshot
from pilot_wsgi import build_app


class PilotDeploymentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.db = self.path / "pilot.db"
        init_db(self.db)
        self.config = {"KARMOLAB_PILOT_HOST": "pilot.example.test",
                       "KARMOLAB_PILOT_DB": str(self.db),
                       "KARMOLAB_PILOT_SECRET": secrets.token_urlsafe(48)}

    def test_https_exact_host_and_secure_cookie(self):
        client = build_app(self.config).test_client()
        host = {"Host": "pilot.example.test"}
        self.assertEqual(client.get("/", headers=host).status_code, 400)
        self.assertEqual(client.get("/", headers={"Host": "other.example.test", "X-Forwarded-Proto": "https"}).status_code, 400)
        proxy = {**host, "X-Forwarded-Proto": "https"}
        response = client.get("/", headers=proxy)
        self.assertEqual(response.status_code, 200)
        for attribute in ("Secure", "HttpOnly", "SameSite=Lax"):
            self.assertIn(attribute, response.headers["Set-Cookie"])
        self.assertIn("max-age", response.headers["Strict-Transport-Security"])
        self.assertEqual(client.get("/healthz", headers=proxy).get_json(), {"status": "ok"})

    def test_safe_snapshot_restore_and_session_invalidation(self):
        with closing(connect(self.db)) as db, db:
            db.execute("INSERT INTO users(id,email,role,pw_hash) VALUES (1,'demo@example.test','trainer','test')")
            db.execute("INSERT INTO account_sessions(token_hash,user_id,expires_at) VALUES ('fictional',1,6000)")
        backup, restored = self.path / "snapshot.db", self.path / "restored.db"
        snapshot(self.db, backup)
        with self.assertRaises(FileExistsError):
            snapshot(self.db, backup)
        snapshot(backup, restored, restore=True)
        with closing(connect(restored)) as db:
            self.assertEqual(db.execute("SELECT email FROM users").fetchone()[0], "demo@example.test")
            self.assertEqual(db.execute("SELECT count(*) FROM account_sessions").fetchone()[0], 0)
        self.assertEqual(restored.stat().st_mode & 0o777, 0o600)
        foreign = self.path / "foreign.db"
        with closing(sqlite3.connect(foreign)):
            pass
        with self.assertRaises(ValueError):
            snapshot(foreign, self.path / "forbidden.db")
        self.assertFalse((self.path / "forbidden.db").exists())

    def test_ai_unconfigured_returns_fallback_without_network(self):
        from assessment import CASES
        with patch.dict(os.environ, {"KARMOLAB_AI_ENABLED": "1", "GEMINI_API_KEY": ""}, clear=False):
            with patch("ai_review.build_opener") as opener:
                result = review("You will receive your refund today.", next(iter(CASES)), self.path / "ai.db")
        self.assertEqual(result["review_mode"], "fallback")
        self.assertEqual(result["fallback_reason"], "configuration")
        opener.assert_not_called()
