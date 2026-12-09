import unittest,json
from gastronomy_v32_draft import draft
class DraftTests(unittest.TestCase):
    def test_no_evidence(self):
        with self.assertRaises(ValueError):draft("Bacalhau",[],lambda _:self.fail("paid call"))
    def test_saved_evidence(self):
        url="https://example.org/cod"
        def transport(p):
            self.assertNotIn("tools",p)
            self.assertIn(url,p["input"])
            desc=" ".join(["A detailed description of culinary preparation and ingredients"]*4)
            d=dict(name="Bacalhau",es=desc,en=desc,it=desc,category="restaurant",sources=[url])
            return {"output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"dishes":[d]})}]}]}
        result,_=draft("Bacalhau",[{"url":url,"excerpt":"Example test evidence"}],transport)
        self.assertEqual(result["sources"],[url])

    def test_resume_preserves_saved(self):
        import tempfile
        from pathlib import Path
        from gastronomy_v32_draft import resume_drafts
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"; e=Path(tmp)/"evidence.json"
            names=[str(i) for i in range(9)]+["Bacalhau"]
            saved=[dict(rank=i+1,name=n,marker="unchanged") for i,n in enumerate(names[:9])]
            p.write_text(json.dumps(dict(city="lisbon",country="portugal",dishes=saved)))
            url="https://example.org/cod"
            e.write_text(json.dumps({n:[dict(url=url,excerpt="Test evidence")] for n in names}))
            calls=[]
            def transport(payload):
                calls.append(payload)
                self.assertNotIn("tools",payload)
                self.assertEqual(json.loads(payload["input"])["name"],"Bacalhau")
                desc=" ".join(["A detailed description of culinary preparation and ingredients"]*4)
                d=dict(name="Bacalhau",es=desc,en=desc,it=desc,category="restaurant",sources=[url])
                return {"output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"dishes":[d]})}]}]}
            r=resume_drafts("lisbon","portugal",names,p,e,transport)
            self.assertEqual(r["dishes"][:9],saved)
            self.assertEqual(len(r["dishes"]),10)
            resume_drafts("lisbon","portugal",names,p,e,lambda _:self.fail("repeat call"))
            self.assertEqual(len(calls),1)
