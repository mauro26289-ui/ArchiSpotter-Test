import unittest
from photo_search import assess
from photo_review import rank_candidate
class PhotoTests(unittest.TestCase):
    def test_exact_name_priority(self):
        dish={"name":"Pa amb tomàquet","queries":["bread with tomato"],"visual_criteria":"bread"}
        a={"description":"Pa amb tomaquet","source":"https://example.com/a","width":1000,"height":1000}
        b={"description":"pizza","source":"https://example.com/b","width":4000,"height":4000}
        self.assertLess(rank_candidate(a,dish),rank_candidate(b,dish))
    def test_illustration(self):
        row={"provider":"Pexels","description":"heart illustration","source":"https://www.pexels.com/photo/example-123/","width":1000,"height":1000,"author":"A","preview":"https://images.pexels.com/photos/123/example.jpg","license_url":"https://www.pexels.com/license/"}
        self.assertEqual(assess(row,{"visual_criteria":"bread"}),"unrelated_metadata")
    def test_license_gate(self):
        row={"provider":"Pexels","description":"traditional food","source":"https://www.pexels.com/photo/example-123/","width":1000,"height":1000,"author":"A","preview":"https://images.pexels.com/photos/123/example.jpg","license_url":"https://www.pexels.com/license/"}
        self.assertIsNone(assess(row,{}))
        for changes in ({"license_url":"https://example.com/license"},{"provider":"unknown"},{"source":"https://example.com/photo"},{"license_url":"http://www.pexels.com/license/"}):
            with self.subTest(changes=changes):
                self.assertEqual(assess(dict(row,**changes),{}),"unverified_license")
