"""Independent evidence review, without photos or venues."""
from city_discovery import search
from city_evidence import canonical
from urllib.parse import urlsplit
import json

def publisher(url):
    host=(urlsplit(url).hostname or "").lower().removeprefix("www.")
    if any(x in url.lower() for x in ("wikipedia","wikimedia","wiktionary","wikisort","viki.cat")): return None
    if host.endswith(("visitbarcelona.com","barcelonaturisme.cat","barcelonaturisme.com")): return "barcelona-tourism"
    if host.endswith(("cocina-mallorquina.com","cocina-mallorquina.es")): return "cocina-mallorquina"
    return host or None

def institutional_identity(url,city,country):
    host=(urlsplit(url).hostname or "").lower().removeprefix("www.")
    # Explicit jurisdiction mapping; never infer authority from a domain suffix.
    return country.strip().casefold()=="españa" and city.strip().casefold()=="madrid" and host in {"comunidad.madrid","esmadrid.com","madrid.es","visitmadrid.es","gestionesytramites.madrid.org"}

CHECKS=("local_identity","category","description","origin","translations")

AUDIT_CHECK_SCHEMA={"type":"object","properties":{"verdict":{"type":"string","enum":["pass","fail","uncertain"]},"explanation":{"type":"string"},"source_urls":{"type":"array","items":{"type":"string"}}},"required":["verdict","explanation","source_urls"],"additionalProperties":False}
AUDIT_SCHEMA={"type":"object","properties":{"checks":{"type":"object","properties":{k:AUDIT_CHECK_SCHEMA for k in CHECKS},"required":list(CHECKS),"additionalProperties":False}},"required":["checks"],"additionalProperties":False}

def audit_search(prompt):
    return search(prompt,schema=AUDIT_SCHEMA)

def audit_dish(city,country,row,research=audit_search,targets=CHECKS):
    result,urls=research("Independently research the following dish. Verify local identity, category, factual description, historical accuracy of the supplied text (not discovery of origin), and semantic equivalence of ES EN IT translations. Do not assume supplied claims are true. Start with official local tourism and cultural institutions using the local dish name, then independently retrieve and read corroborating sources. No specific provider is required. Retrieve these existing documentary sources FIRST, before broad search. They are leads only until independently retrieved: "+json.dumps([u for u in row.get("sources",[]) if publisher(u)],ensure_ascii=False)+". Only if those sources do not cover a requested claim, search for official regional tourism, public cultural institutions, culinary associations and reputable local publications, using local-language dish names. Wikipedia, Wikimedia, Wiktionary, encyclopedia mirrors and viki.cat are prohibited as evidence, even if returned by search. If these dominate results, perform another targeted search excluding them before answering. For each factual check select exact retrieved URLs from eligible publishers; do not substitute a Wikipedia citation for an eligible source. If evidence is insufficient return uncertain, not pass. One competent official institution explicitly identifying the dish as local is sufficient for local identity; otherwise require two independent publishers. Require two independent publishers for documented origin and legends; do not count mirrors or translations of the same publisher. Check whether the category reflects typical serving context. Verify each factual claim, distinguish first written mention from invention, and reject repeated history or semantic differences. For unknown origin, assess whether the text avoids unsupported claims; accept documented cultural tradition without an invention date, birthplace or inventor. Do not fail a dish merely because its precise origin is unknown. Approximate centuries still require evidence. for legends verify attribution. Translation equivalence is a textual check and does not require external sources. Compare ALL six description and history fields sentence by sentence, not the dish name. Reject grammatical errors, awkward or meaningless wording, and changes from hypothesis to certainty. An unknown origin is not an uncertain audit verdict: pass only when every actual claim is supported; fail or uncertain if a specific claim lacks evidence. Explain any differences in ingredients, dates, certainty and serving context. For category, a tapa or cold dish is not automatically street food. For uncertain origin, pass if the wording accurately communicates uncertainty and all remaining cultural or historical claims are supported; no evidence proving an exact origin is required. Cite exact URLs retrieved in this audit search; previously discovered leads count only if independently retrieved and checked. Never mark a factual check pass without eligible supporting URLs. Do not confuse agreement between translations with factual verification. If an optional historical detail is unsupported, identify it explicitly so it can be removed rather than demanding a new origin story. Return JSON with checks object keyed local_identity, category, description, origin, translations. Each check must contain verdict (pass, fail, uncertain), explanation, source_urls. Distinguish unknown origin from invented origin. Only research these requested checks: "+json.dumps(list(targets))+". For other schema keys return uncertain with empty source_urls and explanation not requested. The legacy schema key origin means historical_accuracy: assess only historical statements actually written, not the undiscovered invention. A documented cultural tradition can pass without any origin claim. Do not return uncertain merely because the invention is unknown. Data: "+json.dumps([city,country,{k:row.get(k) for k in ("name","category","origin_kind","languages")}],ensure_ascii=False))
    cited={canonical(s) for s in urls if canonical(s)}
    checks=result.get("checks") or {}
    if not isinstance(checks,dict): checks={}
    format_errors=[]
    failures=[]
    for key in targets:
        check=checks.get(key) or {}
        if not isinstance(check,dict): check={}
        if not isinstance(check.get("source_urls"),list) or not all(isinstance(u,str) for u in check.get("source_urls",[])):
            format_errors.append(key)
            check["source_urls"]=[]
        checks[key]=check
        evidence={canonical(s) for s in (check.get("source_urls") or []) if canonical(s)} & cited
        evidence={s for s in evidence if publisher(s)}
        check["accepted_source_urls"]=sorted(evidence)
        if key in format_errors or check.get("verdict")!="pass" or not check.get("explanation") or (key!="translations" and not evidence):
            failures.append(key)
        elif ((key=="local_identity" and not any(institutional_identity(s,city,country) for s in evidence)) or (key=="origin" and row.get("origin_kind")!="uncertain")) and len({publisher(s) for s in evidence})<2:
            failures.append(key)
    return {"audit_version":3,"checks":checks,"cited_urls":urls,"failed_checks":failures,"supported":not failures,"format_errors":format_errors}


def check_scope(row,key):
    langs=row.get("languages") or {}
    if key=="local_identity":return (row.get("name"),)
    if key=="category":return (row.get("name"),row.get("category"))
    field={"description":"description","origin":"history"}.get(key)
    return (row.get("name"),row.get("origin_kind") if key=="origin" else None, {k:v.get(field) if field else v for k,v in langs.items()})

def preserve_checks(item,audit,history):
    """Reuse passed checks only for identical content, never override a substantive rejection."""
    import copy
    result=copy.deepcopy(audit)
    if result.get("audit_version")!=3:return result
    for key in list(result.get("failed_checks",[])):
        current=result.get("checks",{}).get(key,{})
        if key in result.get("format_errors",[]) or current.get("verdict")!="pass":continue
        for entry in reversed(history):
            old=entry.get("audit",{})
            if old.get("audit_version")!=3 or key in old.get("failed_checks",[]) or key in old.get("format_errors",[]):continue
            if check_scope(entry.get("record",{}),key)!=check_scope(item,key):continue
            check=old.get("checks",{}).get(key,{})
            if check.get("verdict")!="pass":continue
            cited={canonical(u) for u in old.get("cited_urls",[]) if canonical(u)}
            evidence=[u for u in check.get("accepted_source_urls",[]) if u in cited and publisher(u)]
            if key!="translations" and not evidence:continue
            result["checks"][key]=dict(check,reused_verified_check=True)
            result["cited_urls"]=sorted(set(result.get("cited_urls",[]))|set(evidence))
            result["failed_checks"].remove(key)
            break
    result["supported"]=not result["failed_checks"]
    return result


def editorial_review(row):
    """Independent text-only review; no web tool or new historical research."""
    import os,urllib.request
    schema={"type":"object","properties":{"translations":AUDIT_CHECK_SCHEMA},"required":["translations"],"additionalProperties":False}
    prompt="Review all six texts in ES EN IT for grammar, natural wording, semantic equivalence, ingredients, dates and degree of certainty. Compare against supplied documentary facts for unsupported additions. Empty history in all three languages is allowed; do not invent missing history. Explicitly reject meaningless phrases such as llamadas del guiso con callos. Do not invent facts or judge whether an unknown origin can be discovered. Return pass only if all six texts are sound; explain exact corrections otherwise. source_urls must be empty. Data: "+json.dumps({"languages":row.get("languages"),"facts":row.get("documentation",{}).get("facts",[])},ensure_ascii=False)
    payload={"model":"gpt-4.1-mini","input":prompt,"text":{"format":{"type":"json_schema","name":"editorial_review","strict":True,"schema":schema}},"max_output_tokens":1000}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as response:raw=json.load(response)
    if raw.get("status")!="completed":raise ValueError("Incomplete editorial review")
    return json.loads("".join(c["text"] for o in raw.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"))["translations"]

def cached_editorial_review(row,history):
    """Reuse only a completed text-only pass for identical texts and facts."""
    for entry in reversed(history):
        old=entry.get("record",{})
        if old.get("languages")!=row.get("languages") or old.get("documentation",{}).get("facts")!=row.get("documentation",{}).get("facts"):continue
        audit=entry.get("audit",{})
        check=audit.get("checks",{}).get("translations",{})
        if check.get("review_mode")!="text_only":continue
        if check.get("verdict")=="pass" and "translations" not in audit.get("failed_checks",[]) and check.get("source_urls")==[] and check.get("explanation"):
            return dict(check,reused_editorial_check=True)
        return None
    return None

def apply_editorial_review(audit,check):
    import copy
    result=copy.deepcopy(audit)
    result["checks"]["translations"]=dict(check,accepted_source_urls=[],review_mode="text_only")
    result["failed_checks"]=[k for k in result["failed_checks"] if k!="translations"]
    if check.get("verdict")!="pass" or not check.get("explanation") or check.get("source_urls")!=[]:
        result["failed_checks"].append("translations")
    result["supported"]=not result["failed_checks"]
    return result


def cached_documentary_checks(row,history):
    """Recover verified exact-scope passes; later missing evidence does not erase them."""
    checks={}
    for key in CHECKS[:-1]:
        for entry in reversed(history):
            old=entry.get("audit",{})
            if old.get("audit_version")!=3 or check_scope(entry.get("record",{}),key)!=check_scope(row,key):continue
            check=old.get("checks",{}).get(key,{})
            if check.get("verdict")=="fail":break
            if check.get("verdict")!="pass" or key in old.get("failed_checks",[]) or key in old.get("format_errors",[]):continue
            cited={canonical(u) for u in old.get("cited_urls",[]) if canonical(u)}
            evidence=[u for u in check.get("accepted_source_urls",[]) if u in cited and publisher(u)]
            if evidence:
                checks[key]=dict(check,accepted_source_urls=evidence,reused_verified_check=True)
                break
    langs=row.get("languages") or {}
    if row.get("origin_kind")=="uncertain" and all(isinstance(langs.get(l,{}).get("history"),str) and not langs[l]["history"].strip() for l in ("es","en","it")):
        checks["origin"]={"verdict":"pass","explanation":"No historical claims supplied; optional history omitted.","source_urls":[],"accepted_source_urls":[],"not_applicable":True}
    return checks

def targeted_audit(city,country,row,history,research,offline=False):
    cached=cached_documentary_checks(row,history)
    langs=row.get("languages") or {}
    if row.get("origin_kind")=="uncertain" and all(isinstance(langs.get(l,{}).get("history"),str) and not langs[l]["history"].strip() for l in ("es","en","it")):
        cached["origin"]={"verdict":"pass","explanation":"No historical claims supplied; optional history omitted.","source_urls":[],"accepted_source_urls":[],"not_applicable":True}
    targets=tuple(k for k in CHECKS[:-1] if k not in cached)
    if offline:
        return {"audit_version":3,"checks":cached,"cited_urls":sorted({u for v in cached.values() for u in v["accepted_source_urls"]}),"failed_checks":list(targets),"format_errors":[],"supported":not targets,"researched_checks":[]}
    result=audit_dish(city,country,row,research,targets) if targets else {"audit_version":3,"checks":{},"cited_urls":[],"failed_checks":[],"format_errors":[],"supported":True}
    result["checks"]={k:v for k,v in result["checks"].items() if k in targets}
    result["checks"].update(cached)
    result["cited_urls"]=sorted(set(result["cited_urls"])|{u for v in cached.values() for u in v["accepted_source_urls"]})
    result["researched_checks"]=list(targets)
    return result

def import_registry(report,registry):
    """Restore exact-scope documentary evidence from a matching saved registry."""
    if any(report.get(k)!=registry.get(k) for k in ("city","country")):
        raise ValueError("Registry city/country mismatch")
    saved={r["name"]:r for r in registry["dishes"]}
    for row in report["dishes"]:
        old=saved.get(row["name"],{})
        checks={k:v for k,v in old.get("verified_checks",{}).items() if k in CHECKS[:-1] and check_scope(old,k)==check_scope(row,k) and v.get("verdict")=="pass" and v.get("accepted_source_urls") and all(publisher(u) for u in v["accepted_source_urls"])}
        if checks:
            entry={"record":{k:old.get(k) for k in ("name","category","origin_kind","languages")},"audit":{"audit_version":3,"checks":checks,"failed_checks":[k for k in CHECKS[:-1] if k not in checks],"cited_urls":sorted({u for v in checks.values() for u in v["accepted_source_urls"]})}}
            history=row.setdefault("audit_history",[])
            if entry not in history:history.insert(0,entry)
    return report


def consolidate_report(report):
    """Export exact-scope verified documentary checks without network or model calls."""
    rows=[]
    for row in report["dishes"]:
        checks=cached_documentary_checks(row,row.get("audit_history",[]))
        rows.append({"name":row["name"],"category":row["category"],"origin_kind":row.get("origin_kind"),"languages":row.get("languages"),"verified_checks":checks,"pending_checks":[k for k in CHECKS[:-1] if k not in checks]})
    return {"city":report["city"],"country":report["country"],"publication_allowed":False,"dishes":rows}

if __name__=="__main__":
    import sys
    from pathlib import Path
    report=json.loads(Path(sys.argv[1]).read_text())
    if len(sys.argv)==4 and sys.argv[3]=="--import":
        registry=json.loads(Path(sys.argv[2]).read_text())
        Path(sys.argv[1]).write_text(json.dumps(import_registry(report,registry),ensure_ascii=False,indent=2))
        sys.exit(0)
    Path(sys.argv[2]).write_text(json.dumps(consolidate_report(report),ensure_ascii=False,indent=2))
