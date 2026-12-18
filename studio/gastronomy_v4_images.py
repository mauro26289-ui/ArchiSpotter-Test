"""Discover photo leads for completed V4 reports; never approve automatically."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from gastronomy_v3 import image_candidates, commons_candidates
from gastronomy_v4 import save

MAX_IMAGE_SEARCHES = 3


def photo_key(url):
    p=urlsplit(url)
    return (p.hostname,p.path)

def discover(path, providers=(image_candidates, commons_candidates), retry=False):
    path=Path(path)
    report=json.loads(path.read_text(encoding="utf-8"))
    dishes=report["dishes"]
    if len(dishes) not in (5,10) or len({d["name"] for d in dishes})!=len(dishes):
        raise ValueError("Five distinct dishes required (ten accepted for legacy reports)")
    for dish in dishes:
        if dish.get("image") or dish.get("image_candidates"):
            continue
        if dish.get("image_discovery_complete") and not retry:
            continue
        candidates=[]
        errors=[]
        seen={photo_key(c["image_url"]) for c in dish.get("rejected_photo_candidates",[]) if c.get("image_url")}
        attempts = dish.get("image_search_attempts", 0)
        if type(attempts) is not int or attempts < 0:
            raise ValueError("Invalid image search attempt count")
        for provider in providers:
            if attempts >= MAX_IMAGE_SEARCHES:
                break
            attempts += 1
            dish["image_search_attempts"] = attempts
            save(path, report)
            try:
                for c in provider(dish["name"]):
                    if not all(c.get(k) for k in ("page","image_url","license","license_url")):
                        continue
                    if photo_key(c["image_url"]) in seen:
                        continue
                    seen.add(photo_key(c["image_url"]))
                    candidates.append({**c,"status":"pending_visual_and_license_review"})
            except (OSError, ValueError, RuntimeError) as exc:
                errors.append(type(exc).__name__+": "+str(exc))
        dish["image_candidates"]=candidates
        dish["image_discovery_errors"]=errors
        dish["image_discovery_complete"]=not errors or attempts >= MAX_IMAGE_SEARCHES
        dish["image_status"]="pending_visual_and_license_review" if candidates else ("search_exhausted" if attempts >= MAX_IMAGE_SEARCHES else "retryable" if errors else "no_candidates")
        save(path,report)
    report["photo_summary"]={"selected":sum(bool(d.get("image")) for d in dishes),"with_candidates":sum(bool(d.get("image_candidates")) for d in dishes),"without_candidates":sum(not d.get("image") and not d.get("image_candidates") for d in dishes)}
    save(path,report)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("--retry",action="store_true")
    a=p.parse_args()
    print(discover(a.report,retry=a.retry)["photo_summary"])
