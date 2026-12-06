import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from gastronomy_v2 import review_pending, REVIEW_CHECKS
from gastronomy_v2_photos import process_photos

class RetryTests(unittest.TestCase):
    def test_incomplete_review_retry(self):
        report={"city":"City","country":"Country","dishes":[{"name":"Dish"}],"validation_errors":[]}
        good={"checks":{k:{"verdict":"pass"} for k in REVIEW_CHECKS}}
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"research.json"
            with patch("gastronomy_v2.review_dish",side_effect=[{"checks":{}},good,good]) as audit:
                review_pending(report,path)
                review_pending(report,path)
                self.assertEqual(audit.call_count,1)
                review_pending(report,path,retry_failed=True)
                review_pending(report,path,retry_failed=True)
                self.assertEqual(audit.call_count,3)
                self.assertTrue(report["review_history"])

    def test_photo_discovery_retry(self):
        manifest={"city":"City","country":"Country","dishes":[{"approval_key":"key","name":"Dish"}]}
        discover=Mock(side_effect=[{"candidates":[],"errors":["missing_key"]},{"candidates":[],"errors":[]}])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"photos.json"
            process_photos(manifest,path,discover_fn=discover)
            process_photos(manifest,path,discover_fn=discover)
            self.assertEqual(discover.call_count,1)
            process_photos(manifest,path,discover_fn=discover,retry_failed=True)
            process_photos(manifest,path,discover_fn=discover,retry_failed=True)
            self.assertEqual(discover.call_count,2)

    def test_retry_requires_live_resume(self):
        from gastronomy_v2 import main
        with patch("sys.argv",["bot","--city","City","--country","Country","--retry-failed"]), patch("gastronomy_v2.request") as request:
            with self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code,2)
            request.assert_not_called()
