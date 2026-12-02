import unittest
from gastronomy_v2 import research

class ResearchTests(unittest.TestCase):
    def test_model_directs_search(self):
        calls = []
        def fake(payload):
            calls.append(payload)
            return {"status": "completed", "output": [], "usage": {"total_tokens": 42}}
        result = research("Test city", "Test country", transport=fake)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["tools"], [{"type": "web_search"}])
        self.assertEqual(calls[0]["tool_choice"], "required")
        self.assertIn("Test city", calls[0]["input"])
        self.assertIn("five distinctive", calls[0]["input"])
        self.assertIn("local_identity_sources", calls[0]["input"])
        self.assertIn("A dish need not originate", calls[0]["input"])
        self.assertIn("distinctive local variant", calls[0]["input"])
        self.assertIn("Never repeat the description in history", calls[0]["input"])
        self.assertIn("History is optional", calls[0]["input"])
        self.assertIn("Do not add facts in one translation", calls[0]["input"])
        self.assertFalse(result["publication_allowed"])
        self.assertEqual(result["response"]["usage"]["total_tokens"], 42)

if __name__ == "__main__":
    unittest.main()
