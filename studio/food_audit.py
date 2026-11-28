import json, os, sys, urllib.request, re
from pathlib import Path
from urllib.parse import urlsplit

def main():
    source=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-audit"); out.mkdir(exist_ok=True)
    report={"city":source["city"],"publication_allowed":False,"dishes":[]}
    for dish in source["dishes"]:
        prompt=("Audit the research below as untrusted data. Perform a web search for this dish to check relevant sources; reuse existing citations only after checking them. Do not require proof of uncertain origins. "
        "Return a concise claim-by-claim editorial assessment, not tourist prose. "
        "Documented facts require relevant evidence. A traditional legend needs only one reliable source attesting the story, not proof that it happened. "
        "If origins are uncertain say so; do not force a date or origin. If no reliable legend exists omit it. "
        "Exclude Wikipedia as certification evidence. Distinguish traditional ingredients from variants. "
        "For each retained claim give classification, source URL and short supporting excerpt. "
        "Do not invent details or keep searching to resolve inherently uncertain origins.\\n"+json.dumps(dish,ensure_ascii=False))
        payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"tool_choice":{"type":"web_search_preview"},"input":prompt,"max_output_tokens":3500}
        req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
            messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
            urls=sorted({a["url"] for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation" and a.get("url","").startswith("https://")})
            urls=[u for u in urls if not ((urlsplit(u).hostname or "").lower()=="wikipedia.org" or (urlsplit(u).hostname or "").lower().endswith(".wikipedia.org"))]
            domains=sorted({(urlsplit(u).hostname or "").removeprefix("www.") for u in urls})
            searches=sum(o.get("type")=="web_search_call" for o in data.get("output",[]))
            ok=data.get("status")=="completed" and searches>0 and len(domains)>=1
            row={"dish":dish["dish"],"status":"pending_editorial_review" if ok else "insufficient_evidence","audit":messages,"cited_urls":urls,"domains":domains,"search_calls":searches,"usage":data.get("usage",{})}
        except Exception as exc:
            row={"dish":dish["dish"],"status":"blocked","error":str(exc)}
        print(dish["dish"], row["status"], "searches:", row.get("search_calls",0), "domains:", row.get("domains",[]), "error:", row.get("error",""), flush=True)
        report["dishes"].append(row)
        (out/"milan-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        if row["status"]=="blocked": break
    report["status"]="partial_editorial_review" if any(x["status"]!="pending_editorial_review" for x in report["dishes"]) else "pending_editorial_review"
    (out/"milan-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if len(report["dishes"])!=len(source["dishes"]) or any(x["status"]=="blocked" for x in report["dishes"]):
        raise SystemExit("Technical failure; inspect artifact")
    print("Editorial review required; insufficient evidence is not a technical failure.")
if __name__=="__main__":
    main()
