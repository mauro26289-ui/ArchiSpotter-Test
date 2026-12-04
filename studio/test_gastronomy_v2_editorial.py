import tempfile
import unittest
from pathlib import Path
from gastronomy_v2 import accept_recovered_checks, approval_key, check_key, REVIEW_CHECKS

class EditorialAcceptanceTests(unittest.TestCase):
    def test_exact_check_only_and_no_automatic_card_approval(self):
        dish = {"name":"Example","languages":{"es":{"description":"Example","history":""}}}
        report = {"city":"City","country":"Country","dishes":[dish],"validation_errors":[]}
        key = approval_key("City","Country",dish)
        ck = check_key("City","Country",dish,"translations")
        report["reviews"] = {key:{"offline_recovered":True,"checks":{},"approved":False}}
        report["recovered_check_reviews"] = {ck:{"verdict":"pass","sources":[]}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"research.json"
            with self.assertRaises(ValueError):
                accept_recovered_checks(report, {"unknown":"reason"}, path)
            accept_recovered_checks(report,{ck:"Editorially checked"},path)
            self.assertEqual(report["check_reviews"][ck]["editorial_acceptance"],"Editorially checked")
            self.assertFalse(report["reviews"][key]["approved"])
