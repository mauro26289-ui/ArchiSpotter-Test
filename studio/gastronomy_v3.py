"""V3: preserve the supplied TasteAtlas Best rated order; never guess it."""
import argparse
import json
import os
import re
import urllib.request
import urllib.error
import time
import urllib.parse
from pathlib import Path

def ranked_names(raw):
    names = [s.strip() for s in raw.splitlines() if s.strip()]
    if len(names) not in (10, 12) or len({s.casefold() for s in names}) != len(names):
        raise ValueError("Supply ten or twelve distinct names in Best rated order")
    return names

def request(payload):
    req = urllib.request.Request("https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode(), headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],
        "Content-Type":"application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                raise
            try:
                error = json.loads(exc.read()).get('error', {})
            except (ValueError, AttributeError):
                error = {}
            code = error.get('code') or error.get('type')
            if code in {'insufficient_quota', 'credit_balance_exhausted'} or attempt == 3:
                raise RuntimeError('OpenAI 429: '+str(code or 'rate limit')) from None
            delay = max(60 * (attempt+1), float(exc.headers.get('Retry-After','0')) if exc.headers.get('Retry-After','0').isdigit() else 0)
            print(f'Rate limit; waiting {delay}s before retry', flush=True)
            time.sleep(delay)

def clean_description(value):
    return re.sub(r"\s*\[([^\]]+)\]\(https?://[^\s)]+\)\)?", "", value).strip()

def describe_batch(city,country,names,transport=request,raw_path=None):
    fields={k:{"type":"string"} for k in ("name","es","en","it")}
    fields["category"]={"type":"string","enum":["street_food","restaurant"]}
    fields["sources"]={"type":"array","items":{"type":"string"}}
    schema={"type":"object","properties":{"dishes":{"type":"array","items":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}}},"required":["dishes"],"additionalProperties":False}
    response=transport({"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
        "tools":[{"type":"web_search","search_context_size":"low"}],"tool_choice":"required",
        "text":{"format":{"type":"json_schema","name":"gastronomy_batch","strict":True,"schema":schema}},
        "max_tool_calls":max(2,len(names)),"max_output_tokens":3500,
        "temperature":0.2,
        "input":f"Research these dishes in {city}, {country}: "+json.dumps(names,ensure_ascii=False)+
        f". Return exactly {len(names)} entries, one per supplied name, even if only one name is supplied. Treat each name as a single food entity, not a request for a list of recipes. For generic foods describe the food and its culinary tradition, never expand into separate variants. Preserve exact names and order. Use shared searches where possible, one reliable consulted source per dish minimum. Write 35–50 words per language ES EN IT, ingredients and preparation, plain text. Category must be exactly street_food or restaurant. Classify by customary consumption, no quotas. Do not invent facts or sources. Return only a JSON object with dishes array; each dish has name, es, en, it, category, sources (array of plain URLs). Never use the dish name alone as description."})
    if raw_path is not None:
        raw_path.parent.mkdir(parents=True,exist_ok=True)
        raw_path.write_text(json.dumps(response,ensure_ascii=False,indent=2))
    return validate_response(response,names)

def validate_response(response,names):
    raw="".join(p["text"] for item in response["output"] if item["type"]=="message" for p in item["content"] if p["type"]=="output_text")
    raw=raw.strip()
    if raw.startswith("```"): raw=raw.split("\n",1)[1].rsplit("```",1)[0]
    data=json.loads(raw)["dishes"]
    by_name={}
    for d in data:
        if d["name"] in names:
            by_name.setdefault(d["name"],[]).append(d)
    unexpected=[d["name"] for d in data if d["name"] not in names]
    if unexpected: print("Unexpected entries ignored:",unexpected)
    result=[]
    for name in names:
        matches=by_name.get(name,[])
        if len(matches)!=1:
            print(f"{name}: missing or duplicate identity")
            result.append(None)
            continue
        d=matches[0]
        descriptions={k:{"description":clean_description(d[k])} for k in ("es","en","it")}
        if not all(25<=len(v["description"].split())<=65 for v in descriptions.values()) or d["category"] not in {"street_food","restaurant"}:
            print(f"{name}: invalid description lengths", {k:len(v["description"].split()) for k,v in descriptions.items()})
            result.append(None)
            continue
        sources=list(dict.fromkeys(re.sub(r"[?&]utm_source=openai(?=&|$)","",u) for value in d["sources"] for u in re.findall(r"https?://[^\s)\]]+",value)))
        if not sources:
            result.append(None)
            continue
        result.append({"category":d["category"],"languages":descriptions,"sources":sources})
    return result,{"usage":response.get("usage",{}),"web_search_calls":sum(i["type"]=="web_search_call" for i in response["output"]),"names":names}

def image_candidates(name):
    """Discover openly licensed image leads through Openverse; no API key."""
    aliases={"Soufflé au chocolat":"chocolate souffle dessert","Châteaubriand":"chateaubriand beef tenderloin","Galette de Bretagne":"buckwheat savory crepe"}
    query=aliases.get(name,name)
    url="https://api.openverse.org/v1/images/?"+urllib.parse.urlencode({
        "q":query,"page_size":5,"license":"cc0,pdm,by","mature":"false"})
    req=urllib.request.Request(url,headers={"User-Agent":"ArchiSpotter/3.0 (image discovery)"})
    with urllib.request.urlopen(req,timeout=30) as response:
        data=json.load(response)
    results=[]
    for p in data.get("results",[]):
        if p.get("license") not in {"cc0","pdm","by"} or not p.get("license_url") or not p.get("foreign_landing_url"):
            continue
        if "pexels" in str(p.get("provider","")).lower() or "pexels" in str(p.get("foreign_landing_url","")).lower():
            continue
        results.append({"id":p["id"],"page":p["foreign_landing_url"],"image_url":p.get("url"),
            "author":p.get("creator"),"alt":p.get("title",""),"license":p["license"],
            "license_url":p["license_url"],"status":"pending_visual_and_license_review"})
    print(f"Openverse: {name}: {len(results)} candidates")
    return results

COMMONS_QUERIES={"Païdakia":"Greek grilled lamb chops paidakia","Chtapodi sti schara":"Greek grilled octopus","Soufflé au chocolat":"chocolate souffle","Châteaubriand":"Chateaubriand steak","Galette de Bretagne":"galette bretonne"}

def commons_candidates(name):
    query=COMMONS_QUERIES.get(name,name)
    params={"action":"query","format":"json","generator":"search","gsrnamespace":6,
        "gsrsearch":query,"gsrlimit":15,"prop":"imageinfo","iiprop":"url|mime|extmetadata"}
    req=urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params),
        headers={"User-Agent":"ArchiSpotter/3.0 (https://github.com/mauro26289-ui/ArchiSpotter-Test)"})
    with urllib.request.urlopen(req,timeout=40) as response:
        data=json.load(response)
    if "error" in data:
        raise RuntimeError(str(data["error"]))
    results=[]
    for p in sorted(data.get("query",{}).get("pages",{}).values(),key=lambda p:p.get("index",999)):
        info=p.get("imageinfo",[{}])[0]
        meta=info.get("extmetadata",{})
        license_name=meta.get("LicenseShortName",{}).get("value","")
        license_url=meta.get("LicenseUrl",{}).get("value","")
        if not (license_name.startswith("CC BY ") or license_name.startswith("CC BY-SA ") or license_name=="CC0"):
            continue
        if not license_url or info.get("mime") not in {"image/jpeg","image/png","image/webp"}:
            continue
        if not info.get("url") or not info.get("descriptionurl"):
            continue
        results.append({"id":"commons-"+str(p["pageid"]),"page":info["descriptionurl"],
            "image_url":info["url"],"author":meta.get("Artist",{}).get("value",""),
            "alt":p["title"],"license":license_name,"license_url":license_url,
            "status":"pending_visual_and_license_review"})
    print(f"Commons: {name}: {len(results)} candidates")
    return results[:5]

def active_names(names, rejected=()):
    rejected=set(rejected)
    if not rejected.issubset(names[:10]):
        raise ValueError("Only ranked titular dishes may be replaced")
    active=[n for n in names if n not in rejected][:10]
    if len(active)!=10:
        raise ValueError("Not enough reserve dishes")
    return active

def run(city,country,names,path,transport=request,photos=image_candidates,commons=commons_candidates,rejected=()):
    ranking=list(names)
    names=active_names(ranking,rejected)
    path=Path(path)
    report=json.loads(path.read_text()) if path.exists() else {"city":city,"country":country,
        "ranking_source":"TasteAtlas Best rated (user supplied)", "dishes":[], "publication_allowed":False}
    if (report["city"],report["country"])!=(city,country):
        raise ValueError("Different destination")
    if any(d["name"] not in ranking or d["rank"] not in (ranking.index(d["name"])+1, names.index(d["name"])+1 if d["name"] in names else -1) for d in report["dishes"]) or len({d["name"] for d in report["dishes"]})!=len(report["dishes"]):
        raise ValueError("Ranking changed")
    archived=report.setdefault("archived_dishes",{})
    for d in report["dishes"]:
        if d["name"] not in names: archived[d["name"]]=d
    report["dishes"]=[d for d in report["dishes"] if d["name"] in names]
    for n in names:
        if n in archived and not any(d["name"]==n for d in report["dishes"]): report["dishes"].append(archived.pop(n))
    for d in report["dishes"]:
        d["tasteatlas_rank"]=ranking.index(d["name"])+1
        d["rank"]=names.index(d["name"])+1
    report["dishes"].sort(key=lambda d:d["rank"])
    report["tasteatlas_ranking"]=ranking
    report["rejected_titulars"]=list(rejected)
    if os.getenv("V3_IMAGES_ONLY")=="1" and len(report["dishes"])!=10:
        raise ValueError("Images-only requires ten saved descriptions; no paid calls made")
    pending=[n for n in names if n not in {d["name"] for d in report["dishes"]}]
    batch_size=2 if report.get("economy_usage") and len(pending)<=4 else 5
    max_batches=2
    for batch_index in range(0,len(pending),batch_size):
        if batch_index//batch_size>=max_batches: raise ValueError("Request budget reached")
        batch=pending[batch_index:batch_index+batch_size]
        results,usage=describe_batch(city,country,batch,transport,path.parent / ("raw-batch-"+str(names.index(batch[0])+1)+".json"))
        for name,result in zip(batch,results):
            if result is None: continue
            report["dishes"].append({"rank":names.index(name)+1,"tasteatlas_rank":ranking.index(name)+1,"name":name,**result,"image":None,"image_status":"pending_license_verification"})
        report["dishes"].sort(key=lambda d:d["rank"])
        report.setdefault("economy_usage",[]).append(usage)
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        tmp.replace(path)
    if len(report["dishes"])!=10:
        raise ValueError("Pending validation for: "+", ".join(n for n in names if n not in {d["name"] for d in report["dishes"]}))
    for dish in report["dishes"]:
        if dish.get("image"):
            continue
        name=dish["name"]
        if dish.get("image_candidates"):
            continue
        if dish.get("image_search_revision")==3 and not dish.get("image_discovery_errors"):
            continue
        candidates=[]
        errors=[]
        try:
            candidates=photos(name)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError, RuntimeError) as exc:
            errors.append(f"Openverse: {type(exc).__name__}: {exc}")
        if not candidates:
            try:
                candidates=commons(name)
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError, RuntimeError) as exc:
                errors.append(f"Commons: {type(exc).__name__}: {exc}")
        dish["image_candidates"]=candidates
        if candidates:
            dish["image_search_revision"]=3
            dish["image_status"]="pending_visual_and_license_review"
            dish.pop("image_discovery_errors",None)
        elif errors:
            dish["image_status"]="discovery_failed_retryable"
            dish["image_discovery_errors"]=errors
            dish.pop("image_search_revision",None)
        else:
            dish["image_search_revision"]=3
            dish["image_status"]="no_candidates"
            dish.pop("image_discovery_errors",None)
        if errors:
            print(f"Image discovery issue for {name}: {'; '.join(errors)}",flush=True)
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        tmp.replace(path)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--city",required=True)
    p.add_argument("--country",required=True)
    p.add_argument("--ranked-names",required=True)
    p.add_argument("--output",default="gastronomy-v3.json")
    p.add_argument("--approved-photos")
    p.add_argument("--replace",action="append",default=[],help="Titular dish to replace with next reserve")
    p.add_argument("--draft-evidence",help="JSON mapping pending food names to reviewed evidence; no web search")
    p.add_argument("--preview-output",default="gastronomy-preview")
    a=p.parse_args()
    names=ranked_names(Path(a.ranked_names).read_text())
    if a.draft_evidence:
        from gastronomy_v32_draft import resume_drafts
        resume_drafts(a.city,a.country,active_names(names,a.replace),a.output,a.draft_evidence)
    elif a.approved_photos:
        from gastronomy_v31_package import package
        report=json.loads(Path(a.output).read_text())
        if (report["city"],report["country"])!=(a.city,a.country) or [d["name"] for d in report["dishes"]]!=active_names(names,a.replace):
            raise ValueError("Saved report destination or ranking mismatch")
        package(a.output,a.approved_photos,a.preview_output)
    else:
        run(a.city,a.country,names,a.output,rejected=a.replace)
