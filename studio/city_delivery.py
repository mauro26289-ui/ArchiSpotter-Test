"""Assemble review package without publishing or claiming verification."""
import json
from pathlib import Path

def assemble(data, photos, audit, second):
    result={"city":data["city"],"country":data["country"],"publication_allowed":False,"dishes":[],"venues":[],"status":"pending_final_review"}
    for kind in ("dishes","venues"):
        checks={r["name"]:r for r in audit[kind]}
        reviews={r["name"]:r for r in second[kind]}
        for row in data[kind]:
            name=row["name"]
            check=checks.get(name,{})
            review=reviews.get(name,{})
            supported=check.get("missing")==[] and review.get("status")=="second_pass_supported"
            item={"record":row,"structural_audit":check,"second_pass":review,"status":"needs_review"}
            if kind=="dishes":
                p=next((p for p in photos["dishes"] if p["name"]==name),{})
                approved={(v["provider"],v["id"]) for v in review.get("visual",[]) if v.get("second_pass_supported") is True}
                candidates=[c for c in p.get("candidates",[]) if (c["provider"],c["id"]) in approved and c["id"] in p.get("shortlist",[]) and c.get("visual_review",{}).get("match")=="yes" and c.get("visual_review",{}).get("quality",0)>=85]
                item["photo"]=candidates[0] if candidates else None
                supported=supported and bool(candidates)
            if supported: item["status"]="candidate_for_final_review"
            result[kind].append(item)
    result["counts"]={k:{"total":len(result[k]),"supported":sum(r["status"]=="candidate_for_final_review" for r in result[k])} for k in ("dishes","venues")}
    result["complete"]=bool(audit.get("structural_complete") and all(v["total"]>0 and v["total"]==v["supported"] for v in result["counts"].values()))
    return result

def main():
    def read(path): return json.loads(Path(path).read_text())
    result=assemble(read("studio-city/research.json"),read("studio-output/review.json"),read("studio-city/audit.json"),read("studio-city/second-pass.json"))
    Path("studio-city/delivery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result["counts"]))
if __name__=="__main__": main()
