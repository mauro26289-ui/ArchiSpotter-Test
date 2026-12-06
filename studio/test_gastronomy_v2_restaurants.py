import unittest
import json
from unittest.mock import Mock
from gastronomy_v2 import check_key, approval_key
from gastronomy_v2_restaurants import restaurant_manifest, discover_restaurants, validate_restaurants, audit_restaurant, RESTAURANT_CHECKS, process_restaurants

class RestaurantTests(unittest.TestCase):
    def test_only_approved_dishes_and_no_empty_request(self):
        dish = {"name":"Dish","category":"street_food"}
        report = {"city":"City","country":"Country","dishes":[dish],"reviews":{}}
        transport = Mock()
        self.assertEqual(discover_restaurants(restaurant_manifest(report),transport)["candidates"],[])
        transport.assert_not_called()
        key = approval_key("City","Country",dish)
        report["reviews"][key] = {"approved":True}
        self.assertEqual(restaurant_manifest(report)["dishes"], [])
        report["check_reviews"] = {check_key("City","Country",dish,"local_identity"):{"verdict":"pass"}}
        manifest = restaurant_manifest(report)
        self.assertEqual(manifest["dishes"][0]["name"],"Dish")
        transport.return_value = {"status":"completed","output":[{"type":"message","content":[
            {"type":"output_text","text":"{\"candidates\": []}"}]}]}
        result = discover_restaurants(manifest,transport)
        self.assertEqual(result["errors"],[])
        self.assertFalse(result["publication_allowed"])
        self.assertEqual(transport.call_count,1)
        self.assertIn("up to ten",transport.call_args.args[0]["input"])

    def test_validation_rating_and_duplicates(self):
        url = "https://example.org/menu"
        manifest = {"dishes":[{"name":"Dish","category":"restaurant"}]}
        row = {"name":"Place","address":"Street 1","category":"restaurant","dishes":["Dish"],
               "menu_sources":[url],"location_sources":[url],"latitude":40,"longitude":-3,
               "ratings":[{"platform":"A","score":4.6,"review_count":10,"source":url},
                          {"platform":"A","score":5,"review_count":10,"source":url},
                          {"platform":"B","score":4.4,"review_count":20,"source":url}]}
        rows = validate_restaurants(manifest,{"candidates":[row,row],"cited_urls":[url]})
        self.assertTrue(rows[0]["eligible_for_audit"])
        self.assertEqual(rows[0]["average_rating"],4.5)
        self.assertEqual(rows[0]["rating_platform_count"],2)
        self.assertIn("duplicate",rows[1]["validation_errors"])
        self.assertFalse(rows[0]["publication_allowed"])
        self.assertFalse(validate_restaurants(manifest,{"candidates":[row],"cited_urls":[]})[0]["eligible_for_audit"])

    def test_independent_audit_requires_cited_evidence(self):
        manifest = {"city":"City","country":"Country"}
        row = {"name":"Place","eligible_for_audit":True}
        url = "https://example.org/evidence"
        checks = {k:{"verdict":"pass","explanation":"Verified","sources":[url]} for k in RESTAURANT_CHECKS}
        def fake(payload):
            return {"status":"completed","output":[{"type":"message","content":[
                {"type":"output_text","text":json.dumps({"checks":checks}),
                 "annotations":[{"type":"url_citation","url":url}]}]}]}
        self.assertTrue(audit_restaurant(manifest,row,fake)["approved"])
        checks["menu"]["sources"] = []
        self.assertFalse(audit_restaurant(manifest,row,fake)["approved"])
        transport = Mock()
        self.assertFalse(audit_restaurant(manifest,dict(row,eligible_for_audit=False),transport)["approved"])
        transport.assert_not_called()
        self.assertEqual(row,{"name":"Place","eligible_for_audit":True})

    def test_restaurant_resume_preserves_reviews(self):
        import tempfile
        from pathlib import Path
        url = "https://example.org/menu"
        manifest = {"city":"City","country":"Country","dishes":[{"name":"Dish","category":"restaurant"}]}
        row = {"name":"Place","address":"Street 1","category":"restaurant","dishes":["Dish"],
               "menu_sources":[url],"location_sources":[url],"latitude":40,"longitude":-3,
               "ratings":[{"platform":"A","score":4.6,"review_count":10,"source":url}]}
        discovery = Mock(return_value={"candidates":[row],"cited_urls":[url]})
        audit = Mock(return_value={"approved":True})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"restaurants.json"
            process_restaurants(manifest,path,discovery,audit)
            result = process_restaurants(manifest,path,discovery,audit)
            self.assertTrue(result["candidates"][0]["approved"])
            self.assertFalse(result["candidates"][0]["publication_allowed"])
            self.assertEqual(discovery.call_count,1)
            self.assertEqual(audit.call_count,1)

    def test_editorial_key_change_does_not_repeat_discovery(self):
        import tempfile
        from pathlib import Path
        manifest = {"city":"City","country":"Country","dishes":[
            {"name":"Dish","category":"restaurant","approval_key":"old"}]}
        discovery = Mock(return_value={"candidates":[],"cited_urls":[]})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"restaurants.json"
            process_restaurants(manifest,path,discovery)
            manifest["dishes"][0]["approval_key"]="new"
            process_restaurants(manifest,path,discovery)
            discovery.assert_called_once()

    def test_new_dish_only_searches_delta(self):
        import tempfile
        from pathlib import Path
        manifest = {"city":"City","country":"Country","dishes":[{"name":"A","category":"restaurant"}]}
        discovery = Mock(return_value={"candidates":[],"cited_urls":[]})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"restaurants.json"
            process_restaurants(manifest,path,discovery)
            manifest["dishes"].append({"name":"B","category":"street_food"})
            process_restaurants(manifest,path,discovery)
            self.assertEqual(discovery.call_count,2)
            self.assertEqual(discovery.call_args.args[0]["dishes"],[{"name":"B","category":"street_food"}])
            process_restaurants(manifest,path,discovery)
            self.assertEqual(discovery.call_count,2)

    def test_failed_discovery_requires_explicit_retry(self):
        import tempfile
        from pathlib import Path
        manifest = {"city":"City","country":"Country","dishes":[{"name":"A","category":"restaurant"}]}
        discovery = Mock(side_effect=[{"candidates":[],"errors":["invalid_response"]},
                                      {"candidates":[],"errors":[],"cited_urls":[]}])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"restaurants.json"
            process_restaurants(manifest,path,discovery)
            process_restaurants(manifest,path,discovery)
            self.assertEqual(discovery.call_count,1)
            state = process_restaurants(manifest,path,discovery,retry_failed=True)
            self.assertEqual(discovery.call_count,2)
            self.assertTrue(state["discovery_history"])
            process_restaurants(manifest,path,discovery,retry_failed=True)
            self.assertEqual(discovery.call_count,2)
