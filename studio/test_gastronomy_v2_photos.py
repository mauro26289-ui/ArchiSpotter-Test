import unittest
from gastronomy_v2_photos import discover

class PhotoTests(unittest.TestCase):
    def test_provider_candidates_deduplicated_and_unapproved(self):
        row = {"approval_key":"abc","providers":["pexels"],"queries":["dish","dish city"],
               "minimum_short_edge":600}
        def fake(url, headers):
            return {"photos":[{"id":1,"width":800,"height":700,"url":"https://www.pexels.com/photo/1/",
                "src":{"large":"https://images.pexels.com/1.jpg"},"photographer":"Author"},
                {"id":2,"width":300,"height":700,"url":"https://www.pexels.com/photo/2/",
                "src":{"large":"https://images.pexels.com/2.jpg"},"photographer":"Author"}]}
        result = discover(row, fake, {"PEXELS_API_KEY":"fake"})
        self.assertEqual(len(result["candidates"]),1)
        self.assertFalse(result["candidates"][0]["license_verified"])
        self.assertFalse(result["candidates"][0]["visual_verified"])
        self.assertEqual(discover(row, fake, {})["errors"], ["pexels:missing_key"])
