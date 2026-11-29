"""Fail-closed structural audit. Evidence presence is not independent verification."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from city_evidence import canonical, platform

def url(v):
    return isinstance(v,str) and urlsplit(v).scheme=="https" and bool(urlsplit(v).hostname)

def audit(data, photos):
    cited={canonical(s) for s in data.get("cited_urls",[]) if canonical(s)}
    rows=[]
    names={d["name"] for d in data["dishes"]}
    for d in data["dishes"]:
        missing=[]
        sources=[s for s in d.get("sources",[]) if url(s) and canonical(s) in cited]
        if len({urlsplit(s).hostname for s in sources})<2: missing.append("two_cited_source_hosts")
        for lang in ("es","en","it"):
            t=d.get("languages",{}).get(lang,{})
            if not isinstance(t,dict) or not all(isinstance(t.get(k),str) and t[k].strip() for k in ("description","history")): missing.append("text_"+lang)
        p=next((p for p in photos.get("dishes",[]) if p["name"]==d["name"]),{})
        if not any(c.get("id") in p.get("shortlist",[]) and c.get("visual_review",{}).get("match")=="yes" and c.get("visual_review",{}).get("quality",0)>=85 and url(c.get("license_url")) for c in p.get("candidates",[])): missing.append("qualifying_photo")
        rows.append({"name":d["name"],"missing":missing,"independent_review":False})
    venues=[]
    for v in data["venues"]:
        missing=[]
        for k in ("official_menu_url","google_source","tripadvisor_source"):
            if not url(v.get(k)) or canonical(v[k]) not in cited: missing.append(k)
        for kind in ("google","tripadvisor"):
            if not platform(v.get(kind+"_source"),kind): missing.append(kind+"_direct_platform")
        for k in ("address","menu_excerpt"):
            if not isinstance(v.get(k),str) or not v[k].strip(): missing.append(k)
        if not v.get("dishes") or not set(v["dishes"])<=names: missing.append("dish_coverage")
        if v.get("kind") not in ("restaurant","street_food"): missing.append("kind")
        a,b=v.get("google_rating"),v.get("tripadvisor_rating")
        if not all(type(x) in (int,float) and 0<=x<=5 for x in (a,b)) or a+b<9 or type(v.get("google_count")) is not int or v["google_count"]<200: missing.append("reputation")
        lat,lon=v.get("latitude"),v.get("longitude")
        if not all(type(x) in (int,float) for x in (lat,lon)) or not (-90<=lat<=90 and -180<=lon<=180): missing.append("coordinates")
        if len({urlsplit(s).hostname for s in (v.get("location_sources") or []) if url(s) and canonical(s) in cited})<2: missing.append("location_sources")
        if not any(url(s) and canonical(s) in cited for s in (v.get("recent_review_sources") or [])): missing.append("recent_reviews")
        venues.append({"name":v["name"],"missing":missing,"independent_review":False})
    return {"city":data["city"],"dishes":rows,"venues":venues,"publication_allowed":False,"status":"pending_independent_review","photo_errors":photos.get("visual_errors"),"structural_complete":bool(rows and venues and len(rows)==data.get("requested_dishes") and all(not r["missing"] for r in rows+venues) and {v["kind"] for v in data["venues"]}=={"restaurant","street_food"} and names<=set(d for v in data["venues"] for d in v["dishes"]) and photos.get("visual_errors")==0)}

if __name__=="__main__":
    data=json.loads(Path("studio-city/research.json").read_text())
    photos=json.loads(Path("studio-output/review.json").read_text())
    report=audit(data,photos)
    Path("studio-city/audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))
