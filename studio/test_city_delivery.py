import unittest
from city_delivery import assemble

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.data={"city":"Roma","country":"Italia","dishes":[{"name":"Supplì"}],"venues":[{"name":"Example"}]}
        self.photos={"dishes":[{"name":"Supplì","shortlist":["1"],"candidates":[{"id":"1","provider":"Pexels","visual_review":{"match":"yes","quality":90}}]}]}
        self.audit={"structural_complete":True,"dishes":[{"name":"Supplì","missing":[]}],"venues":[{"name":"Example","missing":[]}]}
        self.second={"dishes":[{"name":"Supplì","status":"second_pass_supported","visual":[{"id":"1","provider":"Pexels","second_pass_supported":True}]}],"venues":[{"name":"Example","status":"second_pass_supported"}]}
    def result(self):
        return assemble(self.data,self.photos,self.audit,self.second)
    def test_supported_never_publishes(self):
        r=self.result()
        self.assertTrue(r["complete"])
        self.assertFalse(r["publication_allowed"])
    def test_wrong_provider(self):
        self.second["dishes"][0]["visual"][0]["provider"]="Unsplash"
        self.assertFalse(self.result()["complete"])
    def test_missing_evidence(self):
        self.audit["venues"][0]["missing"]=["menu"]
        self.assertFalse(self.result()["complete"])
    def test_low_quality(self):
        self.photos["dishes"][0]["candidates"][0]["visual_review"]["quality"]=84
        self.assertFalse(self.result()["complete"])
    def test_missing_second_pass(self):
        self.second["venues"]=[]
        self.assertFalse(self.result()["complete"])
if __name__=="__main__": unittest.main()
