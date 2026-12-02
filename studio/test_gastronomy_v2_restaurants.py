import unittest
from unittest.mock import Mock
from gastronomy_v2 import approval_key
from gastronomy_v2_restaurants import restaurant_manifest, discover_restaurants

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
