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
        row={"description":"heart illustration","source":"https://example.com/a","width":1000,"height":1000,"author":"A","preview":"https://example.com/p","license_url":"https://example.com/l"}
        self.assertEqual(assess(row,{"visual_criteria":"bread"}),"unrelated_metadata")
