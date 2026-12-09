import unittest,tempfile,json,io
from pathlib import Path
from PIL import Image
from gastronomy_v31_package import package
class Package(unittest.TestCase):
    def test_offline_cache_and_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); names=[str(i) for i in range(10)]
            report=dict(city="test",country="test",dishes=[dict(rank=i+1,name=n,languages={k:{"description":"text"} for k in ("es","en","it")},sources=["https://example.org"]) for i,n in enumerate(names)])
            approvals=dict(city="test",country="test",photos={n:dict(approved=True,image_url="https://example.org/"+n,page="https://example.org",license="CC BY 4.0",license_url="https://creativecommons.org/licenses/by/4.0/",author="Test") for n in names})
            (p/"r.json").write_text(json.dumps(report));(p/"a.json").write_text(json.dumps(approvals))
            buf=io.BytesIO();Image.new("RGB",(20,20)).save(buf,format="PNG")
            calls=[]
            def fetch(url):calls.append(url);return buf.getvalue()
            args=(p/"r.json",p/"a.json",p/"out")
            self.assertEqual(len(package(*args,fetch)),10)
            self.assertEqual(len(calls),10)
            self.assertEqual((p/"out/preview.html").read_text().count("data:image/webp;base64,"),10)
            package(*args,lambda u:self.fail("repeated download"))
            approvals["photos"]["0"]["approved"]=False
            (p/"a.json").write_text(json.dumps(approvals))
            with self.assertRaises(ValueError):package(*args,fetch)
