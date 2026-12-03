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
