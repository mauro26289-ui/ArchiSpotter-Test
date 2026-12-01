"""Bot 1: local dishes and editorial research only."""
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from city_discovery import search
from city_evidence import canonical
from gastronomy_audit import audit_dish

def validate_dish(row, urls):
    errors=[]
    if row.get("category") not in ("restaurant","street_food"): errors.append("category")
    if row.get("origin_kind") not in ("documented","legend","uncertain"): errors.append("origin_kind")
    languages=row.get("languages") or {}
    for lang in ("es","en","it"):
        t=languages.get(lang)
        if not isinstance(t,dict) or not all(isinstance(t.get(k),str) and t[k].strip() for k in ("description","history")): errors.append("text_"+lang)
    if not errors and len({languages[l]["description"].strip().casefold() for l in ("es","en","it")})<3: errors.append("duplicate_translations")
    cited={canonical(s) for s in urls if canonical(s)}
    evidence=sorted({canonical(s) for s in (row.get("sources") or []) if canonical(s)} & cited)
    if len({urlsplit(s).hostname.removeprefix("www.") for s in evidence})<2: errors.append("independent_source_hosts")
    if row.get("origin_kind")=="legend":
        markers={"es":("leyenda","tradición oral"),"en":("legend","oral tradition"),"it":("leggenda","tradizione orale")}
        for lang,words in markers.items():
            t=languages.get(lang) or {}
            if not any(w in str(t.get("history","")).casefold() for w in words):errors.append("legend_label_"+lang)
    return errors,evidence

def correct_and_audit(city,country,item,research=search):
    history=[]
    for attempt in range(2):
        errors,evidence=validate_dish(item,item["cited_urls"])
        item.update(errors=errors,verified_source_overlap=evidence)
        audit=audit_dish(city,country,item,research) if not errors else {"supported":False,"failed_checks":errors}
        history.append({"record":dict(item),"audit":audit})
        if audit["supported"]:
            return dict(item,status="audited_candidate",audit_history=history)
        if attempt==0:
            revised,urls=research("Correct only the unsupported claims in this record using web research. Keep the dish name unchanged. Return category, origin_kind, languages (es,en,it each description and history), sources. Do not invent facts; explicitly label legends or uncertainty. Data: "+json.dumps([city,country,item,audit],ensure_ascii=False))
            item={**item,**{k:revised.get(k) for k in ("category","origin_kind","languages","sources")},"cited_urls":urls}
    return dict(item,status="needs_review",audit_history=history)

def run(city,country,count,live=False,research=search,out=Path("studio-gastronomy"),audit_enabled=True):
    out.mkdir(parents=True,exist_ok=True)
    report={"schema_version":1,"city":city,"country":country,"requested_dishes":count,"publication_allowed":False,"status":"planned","dishes":[]}
    def save(): (out/"gastronomy.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    save()
    if not live:return report
    Path("studio-city").mkdir(exist_ok=True)
    selected,urls=research("Select exactly the requested number of distinctive traditional local dishes, covering restaurant and street food when supported. Distinguish local origin from popularity. Return dishes array with name and category (restaurant or street_food). No venues or photos. Data: "+json.dumps([city,country,count],ensure_ascii=False))
    rows=selected["dishes"]
    if len(rows)!=count or any(not isinstance(r.get("name"),str) or not r["name"].strip() for r in rows) or len({r["name"].strip().casefold() for r in rows})!=count: raise ValueError("Invalid dish selection")
    report["selection_sources"]=urls
    report["status"]="researching"
    save()
    for row in rows:
        detail, citations=research("Investigate this dish's local identity and origin using reliable sources. Return origin_kind (documented, legend, uncertain), languages (es,en,it each description and history strings), sources (URLs). Short natural descriptions, equivalent facts in each language, no invented origin. Explicitly label legends in every language; if unsupported state uncertainty. Spanish uses ti. Data: "+json.dumps([city,country,row],ensure_ascii=False))
        item={**row,**{k:detail.get(k) for k in ("origin_kind","languages","sources")},"cited_urls":citations}
        errors,evidence=validate_dish(item,citations)
        item.update(errors=errors,verified_source_overlap=evidence,status="needs_review" if errors else "pending_independent_review")
        report["dishes"].append(item);save()
        if audit_enabled:
            report["dishes"][-1]=correct_and_audit(city,country,item,research);save()
    report["status"]=("audited_candidates" if audit_enabled else "pending_independent_review") if all(d["status"] in ("audited_candidate","pending_independent_review") for d in report["dishes"]) else "needs_review"
    save()
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--city",required=True);p.add_argument("--country",required=True)
    p.add_argument("--count",type=int,default=6);p.add_argument("--live",action="store_true")
    a=p.parse_args()
    if not 1<=a.count<=12 or not a.city.strip() or not a.country.strip():p.error("Invalid input")
    run(a.city,a.country,a.count,a.live)
if __name__=="__main__":main()
