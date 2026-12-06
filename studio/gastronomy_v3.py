"""V3: preserve the supplied TasteAtlas Best rated order; never guess it."""
import argparse
import json
import os
import urllib.request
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
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)

def describe(city, country, name, transport=request):
    response = transport({"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
        "tools":[{"type":"web_search"}], "tool_choice":"required",
        "include":["web_search_call.action.sources"],
        "input": "Research "+name+" in "+city+", "+country+
        ". Write a short original description of ingredients and preparation in Spanish, English and Italian. "
        "Return only JSON with es, en, it strings and sources (URLs actually consulted). Do not invent facts."})
    raw = "".join(p["text"] for item in response["output"] if item["type"]=="message"
        for p in item["content"] if p["type"]=="output_text").strip()
    if raw.startswith("```"):
        raw = raw.split("\n",1)[1].rsplit("```",1)[0]
    data = json.loads(raw)
    if not all(isinstance(data.get(k),str) and data[k].strip() for k in ("es","en","it")):
        raise ValueError("Missing description")
    return {"languages":{k:{"description":data[k]} for k in ("es","en","it")},
            "sources":data.get("sources",[]), "usage":response.get("usage",{})}

def image_candidates(name):
    """Pexels search results are leads, not verified dish photographs."""
    key=os.getenv("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is missing; configure the repository secret")
    aliases={"Soufflé au chocolat":"chocolate souffle","Châteaubriand":"chateaubriand beef tenderloin","Croissant":"butter croissant","Crème brûlée":"creme brulee","Crêpes":"French crepes","Steak au poivre":"peppercorn steak","Gratin dauphinois":"potato gratin","Magret de canard":"seared duck breast","Galette de Bretagne":"buckwheat savory crepe","Kouign-amann":"kouign amann"}
    results=[]
    for query in dict.fromkeys([name,aliases.get(name,name+" food")]):
        url="https://api.pexels.com/v1/search?"+urllib.parse.urlencode({"query":query,"per_page":5})
        req=urllib.request.Request(url,headers={"Authorization":key})
        with urllib.request.urlopen(req,timeout=30) as response:
            data=json.load(response)
        print(f"Pexels: {query}: {len(data.get('photos',[]))} candidates")
        results.extend(data.get("photos",[]))
        if results:
            break
    data={"photos":results}

    return [{"id":p["id"],"page":p["url"],"image_url":p["src"]["large"],
             "author":p["photographer"],"alt":p.get("alt",""),
             "license_url":"https://www.pexels.com/license/",
             "status":"pending_visual_and_license_review"} for p in data.get("photos",[])]

def run(city,country,names,path,transport=request,photos=image_candidates):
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
        if dish.get("image") or dish.get("image_candidates"):
            continue
        dish["image_candidates"]=photos(dish["name"])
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
