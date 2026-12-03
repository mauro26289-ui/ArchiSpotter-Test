import unittest
import json
from gastronomy_v2_photos import discover, visual_review, license_review, process_photos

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

    def test_visual_review_uses_image_and_preserves_license(self):
        row = {"name":"Dish","visual_criteria":"Specific ingredients"}
        candidate = {"preview":"https://images.pexels.com/1.jpg","license_verified":False}
        def fake(payload):
            self.assertEqual(payload["input"][0]["content"][1]["image_url"],candidate["preview"])
            return {"status":"completed","output":[{"type":"message","content":[
                {"type":"output_text","text":json.dumps({"verdict":"pass","score":90,"explanation":"Matches"})}]}]}
        result = visual_review(row,candidate,fake)
        self.assertTrue(result["visual_verified"])
        self.assertFalse(result["license_verified"])
        self.assertNotIn("visual_verified",candidate)

    def test_license_identity_is_not_publication_permission(self):
        candidate = {"provider":"pexels","id":"1","source":"https://www.pexels.com/photo/1/",
                     "preview":"https://images.pexels.com/1.jpg","author":"Author","visual_verified":True}
        def fake(url, headers):
            return {"id":1,"url":candidate["source"],"src":{"large":candidate["preview"]},
                    "photographer":"Author"}
        result = license_review(candidate, fake, {"PEXELS_API_KEY":"fake"})
        self.assertTrue(result["provider_identity_verified"])
        self.assertFalse(result["license_verified"])
        self.assertFalse(result["publication_allowed"])
        changed = dict(candidate, author="Other")
        self.assertFalse(license_review(changed, fake, {"PEXELS_API_KEY":"fake"}).get("provider_identity_verified",False))

    def test_photo_resume_no_repeated_calls(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock
        manifest = {"city":"City","country":"Country","dishes":[{"approval_key":"a"}]}
        candidate = {"provider":"pexels","id":"1"}
        discovery = Mock(return_value={"candidates":[candidate]})
        license_check = Mock(return_value=dict(candidate,provider_identity_verified=True,
            usage_policy={"automated_visual_review_authorized":True}))
        visual = Mock(return_value=dict(candidate,provider_identity_verified=True,
                                       visual_verified=True,visual_response={},
                                       usage_policy={"automated_visual_review_authorized":True}))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"photos.json"
            process_photos(manifest,path,discovery,license_check,visual)
            process_photos(manifest,path,discovery,license_check,visual)
            for fn in (discovery,license_check,visual):
                self.assertEqual(fn.call_count,1)

    def test_unconfirmed_permission_blocks_visual_calls(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock
        manifest={"city":"City","country":"Country","dishes":[{"approval_key":"a"}]}
        candidate={"provider":"pexels","id":"1"}
        discovery=Mock(return_value={"candidates":[candidate]})
        license_check=Mock(return_value=dict(candidate,provider_identity_verified=True,
            usage_policy={"automated_visual_review_authorized":False}))
        visual=Mock()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"photos.json"
            state=process_photos(manifest,path,discovery,license_check,visual)
            process_photos(manifest,path,discovery,license_check,visual)
            visual.assert_not_called()
            self.assertEqual(discovery.call_count,1)
            self.assertEqual(license_check.call_count,1)
            self.assertNotIn("selected_candidate",next(iter(state["records"].values())))
