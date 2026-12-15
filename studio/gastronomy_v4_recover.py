import json,sys
from pathlib import Path
from gastronomy_v4 import parse,save,report_warnings
from gastronomy_v4_sources import output_json

def recover(path):
    path=Path(path)
    r=json.loads(path.read_text())
    done={d["name"]:d for d in r["dishes"]}
    for raw in sorted(path.parent.glob("raw-describe-*.json")):
        response=json.loads(raw.read_text())
        for item in output_json(response).get("dishes",[]):
            name=item.get("name")
            if name in done or name not in r["entries"]: continue
            e=r["entries"][name]
            result,reason=parse(response,[e])[0]
            if result is None: continue
            result["story_check"]="manual_review_required"
            result["warnings"].append("recovered_from_saved_response")
            done[name]={"name":name,"english_name":e["english_name"],"origin":e["origin"],"presence":e["presence"],"selection_sources":e["selection_sources"],**result,"image":None,"image_status":"pending_photo_selection"}
    original=list(r["active"])
    for replacement in reversed(r.get("replacements",[])):
        if replacement["by"] in original:
            original[original.index(replacement["by"])]=replacement["replaced"]
    order=[n for n in original if n in done]
    order+= [n for n in r["active"] if n in done and n not in order]
    order=order[:10]
    r["recovery_previous_active"]=r["active"]
    r["active"]=order+[n for n in original if n not in order][:10-len(order)]
    r["dishes"]=[dict(done[n],rank=i+1) for i,n in enumerate(r["active"]) if n in done]
    r["reserves"]=[n for n in r["entries"] if n not in r["active"]]
    r["status"]="recovered_pending_editorial_review"
    r["publication_allowed"]=False
    r["warnings"]=report_warnings(r)
    save(path,r)
    print("Recovered",len(r["dishes"]),"of 10 dishes; no paid requests")
    return r

if __name__=="__main__":
    recover(sys.argv[1])
