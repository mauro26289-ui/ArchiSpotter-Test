import unittest
from unittest.mock import Mock
from gastronomy_v2 import approval_key
from gastronomy_v2_restaurants import restaurant_manifest, discover_restaurants, validate_restaurants

class RestaurantTests(unittest.TestCase):
    def test_only_approved_dishes_and_no_empty_request(self):
        dish = {"name":"Dish","category":"street_food"}
        report = {"city":"City","country":"Country","dishes":[dish],"reviews":{}}
        transport = Mock()
        self.assertEqual(discover_restaurants(restaurant_manifest(report),transport)["candidates"],[])
        transport.assert_not_called()
        key = approval_key("City","Country",dish)
        report["reviews"][key] = {"approved":True}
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
