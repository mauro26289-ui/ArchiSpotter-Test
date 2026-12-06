import unittest
import tempfile
from pathlib import Path
from gastronomy_v2 import check_key, approval_key, save_report
from gastronomy_v2_package import build_package

class PackageTests(unittest.TestCase):
    def test_package_never_publishes(self):
        dish = {"name":"Dish"}
        report = {"city":"City","country":"Country","dishes":[dish],"reviews":{}}
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(build_package(report,folder)["text_approved_count"],0)
            report["reviews"][approval_key("City","Country",dish)] = {"approved":True}
            self.assertEqual(build_package(report,folder)["text_approved_count"],0)
            report["check_reviews"] = {check_key("City","Country",dish,"local_identity"):{"verdict":"pass"}}
            package = build_package(report,folder)
            self.assertEqual(package["text_approved_count"],1)
            self.assertFalse(package["publication_allowed"])
            save_report(Path(folder)/"photos.json",{"city":"Other","country":"Country"})
            with self.assertRaises(ValueError):
                build_package(report,folder)
