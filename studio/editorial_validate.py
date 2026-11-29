import json, sys
from pathlib import Path

def validate(seed, draft, credits):
    errors=[]
    expected={d["name"]:d for d in seed["dishes"]}
    actual={d["name"]:d for d in draft["dishes"]}
    if len(actual)!=len(draft["dishes"]) or set(expected)!=set(actual): errors.append("Dish coverage mismatch")
    if draft.get("publication_allowed") is not False: errors.append("Publication must remain blocked")
    for name in expected.keys() & actual.keys():
        a,b=expected[name],actual[name]
        if a["facts"]!=b["facts"]: errors.append(name+": evidence changed")
        if set(b["fact_ids"])!={f["id"] for f in a["facts"]}: errors.append(name+": fact IDs mismatch")
        if set(b["languages"])!={"es","en","it"}: errors.append(name+": language coverage mismatch")
        for lang, value in b["languages"].items():
            if not value.strip() or len(value.split())!=b["word_counts"].get(lang): errors.append(name+": invalid text/count "+lang)
    return {"status":"blocked" if errors else "structural_validation_passed","publication_allowed":False,"errors":errors,"dish_count":len(actual),"photo_credit_records_present":bool(credits),"semantic_review":"manual_pending_source_review"}

def main():
    seed,draft,credits=[json.loads(Path(p).read_text()) for p in sys.argv[1:4]]
    report=validate(seed,draft,credits)
    out=Path("studio-validation");out.mkdir(exist_ok=True)
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))
    if report["errors"]: raise SystemExit(1)

if __name__=="__main__": main()
