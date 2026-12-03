import unittest
from gastronomy_v2_openverse import discover_openverse
class OpenverseTests(unittest.TestCase):
    def test_metadata_is_not_permission(self):
        row={"id":"1","license":"cc0","category":"photograph","provider":"flickr",
             "foreign_landing_url":"https://flickr.com/photo/1","url":"https://example.org/photo.jpg",
             "license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
             "width":800,"height":700}
        def fake(url,headers):
            self.assertIn("excluded_source=wikimedia",url)
            return {"results":[row,dict(row,provider="wikimedia"),dict(row,license="by-nc")]}
        result=discover_openverse("dish",fake)
        self.assertEqual(len(result),1)
        self.assertFalse(result[0]["publication_allowed"])
        self.assertFalse(result[0]["license_verified"])

    def test_original_license_confirmation_does_not_publish(self):
        from gastronomy_v2_openverse import verify_original_license
        candidate={"original_provider":"flickr","source":"https://www.flickr.com/photos/author/123/",
                   "claimed_license":"by"}
        def fake(url,headers):
            if "licenses.getInfo" in url:
                return {"stat":"ok","licenses":{"license":[{"id":4,"url":"https://creativecommons.org/licenses/by/2.0/"}]}}
            return {"stat":"ok","photo":{"id":"123","license":"4","owner":{"username":"Author"}}}
        result=verify_original_license(candidate,fake,{"FLICKR_API_KEY":"fake"})
        self.assertTrue(result["original_license_confirmed"])
        self.assertFalse(result["publication_allowed"])
        self.assertFalse(result["license_verified"])
        self.assertFalse(verify_original_license(dict(candidate,claimed_license="cc0"),fake,{"FLICKR_API_KEY":"fake"})["original_license_confirmed"])

    def test_registry_reuses_discovery_and_verified_license(self):
        from gastronomy_v2_openverse import process_openverse
        from unittest.mock import Mock
        from tempfile import TemporaryDirectory
        from pathlib import Path
        manifest={"city":"City","country":"Country","dishes":[{"name":"Dish","approval_key":"a"}]}
        discover=Mock(return_value=[{"id":"1"}])
        verify=Mock(return_value={"original_license_confirmed":True,"publication_allowed":False})
        with TemporaryDirectory() as folder:
            path=Path(folder)/"openverse.json"
            process_openverse(manifest,path,discover,verify)
            manifest["dishes"][0]["approval_key"]="b"
            process_openverse(manifest,path,discover,verify,retry_failed=True)
            discover.assert_called_once()
            verify.assert_called_once()
