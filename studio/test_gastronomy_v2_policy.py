import unittest
from gastronomy_v2_photos import provider_policy
class PolicyTests(unittest.TestCase):
    def test_no_automatic_permission(self):
        for provider in ("unsplash","pexels"):
            policy=provider_policy(provider)
            self.assertFalse(policy["automated_visual_review_authorized"])
            self.assertFalse(policy["publication_allowed"])
            self.assertTrue(policy["third_party_rights_review_required"])

    def test_attribution_is_not_permission(self):
        from gastronomy_v2_photos import license_review
        candidate={"provider":"pexels","id":"1","source":"https://www.pexels.com/photo/1/",
                   "preview":"https://images.pexels.com/1.jpg","author":"Author"}
        def fake(url,headers):
            return {"id":1,"url":candidate["source"],"src":{"large":candidate["preview"]},
                    "photographer":"Author"}
        result=license_review(candidate,fake,{"PEXELS_API_KEY":"fake"})
        self.assertEqual(result["attribution"]["source_url"],candidate["source"])
        self.assertEqual(result["attribution"]["author"],"Author")
        self.assertFalse(result["attribution"]["publication_allowed"])
        self.assertFalse(result["license_verified"])
