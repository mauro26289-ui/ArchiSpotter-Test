"""Audit saved source URLs without paid calls or rewriting descriptions."""
import json, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urlsplit
def audit(report, probe=None, previous=None):
    def check(url):
        req=urllib.request.Request(url,headers={"User-Agent":"ArchiSpotter/3.1 source audit"})
        try:
            with urllib.request.urlopen(req,timeout=15) as r:
                return {"status":"reachable_unverified","http":r.status,"final_url":r.url}
        except urllib.error.HTTPError as e:
            return {"status":"broken" if e.code in (404,410) else "retryable","http":e.code}
        except (OSError,ValueError):
            return {"status":"retryable"}
    probe=probe or check
    cache=dict(previous or {})
    results=[]
    for dish in report["dishes"]:
        links=[]
        for url in dict.fromkeys(dish.get("sources",[])):
            if urlsplit(url).scheme not in ("http","https") or not urlsplit(url).hostname:
                links.append({"url":url,"status":"invalid"});continue
            if cache.get(url,{}).get("status") not in ("reachable_unverified","content_verified","broken"):
                cache[url]=probe(url)
            links.append({"url":url,**cache[url]})
        results.append({"name":dish["name"],"sources":links,"content_verified":bool(links) and any(x["status"]=="content_verified" for x in links)})
    return {"city":report["city"],"country":report["country"],"dishes":results,"cache":cache}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("report");p.add_argument("output");a=p.parse_args()
    out=Path(a.output);report=json.loads(Path(a.report).read_text())
    old=json.loads(out.read_text()) if out.exists() else {}
    if old and (old["city"],old["country"])!=(report["city"],report["country"]):raise ValueError("Destination mismatch")
    result=audit(report,previous=old.get("cache"))
    tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2));tmp.replace(out)
