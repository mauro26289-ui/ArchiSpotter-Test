import unittest
from gastronomy_v2_photos import provider_policy
class PolicyTests(unittest.TestCase):
    def test_no_automatic_permission(self):
        for provider in ("unsplash","pexels"):
            policy=provider_policy(provider)
            self.assertFalse(policy["automated_visual_review_authorized"])
            self.assertFalse(policy["publication_allowed"])
            self.assertTrue(policy["third_party_rights_review_required"])
