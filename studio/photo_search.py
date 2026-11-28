import argparse
import json
import os
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

def request(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent":"ArchiSpotterStudio/0.1", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def pexels(query, key):
    data = request("https://api.pexels.com/v1/search?" + urllib.parse.urlencode({"query":query,"per_page":8}), {"Authorization":key})
    return [{"provider":"Pexels","id":str(p["id"]),"author":p["photographer"],"source":p["url"],"preview":p["src"]["medium"],"width":p["width"],"height":p["height"],"license_url":"https://www.pexels.com/license/"} for p in data["photos"]]

def unsplash(query, key):
    data = request("https://api.unsplash.com/search/photos?" + urllib.parse.urlencode({"query":query,"per_page":8}), {"Authorization":"Client-ID "+key})
    return [{"provider":"Unsplash","id":p["id"],"author":p["user"]["name"],"source":p["links"]["html"],"preview":p["urls"]["small"],"width":p["width"],"height":p["height"],"license_url":"https://unsplash.com/license","download_location":p["links"]["download_location"]} for p in data["results"]]

def normalize_key(raw):
    key = raw.strip().strip('"').strip("'").strip()
    if not key or not key.isascii() or any(ch.isspace() or ord(ch)<33 or ord(ch)==127 for ch in key):
        raise ValueError("invalid credential format")
    return key

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("--output",default="studio-output/candidates.json")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    manifest=json.loads(Path(args.manifest).read_text())
    providers=[("Unsplash",unsplash,"UNSPLASH_ACCESS_KEY"),("Pexels",pexels,"PEXELS_API_KEY")]
    report={"city":manifest["city"],"dry_run":args.dry_run,"providers":{},"dishes":[]}
    keys={}
    for name,fn,env in providers:
        raw=os.getenv(env,"")
        if not raw:
            report["providers"][name]="missing_key"
            continue
        try:
            keys[name]=normalize_key(raw)
            report["providers"][name]="configured"
        except ValueError:
            report["providers"][name]="invalid_key_format"
    print("Provider configuration:", report["providers"], flush=True)
    for dish in manifest["dishes"]:
        queries=list(dict.fromkeys(dish["queries"]))
        if not 3<=len(queries)<=4:
            raise ValueError("Expected 3-4 distinct queries: "+dish["name"])
        result={"name":dish["name"],"queries":queries,"candidates":[],"attempts":[]}
        seen=set()
        for name,fn,env in providers:
            for query in queries:
                attempt={"provider":name,"query":query}
                if args.dry_run or name not in keys:
                    attempt["status"]="planned" if args.dry_run else report["providers"][name]
                else:
                    try:
                        rows=fn(query,keys[name])
                        attempt.update(status="ok",count=len(rows))
                        for row in rows:
                            k=(name,row["id"])
                            if k not in seen:
                                seen.add(k)
                                row.update(review_status="pending",matched_query=query)
                                result["candidates"].append(row)
                    except Exception as exc:
                        attempt.update(status="error",error=type(exc).__name__)
                        if isinstance(exc, json.JSONDecodeError):
                            attempt["error"]="invalid_json_response"
                        elif isinstance(exc, ValueError):
                            attempt["error"]="request_value_error"
                        if isinstance(exc, urllib.error.HTTPError):
                            attempt["http_status"]=exc.code
                        print(name, query, attempt["error"], attempt.get("http_status",""), flush=True)
                result["attempts"].append(attempt)
        report["dishes"].append(result)
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Report:",path)
    if not args.dry_run and not any(d["candidates"] for d in report["dishes"]):
        raise SystemExit("No candidates retrieved; inspect report and provider configuration.")

if __name__=="__main__":
    main()
