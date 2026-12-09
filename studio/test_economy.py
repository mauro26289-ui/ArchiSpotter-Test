import unittest,tempfile,json,os
from pathlib import Path
from unittest.mock import patch
from gastronomy_v3 import run,describe_batch,ranked_names
N=[f"Dish {i}" for i in range(10)]
def fake(names):
    return {"output":[{"type":"web_search_call"},{"type":"message","content":[{"type":"output_text","text":json.dumps({"dishes":[dict(name=n,es="Texto "*35,en="Text "*35,it="Testo "*35,category="restaurant",sources=["https://example.org"]) for n in names]})}]}],"usage":{"input_tokens":100}}
class Economy(unittest.TestCase):
    def test_batches_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"; calls=[]
            def transport(payload):
                self.assertEqual(payload["max_tool_calls"],5)
                self.assertEqual(payload["max_output_tokens"],3500)
                self.assertEqual(payload["temperature"],0.2)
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
            r=run("test","test",N,p,lambda x:fake(N[5:]),lambda n:[],lambda n:[])
            self.assertEqual(len(r["dishes"]),10)
    def test_order(self):
        raw=fake(N[:2][::-1])
        data=json.loads(raw["output"][1]["content"][0]["text"])
        for d in data["dishes"]:d["sources"]=["https://example.org/"+d["name"].replace(" ","-")]
        raw["output"][1]["content"][0]["text"]=json.dumps(data)
        result,_=describe_batch("test","test",N[:2],lambda x:raw)
        self.assertEqual([d["sources"][0] for d in result],["https://example.org/Dish-0","https://example.org/Dish-1"])
    def test_missing_source(self):
        r=fake(N[:1]);v=json.loads(r["output"][1]["content"][0]["text"]);v["dishes"][0]["sources"]=[];r["output"][1]["content"][0]["text"]=json.dumps(v)
        self.assertEqual(describe_batch("test","test",N[:1],lambda x:r)[0],[None])
    def test_duplicate(self):
        with self.assertRaises(ValueError):ranked_names("\n".join(["x"]*10))
    def test_images_only(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"V3_IMAGES_ONLY":"1"}):
            with self.assertRaises(ValueError):run("test","test",N,Path(d)/"r.json",lambda x:self.fail("paid call"))
    def test_openverse_504_falls_back_to_commons(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"V3_IMAGES_ONLY":"1"}):
            p=Path(d)/"report.json"
            p.write_text(json.dumps({"city":"test","country":"test","dishes":[{"rank":i+1,"name":n,"image":None} for i,n in enumerate(N)]}))
            hits=[]
            def fail_openverse(name):
                raise urllib.error.HTTPError("https://api.openverse.org",504,"Gateway Timeout",{},None)
            def commons(name):
                hits.append(name)
                return [{"page":"https://commons.wikimedia.org/wiki/File:Example.jpg","license":"CC BY 4.0"}]
            result=run("test","test",N,p,lambda x:self.fail("paid API called"),fail_openverse,commons)
            self.assertEqual(hits,N)
            self.assertEqual(len(result["dishes"]),10)
            self.assertTrue(all(x["image_status"]=="pending_visual_and_license_review" for x in result["dishes"]))
            self.assertTrue(all(x["image_search_revision"]==3 for x in result["dishes"]))
    def test_both_photo_services_fail_without_losing_dishes(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"V3_IMAGES_ONLY":"1"}):
            p=Path(d)/"report.json"
            p.write_text(json.dumps({"city":"test","country":"test","dishes":[{"rank":i+1,"name":n,"image":None} for i,n in enumerate(N)]}))
            def fail(name):
                raise urllib.error.HTTPError("https://example.org",504,"Gateway Timeout",{},None)
            result=run("test","test",N,p,lambda x:self.fail("paid API called"),fail,fail)
            self.assertEqual(len(result["dishes"]),10)
            self.assertTrue(all(x["image_status"]=="discovery_failed_retryable" for x in result["dishes"]))
            self.assertTrue(all("image_search_revision" not in x for x in result["dishes"]))
            self.assertEqual(len(json.loads(p.read_text())["dishes"]),10)
    def test_selective_partial_provider_retry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.json"
            dishes=[dict(rank=i+1,name=n,image=None,image_search_revision=3,image_candidates=[{"id":str(i)}]) for i,n in enumerate(N)]
            dishes[2].update(image_candidates=[],image_discovery_errors=["timeout"])
            dishes[4].update(image={"id":"approved"},image_candidates=[])
            p.write_text(json.dumps(dict(city="test",country="test",dishes=dishes)))
            hits=[]
            def fail(n):
                hits.append(n)
                raise TimeoutError("offline")
            r=run("test","test",N,p,lambda x:self.fail("paid call"),fail,lambda n:[])
            self.assertEqual(hits,[N[2]])
            self.assertEqual(r["dishes"][2]["image_status"],"discovery_failed_retryable")
            self.assertNotIn("image_search_revision",r["dishes"][2])
            self.assertEqual(r["dishes"][4]["image"],{"id":"approved"})
            r=run("test","test",N,p,lambda x:self.fail("paid call"),lambda n:[{"id":"recovered"}],lambda n:[])
            self.assertEqual(r["dishes"][2]["image_candidates"],[{"id":"recovered"}])
if __name__=="__main__":unittest.main()
