"""Offline delivery inventory; never authorizes publication."""
import json
from pathlib import Path
from gastronomy_bot import is_closed

def build(root=Path(".")):
    def load(path):
        file=root/path
        return json.loads(file.read_text()) if file.exists() else None
    report=load("studio-gastronomy/gastronomy.json")
    city,country=report["city"],report["country"]
    def scoped(path):
        data=load(path)
        if data is not None and (data.get("city"),data.get("country"))!=(city,country):
            raise ValueError("Artifact city/country mismatch: "+path)
        return data
    registry=scoped("studio-gastronomy/verified-registry.json")
    photos=scoped("studio-output/licenses.json")
    restaurants=scoped("studio-restaurant-review/consolidated-evidence.json")
    verified={d["name"]:d for d in (registry or {}).get("dishes",[])}
    photo_rows={d["name"]:d for d in (photos or {}).get("dishes",[])}
    dishes=[]
    for dish in report["dishes"]:
        name=dish["name"]
        record=verified.get(name,{})
        checks=record.get("verified_checks",{})
        documentary=(record.get("pending_checks")==[] and set(checks)=={"local_identity","category","description","origin"} and all(c.get("verdict")=="pass" for c in checks.values()) and record.get("languages")==dish.get("languages") and record.get("category")==dish.get("category"))
        images=[row for row in photo_rows.get(name,{}).get("candidates",[]) if row.get("review_status")=="visual_candidate" and row.get("license_check",{}).get("status")=="license_candidate"]
        venues=[row["draft"] for row in (restaurants or {}).get("candidates",[]) if row.get("status")=="ready_for_final_review" and name in row.get("draft",{}).get("dishes",[])]
        editorial=is_closed(dish,require_editorial=True)
        pending=[]
        if not documentary: pending.append("documentation")
        if not editorial: pending.append("editorial")
        if not images: pending.append("photo")
        if not venues: pending.append("restaurants")
        dishes.append({"pending":pending,"name":name,"category":dish["category"],"languages":dish["languages"],"documentary_complete":documentary,"editorial_complete":editorial,"photo_candidates":images,"restaurant_candidates":venues,"publication_allowed":False})
    return {"city":city,"country":country,"status":"pending_final_review","publication_allowed":False,"dishes":dishes,"missing_artifacts":[name for name,value in (("registry",registry),("licenses",photos),("restaurants",restaurants)) if value is None]}

if __name__=="__main__":
    Path("studio-gastronomy/delivery.json").write_text(json.dumps(build(),ensure_ascii=False,indent=2))
