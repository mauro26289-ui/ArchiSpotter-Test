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

    def test_rawpixel_is_not_enabled_for_automatic_collection(self):
        policy=provider_policy("rawpixel")
        self.assertEqual(policy["required_item_license"],"CC0")
        for field in ("automated_discovery_authorized","automated_download_authorized",
                      "automated_visual_review_authorized","publication_allowed"):
            self.assertFalse(policy[field])
        self.assertTrue(policy["exclude_ai_generated"])
        self.assertTrue(policy["exclude_editorial_only"])
