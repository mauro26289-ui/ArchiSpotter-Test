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
