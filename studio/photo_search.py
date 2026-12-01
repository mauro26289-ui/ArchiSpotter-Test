import argparse
import json
import os
import re
import html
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
    return [{"provider":"Pexels","id":str(p["id"]),"author":p["photographer"],"source":p["url"],"preview":p["src"]["medium"],"description":p.get("alt",""),"width":p["width"],"height":p["height"],"license_url":"https://www.pexels.com/license/"} for p in data["photos"]]

def unsplash(query, key):
    data = request("https://api.unsplash.com/search/photos?" + urllib.parse.urlencode({"query":query,"per_page":8}), {"Authorization":"Client-ID "+key})
    return [{"provider":"Unsplash","id":p["id"],"author":p["user"]["name"],"source":p["links"]["html"],"preview":p["urls"]["small"],"width":p["width"],"height":p["height"],"license_url":"https://unsplash.com/license","description":" ".join(filter(None,[p.get("description"),p.get("alt_description")])),"download_location":p["links"]["download_location"]} for p in data["results"]]

def commons(query, key=None):
    params={"action":"query","generator":"search","gsrsearch":query,"gsrnamespace":6,"gsrlimit":8,"prop":"imageinfo","iiprop":"url|size|mime|extmetadata","iiurlwidth":600,"format":"json"}
    data=request("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params))
    if "error" in data:
        raise ValueError("Commons API error")
    rows=[]
    for page in data.get("query",{}).get("pages",{}).values():
        info=page.get("imageinfo",[{}])[0]
        meta=info.get("extmetadata",{})
        def field(name):
            return html.unescape(re.sub(r"<[^>]*>","",meta.get(name,{}).get("value",""))).strip()
        license=field("LicenseShortName")
        if not re.fullmatch(r"CC BY(?:-SA)? (?:2\.0|2\.5|3\.0|4\.0)|CC0 1\.0|Public domain",license,re.I):
            continue
        if info.get("mime") not in ("image/jpeg","image/png") or not field("Artist"):
            continue
        rows.append({"provider":"Wikimedia Commons","id":str(page["pageid"]),"author":field("Artist"),"source":info.get("descriptionurl",""),"preview":info.get("thumburl",info.get("url","")),"original":info.get("url",""),"width":info.get("width",0),"height":info.get("height",0),"license":license,"license_url":field("LicenseUrl"),"description":page["title"]+" "+field("ImageDescription")})
    return rows

def assess(row,dish):
    if not all(type(row.get(k)) in (int,float) and row[k]>=600 for k in ("width","height")):
        return "low_resolution"
    if not all(row.get(k) for k in ("author","source","preview","license_url")):
        return "missing_attribution"
    provider=row.get("provider")
    try:
        source=urllib.parse.urlsplit(row["source"])
        license=urllib.parse.urlsplit(row["license_url"])
        preview=urllib.parse.urlsplit(row["preview"])
        if any(u.scheme!="https" or not u.hostname or u.username or u.password for u in (source,license,preview)):
            return "unverified_license"
    except (ValueError,TypeError):
        return "unverified_license"
    if source.scheme!="https" or license.scheme!="https":
        return "unverified_license"
    allowed={"Unsplash":({"unsplash.com","www.unsplash.com"},"unsplash.com","/license"),"Pexels":({"pexels.com","www.pexels.com"},"www.pexels.com","/license")}
    if provider in allowed:
        hosts,license_host,license_path=allowed[provider]
        if source.hostname not in hosts or license.hostname!=license_host or license.path.rstrip("/")!=license_path:
            return "unverified_license"
    elif provider=="Wikimedia Commons":
        if source.hostname!="commons.wikimedia.org" or license.hostname!="creativecommons.org" or not re.fullmatch(r"/(?:licenses/(?:by|by-sa)/(?:2\.0|2\.5|3\.0|4\.0)|publicdomain/(?:zero|mark)/1\.0)/?",license.path):
            return "unverified_license"
    else:
        return "unverified_license"
    label=urllib.parse.unquote((row.get("description") or "")+" "+urllib.parse.urlparse(row["source"]).path).lower()
    label=re.sub(r"[-_]"," ",label)
    if re.search(r"\b(illustration|vector|painting|portrait|skyline|cathedral|church|menu board|shop sign)\b",label):
        return "unrelated_metadata"
    return None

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
    parser.add_argument("--allow-commons",action="store_true",help="Explicitly enable Wikimedia fallback")
    parser.add_argument("--openverse",help="Independently verified Openverse report")
    parser.add_argument("--approved-registry",help="Previously approved photo registry for this city")
    parser.add_argument("--resume-report",help="Previous photo candidate report")
    args=parser.parse_args()
    manifest=json.loads(Path(args.manifest).read_text())
    if args.approved_registry:
        registry=json.loads(Path(args.approved_registry).read_text())
        if registry.get("city")!=manifest["city"] or (registry.get("country") and registry["country"]!=manifest.get("country")): raise ValueError("Approved photo registry city/country mismatch")
        for dish in manifest["dishes"]:
            for a in registry.get("approved",[]):
                if a.get("user_approved") and a["dish"]==dish["name"]:
                    dish["editorial_selection"]=a
    previous={}
    if args.resume_report and not args.dry_run:
        saved=json.loads(Path(args.resume_report).read_text())
        if (saved.get("city"),saved.get("country"))!=(manifest["city"],manifest.get("country")):
            raise ValueError("Previous photo report city/country mismatch")
        if not saved.get("dry_run"):
            previous={d["name"]:d for d in saved["dishes"]}
    providers=[("Unsplash",unsplash,"UNSPLASH_ACCESS_KEY"),("Pexels",pexels,"PEXELS_API_KEY")]
    if args.allow_commons:
        providers.append(("Wikimedia Commons",commons,None))
    report={"city":manifest["city"],"country":manifest.get("country"),"dry_run":args.dry_run,"providers":{},"dishes":[]}
    keys={}
    for name,fn,env in providers:
        if env is None:
            keys[name]=None
            report["providers"][name]="configured_no_key"
            continue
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
        if not 1<=len(queries)<=4:
            raise ValueError("Expected 1-4 distinct queries: "+dish["name"])
        result={"name":dish["name"],"visual_criteria":dish.get("visual_criteria",""),"visual_confusers":dish.get("visual_confusers",[]),"queries":queries,"candidates":[],"rejected":[],"attempts":[]}
        if dish.get("editorial_selection"):
            result["editorial_selection"]=dish["editorial_selection"]
            a=dish["editorial_selection"]
            if a.get("user_approved"):
                row=dict(a,provider=a.get("provider","Wikimedia Commons"),preview=a.get("image"),license_url=a.get("license"),visual_review={"match":"yes","quality":a["quality"]},review_status="visual_candidate")
                reason=assess(row,dish)
                if not reason:
                    result["candidates"].append(row)
                    report["dishes"].append(result)
                    continue
                result["rejected"].append(dict(row,reason=reason,review_status="rejected_metadata"))
                result.pop("editorial_selection",None)
        result["fallback"]=dish.get("fallback")
        seen=set()
        prior=previous.get(dish["name"],{})
        completed=set()
        if all(prior.get(k)==result[k] for k in ("queries","visual_criteria","visual_confusers")):
            completed={(a["provider"],a["query"]) for a in prior.get("attempts",[]) if a.get("status")=="ok" and a.get("count",0)>0}
            for row in prior.get("candidates",[]):
                k=(row["provider"],row["id"])
                if k in seen or row["provider"] not in {p[0] for p in providers} or (row["provider"],row.get("matched_query")) not in completed or assess(row,dish) or (row["provider"]=="Wikimedia Commons" and row["id"] in dish.get("excluded_ids",[])) or (row["provider"]=="Unsplash" and row["id"] in dish.get("excluded_unsplash_ids",[])): continue
                seen.add(k)
                result["candidates"].append(dict(row,review_status="pending"))
        completed &= {(row["provider"],row.get("matched_query")) for row in result["candidates"]}
        for name,fn,env in providers:
            for query in queries:
                attempt={"provider":name,"query":query}
                if (name,query) in completed:
                    attempt.update(next(a for a in prior["attempts"] if a["provider"]==name and a["query"]==query and a.get("status")=="ok"))
                    attempt["reused"]=True
                elif args.dry_run or name not in keys:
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
                                reason="editorial_exclusion" if ((row["provider"]=="Wikimedia Commons" and row["id"] in dish.get("excluded_ids",[])) or (row["provider"]=="Unsplash" and row["id"] in dish.get("excluded_unsplash_ids",[]))) else assess(row,dish)
                                if reason:
                                    row.update(review_status="rejected_metadata",reason=reason)
                                    result["rejected"].append(row)
                                else:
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
    if args.openverse:
        extra=json.loads(Path(args.openverse).read_text())
        if extra["city"]!=manifest["city"] or (extra.get("country") and extra["country"]!=manifest.get("country")): raise ValueError("Openverse city/country mismatch")
        by_name={d["name"]:d for d in extra["dishes"]}
        for dish in report["dishes"]:
            if dish.get("editorial_selection"): continue
            seen_urls={r["preview"].split("?")[0] for r in dish["candidates"]}
            for row in by_name.get(dish["name"],{}).get("candidates",[]):
                if row.get("license_check",{}).get("status")!="license_candidate": continue
                if not all(row.get(k) for k in ("id","source","preview","author","license_url")): continue
                key=row["preview"].split("?")[0]
                if key in seen_urls or assess(row,dish): continue
                seen_urls.add(key)
                dish["candidates"].append(dict(row,description=row.get("title") or "",review_status="pending"))
    report["visual_validation"]="not_performed"
    report["publication_allowed"]=False
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Report:",path)


if __name__=="__main__":
    main()
