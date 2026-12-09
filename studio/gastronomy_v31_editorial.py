"""Claim-specific editorial evidence gate. Never equates HTTP success with historical evidence."""
import hashlib,json
def fingerprint(dish):
    return hashlib.sha256(json.dumps({"languages":dish["languages"],"sources":dish["sources"]},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def review(report, decisions):
    results=[]
    for dish in report["dishes"]:
        key=fingerprint(dish)
        record=decisions.get(dish["name"],{})
        evidence=record.get("evidence",[])
        valid=record.get("fingerprint")==key and record.get("decision")=="approved" and bool(evidence) and all(e.get("url") in dish["sources"] and e.get("claim") and e.get("excerpt") for e in evidence)
        results.append({"name":dish["name"],"fingerprint":key,"status":"editorially_approved" if valid else "pending_editorial_review","evidence":evidence if valid else []})
    return results
