import tempfile
import unittest
from pathlib import Path

from cloud_app import create_app


class PolicyEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        app = create_app(Path(temporary.name) / "practice.sqlite3")
        self.client = app.test_client()
        self.headers = {"Accept": "application/json, text/event-stream"}

    def rpc(self, method, params=None, *, identifier=1, headers=None):
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if identifier is not None:
            body["id"] = identifier
        return self.client.post("/mcp", json=body, headers=headers or self.headers)

    def test_client_can_initialize_list_and_call_with_matching_corpus(self):
        hello = self.rpc("initialize", {"protocolVersion": "2025-11-25"})
        self.assertEqual(hello.status_code, 200)
        self.assertEqual(hello.json["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(self.rpc("notifications/initialized", identifier=None).status_code, 202)
        tools = self.rpc("tools/list").json["result"]["tools"]
        self.assertTrue(all(tool["annotations"]["readOnlyHint"] for tool in tools))
        review = self.rpc("tools/call", {"name": "retrieve_policy", "arguments": {"case_id": "timing"}})
        policy = review.json["result"]["structuredContent"]
        self.assertEqual(policy["method"], "contextual_hybrid")
        self.assertEqual(len(policy["passages"]), 2)
        self.assertEqual(policy["passages"][0]["id"], "3-timing")
        self.assertIn("context", policy["passages"][0])
        metrics = self.rpc("tools/call", {"name": "retrieval_evaluation"}).json["result"]["structuredContent"]
        self.assertEqual(metrics["corpus_sha256"], policy["hash"])

    def test_transport_and_tool_permissions(self):
        self.assertEqual(self.client.get("/mcp").status_code, 405)
        self.assertEqual(self.rpc("tools/list", headers={"Accept": "application/json"}).status_code, 406)
        self.assertEqual(self.rpc("tools/list", headers={**self.headers, "Origin": "https://example.org"}).status_code, 403)
        result = self.rpc("tools/call", {"name": "retrieve_policy", "arguments": {"case_id": "timing", "user_id": 1}})
        self.assertEqual(result.json["error"]["code"], -32602)
        self.assertEqual(self.rpc("resources/read", {"uri": "/api/history"}).json["error"]["code"], -32601)

    def test_explorer_and_design_show_public_evidence(self):
        explorer = self.client.get("/docs/retrieval?case=transfer&method=dense")
        self.assertEqual(explorer.status_code, 200)
        self.assertIn(b"gemini-embedding-001", explorer.data)
        self.assertIn(b"Retrieval benchmark", explorer.data)
        self.assertIn(b'id="2-transfer"', explorer.data)
        self.assertEqual(self.client.get("/docs/retrieval?method=unpublished").status_code, 400)
        self.assertIn(b"Desktop wireframe", self.client.get("/docs/design").data)
