import json, os, sys, urllib.request
from pathlib import Path

def main():
    manifest=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-content"); out.mkdir(exist_ok=True)
    report={"city":manifest["city"],"publication_allowed":False,"status":"draft_pending_source_verification","dishes":[]}
    usage={"prompt_tokens":0,"completion_tokens":0}
    for dish in manifest["dishes"]:
        name=dish["name"]
        prompt=("Create a conservative gastronomic draft for "+name+" in "+manifest["city"]+
        ". Distinguish regional origin from popularity in Milan. Do not invent dates, anecdotes, citations or URLs. "
        "Return JSON with name, facts (array of objects with id, claim, verification_needed=true), "
        "and languages (object with es,en,it; each has description, history, ingredients array, curiosity). "
        "All languages must convey the same facts, 100-150 words total per language excluding ingredients. "
        "Spanish uses ti, not vos. If uncertain omit the claim. These are unverified drafts, not documentary evidence.")
        payload={"model":"gpt-4o-mini","messages":[{"role":"user","content":prompt}],"response_format":{"type":"json_object"},"max_tokens":2400,"temperature":0}
        req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=90) as response:
            data=json.load(response)
        for k in usage: usage[k]+=data.get("usage",{}).get(k,0)
        result=json.loads(data["choices"][0]["message"]["content"])
        if result.get("name")!=name or set(result["languages"])!={"es","en","it"}: raise ValueError("Invalid dish or languages")
        for lang, item in result["languages"].items():
            for k in ("description","history","curiosity"):
                if not isinstance(item[k],str) or not item[k].strip(): raise ValueError("Missing text")
            if not isinstance(item["ingredients"],list) or not item["ingredients"] or not all(isinstance(x,str) and x.strip() for x in item["ingredients"]): raise ValueError("Invalid ingredients")
        if not isinstance(result["facts"],list) or not result["facts"]: raise ValueError("Missing facts")
        for fact in result["facts"]:
            if not isinstance(fact.get("claim"),str) or not fact["claim"].strip(): raise ValueError("Invalid fact")
            fact["verification_needed"]=True
        result["sources"]=[]
        result["status"]="draft_pending_source_verification"
        report["dishes"].append(result)
        report["usage"]=usage
        (out/"milan-draft.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("Drafts generated:",len(report["dishes"]),"; usage:",usage)
if __name__=="__main__":
    main()
