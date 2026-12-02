import unittest
import json
from restaurant_audit import extract_findings, valid_proposal, apply_proposals, certify_draft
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

    def test_partial_audit_resume(self):
        import tempfile, os, sys, hashlib
        from pathlib import Path
        from unittest.mock import patch
        import restaurant_audit
        task={"name":"Example","address":"Street","dishes":["A"],"pending_checks":["menu_review","location_review"]}
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        finding={"verdict":"pass","source_urls":["https://example.com/menu"],"evidence":"Menu"}
        old=os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                Path("plan.json").write_text(json.dumps({"city":"Example","country":"Example","tasks":[task]}))
                folder=Path("studio-restaurant-review")
                folder.mkdir()
                (folder/"audit-results.json").write_text(json.dumps({"city":"Example","country":"Example","publication_allowed":False,"results":{key:{"status":"pending_evidence_review","cited_urls":finding["source_urls"],"findings":{"menu_review":finding}}}}))
                with patch.object(sys,"argv",["audit","plan.json"]), patch.object(restaurant_audit,"research",return_value={"status":"pending_evidence_review","cited_urls":finding["source_urls"],"findings":{"location_review":finding}}) as mock:
                    restaurant_audit.main()
                    self.assertEqual(mock.call_args.args[0]["pending_checks"],["location_review"])
                result=json.loads((folder/"audit-evidence.json").read_text())
                self.assertEqual(set(result["candidates"][0]["findings"]),{"menu_review","location_review"})
                self.assertFalse(result["publication_allowed"])
            finally:
                os.chdir(old)

    def test_uncertain_restaurant_check_is_retried(self):
        import tempfile, os, sys, hashlib
        from pathlib import Path
        from unittest.mock import patch
        import restaurant_audit
        task={"name":"Example","address":"Street","dishes":["A"],"pending_checks":["menu_review","location_review"]}
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        finding={"verdict":"pass","source_urls":["https://example.com/menu"],"evidence":"Menu"}
        old=os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                Path("plan.json").write_text(json.dumps({"city":"Example","country":"Example","tasks":[task]}))
                folder=Path("studio-restaurant-review")
                folder.mkdir()
                (folder/"audit-results.json").write_text(json.dumps({"city":"Example","country":"Example","publication_allowed":False,"results":{key:{"status":"pending_evidence_review","cited_urls":finding["source_urls"],"findings":{"menu_review":finding,"location_review":dict(finding,verdict="unknown")}}}}))
                with patch.object(sys,"argv",["audit","plan.json"]), patch.object(restaurant_audit,"research",return_value={"status":"pending_evidence_review","cited_urls":finding["source_urls"],"findings":{"location_review":finding}}) as mock:
                    restaurant_audit.main()
                    self.assertEqual(mock.call_args.args[0]["pending_checks"],["location_review"])
                result=json.loads((folder/"audit-evidence.json").read_text())
                self.assertEqual(set(result["candidates"][0]["findings"]),{"menu_review","location_review"})
                self.assertFalse(result["publication_allowed"])
            finally:
                os.chdir(old)

    def test_proposed_ratings(self):
        url="https://example.com/reviews"
        rating=dict(score=4.7,platform="Example",source_url=url)
        entry=dict(verdict="pass",source_urls=[url],evidence="Rating",value=[rating])
        self.assertTrue(valid_proposal("verified_ratings",entry))
        self.assertFalse(valid_proposal("verified_ratings",dict(entry,value=[rating,dict(rating,platform=" example ")])))
        self.assertFalse(valid_proposal("verified_ratings",dict(entry,value=[dict(rating,score=6)])))
        self.assertFalse(valid_proposal("verified_ratings",dict(entry,source_urls=["https://other.example"])))

    def test_proposed_geography(self):
        entry=dict(verdict="pass",source_urls=["https://example.com/map"],evidence="Location")
        self.assertTrue(valid_proposal("city_bounds",dict(entry,value=self.bounds)))
        self.assertFalse(valid_proposal("city_bounds",dict(entry,value=dict(self.bounds,north=39))))
        self.assertTrue(valid_proposal("coordinates",dict(entry,value=dict(latitude=40.5,longitude=1.5))))
        self.assertFalse(valid_proposal("coordinates",dict(entry,value=dict(latitude=100,longitude=1.5))))

    def test_proposed_menu(self):
        url="https://example.com/menu"
        entry=dict(verdict="pass",source_urls=[url],evidence="Menu",value=url)
        self.assertTrue(valid_proposal("official_menu_url",entry))
        self.assertFalse(valid_proposal("official_menu_url",dict(entry,value="https://other.example/menu")))
        self.assertFalse(valid_proposal("official_menu_url",dict(entry,verdict="unknown")))
        self.assertTrue(valid_proposal("menu_evidence:A",dict(entry,value=dict(url=url,excerpt="A"))))
        self.assertFalse(valid_proposal("menu_evidence:A",dict(entry,value=dict(url=url,excerpt=""))))

    def test_apply_proposals_preserves_original(self):
        from copy import deepcopy
        task={"name":"Example","address":"Old address","dishes":["A"],"menu_evidence":{"A":{"url":"https://example.com/menu","excerpt":"A"}},"existing_ratings":[]}
        original=deepcopy(task)
        proposals={"verified_address":{"value":"New address"},"coordinates":{"value":{"latitude":40.5,"longitude":1.5}},"menu_evidence:A":{"value":{"url":"https://example.com/new-menu","excerpt":"New A"}},"menu_evidence:B":{"value":{"url":"https://example.com/menu","excerpt":"B"}},"verified_ratings":{"value":[{"score":4.7,"verified":True}]},"city_bounds":{"value":self.bounds}}
        draft=apply_proposals(task,proposals)
        self.assertEqual(task,original)
        self.assertEqual(draft["address"],"New address")
        self.assertEqual(draft["latitude"],40.5)
        self.assertEqual(draft["menu_evidence"]["A"]["excerpt"],"New A")
        self.assertNotIn("B",draft["menu_evidence"])
        self.assertFalse(draft["proposed_ratings"][0]["verified"])
        self.assertFalse(draft["publication_allowed"])
        draft["proposed_bounds"]["north"]=0
        self.assertEqual(self.bounds["north"],41)

    def test_candidate_certification(self):
        draft=dict(self.candidate,address=self.candidate["verified_address"],existing_ratings=self.candidate["ratings"],menu_reviewed=False,location_reviewed=False)
        url="https://example.com/menu"
        entry=dict(verdict="pass",source_urls=[url],evidence="Independent evidence")
        findings={"menu_review":entry,"location_review":entry}
        candidate,result=certify_draft(draft,{},findings,[url],self.bounds)
        self.assertEqual(result["status"],"ready_for_final_review")
        self.assertFalse(result["publication_allowed"])
        self.assertFalse(draft["menu_reviewed"])
        _,result=certify_draft(draft,{},findings,[],self.bounds)
        self.assertIn("menu_review",result["missing"])
        _,result=certify_draft(draft,{"menu_excerpt":{"value":"Changed"}},findings,[url],self.bounds)
        self.assertIn("menu_review",result["missing"])
        _,result=certify_draft(draft,{},findings,[url],None)
        self.assertIn("city_bounds",result["missing"])

    def test_shared_city_bounds(self):
        import tempfile, os, sys
        from pathlib import Path
        from unittest.mock import patch
        import restaurant_audit
        url="https://example.com/bounds"
        response={"status":"pending_evidence_review","findings":{"city_bounds":{"verdict":"pass","source_urls":[url],"evidence":"City boundary","value":self.bounds}},"cited_urls":[url]}
        tasks=[{"name":name,"address":"Street","dishes":["A"],"pending_checks":["city_bounds"]} for name in ("One","Two")]
        old=os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                Path("plan.json").write_text(json.dumps({"city":"Example","country":"Example","tasks":tasks}))
                with patch.object(sys,"argv",["audit","plan.json"]), patch.object(restaurant_audit,"research",return_value=response) as mock:
                    restaurant_audit.main()
                    restaurant_audit.main()
                    self.assertEqual(mock.call_count,1)
                result=json.loads(Path("studio-restaurant-review/consolidated-evidence.json").read_text())
                self.assertEqual(result["bounds"],self.bounds)
                self.assertEqual(len(result["candidates"]),2)
                self.assertFalse(result["publication_allowed"])
            finally:
                os.chdir(old)

    def test_credentials(self):
        self.candidate["official_menu_url"]="https://user:password@example.com/menu"
        self.assertIn("official_menu_url",review(self.candidate,self.bounds)["missing"])

if __name__=="__main__":
    unittest.main()
