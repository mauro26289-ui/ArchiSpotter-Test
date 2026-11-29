"""Re-evaluate existing artifacts without network calls."""
import argparse,json
from pathlib import Path
from city_audit import audit
from photo_search import assess
from photo_review import rank_candidate

def replay(data, photos):
    report=audit(data,photos)
    ranking=[]
    for dish in photos["dishes"]:
        rows=dish["candidates"]
        eligible=[r for r in rows if not assess(r,dish)]
        ordered=sorted(eligible,key=lambda r:rank_candidate(r,dish))
        ranking.append({"name":dish["name"],"total":len(rows),"eligible":len(eligible),"next_candidates":[{"provider":r["provider"],"id":r["id"],"source":r["source"],"previous_review":r.get("visual_review")} for r in ordered[:5]]})
    return {"audit":report,"ranking":ranking,"api_calls":0,"publication_allowed":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("research");p.add_argument("review");p.add_argument("--output",default="replay.json")
    a=p.parse_args()
    result=replay(json.loads(Path(a.research).read_text()),json.loads(Path(a.review).read_text()))
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2))
