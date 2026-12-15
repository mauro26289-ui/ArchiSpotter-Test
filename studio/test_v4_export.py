import io,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from gastronomy_v4_generate import generate
from gastronomy_v4_html import render

class Export(unittest.TestCase):
    def test_generation_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            p.write_text(json.dumps({"city":"Test","country":"Test","dishes":[{"name":"<dish>","real_photo_search_exhausted":True,"languages":{"es":{"description":"Texto"},"en":{"description":"Text"},"it":{"description":"Testo"}}},{"name":"Pending"},{"name":"Real","real_photo_search_exhausted":True,"review_ready_candidates":["real"]}]}))
            calls=[]
            def fake(prompt):
                calls.append(prompt)
                b=io.BytesIO()
                Image.new("RGB",(32,32)).save(b,format="PNG")
                return b.getvalue()
            generate(p,1,fake)
            generate(p,1,fake)
            self.assertEqual(len(calls),1)
            r=json.loads(p.read_text())
            self.assertFalse(r["dishes"][0]["ai_image"]["publication_allowed"])
            out=Path(tmp)/"review.html"
            render(p,out)
            s=out.read_text()
            for token in ("Texto","Text","Testo","&lt;dish&gt;","data:image/webp;base64,","AI-generated illustrative image"):
                self.assertIn(token,s)
