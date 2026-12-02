"""Recover documented facts from saved search responses without network calls."""
import argparse,json
from pathlib import Path
from city_discovery import parse_object
from gastronomy_document import normalize_document
from gastronomy_bot import recover_verified_description
from gastronomy_audit import validate_audit_response, CHECKS

def recover_audits(row, report, responses):
    # Only replay requests with an exact saved input scope, never infer scope from URLs.
    scope=[report.get('city'),report.get('country'),{k:row.get(k) for k in ('name','category','origin_kind','languages')}]
    history=row.get('audit_history',[])
    for raw in responses:
        prompt=raw.get('prompt','')
        if not isinstance(prompt,str) or not prompt.startswith('Only research these requested checks: '):continue
        try:
            targets=json.JSONDecoder().raw_decode(prompt.split(': ',1)[1])[0]
            if not isinstance(targets,list) or not targets or not set(targets)<=set(CHECKS)-{'translations'}:continue
            if json.loads(prompt.rsplit('Data: ',1)[1])!=scope:continue
            result=parse_object(raw['text'])
            audit=validate_audit_response(row,result,raw['cited_urls'],targets)
        except (ValueError,KeyError,TypeError,IndexError):continue
        # Recovery must not supersede later explicit failures or certify translations.
        if any(entry.get('audit',{}).get('checks',{}).get(k,{}).get('verdict')=='fail' for entry in history for k in targets):continue
        if not any(audit['checks'].get(k,{}).get('verdict')=='pass' and k not in audit['failed_checks'] for k in targets):continue
        record={'record':{k:row.get(k) for k in ('name','category','origin_kind','languages')},'audit':audit}
        if record not in history:history.append(record)
    if history:row['audit_history']=history

def recover(report,folder):
    responses=[]
    for path in sorted(folder.glob("search-response-*.json")):
        try:
            raw=json.loads(path.read_text())
            if isinstance(raw,dict):responses.append(raw)
        except (ValueError,OSError):continue
    for i,row in enumerate(report["dishes"]):
        if row.get("status") != "audited_candidate":
            row = recover_verified_description(row, row.get("audit_history", []))
            report["dishes"][i] = row
            recover_audits(row,report,responses)
        if (row.get("documentation") or {}).get("facts"):continue
        pending=row.get("pending_documentation") or {}
        urls=pending.get("cited_urls",[])
        if not urls:continue
        matches={}
        for raw in responses:
            try:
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
