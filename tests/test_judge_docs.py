import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloud_app import create_app
from judge_docs import DEFAULT_SECTIONS


class JudgeDocsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "practice.sqlite3"
        self.client = create_app(self.path).test_client()
        self.password = "test-only-publisher-password"
        key = patch.dict("os.environ", {"KARMOLAB_DOCS_ADMIN_SHA256": hashlib.sha256(self.password.encode()).hexdigest()})
        key.start()
        self.addCleanup(key.stop)
        self.auth = ("publisher", self.password)

    def publish(self, **payload):
        return self.client.post("/docs/admin", auth=self.auth, json=payload, headers={"X-Karmolab-Docs":"1"})

    def test_public_docs_link_real_prompt_and_live_counts(self):
        self.assertIn(b"Show the evidence", self.client.get("/docs").data)
        self.assertIn(b"untrusted data", self.client.get("/docs/prompts").data)
        self.assertEqual(self.client.get("/docs/status.json").json["public_demo_attempts"], 0)
        reply = self.client.post("/api/assess", json={
            "id":"6cadbc50-816d-42a6-81ef-b88d07bff1af", "case_id":"initial", "answer":"Send a photo and order number."
        })
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(self.client.get("/docs/status.json").json["public_demo_attempts"], 1)

    def test_visibility_protects_all_routes_and_persists(self):
        self.assertEqual(self.client.get("/docs/admin").status_code, 401)
        self.assertEqual(self.client.get("/docs/admin", auth=self.auth).status_code, 200)
        self.assertEqual(self.client.post("/docs/admin", auth=self.auth, json={}).status_code, 403)
        future = self.publish(action="visibility", enabled=True, start="2099-01-01T00:00", end="", version=0)
        self.assertEqual(future.status_code, 200)
        for path in ("/docs", "/docs/", "/docs/markdown", "/docs/prompts", "/prompts", "/docs/status.json"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(create_app(self.path).test_client().get("/docs").status_code, 404)
        self.assertEqual(self.publish(action="visibility", enabled=False, start="", end="", version=1).status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 404)
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertEqual(self.publish(action="visibility", enabled=True, start="", end="", version=2).status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_draft_is_private_publish_is_escaped_and_stale_edit_conflicts(self):
        edited = {**DEFAULT_SECTIONS, "Problem": "<script>Example</script>"}
        self.assertEqual(self.publish(action="draft", version=0, sections=edited).status_code, 200)
        self.assertNotIn(b"Example", self.client.get("/docs").data)
        self.assertEqual(self.publish(action="publish", version=0, sections=edited).status_code, 409)
        self.assertEqual(self.publish(action="publish", version=1, sections=edited).status_code, 200)
        self.assertIn(b"&lt;script&gt;Example&lt;/script&gt;", self.client.get("/docs").data)
        self.assertEqual(self.client.get("/docs").headers["Cache-Control"], "no-store")
