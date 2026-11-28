import json, os, sys, urllib.request
from pathlib import Path

LANGS=("es","en","it")
PREFIX={"legend":{"es":"Cuenta la leyenda que ","en":"Legend has it that ","it":"Secondo la leggenda, "},"uncertain":{"es":"Su origen exacto es incierto. ","en":"Its exact origin is uncertain. ","it":"La sua origine esatta è incerta. "}}

def assemble(facts, result):
    if set(result)!={f["id"] for f in facts}: raise ValueError("Fact coverage mismatch")
    texts={k:[] for k in LANGS}
    for fact in facts:
        for k in LANGS:
            value=result[fact["id"]][k].strip()
            if not value: raise ValueError("Empty fact translation")
            prefix=PREFIX.get(fact["kind"],{}).get(k,"")
            if fact["kind"]=="legend": value=value[0].lower()+value[1:]
            texts[k].append(prefix+value)
    return {k:" ".join(v) for k,v in texts.items()}

def main():
    seed=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-editorial"); out.mkdir(exist_ok=True)
    report={"city":seed["city"],"publication_allowed":False,"status":"draft_pending_review","dishes":[]}
    for dish in seed["dishes"]:
        facts=dish["facts"]
        leaf={"type":"object","properties":{k:{"type":"string"} for k in LANGS},"required":list(LANGS),"additionalProperties":False}
        schema={"type":"object","properties":{f["id"]:leaf for f in facts},"required":[f["id"] for f in facts],"additionalProperties":False}
        prompt=("Translate each supplied claim separately into natural Spanish, English and Italian. Preserve every detail and uncertainty. Do not add any facts, marketing, headings or legend labels. For legend claims write a grammatical clause that can follow 'Legend has it that'. No length target. Return only the translations keyed by fact ID. Input: "+json.dumps(facts,ensure_ascii=False))
        payload={"model":"gpt-4o-mini","messages":[{"role":"user","content":prompt}],"response_format":{"type":"json_schema","json_schema":{"name":"fact_translations","strict":True,"schema":schema}},"max_tokens":2000,"temperature":0}
        row={"name":dish["name"],"facts":facts}
        try:
            req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=90) as response: data=json.load(response)
            row["usage"]=data.get("usage",{})
            choice=data["choices"][0]
            row["raw_choice"]=choice
            if choice["finish_reason"]!="stop" or choice["message"].get("refusal"): raise ValueError("Incomplete generation")
            result=json.loads(choice["message"]["content"])
            languages=assemble(facts,result)
            row.update(status="draft_pending_review",translations=result,languages=languages,word_counts={k:len(v.split()) for k,v in languages.items()})
        except Exception as exc:
            row.update(status="blocked",error=str(exc))
        report["dishes"].append(row)
        print(row["name"],row["status"],row.get("error",""),flush=True)
    if any(x["status"]=="blocked" for x in report["dishes"]): report["status"]="partial"
    (out/"milan-editorial-draft.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    if report["status"]=="partial": raise SystemExit("Partial generation; inspect artifact")

if __name__=="__main__":
    main()
