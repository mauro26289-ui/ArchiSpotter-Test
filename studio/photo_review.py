import re, unicodedata, urllib.parse
import hashlib, json, os, urllib.request, urllib.error, time
from pathlib import Path

def rank_candidate(row,dish):
    def norm(s):
        return re.sub(r"[^a-z0-9]+"," ",unicodedata.normalize("NFKD",urllib.parse.unquote(s).lower()).encode("ascii","ignore").decode()).strip()
    label=norm(row.get("description","")+" "+row.get("source",""))
    name=norm(dish["name"])
    queries=[norm(q) for q in dish.get("queries",[])]
    exact=bool(name and name in label)
    matched=max((len(q.split()) for q in queries if q and q in label),default=0)
    return (not exact,-matched,-min(row.get("width",0),row.get("height",0)))

def main():
    path=Path("studio-output/candidates.json")
    report=json.loads(path.read_text())
    if report["dry_run"]:
        return
    key=os.environ.get("OPENAI_API_KEY","").strip()
    if not key:
        raise SystemExit("Missing OPENAI_API_KEY")
    criteria={"Panzerotto":"small fried folded dough pocket, not open pizza or potato croquette","Risotto alla milanese":"creamy yellow saffron risotto, visible rice grains, not soup or mash","Cotoletta alla milanese":"breaded fried veal cutlet, traditionally bone-in, not raw meat or fish"}
    cache_path=Path("studio-cache/reviews.json")
    cache=json.loads(cache_path.read_text()) if cache_path.exists() else {}
    cache_hits=0
    calls=0
    errors=0
    halted=False
    usage={"prompt_tokens":0,"completion_tokens":0}
    active=sum(not d.get("editorial_selection") for d in report["dishes"])
    for dish in report["dishes"]:
        if dish.get("editorial_selection"):
            dish["shortlist"]=[dish["editorial_selection"]["id"]]
            continue
        rows=dish["candidates"]
        # Prioritize specific metadata, then provider diversity.
        rows.sort(key=lambda x: rank_candidate(x,dish))
        dish_calls=0
        for row in rows:
            cache_key=hashlib.sha256(json.dumps(["v5-exact-dish",dish["name"],dish.get("visual_criteria"),dish.get("visual_confusers"),row["provider"],row["id"],row["preview"].split("?")[0]],ensure_ascii=False).encode()).hexdigest()
            if cache_key in cache:
                result=cache[cache_key]
                cache_hits+=1
                cache[cache_key]=result
                cache[cache_key]=result
                row["visual_review"]=result
                row["review_status"]="visual_candidate" if result["match"]=="yes" and result["quality"]>=85 else "visual_rejected" if result["match"]=="no" else "visual_uncertain"
                if row["review_status"]=="visual_candidate": break
                continue
            if dish_calls>=min(8,16//max(1,active)):
                break
            if calls>=16 or errors>=3 or halted:
                break
            calls+=1
            dish_calls+=1
            prompt="Assess the actual image for "+dish["name"]+". Criteria: "+(dish.get("visual_criteria") or criteria.get(dish["name"],dish["name"]))+". Confusable dishes: "+json.dumps(dish.get("visual_confusers",[]),ensure_ascii=False)+". Require the dish to dominate the frame, natural attractive lighting, sharp focus, clean styling, appetizing colors, no fast-food branding, no clutter. Judge match separately from quality; a correctly identified dish may have low photographic quality and vice versa. Quality measures aesthetics only. Return JSON only with match (yes/no/uncertain), quality (integer 0-100), reason (short). Do not infer authenticity or license from pixels. Reject unrelated dishes. Allow optional garnishes and authentic variants of the same recipe, but reject distinct named recipes with different defining ingredients. Do not require invisible oil or salt or optional toppings. For escudella i carn d’olla, maize-based escudella is not sufficient."
            payload={"model":"gpt-4o-mini","messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":row["preview"],"detail":"low"}}]}],"response_format":{"type":"json_object"},"max_tokens":180,"temperature":0}
            req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req,timeout=60) as response:
                    data=json.load(response)
                for field in usage:
                    usage[field]+=data.get("usage",{}).get(field,0)
                result=json.loads(data["choices"][0]["message"]["content"])
                if result.get("match") not in ("yes","no","uncertain") or type(result.get("quality")) is not int or not 0<=result["quality"]<=100 or not isinstance(result.get("reason"),str):
                    raise ValueError("Invalid review")
                row["visual_review"]=result
                row["review_status"]="visual_candidate" if result["match"]=="yes" and result["quality"]>=85 else "visual_rejected" if result["match"]=="no" else "visual_uncertain"
            except Exception as exc:
                errors+=1
                row["visual_review_error"]=str(exc.code) if isinstance(exc,urllib.error.HTTPError) else type(exc).__name__
                print("Review error:",row["visual_review_error"],flush=True)
                if isinstance(exc,urllib.error.HTTPError) and exc.code in (401,403,429):
                    halted=True
            if row.get("review_status")=="visual_candidate": break
            time.sleep(1)
        dish["shortlist"]=[x["id"] for x in sorted((x for x in rows if x["review_status"]=="visual_candidate"),key=lambda x:-x["visual_review"]["quality"])[:3]]
        if not dish["shortlist"] and dish.get("fallback") and not errors and any(a.get("status")=="ok" for a in dish["attempts"]):
            dish["fallback_selection"]=dish["fallback"]
    cache_path.parent.mkdir(parents=True,exist_ok=True)
    cache_path.write_text(json.dumps(cache,ensure_ascii=False,indent=2))
    report["cache_hits"]=cache_hits
    report["visual_validation"]="partial_pilot"
    report["usage"]=usage
    report["visual_calls"]=calls
    report["visual_errors"]=errors
    report["publication_allowed"]=False
    Path("studio-output/review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    summary=os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as out:
            out.write("## Studio editorial review\n\n")
            for dish in report["dishes"]:
                out.write("### "+dish["name"]+"\n\n")
                if dish.get("editorial_selection"):
                    out.write("Retained editorial selection: "+dish["editorial_selection"]["source"]+"\n\n")
                    continue
                for row in dish["candidates"]:
                    if row["id"] in dish["shortlist"]:
                        out.write("- "+str(row["visual_review"]["quality"])+"/100 — "+row["source"]+"\n")
                if not dish["shortlist"]:
                    out.write("No qualifying candidates.\n")
                    if dish.get("fallback_selection"):
                        out.write("Retained fallback: "+dish["fallback_selection"]["source"]+"\n")
            out.write("\nRequests: "+str(calls)+"; errors: "+str(errors)+"; tokens: "+str(usage)+"\n")
    print("Visual requests:",calls,"errors:",errors)
    if errors:
        raise SystemExit("Review incomplete; inspect report")
if __name__=="__main__":
    main()
