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

    def test_stale_assets_excluded_without_mutating_registries(self):
        dish = {"name":"Dish","category":"restaurant"}
        key = approval_key("City","Country",dish)
        report = {"city":"City","country":"Country","dishes":[dish],
                  "reviews":{key:{"approved":True}},
                  "check_reviews":{check_key("City","Country",dish,"local_identity"):{"verdict":"pass"}}}
        with tempfile.TemporaryDirectory() as folder:
            base = {"city":"City","country":"Country"}
            records = {"valid":{"approval_key":key},"stale":{"approval_key":"old"}}
            save_report(Path(folder)/"photos.json",dict(base,records=records))
            save_report(Path(folder)/"openverse.json",dict(base,records=records))
            save_report(Path(folder)/"restaurants.json",dict(base,candidates=[
                {"name":"Valid","category":"restaurant","dishes":["Dish"]},
                {"name":"Stale","category":"restaurant","dishes":["Old"]}]))
            package = build_package(report,folder)
            self.assertEqual(set(package["photo_registry"]["records"]),{"valid"})
            self.assertEqual(set(package["openverse_registry"]["records"]),{"valid"})
            self.assertEqual([r["name"] for r in package["restaurant_registry"]["candidates"]],["Valid"])
            import json
            self.assertEqual(json.loads((Path(folder)/"photos.json").read_text())["records"],records)
            report["check_reviews"] = {}
            package = build_package(report,folder)
            self.assertEqual(package["photo_registry"]["records"],{})
            self.assertEqual(package["restaurant_registry"]["candidates"],[])
