import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from gastronomy_v4_visual import review
class Visual(unittest.TestCase):
    def test_budget_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"dishes":[{"name":str(i),"image":{"approved":True} if i==0 else None,"image_candidates":[{"image_url":"https://example.org/"+str(i)+".jpg"}]} for i in range(3)]}))
            calls=[]
            def transport(payload):
                calls.append(payload)
                return {}
            with patch("gastronomy_v4_visual.output_json",return_value={"verdict":"match","reason":"fixture"}):
                r=review(p,transport,budget=1)
                self.assertEqual(len(calls),1)
                self.assertNotIn("visual_review",r["dishes"][0]["image_candidates"][0])
                self.assertEqual(r["dishes"][1]["image_candidates"][0]["visual_review"]["verdict"],"match")
                review(p,transport,budget=1)
                review(p,transport,budget=1)
                self.assertEqual(len(calls),2)
                self.assertIsNone(json.loads(p.read_text())["dishes"][1]["image"])

    def test_shared_budget_after_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"dishes":[{"name":"dish","image_candidates":[{"image_url":"https://example.org/first.jpg"}]}]}))
            calls=[]
            def transport(payload):
                calls.append(payload)
                return {}
            with patch("gastronomy_v4_visual.output_json",return_value={"verdict":"match","reason":"fixture","quality":85}):
                r=review(p,transport,budget=2)
                remaining=2-r["visual_calls_last_run"]
                self.assertEqual(remaining,1)
                r["dishes"][0]["image_candidates"] += [{"image_url":"https://example.org/"+str(i)+".jpg"} for i in range(3)]
                p.write_text(json.dumps(r))
                r=review(p,transport,budget=remaining)
                self.assertEqual(len(calls),2)
                self.assertEqual(r["visual_calls_last_run"],1)
                self.assertEqual(r["dishes"][0]["image_candidates"][0]["visual_review"]["quality"],85)
                review(p,transport,budget=0)
                self.assertEqual(len(calls),2)
