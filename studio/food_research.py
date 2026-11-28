import json, os, sys, urllib.request
from pathlib import Path

def main():
    manifest=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-research"); out.mkdir(exist_ok=True)
    report={"city":manifest["city"],"publication_allowed":False,"status":"pending_independent_review","dishes":[]}
    for dish in manifest["dishes"]:
        name=dish["name"]
        prompt=f"""Research {name} in relation to Milan using web search. Prioritize official tourism, municipal and cultural institutions, then reputable culinary sources. Search Italian sources. Distinguish regional origin, Milan popularity, traditional ingredients and legends. Find at least two independent sources where possible. For each factual claim provide the supporting source URL and a short evidence excerpt (maximum 20 words). Do not invent sources or treat legends as facts. Flag contradictions and missing evidence. Return a readable research report, not a finished tourist description."""
        payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"input":prompt,"max_output_tokens":3000}
        req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
            messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
            citations=[a for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation"]
            urls=sorted({a["url"] for a in citations if a.get("url","").startswith("https://")})
            searches=sum(o.get("type")=="web_search_call" for o in data.get("output",[]))
            ok=data.get("status")=="completed" and searches>0 and len(urls)>=2
            row={"dish":name,"status":"pending_independent_review" if ok else "insufficient_evidence","research":messages,"cited_urls":urls,"search_calls":searches,"usage":data.get("usage",{})}
        except Exception as exc:
            row={"dish":name,"status":"blocked","error":str(exc)}
        report["dishes"].append(row)
        (out/"milan-research.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        if row["status"]=="blocked": break
    print("Research results:",[(x["dish"],x["status"]) for x in report["dishes"]])
    if len(report["dishes"])!=len(manifest["dishes"]) or any(x["status"]!="pending_independent_review" for x in report["dishes"]):
        raise SystemExit("Research incomplete; inspect artifact before retrying")
if __name__=="__main__":
    main()
