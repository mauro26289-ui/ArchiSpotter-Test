"""V3: preserve the supplied TasteAtlas Best rated order; never guess it."""
import argparse
import json
import os
import urllib.request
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

def run(city,country,names,path,transport=request):
    path=Path(path)
    report=json.loads(path.read_text()) if path.exists() else {"city":city,"country":country,
        "ranking_source":"TasteAtlas Best rated (user supplied)", "dishes":[], "publication_allowed":False}
    if (report["city"],report["country"])!=(city,country):
        raise ValueError("Different destination")
    if [d["name"] for d in report["dishes"]]!=names[:len(report["dishes"])]:
        raise ValueError("Ranking changed")
    for rank,name in enumerate(names,1):
        if rank<=len(report["dishes"]):
            continue
        report["dishes"].append({"rank":rank,"name":name,**describe(city,country,name,transport),
            "image":None,"image_status":"pending_license_verification"})
        path.parent.mkdir(parents=True,exist_ok=True)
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
