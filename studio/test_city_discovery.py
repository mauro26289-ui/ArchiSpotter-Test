import unittest
from city_discovery import normalize_text, validate

class DiscoveryTests(unittest.TestCase):
    def test_list_criteria(self):
        d={"dishes":[{"name":"Example","queries":["a","b","c"],"visual_criteria":["one","two"],"visual_confusers":["three"],"languages":{"es":{},"en":{},"it":{}},"origin_kind":"uncertain","sources":[]}],"venues":[]}
        result=validate(d,[])
        self.assertEqual(result["dishes"][0]["visual_criteria"],"one; two")
    def test_string(self):
        self.assertEqual(normalize_text(" one "),"one")
    def test_invalid(self):
        with self.assertRaises(ValueError): normalize_text({"x":1})
