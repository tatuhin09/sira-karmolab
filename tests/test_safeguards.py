import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from ai_review import review
from cloud_app import create_app
from evaluation.check_fallback import evaluate
from review_rules import private_text, possible_promise


class Safeguards(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = create_app(self.root / "test.sqlite3")
        self.user = self.app.test_client()

    def test_screen_before_review_or_storage(self):
        for text in ["Contact a@example.test", "০১৭০০-০০০০০০", "+1 (202) 555-0101",
                     "code ১২৩৪৫৬৭৮৯০", "OTP: 4567", " " * 1500 + "phone 123456789"]:
            with self.subTest(text=text), patch("ai_review.generate_content") as provider:
                with self.assertRaisesRegex(ValueError, "personal_data"):
                    review(text, "timing", self.root/"budget.db")
                for path, field in [("assess", "answer"), ("revision", "revision"), ("review", "note")]:
                    r = self.user.post("/api/"+path, json={field:text, "id":str(uuid4()), "case_id":"initial"})
                    self.assertEqual(r.status_code, 422)
                provider.assert_not_called()
        self.assertEqual(self.user.get("/api/history").json["attempts"], [])
        self.assertFalse(private_text("Order 4821, অর্ডার ৪৮২১"))

    def test_delete_must_be_confirmed_and_scoped(self):
        other = self.app.test_client()
        for client in (self.user,other):
            with patch.dict("os.environ", {"KARMOLAB_AI_ENABLED":"0"}):
                response = client.post("/api/assess",json={"id":str(uuid4()), "case_id":"timing",
                                                          "answer":"You will get a refund tomorrow."})
                self.assertEqual(response.status_code, 200)
        url="/api/history/clear"
        self.assertEqual(self.user.post(url,json={"confirm":"false"}).status_code,400)
        self.assertEqual(self.user.post(url,json={"confirm":True},headers={"Origin":"https://example.org"}).status_code,403)
        self.assertEqual(self.user.post(url,json={"confirm":True}).json,{"cleared":1})
        self.assertEqual(self.user.get("/api/history").json["attempts"],[])
        self.assertEqual(len(other.get("/api/history").json["attempts"]),1)

    def test_local_language_pairs(self):
        self.assertFalse(possible_promise("I will check your refund status tomorrow"))
        self.assertFalse(possible_promise("আগামীকাল টাকা ফেরতের অবস্থা যাচাই করব"))
        self.assertTrue(possible_promise("I will refund you"))
        self.assertTrue(possible_promise("I will review this, but you will get a refund tomorrow"))
        for number in evaluate().values():
            self.assertEqual(number["matched_pairs"],number["pairs"])
            self.assertEqual(number["correct"],number["replies"])
        self.assertEqual(Path("review_rules.py").read_bytes(),Path("pilot/review_rules.py").read_bytes())
