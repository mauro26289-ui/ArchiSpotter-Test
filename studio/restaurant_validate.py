import json, sys
from pathlib import Path
from urllib.parse import urlsplit

def review(candidate):
    missing=[]
    for key in ("official_menu_url","menu_excerpt","verified_address","location_source"):
        if not isinstance(candidate.get(key),str) or not candidate[key].strip(): missing.append(key)
    for key in ("official_menu_url","location_source"):
        if key not in missing and urlsplit(candidate[key]).scheme!="https": missing.append(key)
    lat,lon=candidate.get("latitude"),candidate.get("longitude")
    if type(lat) not in (float,int) or type(lon) not in (float,int) or not (45.35<=lat<=45.60 and 9.00<=lon<=9.35): missing.append("milan_coordinates")
    if candidate.get("menu_reviewed") is not True: missing.append("menu_review")
    if candidate.get("location_reviewed") is not True: missing.append("location_review")
    return {"name":candidate["name"],"dishes":candidate["dishes"],"missing":missing,"status":"pending_review" if missing else "ready_for_final_review","publication_allowed":False}

def main():
    data=json.loads(Path(sys.argv[1]).read_text())
    rows=[review(c) for c in data["candidates"]]
    report={"city":data["city"],"publication_allowed":False,"candidates":rows}
    out=Path("studio-restaurant-review");out.mkdir(exist_ok=True)
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__": main()
