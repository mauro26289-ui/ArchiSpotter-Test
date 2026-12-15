import unittest,json,tempfile
from pathlib import Path
from gastronomy_v4_images import discover
class Photos(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"dishes":[{"name":str(i),"languages":{"es":"saved"},"image":{"approved":True} if i==0 else None} for i in range(10)]}))
            calls=[]
            def provider(name):
                calls.append(name)
                return [{"page":"https://example.org/"+name,"image_url":"https://example.org/"+name+".jpg","license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/"}]
            r=discover(p,(provider,provider))
            self.assertEqual(len(calls),18)
            self.assertEqual(r["photo_summary"],{"selected":1,"with_candidates":9,"without_candidates":0})
            self.assertEqual(r["dishes"][1]["languages"],{"es":"saved"})
            self.assertEqual(len(r["dishes"][1]["image_candidates"]),1)
            self.assertIsNone(r["dishes"][1]["image"])
            discover(p,(provider,))
            self.assertEqual(len(calls),18)
