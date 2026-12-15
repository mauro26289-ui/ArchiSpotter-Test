import unittest
from gastronomy_v4_geography import geographic_status, replenish

class GeographyTests(unittest.TestCase):
    def test_exclusion(self):
        self.assertEqual(geographic_status({"name":"Tarta de Santiago","origin":"Galicia","selection_sources":["https://example.org"]},"Madrid","España"),"excluded")
    def test_national_requires_evidence(self):
        self.assertEqual(geographic_status({"name":"Churros","origin":"España","selection_sources":["https://example.org"]},"Madrid","España"),"pending_local_tradition")
    def test_replenish_preserves_active(self):
        r={"city":"Madrid","country":"España","active":["A","B","C","D","E"],"reserves":["F"],"entries":{},"dishes":[{"name":"A","image":"approved"}]}
        candidate={"name":"G","origin":"Madrid","selection_sources":["https://example.org"],"geographic_evidence":"https://example.org","geographic_approval":"approved"}
        replenish(r,[dict(candidate,name="A"),dict(candidate,name="Tarta de Santiago"),candidate])
        self.assertEqual(r["reserves"],["F","G"])
        self.assertEqual(r["reserve_deficit"],0)
        self.assertEqual(r["dishes"],[{"name":"A","image":"approved"}])
    def test_unverified_not_added(self):
        r={"city":"Madrid","country":"España","active":["A"],"reserves":[],"entries":{}}
        replenish(r,[{"name":"G","origin":"Madrid","selection_sources":["https://example.org"]}])
        self.assertEqual(r["reserve_deficit"],2)


    def test_selective_search(self):
        from gastronomy_v4_geography import discover_reserves
        r={"city":"Madrid","country":"España","active":["A","B","C","D","E"],"reserves":["F"],"entries":{}}
        calls=[]
        def search(city,country,count,excluded):
            calls.append((count,excluded))
            return [{"name":"G","origin":"Madrid","selection_sources":["https://example.org"]}]
        discover_reserves(r,search)
        self.assertEqual(calls,[])
        discover_reserves(r,search,1)
        self.assertEqual(calls,[(1,["A","B","C","D","E","F"])])
        self.assertEqual(r["reserves"],["F"])
        discover_reserves(r,search,1)
        self.assertEqual(len(calls),1)
        self.assertEqual(r["reserve_search_calls_last_run"],0)
    def test_invalid_budget(self):
        from gastronomy_v4_geography import discover_reserves
        with self.assertRaises(ValueError):
            discover_reserves({},None,2)
