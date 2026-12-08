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
    if len(names) != 10 or len({s.casefold() for s in names}) != 10:
        raise ValueError("Supply exactly ten distinct names in Best rated order")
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

def describe(city, country, name, transport=request):
    response = transport({"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
        "tools":[{"type":"web_search"}], "tool_choice":"required",
        "include":["web_search_call.action.sources"],
        "input": "Research "+name+" in "+city+", "+country+
        ". Write a short original description of ingredients and preparation in Spanish, English and Italian. "
        "Return only JSON with es, en, it plain text strings (no inline citations or Markdown), sources (URLs actually consulted), and category (street_food or restaurant, according to customary consumption). Never change the ranking or balance categories. Do not invent facts."})
    raw = "".join(p["text"] for item in response["output"] if item["type"]=="message"
        for p in item["content"] if p["type"]=="output_text").strip()
    if raw.startswith("```"):
        raw = raw.split("\n",1)[1].rsplit("```",1)[0]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Recover a JSON object surrounded by prose or citation markers without another API call.
        data = None
        for match in re.finditer(r"\{", raw):
            try:
                candidate, _ = json.JSONDecoder().raw_decode(raw[match.start():])
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict) and all(k in candidate for k in ("es","en","it","category")):
                data = candidate
                break
        if data is None:
            raise ValueError("Response did not contain a complete description JSON object")
    if not all(isinstance(data.get(k),str) and data[k].strip() for k in ("es","en","it")):
        raise ValueError("Missing description")
    if data.get("category") not in {"street_food","restaurant"}:
        raise ValueError("Missing valid category")
    return {"category":data["category"],"languages":{k:{"description":clean_description(data[k])} for k in ("es","en","it")},
            "sources":data.get("sources",[]), "usage":response.get("usage",{})}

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

COMMONS_QUERIES={"Soufflé au chocolat":"chocolate souffle","Châteaubriand":"Chateaubriand steak","Galette de Bretagne":"galette bretonne"}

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

def run(city,country,names,path,transport=request,photos=image_candidates,commons=commons_candidates):
    path=Path(path)
    report=json.loads(path.read_text()) if path.exists() else {"city":city,"country":country,
        "ranking_source":"TasteAtlas Best rated (user supplied)", "dishes":[], "publication_allowed":False}
    if (report["city"],report["country"])!=(city,country):
        raise ValueError("Different destination")
    if [d["name"] for d in report["dishes"]]!=names[:len(report["dishes"])]:
        raise ValueError("Ranking changed")
    if os.getenv("V3_IMAGES_ONLY")=="1" and len(report["dishes"])!=10:
        raise ValueError("Images-only requires ten saved descriptions; no paid calls made")
    for rank,name in enumerate(names,1):
        if rank<=len(report["dishes"]):
            continue
        report["dishes"].append({"rank":rank,"name":name,**describe(city,country,name,transport),
            "image":None,"image_status":"pending_license_verification"})
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        tmp.replace(path)
    for dish in report["dishes"]:
        if dish.get("image"):
            continue
        name=dish["name"]
        if dish.get("image_search_revision")==3:
            continue
        if name in COMMONS_QUERIES and dish.get("image_search_revision")==2:
            candidates=commons(name)
        elif dish.get("image_candidates"):
            continue
        else:
            candidates=photos(name)
            if not candidates:
                candidates=commons(name)
        dish["image_candidates"]=candidates
        dish["image_search_revision"]=3
        dish["image_status"]="pending_visual_and_license_review" if dish["image_candidates"] else "no_candidates"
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
    a=p.parse_args()
    run(a.city,a.country,ranked_names(Path(a.ranked_names).read_text()),a.output)
