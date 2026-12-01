"""Merge only improvements from a targeted run, preserving complete records."""
import json,sys
from pathlib import Path
from gastronomy_audit import cached_documentary_checks,check_scope
from gastronomy_bot import is_closed

def merge(base,update):
    for key in ("city","country","requested_dishes"):
        if base[key]!=update[key]:raise ValueError("Report mismatch: "+key)
    def index(report):
        rows=report["dishes"]
        result={d["name"]:d for d in rows}
        if len(result)!=len(rows):raise ValueError("Duplicate dish")
        return result
    old,new=index(base),index(update)
    if old.keys()!=new.keys():raise ValueError("Dish selection mismatch")
    def rank(d):
        return (is_closed(d,require_editorial=True),is_closed(d),len(cached_documentary_checks(d,d.get("audit_history",[]))),d.get("status")=="audited_candidate",bool(d.get("languages")),len((d.get("documentation") or {}).get("facts",[])))
    def choose(old,new):
        if is_closed(old,require_editorial=True):return old
        if is_closed(old) and not is_closed(new,require_editorial=True):return old
        before=cached_documentary_checks(old,old.get("audit_history",[]))
        after=cached_documentary_checks(new,new.get("audit_history",[]))
        if not before.keys() <= after.keys():return old
        for key,check in before.items():
            if check_scope(old,key)!=check_scope(new,key):return old
            if not set(check.get("accepted_source_urls",[])) <= set(after[key].get("accepted_source_urls",[])):return old
        return new if rank(new)>rank(old) else old
    result=dict(base,dishes=[choose(d,new[d["name"]]) for d in base["dishes"]],publication_allowed=False,status="needs_review")
    if all(is_closed(d,require_editorial=True) for d in result["dishes"]):result["status"]="audited_candidates"
    return result

if __name__=="__main__":
    a,b=map(Path,sys.argv[1:])
    result=merge(json.loads(a.read_text()),json.loads(b.read_text()))
    a.write_text(json.dumps(result,ensure_ascii=False,indent=2))
