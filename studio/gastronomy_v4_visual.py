"""Visual review is opt-in and never certifies a license."""
import argparse
import hashlib
import json
from pathlib import Path
from gastronomy_v4 import save
from gastronomy_v4_api import model, paid_request
from gastronomy_v4_sources import output_json

def review(path, transport=paid_request, budget=10):
    if type(budget) is not int or budget < 0:
        raise ValueError("Image budget must be a nonnegative integer")
    path=Path(path)
    report=json.loads(path.read_text(encoding="utf-8"))
    cache=report.setdefault("visual_review_cache",{})
    calls=0
    report["visual_calls_last_run"]=0
    dishes=[d for d in report["dishes"] if not d.get("image")]
    queues=[d.get("image_candidates",[]) for d in dishes]
    for index in range(max(map(len,queues),default=0)):
        for dish,queue in zip(dishes,queues):
            if index>=len(queue):
                continue
            candidate=queue[index]
            if candidate.get("visual_review",{}).get("verdict") in ("match","mismatch"):
                continue
            url=candidate.get("image_url","")
            if not url.startswith("https://"):
                continue
            key=hashlib.sha256(json.dumps([dish["name"],dish.get("languages",{}),url],sort_keys=True).encode()).hexdigest()
            if key not in cache:
                # Preserve ambiguous failed attempts across runs; do not pay twice automatically.
                if candidate.get("visual_error"):
                    continue
                if calls>=budget:
                    # Uncached candidates must not block free recovery of later cached reviews.
                    continue
                prompt="Assess the actual photograph against this dish identity. Reject unrelated food, ingredients alone, packaging, collages and ambiguous images. For matching photos, assess sharpness, lighting and composition together on a 0–100 scale. Do not infer licensing. Dish data: "+json.dumps({"name":dish["name"],"description":dish.get("languages",{}).get("en")},ensure_ascii=False)
                schema={"type":"object","properties":{"verdict":{"type":"string","enum":["match","mismatch","uncertain"]},"reason":{"type":"string"},"quality":{"type":"integer","minimum":0,"maximum":100}},"required":["verdict","reason","quality"],"additionalProperties":False}
                calls+=1
                report["visual_calls_last_run"]=calls
                try:
                    response=transport({"model":model(),"input":[{"role":"user","content":[{"type":"input_text","text":prompt},{"type":"input_image","image_url":url}]}],"text":{"format":{"type":"json_schema","name":"photo_identity","strict":True,"schema":schema}},"max_output_tokens":250})
                    result=output_json(response)
                    if result.get("verdict") not in ("match","mismatch","uncertain") or not isinstance(result.get("reason"),str):
                        raise ValueError("Invalid visual result")
                    cache[key]=result
                except (ValueError,RuntimeError,OSError) as exc:
                    candidate["visual_error"]=type(exc).__name__
                    save(path,report)
                    continue
            candidate["visual_review"]=cache[key]
            candidate.pop("visual_error",None)
            save(path,report)
    save(path,report)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("--live",action="store_true")
    p.add_argument("--budget",type=int,default=10)
    a=p.parse_args()
    if a.live:
        review(a.report,budget=max(0,a.budget))
    else:
        print("Preview only; no paid visual calls.")
