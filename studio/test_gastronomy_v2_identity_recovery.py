import json
import unittest
from gastronomy_v2 import recover_strict_identity

class IdentityRecoveryTests(unittest.TestCase):
    def response(self, verdict="fail", strict=True):
        query = 'Local identity is an eliminatory gate. Only review these requested checks: ["local_identity"].' if strict else "Old audit"
        row = {"verdict":verdict,"explanation":"Evidence requires editorial review",
               "sources":["https://example.org/local","https://example.org/unseen"]}
        return {"id":"saved-response","status":"completed","output":[
            {"type":"web_search_call","action":{"queries":[query],"sources":[
                {"url":"https://example.org/local?utm_source=openai"}]}},
            {"type":"message","content":[{"type":"output_text","annotations":[],
                "text":json.dumps({"checks":{"local_identity":row}})}]}]}

    def test_negative_verdict_and_partial_sources_preserved(self):
        result = recover_strict_identity(self.response(), {})
        self.assertEqual(result["verdict"],"fail")
        self.assertEqual(result["matched_sources"],["https://example.org/local?utm_source=openai"])
        self.assertEqual(len(result["sources"]),2)
        self.assertTrue(result["requires_editorial_verification"])

    def test_positive_verdict_is_not_automatic_approval(self):
        result = recover_strict_identity(self.response("pass"), {})
        self.assertEqual(result["verdict"],"pass")
        self.assertTrue(result["requires_editorial_verification"])
        self.assertNotIn("approved",result)

    def test_legacy_policy_cannot_certify_identity(self):
        self.assertIsNone(recover_strict_identity(self.response(strict=False), {}))

    def test_incomplete_response_rejected(self):
        response = self.response()
        response["status"] = "incomplete"
        self.assertIsNone(recover_strict_identity(response, {}))

    def test_real_api_escaped_query_and_fenced_json(self):
        response = self.response()
        action = response["output"][0]["action"]
        action["queries"] = [q.replace(chr(34), chr(92)+chr(34)) for q in action["queries"]]
        action["query"] = action["queries"][0]
        part = response["output"][1]["content"][0]
        part["text"] = "```json\n" + part["text"] + "\n``` "
        result = recover_strict_identity(response, {})
        self.assertIsNotNone(result)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["matched_sources"], ["https://example.org/local?utm_source=openai"])
        self.assertTrue(result["requires_editorial_verification"])
