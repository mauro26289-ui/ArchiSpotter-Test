import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from gastronomy_v2 import check_key, research, validate, eligible_source, review_dish, REVIEW_CHECKS, review_pending, approval_key, photo_manifest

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
        self.assertIn("Discover five distinct local specialties", calls[0]["input"])
        self.assertIn("TasteAtlas", calls[0]["input"])
        self.assertIn("Independently research the selected names", calls[0]["input"])
        self.assertIn("never scrape or copy", calls[0]["input"])
        self.assertIn("local_identity_sources", calls[0]["input"])
        self.assertIn("Mere popularity or availability is insufficient", calls[0]["input"])
        self.assertIn("documented city-specific variant or tradition", calls[0]["input"])
        self.assertIn("never repeat the description", calls[0]["input"])
        self.assertIn("History is optional", calls[0]["input"])
        self.assertIn("natural equivalent Spanish, English and Italian descriptions", calls[0]["input"])
        self.assertFalse(result["publication_allowed"])
        self.assertEqual(result["response"]["usage"]["total_tokens"], 42)

    def test_validation_preserves_data_and_rejects_duplicates(self):
        url = "https://example.org/local"
        dishes = [{"name": str(i), "category": "restaurant", "local_identity": "Local tradition",
                   "sources": [url], "local_identity_sources": [url],
                   "languages": {l: {"description": "Description", "history": ""} for l in ("es","en","it")}}
                  for i in range(5)]
        def response():
            return {"status":"completed","output":[{"type":"message","content":[
                {"type":"output_text","text":json.dumps({"dishes":dishes}),
                 "annotations":[{"type":"url_citation","url":url}]}]}]}
        self.assertEqual(validate(response()), (dishes, []))
        dishes[1]["name"] = dishes[0]["name"]
        dishes[1]["languages"]["es"]["history"] = "Description!"
        dishes[1]["sources"] = ["https://example.org/unseen"]
        rows, errors = validate(response())
        self.assertEqual(rows, dishes)
        self.assertIn("dish_2:missing_or_duplicate_name", errors)
        self.assertIn("dish_2:es:repeated_text", errors)
        self.assertIn("dish_2:sources", errors)

    def test_consulted_draft_can_enter_audit_without_approval(self):
        from gastronomy_v2 import eligible_dishes
        url = "https://example.org/food"
        dish = {"name":"A", "sources":[url], "local_identity_sources":[url]}
        report = {"city":"Palermo", "country":"Italy", "dishes":[dish], "validation_errors":["dish_1:sources","dish_1:local_identity_sources"],
                  "publication_allowed":False, "response":{"output":[{"type":"web_search_call",
                  "action":{"sources":[{"url":url+"?utm_source=openai"}]}}]}}
        self.assertEqual(eligible_dishes(report), [dish])
        self.assertFalse(report["publication_allowed"])
        self.assertEqual(photo_manifest(report)["dishes"], [])
        dish["sources"] = [url+"?recipe=other"]
        self.assertEqual(eligible_dishes(report), [])
        dish["sources"] = [url]
        report["validation_errors"].append("dish_1:category")
        self.assertEqual(eligible_dishes(report), [])

    def test_saved_destination_matching_case_insensitive(self):
        from gastronomy_v2 import same_destination
        saved = {"city": "Palermo", "country": "Italy"}
        self.assertTrue(same_destination(saved, "palermo", "italy"))
        self.assertTrue(same_destination(saved, "  PALERMO ", " ITALY "))
        self.assertFalse(same_destination(saved, "Roma", "Italy"))
        self.assertFalse(same_destination(saved, "Palermo", "Spain"))
        self.assertFalse(same_destination({"city": None, "country": "Italy"}, "Palermo", "Italy"))

    def test_source_eligibility(self):
        self.assertTrue(eligible_source("https://example.org/food"))
        for url in ("http://example.org", "https://en.wikipedia.org/wiki/Food",
                    "https://mirror.example/wikipedia/Food", "https://user:pass@example.org",
                    "https://[broken"):
            self.assertFalse(eligible_source(url))

    def test_review_requires_evidence_and_does_not_rewrite(self):
        url = "https://example.org/local"
        dish = {"name": "Example", "languages": {l: {"description": "Text", "history": ""}
                for l in ("es", "en", "it")}}
        original = json.dumps(dish)
        checks = {k: {"verdict": "pass", "explanation": "Supported", "sources": [url]}
                  for k in REVIEW_CHECKS}
        calls = []
        def fake(payload):
            calls.append(payload)
            return {"status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps({"checks": checks}),
                 "annotations": [{"type": "url_citation", "url": url}]}]}]}
        self.assertTrue(review_dish("City", "Country", dish, fake)["approved"])
        checks["description"]["sources"] = []
        self.assertFalse(review_dish("City", "Country", dish, fake)["approved"])
        self.assertEqual(json.dumps(dish), original)
        self.assertEqual(len(calls), 2)

    def test_resume_skips_saved_reviews_and_scopes_changes(self):
        report = {"city": "City", "country": "Country", "dishes": [{"name": "A"}, {"name": "B"}],
                  "validation_errors": [], "publication_allowed": False}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            with patch("gastronomy_v2.review_dish", return_value={"checks":{k:{"verdict":"pass"} for k in REVIEW_CHECKS}}) as audit:
                review_pending(report, path)
                self.assertEqual(audit.call_count, 4)
                restored = json.loads(path.read_text())
                review_pending(restored, path)
                self.assertEqual(audit.call_count, 4)
                restored["dishes"][1]["name"] = "Changed"
                review_pending(restored, path)
                self.assertEqual(audit.call_count, 6)
                self.assertFalse(restored["publication_allowed"])
                self.assertEqual(restored["status"], "needs_review")

    def test_photo_manifest_only_approved_exact_cards(self):
        dish = {"name": "Example", "languages": {"en": {"description": "Specific ingredients"}}}
        report = {"city": "City", "country": "Country", "dishes": [dish],
                  "validation_errors": [], "reviews": {}}
        self.assertEqual(photo_manifest(report)["dishes"], [])
        key = approval_key("City", "Country", dish)
        report["reviews"][key] = {"approved": True}
        self.assertEqual(photo_manifest(report)["dishes"], [])
        report["check_reviews"] = {check_key("City","Country",dish,"local_identity"):{"verdict":"pass"}}
        rows = photo_manifest(report)["dishes"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["providers"], ["unsplash", "pexels"])
        self.assertFalse(rows[0]["license_verified"])
        dish["name"] = "Changed"
        self.assertEqual(photo_manifest(report)["dishes"], [])

    def test_module_failure_does_not_block_other_module(self):
        from gastronomy_v2 import run_modules
        dish = {"name":"Dish","category":"restaurant",
                "languages":{"en":{"description":"Ingredients"}}}
        report = {"city":"City","country":"Country","dishes":[dish],"validation_errors":[],
                  "reviews":{approval_key("City","Country",dish):{"approved":True}}}
        report["check_reviews"] = {check_key("City","Country",dish,"local_identity"):{"verdict":"pass"}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"research.json"
            with patch("gastronomy_v2_photos.process_photos",side_effect=RuntimeError("failure")), \
                 patch("gastronomy_v2_restaurants.process_restaurants") as restaurants:
                with self.assertRaises(RuntimeError):
                    run_modules(report,path)
                restaurants.assert_called_once()
                self.assertEqual(json.loads(path.read_text())["module_errors"],{"photos":"RuntimeError"})

    def test_invalid_card_does_not_block_valid_cards(self):
        report = {"city":"City","country":"Country","dishes":[{"name":"A"},{"name":"B"}],
                  "validation_errors":["dish_count","dish_2:sources"]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"report.json"
            with patch("gastronomy_v2.review_dish",return_value={"checks":{k:{"verdict":"pass"} for k in REVIEW_CHECKS}}) as audit:
                review_pending(report,path)
                review_pending(report,path)
                self.assertEqual(audit.call_count, 2)
                self.assertTrue(all(c.args[2]["name"] == "A" for c in audit.call_args_list))
                self.assertEqual(report["status"],"needs_review")

    def test_identity_only_migrates_without_other_checks(self):
        dish = {"name":"Dish"}
        report = {"city":"City","country":"Country","dishes":[dish],"validation_errors":[]}
        key = approval_key("City","Country",dish)
        report["reviews"] = {key:{"approved":True,"checks":{"local_identity":{"verdict":"pass"}}}}
        desc = check_key("City","Country",dish,"description")
        report["check_reviews"] = {desc:{"verdict":"pass"}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"research.json"
            with patch("gastronomy_v2.review_dish",return_value={"checks":{"local_identity":{"verdict":"pass"}}}) as audit:
                review_pending(report,path,identity_only=True)
                review_pending(report,path,identity_only=True)
                audit.assert_called_once()
                self.assertEqual(audit.call_args.kwargs["requested"],("local_identity",))
                self.assertEqual(report["check_reviews"][desc],{"verdict":"pass"})
                self.assertFalse(report["reviews"][key]["approved"])

    def test_failed_identity_blocks_downstream(self):
        report = {"city":"City","country":"Country","dishes":[{"name":"Dish"}],"validation_errors":[]}
        with tempfile.TemporaryDirectory() as folder:
            with patch("gastronomy_v2.review_dish", return_value={"checks":{"local_identity":{"verdict":"fail"}}}) as audit:
                review_pending(report, Path(folder)/"research.json")
                audit.assert_called_once()
                self.assertEqual(audit.call_args.kwargs["requested"], ("local_identity",))
                self.assertFalse(next(iter(report["reviews"].values()))["approved"])

    def test_translation_change_reuses_factual_checks(self):
        dish = {"name":"Dish","languages":{l:{"description":"Text","history":""} for l in ("es","en","it")}}
        report = {"city":"City","country":"Country","dishes":[dish],"validation_errors":[]}
        def fake(*args, requested):
            return {"checks":{k:{"verdict":"pass"} for k in requested}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"research.json"
            with patch("gastronomy_v2.review_dish",side_effect=fake) as audit:
                review_pending(report,path)
                dish["languages"]["it"]["description"]="Corrected"
                review_pending(report,path)
                self.assertEqual(audit.call_args.kwargs["requested"],("translations",))
                self.assertTrue(report["reviews"][approval_key("City","Country",dish)]["approved"])

if __name__ == "__main__":
    unittest.main()
