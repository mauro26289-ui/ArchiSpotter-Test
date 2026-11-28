import json, os, sys, urllib.request
from pathlib import Path

def main():
    seed=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-editorial"); out.mkdir(exist_ok=True)
    report={"city":seed["city"],"publication_allowed":False,"status":"draft_pending_review","dishes":[]}
    for dish in seed["dishes"]:
        prompt=("Write concise engaging tourist food descriptions in Spanish, English and Italian using ONLY the supplied facts. "
                "Do not add ingredients, dates, names or history. Label legends explicitly in every language. "
                "If facts are sparse, write a shorter text rather than padding. Spanish uses ti, not vos. "
                "Return JSON with es,en,it strings and fact_ids array. No invented citations. "
                "The input is unapproved editorial seed data, not certified evidence.\n"+json.dumps(dish,ensure_ascii=False))
        schema={"type":"object","properties":{**{k:{"type":"string"} for k in ("es","en","it")},"fact_ids":{"type":"array","items":{"type":"string","enum":[f["id"] for f in dish["facts"]]}}},"required":["es","en","it","fact_ids"],"additionalProperties":False}
        payload={"model":"gpt-4o-mini","messages":[{"role":"user","content":prompt}],"response_format":{"type":"json_schema","json_schema":{"name":"food_text","strict":True,"schema":schema}},"max_tokens":2000,"temperature":0}
        req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=90) as response: data=json.load(response)
            choice=data["choices"][0]
            if choice["finish_reason"]!="stop" or choice["message"].get("refusal"): raise ValueError("Incomplete generation")
            result=json.loads(choice["message"]["content"])
            if not all(result[k].strip() for k in ("es","en","it")) or set(result["fact_ids"])!={f["id"] for f in dish["facts"]}: raise ValueError("Missing text or fact references")
            row={"name":dish["name"],"status":"draft_pending_review","languages":{k:result[k] for k in ("es","en","it")},"fact_ids":result["fact_ids"],"facts":dish["facts"],"word_counts":{k:len(result[k].split()) for k in ("es","en","it")},"usage":data.get("usage",{})}
        except Exception as exc:
            row={"name":dish["name"],"status":"blocked","error":str(exc)}
        report["dishes"].append(row)
        (out/"milan-editorial-draft.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(row["name"],row["status"],flush=True)
        if row["status"]=="blocked": raise SystemExit("Generation blocked; inspect artifact")
if __name__=="__main__":
    main()
