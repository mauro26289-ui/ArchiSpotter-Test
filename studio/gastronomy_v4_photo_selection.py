"""Propose verified photos without granting publication approval."""
import json
from pathlib import Path
from gastronomy_v4 import save
from gastronomy_v4_images import discover

def photo_rank(c):
    def dimension(key):
        v=c.get(key)
        return v if isinstance(v,int) and not isinstance(v,bool) and 0<v<=30000 else 0
    w,h=dimension("width"),dimension("height")
    q=c.get("visual_review",{}).get("quality")
    q=q if isinstance(q,int) and not isinstance(q,bool) and 0<=q<=100 else -1
    return (q, min(w,h)>=600, min(w,h), w*h)

def propose(path):
    path=Path(path)
    report=json.loads(path.read_text())
    for dish in report["dishes"]:
        if dish.get("image"):
            continue
        ready=[]
        for c in dish.get("image_candidates",[]):
            check=c.get("license_check",{})
            if c.get("visual_review",{}).get("verdict")=="match" and check.get("status")=="license_candidate" and all(check.get(k) for k in ("author","evidence","license_url","scope")) and c.get("image_url"):
                ready.append(c)
        dish["automatic_photo_proposal"]=max(ready,key=photo_rank) if ready else None
        dish["photo_proposal_status"]="ready_for_review" if ready else "needs_photo"
    report["publication_allowed"]=False
    save(path,report)
    return report

def recover_photos(path, providers=None):
    path=Path(path)
    report=propose(path)
    for dish in report["dishes"]:
        if dish.get("image") or dish.get("automatic_photo_proposal"):
            continue
        candidates=dish.get("image_candidates",[])
        rejected=[c for c in candidates if c.get("visual_review",{}).get("verdict")=="mismatch" or c.get("license_check",{}).get("status")=="restricted_or_unknown"]
        if candidates and len(rejected)!=len(candidates):
            continue
        if rejected:
            dish.setdefault("rejected_photo_candidates",[]).extend(rejected)
            dish["image_candidates"]=[]
        dish["image_discovery_complete"]=False
    save(path,report)
    return discover(path,retry=True,**({"providers":providers} if providers is not None else {}))
