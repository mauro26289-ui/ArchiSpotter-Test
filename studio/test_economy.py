import unittest,tempfile,json,os
from pathlib import Path
from unittest.mock import patch
from gastronomy_v3 import run,describe_batch,ranked_names
N=[f"Dish {i}" for i in range(10)]
def fake(names):
    return {"output":[{"type":"web_search_call"},{"type":"message","content":[{"type":"output_text","text":json.dumps({"dishes":[dict(name=n,es="Texto",en="Text",it="Testo",category="restaurant",sources=["https://example.org"]) for n in names]})}]}],"usage":{"input_tokens":100}}
class Economy(unittest.TestCase):
    def test_batches_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"; calls=[]
            def transport(payload):
                self.assertEqual(payload["max_tool_calls"],5)
                self.assertEqual(payload["max_output_tokens"],3500)
                self.assertTrue(payload["text"]["format"]["strict"])
                names=N[len(calls)*5:len(calls)*5+5];calls.append(names)
                return fake(names)
            r=run("test","test",N,p,transport,lambda n:[],lambda n:[])
            self.assertEqual(len(calls),2);self.assertEqual(len(r["dishes"]),10)
            self.assertEqual(len(r["economy_usage"]),2)
            run("test","test",N,p,lambda x:self.fail("paid call"),lambda n:self.fail("photo repeat"),lambda n:[])
    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"; calls=[]
            def first(payload):
                if calls: raise RuntimeError("simulated failure")
                calls.append(1);return fake(N[:5])
            with self.assertRaises(RuntimeError):run("test","test",N,p,first,lambda n:[],lambda n:[])
            self.assertEqual(len(json.loads(p.read_text())["dishes"]),5)
            r=run("test","test",N,p,lambda x:fake(N[5:7]) if "Dish 5" in x["input"] else fake(N[7:9]) if "Dish 7" in x["input"] else fake(N[9:]),lambda n:[],lambda n:[])
            self.assertEqual(len(r["dishes"]),10)
    def test_order(self):
        with self.assertRaises(ValueError):describe_batch("test","test",N[:2],lambda x:fake(N[:2][::-1]))
    def test_missing_source(self):
        r=fake(N[:1]);v=json.loads(r["output"][1]["content"][0]["text"]);v["dishes"][0]["sources"]=[];r["output"][1]["content"][0]["text"]=json.dumps(v)
        self.assertEqual(describe_batch("test","test",N[:1],lambda x:r)[0],[None])
    def test_duplicate(self):
        with self.assertRaises(ValueError):ranked_names("\n".join(["x"]*10))
    def test_images_only(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"V3_IMAGES_ONLY":"1"}):
            with self.assertRaises(ValueError):run("test","test",N,Path(d)/"r.json",lambda x:self.fail("paid call"))
if __name__=="__main__":unittest.main()
