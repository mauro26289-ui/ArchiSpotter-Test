import json,tempfile,unittest
from pathlib import Path
from gastronomy_v4_licenses import audit

class Licenses(unittest.TestCase):
    def test_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            def candidate(n,verdict):
                return {"page":"https://example.org/"+n,"image_url":"https://example.org/"+n+".jpg","license_url":"https://creativecommons.org/licenses/by/4.0/","visual_review":{"verdict":verdict}}
            p.write_text(json.dumps({"dishes":[{"name":"dish","image_candidates":[candidate("a","match"),candidate("b","mismatch"),candidate("c","match")]}]}))
            calls=[]
            def inspect(c):
                calls.append(c["page"])
                return {"status":"license_candidate","author":"Author","evidence":c["page"],"license_url":c["license_url"]} if c["page"].endswith("/a") else {"status":"license_candidate"}
            r=audit(p,inspect)
            self.assertEqual(len(calls),2)
            self.assertEqual(r["dishes"][0]["review_ready_candidates"],["https://example.org/a.jpg"])
            self.assertFalse(r["publication_allowed"])
            audit(p,inspect)
            self.assertEqual(len(calls),3)
