import json, sys
from pathlib import Path
from urllib.parse import urlsplit
from restaurant_discovery import is_directory

def review(candidate, bounds=None):
    missing=[]
    for key in ("official_menu_url","menu_excerpt","verified_address","location_source"):
        if not isinstance(candidate.get(key),str) or not candidate[key].strip(): missing.append(key)
    for key in ("official_menu_url","location_source"):
        if key not in missing:
            parsed=urlsplit(candidate[key])
            if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password: missing.append(key)
    if "official_menu_url" not in missing and is_directory(candidate["official_menu_url"]): missing.append("official_menu_source")
    lat,lon=candidate.get("latitude"),candidate.get("longitude")
    if type(lat) not in (float,int) or type(lon) not in (float,int) or not (-90<=lat<=90 and -180<=lon<=180): missing.append("coordinates")
    elif not isinstance(bounds,dict) or not all(type(bounds.get(k)) in (int,float) for k in ("south","north","west","east")): missing.append("city_bounds")
    elif not (-90<=bounds["south"]<=bounds["north"]<=90 and -180<=bounds["west"]<=bounds["east"]<=180): missing.append("city_bounds")
    elif not (bounds["south"]<=lat<=bounds["north"] and bounds["west"]<=lon<=bounds["east"]): missing.append("city_coordinates")
    evidence=candidate.get("menu_evidence")
    if evidence is None and len(candidate["dishes"])>1:
        missing.append("menu_evidence")
    if evidence is not None:
        for dish in candidate["dishes"]:
            entry=evidence.get(dish,{}) if isinstance(evidence,dict) else {}
            if not isinstance(entry,dict): entry={}
            url=entry.get("url","")
            excerpt=entry.get("excerpt","")
            if not isinstance(url,str) or urlsplit(url).scheme!="https" or is_directory(url) or not isinstance(excerpt,str) or not excerpt.strip():
                missing.append("menu_evidence:"+dish)
    if candidate.get("menu_reviewed") is not True: missing.append("menu_review")
    if candidate.get("location_reviewed") is not True: missing.append("location_review")
    ratings=candidate.get("ratings",[])
    valid={}
    for rating in ratings if isinstance(ratings,list) else []:
        if not isinstance(rating,dict): continue
        score=rating.get("score")
        source=rating.get("source_url")
        platform=rating.get("platform")
        if type(score) in (int,float) and 0<score<=5 and isinstance(source,str) and urlsplit(source).scheme=="https" and urlsplit(source).hostname and isinstance(platform,str) and platform.strip() and rating.get("verified") is True:
            valid[platform.strip().casefold()]=score
    average=sum(valid.values())/len(valid) if valid else None
    if average is None: missing.append("verified_ratings")
    elif average<4.5: missing.append("minimum_rating")
    return {"rating_average":average,"rating_platforms":len(valid),"name":candidate["name"],"dishes":candidate["dishes"],"missing":missing,"status":"pending_review" if missing else "ready_for_final_review","publication_allowed":False}

def main():
    data=json.loads(Path(sys.argv[1]).read_text())
    rows=[review(c,data.get("bounds")) for c in data["candidates"]]
    report={"city":data["city"],"country":data.get("country"),"publication_allowed":False,"candidates":rows}
    out=Path("studio-restaurant-review");out.mkdir(exist_ok=True)
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    tasks=[]
    for candidate,result in zip(data["candidates"],rows):
        if "minimum_rating" in result["missing"]: continue
        pending=result["missing"]
        if not pending: continue
        tasks.append({"name":candidate["name"],"address":candidate.get("verified_address"),"dishes":candidate["dishes"],"menu_evidence":candidate.get("menu_evidence"),"official_menu_url":candidate.get("official_menu_url"),"location_source":candidate.get("location_source"),"pending_checks":pending,"menu_excerpt":candidate.get("menu_excerpt"),"existing_ratings":candidate.get("ratings",[]),"latitude":candidate.get("latitude"),"longitude":candidate.get("longitude"),"menu_reviewed":candidate.get("menu_reviewed",False),"location_reviewed":candidate.get("location_reviewed",False)})
    (out/"audit-plan.json").write_text(json.dumps({"city":data["city"],"country":data.get("country"),"publication_allowed":False,"bounds":data.get("bounds"),"tasks":tasks},ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__": main()
