import unittest
import json
from restaurant_audit import extract_findings
from restaurant_validate import review
from restaurant_discovery import is_directory

class RestaurantTests(unittest.TestCase):
    def setUp(self):
        self.bounds=dict(south=40,north=41,west=1,east=2)
        self.candidate=dict(name="Example",dishes=["A","B"],official_menu_url="https://example.com/menu",menu_excerpt="A",verified_address="Example street",location_source="https://example.com/contact",latitude=40.5,longitude=1.5,menu_reviewed=True,location_reviewed=True,ratings=[dict(score=4.7,source_url="https://example.com/reviews",platform="Example",verified=True)],menu_evidence={d:dict(url="https://example.com/menu",excerpt=d) for d in ("A","B")})

    def test_complete(self):
        result=review(self.candidate,self.bounds)
        self.assertEqual(result["missing"],[])
        self.assertFalse(result["publication_allowed"])

    def test_each_dish(self):
        del self.candidate["menu_evidence"]["B"]
        self.assertIn("menu_evidence:B",review(self.candidate,self.bounds)["missing"])

    def test_multi_dish_requires_evidence(self):
        del self.candidate["menu_evidence"]
        self.assertIn("menu_evidence",review(self.candidate,self.bounds)["missing"])
        self.candidate["dishes"]=["A"]
        self.assertEqual(review(self.candidate,self.bounds)["missing"],[])

    def test_invalid_entry(self):
        self.candidate["menu_evidence"]["B"]=None
        self.assertIn("menu_evidence:B",review(self.candidate,self.bounds)["missing"])

    def test_directory_domains(self):
        for host in ("tripadvisor.fr","thefork.es","google.co.uk"):
            self.assertTrue(is_directory("https://"+host+"/menu"))
        self.assertFalse(is_directory("https://example.com/menu"))

    def test_invalid_location(self):
        self.candidate["latitude"]=42
        self.assertIn("city_coordinates",review(self.candidate,self.bounds)["missing"])
        self.assertIn("city_bounds",review(self.candidate,{})["missing"])

    def test_rating_threshold(self):
        self.candidate["ratings"][0]["score"]=4.4
        self.assertIn("minimum_rating",review(self.candidate,self.bounds)["missing"])
        self.candidate["ratings"][0]["score"]=4.5
        self.assertNotIn("minimum_rating",review(self.candidate,self.bounds)["missing"])

    def test_unverified_rating(self):
        self.candidate["ratings"][0]["verified"]=False
        self.assertIn("verified_ratings",review(self.candidate,self.bounds)["missing"])

    def test_duplicate_platform(self):
        self.candidate["ratings"].append(dict(self.candidate["ratings"][0],platform=" example "))
        result=review(self.candidate,self.bounds)
        self.assertEqual(result["rating_platforms"],1)
        self.assertEqual(result["rating_average"],4.7)

    def test_audit_findings(self):
        url="https://example.com/menu"
        entry=dict(verdict="pass",source_urls=[url],evidence="Menu excerpt")
        messages=[dict(text=json.dumps({"findings":{"menu_review":entry,"unexpected":entry}}))]
        self.assertEqual(extract_findings(messages,[url],["menu_review"]),{"menu_review":entry})
        self.assertEqual(extract_findings(messages,[],["menu_review"]),{})
        self.assertEqual(extract_findings(messages,[url],["location_review"]),{})

    def test_audit_invalid_response(self):
        self.assertEqual(extract_findings([dict(text="not JSON")],[],["menu_review"]),{})
        entry=dict(verdict="pass",source_urls=["https://example.com"],evidence="")
        messages=[dict(text=json.dumps({"findings":{"menu_review":entry}}))]
        self.assertEqual(extract_findings(messages,["https://example.com"],["menu_review"]),{})

    def test_credentials(self):
        self.candidate["official_menu_url"]="https://user:password@example.com/menu"
        self.assertIn("official_menu_url",review(self.candidate,self.bounds)["missing"])

if __name__=="__main__":
    unittest.main()
