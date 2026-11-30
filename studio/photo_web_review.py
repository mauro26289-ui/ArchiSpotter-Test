import json,os,urllib.request
from pathlib import Path
def main():
    path=Path("studio-city/web-photos.json")
    report=json.loads(path.read_text())
    manifest=json.loads(Path("studio-city/photo-manifest.json").read_text())
    criteria={d["name"]:d for d in manifest["dishes"]}
    calls=0
    registry_path=Path("studio/barcelona-photo-approved.json")
    registry=json.loads(registry_path.read_text()) if registry_path.exists() and report.get("city")=="Barcelona" else {}
    for dish in report["dishes"]:
        for row in dish["candidates"]:
            for excluded in registry.get("excluded",[]):
                if excluded["dish"]==dish["name"] and excluded["title"].casefold() in (row.get("title") or "").casefold():
                    row["visual_pass"]=False
                    row["editorial_exclusion"]=excluded["reason"]
        approved=[a for a in registry.get("approved",[]) if a["dish"]==dish["name"] and a.get("user_approved")]
        if approved:
            dish["editorial_selection"]=approved[0]
    for dish in report["dishes"]:
        seen=set()
        if dish.get("editorial_selection"): continue
        if any(row.get("visual_pass") is True and row.get("license_check",{}).get("status")=="license_candidate" for row in dish["candidates"]): continue
        for row in dish["candidates"]:
            if row.get("editorial_exclusion") or row.get("license_check",{}).get("status")!="license_candidate": continue
            url=row.get("preview")
            if not url or url in seen or len(seen)>=5 or calls>=16: continue
            if row.get("visual_review"): continue
            seen.add(url);calls+=1
            d=criteria[dish["name"]]
            prompt="Identify whether the actual photo shows "+dish["name"]+". "+d["visual_criteria"]+". Confusers: "+str(d["visual_confusers"])+". Allow authentic variants and optional toppings including ham when the underlying dish is recognizable. Never require visually invisible salt or oil. Assess identity from visible evidence, not assumed ingredients. Quality measures only lighting, sharpness, composition and appetizing presentation; do not deduct quality for identity uncertainty. Keep identity and quality independent. Distinguish optional accompaniments from a different named recipe. A related regional dish with a different defining ingredient is not an exact match. For escudella i carn d’olla, maize-based escudella is not sufficient evidence of the requested recipe. Missing invisible ingredients or optional toppings must not cause uncertainty. Return JSON with match yes/no/uncertain, quality integer 0-100, reason. Do not infer licensing."
            payload={"model":"gpt-4o-mini","messages":[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":url,"detail":"low"}}]}],"response_format":{"type":"json_object"},"max_tokens":200}
            try:
                req=urllib.request.Request("https://api.openai.com/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=60) as response: data=json.load(response)
                v=json.loads(data["choices"][0]["message"]["content"])
                if v.get("match") not in ("yes","no","uncertain") or type(v.get("quality")) is not int or not 0<=v["quality"]<=100: raise ValueError("Invalid visual result")
                row["visual_review"]=v;row["usage"]=data.get("usage")
                row["visual_pass"]=v["match"]=="yes" and v["quality"]>=85
            except Exception as exc: row["review_error"]=type(exc).__name__
            row["publication_allowed"]=False
            Path("studio-city/web-photo-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
            if row.get("visual_pass") is True: break
    report["visual_calls"]=calls
    Path("studio-city/web-photo-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
