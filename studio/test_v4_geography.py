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


    def test_provider_only_returns_new_bound_candidates(self):
        from unittest.mock import patch
        from gastronomy_v4_select import search_reserves
        calls=[]
        def transport(payload):
            calls.append(payload)
            return {}
        def dish(name, sources):
            return {"name":name,"english_name":name,"origin":"Madrid","category":"restaurant","sources":sources}
        with patch("gastronomy_v4_select.model",return_value="fake"), patch("gastronomy_v4_select.output_json",return_value={"recognized":True,"dishes":[dish("A",["good"]),dish("B",[]),dish("C",["good"]),dish("D",["good"])]}), patch("gastronomy_v4_select.consulted",return_value={"good"}), patch("gastronomy_v4_select.bind",side_effect=lambda urls,known:([u for u in urls if u in known],[])):
            result=search_reserves("Madrid","España",1,["A"],transport=transport)
        self.assertEqual([d["name"] for d in result],["C"])
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0]["max_tool_calls"],4)
        self.assertIn("exactly 1",calls[0]["input"])


    def test_source_screening(self):
        from gastronomy_v4_geography import audit_geography
        entry={"name":"Cocido madrileño","origin":"Madrid","selection_sources":["https://example.org"]}
        result=audit_geography(entry,"Madrid","España",lambda url:"El cocido madrileño es un plato típico de Madrid.")
        self.assertEqual(result["status"],"evidence_found_review_required")
        self.assertEqual(result["source"],"https://example.org")
        result=audit_geography(entry,"Madrid","España",lambda url:"Vendemos cocido madrileño en Madrid.")
        self.assertEqual(result["status"],"manual_review_required")
    def test_source_failure_is_not_approval(self):
        from gastronomy_v4_geography import audit_geography
        def offline(url):
            raise OSError("offline")
        self.assertEqual(audit_geography({"name":"Cocido","origin":"Madrid","selection_sources":["https://example.org"]},"Madrid","España",offline)["status"],"manual_review_required")


    def test_audit_selection_reuses_sources(self):
        from gastronomy_v4_geography import audit_selection
        a={"name":"Cocido","origin":"Madrid","selection_sources":["https://example.org/a"]}
        b={"name":"Callos","origin":"Madrid","selection_sources":["https://example.org/b"]}
        report={"city":"Madrid","country":"España","active":["Cocido"],"reserves":[],"entries":{"Cocido":a},"pending_reserve_candidates":[b],"dishes":[{"name":"Cocido","image":"approved"}]}
        calls=[]
        def fetch(url):
            calls.append(url)
            return "Cocido es típico de Madrid. Callos es típico de Madrid."
        audit_selection(report,fetch)
        audit_selection(report,fetch)
        self.assertEqual(len(calls),2)
        self.assertEqual(set(report["geographic_source_audit"]),{"Cocido","Callos"})
        self.assertEqual(report["dishes"],[{"name":"Cocido","image":"approved"}])
        self.assertNotIn("geographic_approval",b)


    def test_search_to_approved_reserve(self):
        from gastronomy_v4_geography import discover_reserves, auto_approve_selection
        r={"city":"Madrid","country":"España","active":["A"],"reserves":[],"entries":{"A":{"name":"A"}}}
        candidate={"name":"Cocido","origin":"Madrid","selection_sources":["https://one.example/a","https://two.example/b"]}
        discover_reserves(r,lambda *args:[candidate],1)
        auto_approve_selection(r,lambda url:"Cocido es un plato típico de Madrid.")
        self.assertEqual(r["reserves"],["Cocido"])
        self.assertEqual(r["reserve_deficit"],1)
        self.assertEqual(r["pending_reserve_candidates"],[])
    def test_negative_claim_not_approved(self):
        from gastronomy_v4_geography import auto_approve_selection
        candidate={"name":"Cocido","origin":"Madrid","selection_sources":["https://one.example/a","https://two.example/b"]}
        r={"city":"Madrid","country":"España","active":[],"reserves":[],"entries":{},"pending_reserve_candidates":[candidate]}
        auto_approve_selection(r,lambda url:"Cocido no es un plato típico de Madrid.")
        self.assertEqual(r["reserves"],[])

    def test_vienna_rejected_reserve_recovery(self):
        from gastronomy_v4_geography import discover_reserves
        r={"city":"Vienna","country":"Austria","active":["A"],"reserves":["F"],"entries":{},"dishes":[{"name":"A","image":"approved"}],"pending_reserve_candidates":[{"name":"Bosna","origin":"Vienna","selection_sources":["https://example.org"]}]}
        calls=[]
        def search(city,country,count,excluded):
            calls.append((count,excluded))
            return [{"name":"Tafelspitz","origin":"Vienna","selection_sources":["https://example.org"]}]
        discover_reserves(r,search,1)
        self.assertEqual(calls,[(1,["A","F","Bosna"])])
        self.assertEqual(r["rejected_reserve_candidates"][0]["name"],"Bosna")
        self.assertEqual(r["dishes"],[{"name":"A","image":"approved"}])
        discover_reserves(r,search,1)
        self.assertEqual(len(calls),1)

    def test_local_tradition_without_birthplace_claim(self):
        from gastronomy_v4_geography import auto_approve_selection
        e={"name":"Leberkäse-Semmel","origin":"Austria","selection_sources":["https://one.example/a","https://two.example/b"]}
        r={"city":"Vienna","country":"Austria","active":[],"reserves":[],"entries":{},"pending_reserve_candidates":[e]}
        auto_approve_selection(r,lambda url:"Leberkäse-Semmel is a traditional street food in Vienna.")
        self.assertEqual(r["reserves"],["Leberkäse-Semmel"])
        self.assertEqual(e["origin"],"Austria")
        self.assertIn("birthplace not certified",e["geographic_approval_basis"])
