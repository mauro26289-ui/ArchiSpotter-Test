import json, os, sys, hashlib, urllib.request
from pathlib import Path

def research(task, city, country):
    prompt=("Independently verify only the pending checks in this restaurant record. "
            "Use official menus for dishes, reliable location sources for coordinates and actual review platforms for ratings. "
            "Do not invent evidence or treat the supplied claims as verified. "
            "Return JSON with findings for each requested check, verdict pass/fail/unknown, source URLs and evidence. "
            "Include rating scale and review count where available. Do not use markdown fences. "
            +json.dumps({"city":city,"country":country,"task":task},ensure_ascii=False))
    payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"tool_choice":{"type":"web_search_preview"},"input":prompt,"max_output_tokens":3000}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as response:
        data=json.load(response)
    messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
    urls=sorted({a["url"] for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation" and a.get("url","").startswith("https://")})
    if data.get("status")!="completed" or not urls or not any(o.get("type")=="web_search_call" for o in data.get("output",[])):
        raise ValueError("Incomplete independent evidence")
    return {"status":"pending_evidence_review","response":messages,"cited_urls":urls,"usage":data.get("usage",{})}

def main():
    plan=json.loads(Path(sys.argv[1]).read_text())
    destination=Path("studio-restaurant-review/audit-results.json")
    destination.parent.mkdir(parents=True,exist_ok=True)
    report={"city":plan["city"],"country":plan["country"],"publication_allowed":False,"results":{}}
    if destination.exists():
        old=json.loads(destination.read_text())
        if (old["city"],old["country"])!=(report["city"],report["country"]):
            raise ValueError("Audit city/country mismatch")
        report=old
    for task in plan["tasks"]:
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if report["results"].get(key,{}).get("status")=="pending_evidence_review":
            continue
        try:
            result=research(task,plan["city"],plan["country"])
        except Exception as exc:
            report["results"][key]={"task":task,"status":"blocked","error":type(exc).__name__}
            destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
            raise
        report["results"][key]=dict(result,task=task)
        destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
