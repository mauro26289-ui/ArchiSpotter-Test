"""License evidence gate; candidates are not publication approvals."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from gastronomy_v4 import save
from commons_license import inspect as commons_inspect
from photo_license import inspect as flickr_inspect, license_scope

def inspect_candidate(c):
    page=c["page"]
    host=urlsplit(page).hostname
    row={"source":page,"preview":c["image_url"],"license_url":c["license_url"],"author":c.get("author"),"id":c.get("id")}
    if host=="commons.wikimedia.org":
        curid=parse_qs(urlsplit(page).query).get("curid",[""])[0]
        if not curid and re.fullmatch(r"commons-\d+",str(c.get("id",""))):
            curid=c["id"].split("-")[1]
        if curid.isdigit():
            row["source"]="https://commons.wikimedia.org/?curid="+curid
            row["id"]="commons-"+curid
        row["provider"]="wikimedia"
        return commons_inspect(row)
    if host in ("flickr.com","www.flickr.com"):
        row["provider"]="Flickr"
        return flickr_inspect(row)
    return {"status":"manual_license_review_required"}

def audit(path, inspect=inspect_candidate):
    path=Path(path)
    report=json.loads(path.read_text())
    for dish in report["dishes"]:
        if dish.get("image"):
            continue
        for c in dish.get("image_candidates",[]):
            if c.get("visual_review",{}).get("verdict")!="match":
                continue
            scope=license_scope({"provider":urlsplit(c["page"]).hostname,"id":c.get("id"),"source":c["page"],"preview":c["image_url"],"author":c.get("author"),"license_url":c["license_url"]})
            old=c.get("license_check",{})
            if old.get("scope")==scope and old.get("status")=="license_candidate":
                continue
            try:
                result=inspect(c)
                if result.get("status")=="license_candidate" and not (result.get("author") and result.get("evidence") and result.get("license_url")):
                    result={"status":"incomplete_license_evidence"}
                c["license_check"]={**result,"scope":scope}
            except (OSError,ValueError,RuntimeError,KeyError,IndexError,TypeError) as exc:
                c["license_check"]={"status":"error","error":type(exc).__name__}
            save(path,report)
        dish["review_ready_candidates"]=[c["image_url"] for c in dish.get("image_candidates",[]) if c.get("visual_review",{}).get("verdict")=="match" and c.get("license_check",{}).get("status")=="license_candidate"]
    report["publication_allowed"]=False
    save(path,report)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    audit(p.parse_args().report)
