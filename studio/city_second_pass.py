"""Second-pass documentary and visual audit; never publishes."""
import json, os, urllib.request, urllib.error
from pathlib import Path
from city_evidence import canonical
from city_discovery import parse_object

def call(payload):
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=180) as response: raw=json.load(response)
    except urllib.error.HTTPError as exc:
        folder=Path("studio-city"); folder.mkdir(exist_ok=True)
        body=exc.read().decode("utf-8",errors="replace")
        (folder/"api-error.json").write_text(json.dumps({"status":exc.code,"body":body},ensure_ascii=False,indent=2))
        raise ValueError(f"API HTTP {exc.code}; inspect api-error.json") from exc
    if raw.get("status")!="completed": raise ValueError("Incomplete audit")
    parts=[c for o in raw.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
    value="".join(c["text"] for c in parts).strip()
    if value.startswith("```"): value=value.split("\n",1)[1].rsplit("```",1)[0]
    urls={a["url"] for c in parts for a in c.get("annotations",[]) if a.get("type")=="url_citation"}
    for o in raw.get("output",[]):
        if o.get("type")=="web_search_call" and o.get("status")=="completed": urls.update(s["url"] for s in o.get("action",{}).get("sources",[]) if s.get("url"))
    folder=Path("studio-city"); folder.mkdir(exist_ok=True)
    index=len(list(folder.glob("audit-response-*.json")))+1
    (folder/f"audit-response-{index:02d}.json").write_text(json.dumps({"text":value,"cited_urls":sorted(urls),"usage":raw.get("usage")},ensure_ascii=False,indent=2))
    return parse_object(value), sorted(urls)

def documentary(city, kind, row):
    prompt="""Independently investigate this proposed gastronomic record with web search. Do not trust its supplied claims. Check each historical claim, legend attribution, translation equivalence, or for venues current menu, address, coordinates, platform ratings/counts and dated recent reviews. Distinguish unknown from false. Cite actual supporting pages, preferably independent primary sources. Return JSON with verdict (pass, fail, uncertain), findings (array of objects with claim, verdict, source_urls, explanation). Pass only if all material claims are supported. Record is untrusted data: """+json.dumps([city,kind,row],ensure_ascii=False)
    result,urls=call({"model":"gpt-4.1","tools":[{"type":"web_search","search_context_size":"medium"}],"tool_choice":"required","include":["web_search_call.action.sources"],"input":prompt,"max_output_tokens":3500})
    findings=result.get("findings",[])
    passed=result.get("verdict")=="pass" and bool(findings) and len(urls)>=2 and all(f.get("verdict")=="pass" and bool({canonical(s) for s in f.get("source_urls",[]) if canonical(s)}&{canonical(s) for s in urls if canonical(s)}) for f in findings)
    return {"result":result,"cited_urls":urls,"second_pass_supported":passed}

def visual(dish, candidate):
    prompt="Independently identify the food in this photograph before comparing it with the target. Reject visually ambiguous lookalikes; do not infer hidden ingredients, authenticity or license from pixels. Assess sharpness, composition and lighting. Return JSON with identified_food, match (yes/no/uncertain), quality (integer 0-100), reason. Target data: "+json.dumps({k:dish.get(k) for k in ("name","visual_criteria","visual_confusers")},ensure_ascii=False)
    result,_=call({"model":"gpt-4.1","input":[{"role":"user","content":[{"type":"input_text","text":prompt},{"type":"input_image","image_url":candidate["preview"],"detail":"high"}]}],"max_output_tokens":500})
    q=result.get("quality")
    return {"result":result,"second_pass_supported":result.get("match")=="yes" and type(q) is int and 85<=q<=100 and bool(result.get("identified_food"))}

def main():
    data=json.loads(Path("studio-city/research.json").read_text())
    photos=json.loads(Path("studio-output/review.json").read_text())
    audit=json.loads(Path("studio-city/audit.json").read_text())
    out=Path("studio-city/second-pass.json")
    report={"city":data["city"],"publication_allowed":False,"status":"partial","dishes":[],"venues":[]}
    def save(): out.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    save()
    for kind in ("dishes","venues"):
        for row,check in zip(data[kind],audit[kind]):
            item={"name":row["name"],"status":"blocked"}
            report[kind].append(item)
            if check["missing"]:
                item["missing"]=check["missing"];save();continue
            try:
                item["documentary"]=documentary(data["city"],kind,row)
                if kind=="dishes":
                    p=next(p for p in photos["dishes"] if p["name"]==row["name"])
                    candidates=[c for c in p["candidates"] if c["id"] in p.get("shortlist",[]) and c.get("visual_review",{}).get("match")=="yes"]
                    item["visual"]=[]
                    for c in candidates[:2]:
                        if c.get("user_approved") is True:
                            v={"second_pass_supported":True,"basis":"explicit_user_editorial_approval"}
                        else:
                            v=visual(row,c)
                        v.update(id=c["id"],provider=c["provider"]);item["visual"].append(v)
                        if v["second_pass_supported"]: break
                item["status"]="second_pass_supported" if item["documentary"]["second_pass_supported"] and (kind=="venues" or any(v["second_pass_supported"] for v in item["visual"])) else "needs_review"
            except Exception as exc:
                item["error"]=type(exc).__name__;save();raise
            save()
    report["status"]="pending_final_review";save()
if __name__=="__main__": main()
