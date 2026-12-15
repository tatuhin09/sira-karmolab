import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloud_app import create_app
from judge_docs import DEFAULT_SECTIONS
from policy_context import CORPUS_HASH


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
        for path in ("/docs", "/docs/", "/docs/markdown", "/docs/prompts", "/prompts", "/docs/status.json", "/docs/judging", "/docs/judging.json"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(create_app(self.path).test_client().get("/docs").status_code, 404)
        self.assertEqual(self.publish(action="visibility", enabled=False, start="", end="", version=1).status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 404)
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertEqual(self.publish(action="visibility", enabled=True, start="", end="", version=2).status_code, 200)
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_judging_evidence_matches_the_public_corpus(self):
        page = self.client.get("/docs/judging")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Evidence by judging criterion", page.data)
        evidence = self.client.get("/docs/judging.json").json
        self.assertEqual(len(evidence["criteria"]), 5)
        self.assertIn(b'id="innovation"', page.data)
        self.assertTrue(evidence["criteria"][0]["url"].endswith("/docs/judging#innovation"))
        self.assertEqual(len({case["action"] for case in evidence["verification_study"]["example"]}), 2)
        self.assertIn("Results from real learners are pending", evidence["verification_study"]["measurement"])
        self.assertIn(b'id="live-rehearsal"', page.data)
        self.assertIn(b"SIMULATED", page.data)
        rehearsal = evidence["verification_study"]["hosted_rehearsal"]
        self.assertEqual(rehearsal["dataset"], "SIMULATED")
        self.assertEqual(rehearsal["practice_minutes"], 5)
        self.assertEqual({row["name"] for row in rehearsal["groups"]}, {"targeted", "standard"})
        for row in rehearsal["groups"]:
            self.assertEqual((row["learners"], row["practice_completed"]), (1, 1))
            self.assertEqual(row["baseline"]["submitted_replies"], 2)
            self.assertEqual(row["final"]["submitted_replies"], 3)
            self.assertNotIn("policy_errors", row["baseline"])
            self.assertNotIn("policy_errors", row["final"])
        self.assertNotIn(b"@example.test", page.data)
        self.assertIn(b'id="technical-execution"', page.data)
        technical = evidence["technical_execution"]
        expanded = technical["expanded_retrieval"]
        self.assertEqual(expanded["language_counts"], {"bn": 20, "en": 20, "mixed": 20})
        self.assertEqual(expanded["corpus_sha256"], CORPUS_HASH)
        self.assertEqual(len(expanded["results"]), expanded["questions"])
        azure = technical["azure_reliability"]
        self.assertEqual(azure["dataset"], "SIMULATED")
        self.assertEqual(azure["server_verification"]["stored_assessments_matched"], azure["http_200"])
        self.assertEqual(len(azure["runs"]), azure["requests"])
        self.assertEqual(len(azure["excluded_invalid_probes"]), azure["server_verification"]["rejected_before_storage"])
        self.assertTrue(all(row["http_status"] == 400 for row in azure["excluded_invalid_probes"]))
        self.assertIn(b'id="business-readiness"', page.data)
        self.assertIn(b"Live Azure billing check", page.data)
        self.assertTrue(evidence["criteria"][2]["url"].endswith("/docs/judging#business-readiness"))
        business = evidence["business_readiness"]
        trial = business["live_pilot"]
        self.assertEqual(trial["dataset"], "SIMULATED")
        self.assertEqual((trial["trial_days"], trial["plan_bdt"], trial["plan_days"],
                          trial["active_learner_limit"]), (14, 8000, 30, 25))
        buyers = business["buyer_snapshot"]
        self.assertLessEqual(buyers["repeat_payment_accounts"], buyers["payment_confirmed_accounts"])
        self.assertLessEqual(buyers["payment_confirmed_accounts"], buyers["non_demo_trainer_accounts"])
        self.assertIn(b'id="impact-ethical-ai"', page.data)
        self.assertIn(b"Real learner and trainer outcomes", page.data)
        impact = evidence["impact_ethical_ai"]
        self.assertEqual(impact["live_feedback_review"]["dataset"], "SIMULATED")
        self.assertEqual(impact["live_feedback_review"]["unauthorized_learner_write_http"], 403)
        self.assertEqual(impact["live_feedback_review"]["unrelated_trainer_write_http"], 404)
        self.assertIn(impact["live_feedback_review"]["exact_clause_3_quote"],
                      impact["live_feedback_review"]["submitted_reply_bn"])
        self.assertNotIn(b"3/6 errors before practice", page.data)
        self.assertNotIn("simulated_totals", impact)
        self.assertNotIn("paired_scores", impact["study_snapshot"]["SIMULATED"])
        self.assertIn(b'id="language-check"', page.data)
        self.assertIn(b'id="privacy"', page.data)
        self.assertIn(b"/showcase/final-demo.mp4", page.data)
        self.assertEqual(len(evidence["team_roles"]), 3)
        self.assertIn("Presenter", evidence["team_roles"][1]["role"])
        checks = evidence["language_check"]["runs"]
        self.assertEqual(len(checks), 6)
        self.assertEqual(sum(r["review_mode"]=="ai" and r["grounded_promise"] for r in checks), 5)
        self.assertEqual(checks[-1]["fallback_reason"], "provider_timeout")
        self.assertIsNone(impact["real_trainer_review"]["seconds_saved_per_reply"])
        self.assertIn(b'id="scalability-nrb"', page.data)
        self.assertIn(b"Saturation limit".lower(), page.data.lower())
        scaling = evidence["scalability_nrb"]
        load = scaling["load_test"]
        self.assertEqual(load["dataset"], "SIMULATED")
        self.assertEqual([stage["virtual_users"] for stage in load["stages"]], [1, 5, 10, 20, 20])
        self.assertEqual(load["highest_tested"]["completed_requests"], 320)
        self.assertEqual(load["request_total"], sum(stage["requests"] for stage in load["stages"]))
        self.assertEqual(scaling["nrb_collaboration"]["verified_nrb_collaborations"], 0)
        self.assertEqual(evidence["retrieval"]["corpus_sha256"], CORPUS_HASH)
        self.assertEqual(evidence["practice_check"]["expected_observation"]["clause"], "3")
        self.assertIn(b"Recorded Gemini feedback from the public demo", page.data)
        sample = evidence["recorded_hosted_example"]
        self.assertEqual((sample["engine"], sample["review_mode"]), ("gemini", "ai"))
        self.assertEqual(sample["retrieval"]["hash"], CORPUS_HASH)
        self.assertTrue(any(row["quote"] in sample["answer"] and row["clause"] == "3"
                            and row["kind"] == "promise" for row in sample["findings"]))
        self.assertTrue(any(entry["access"] == "invite-only" for entry in evidence["links"]))

    def test_architecture_draft_and_publish(self):
        flow = ["Browser", "Flask", "Policy & review", "Storage <private>"]
        self.assertEqual(self.publish(action="draft", sections=DEFAULT_SECTIONS, version=0, flow=[]).status_code, 400)
        self.assertEqual(self.publish(action="draft", sections=DEFAULT_SECTIONS, version=0, flow=flow).status_code, 200)
        self.assertNotIn(b"Storage &lt;private&gt;", self.client.get("/docs").data)
        self.assertEqual(self.publish(action="publish", sections=DEFAULT_SECTIONS, version=1, flow=flow).status_code, 200)
        self.assertIn(b"Storage &lt;private&gt;", self.client.get("/docs").data)

    def test_draft_is_private_publish_is_escaped_and_stale_edit_conflicts(self):
        edited = {**DEFAULT_SECTIONS, "Problem": "<script>Example</script>"}
        self.assertEqual(self.publish(action="draft", version=0, sections=edited).status_code, 200)
        self.assertNotIn(b"Example", self.client.get("/docs").data)
        self.assertEqual(self.publish(action="publish", version=0, sections=edited).status_code, 409)
        self.assertEqual(self.publish(action="publish", version=1, sections=edited).status_code, 200)
        self.assertIn(b"&lt;script&gt;Example&lt;/script&gt;", self.client.get("/docs").data)
        self.assertEqual(self.client.get("/docs").headers["Cache-Control"], "no-store")
