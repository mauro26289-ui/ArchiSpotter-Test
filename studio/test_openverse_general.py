import unittest
from openverse_filter import filter_rows

class GeneralFilterTests(unittest.TestCase):
    def test_other_city(self):
        row={"title":"Risotto alla milanese","author":"Photographer","license":"by","width":1200,"height":800,"provider":"flickr"}
        result=filter_rows({"dishes":[{"name":"Risotto alla milanese","candidates":[row]}]})
        self.assertEqual(len(result["dishes"][0]["candidates"]),1)
        self.assertFalse(result["dishes"][0]["candidates"][0]["publication_allowed"])
    def test_reject_small(self):
        row={"title":"Risotto","author":"Photographer","license":"by","width":500,"height":800}
        result=filter_rows({"dishes":[{"name":"Risotto","candidates":[row]}]})
        self.assertEqual(result["dishes"][0]["rejected"][0]["filter_reason"],"resolution")
    def test_reject_restricted(self):
        row={"title":"Risotto","author":"Photographer","license":"by-nc","width":1200,"height":800}
        result=filter_rows({"dishes":[{"name":"Risotto","candidates":[row]}]})
        self.assertEqual(result["dishes"][0]["rejected"][0]["filter_reason"],"license")
