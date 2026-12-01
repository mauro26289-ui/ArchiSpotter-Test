"""Recover documented facts from saved search responses without network calls."""
import argparse,json
from pathlib import Path
from city_discovery import parse_object
from gastronomy_document import normalize_document
from gastronomy_bot import recover_verified_description

def recover(report,folder):
    for i,row in enumerate(report["dishes"]):
        if row.get("status") != "audited_candidate":
            row = recover_verified_description(row, row.get("audit_history", []))
            report["dishes"][i] = row
        if (row.get("documentation") or {}).get("facts"):continue
        pending=row.get("pending_documentation") or {}
        urls=pending.get("cited_urls",[])
        if not urls:continue
        matches={}
        for path in folder.glob("search-response-*.json"):
            try:
                raw=json.loads(path.read_text())
                if set(raw.get("cited_urls",[]))!=set(urls):continue
                data=parse_object(raw["text"])
                if isinstance(data.get("facts"),list):matches[json.dumps(data,sort_keys=True,ensure_ascii=False)]=data
            except (ValueError,KeyError,TypeError):continue
        if len(matches)==1:
            doc=normalize_document(next(iter(matches.values())),urls,row)
            if doc["facts"]:row["documentation"]=doc
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    p.add_argument("responses",type=Path)
    a=p.parse_args()
    report=recover(json.loads(a.report.read_text()),a.responses)
    a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print([(d["name"],len(d.get("documentation",{}).get("facts",[]))) for d in report["dishes"]])
