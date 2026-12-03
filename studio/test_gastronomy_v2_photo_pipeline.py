import unittest
from pathlib import Path
from unittest.mock import Mock
from gastronomy_v2_photo_pipeline import process_photo_pipeline
class PipelineTests(unittest.TestCase):
    def test_only_unapproved_dishes_use_fallback(self):
        manifest={"city":"City","country":"Country","dishes":[{"approval_key":"a"},{"approval_key":"b"}]}
        primary=Mock(return_value={"records":{"a":{"approval_key":"a","selected_candidate":"x",
            "reviews":{"x":{"license_verified":True,"visual_verified":True,"publication_allowed":True}}}}})
        fallback=Mock()
        process_photo_pipeline(manifest,Path("photos.json"),primary=primary,fallback=fallback)
        self.assertEqual(fallback.call_args.args[0]["dishes"],[{"approval_key":"b"}])
