"""Independent evidence review, without photos or venues."""
from city_discovery import search
from city_evidence import canonical
from urllib.parse import urlsplit
import json

def publisher(url):
    host=(urlsplit(url).hostname or "").lower().removeprefix("www.")
    if any(x in url.lower() for x in ("wikipedia","wikimedia","wiktionary","wikisort","viki.cat")): return None
    # Group subdomains conservatively; common country-code suffixes retain the registrant.
    labels=host.split(".")
    size=3 if len(labels)>2 and len(labels[-1])==2 and labels[-2] in {"co","com","org","net","gov","ac"} else 2
    return ".".join(labels[-size:]) or None

CHECKS=("local_identity","category","description","origin","translations")

AUDIT_CHECK_SCHEMA={"type":"object","properties":{"verdict":{"type":"string","enum":["pass","fail","uncertain"]},"explanation":{"type":"string"},"source_urls":{"type":"array","items":{"type":"string"}}},"required":["verdict","explanation","source_urls"],"additionalProperties":False}
AUDIT_SCHEMA={"type":"object","properties":{"checks":{"type":"object","properties":{k:AUDIT_CHECK_SCHEMA for k in CHECKS},"required":list(CHECKS),"additionalProperties":False}},"required":["checks"],"additionalProperties":False}

def audit_search(prompt):
    return search(prompt,schema=AUDIT_SCHEMA)

def audit_dish(city,country,row,research=audit_search,targets=CHECKS):
    if research is search:
        research = audit_search
    result,urls=research(
        "Only research these requested checks: "+json.dumps(list(targets))+
        ". Retrieve existing source leads first: "+json.dumps([u for u in row.get("sources",[]) if publisher(u)],ensure_ascii=False)+
        ". If insufficient, search official local tourism, cultural institutions, culinary associations and reputable local publications using local dish names. "
        "Exclude Wikipedia, Wikimedia, Wiktionary, encyclopedia mirrors and viki.cat; retry targeted search if they dominate. "
        "Cite exact independently retrieved eligible URLs for each factual pass. Return uncertain if evidence is insufficient. "
        "Local identity requires two independent publishers explicitly identifying the dish as local. "
        "Documented origins and legends require two independent publishers; mirrors and translations do not count separately. "
        "Category labels describe dishes, never establishments: restaurant means food typically served for seated consumption; street_food means food traditionally sold for takeaway or immediate casual consumption, including bakery sweets where appropriate. Assess typical serving context, not whether the dish is itself a restaurant. Tapas and cold dishes are not automatically street food. Verify every factual claim. "
        "The origin key means historical accuracy of supplied text, not discovery of invention. Distinguish first mention from invention; "
        "accept documented tradition without an invention date, birthplace or inventor. Approximate centuries require evidence; verify legend attribution. "
        "Audit only historical claims actually present in the supplied texts. Do not demand an invention date or assess a different origin story. Unknown origin alone is not grounds for failure. Identify unsupported optional history for removal. "+
        ("For translations compare all six texts sentence by sentence, not names; reject repetition, grammatical errors, awkward or meaningless wording "
        "and differences in ingredients, dates, certainty or serving context. Translation checks need no external sources and do not establish factual accuracy. " if "translations" in targets else "Do not assess translation quality; a separate editorial review handles it. ")+

        "Return checks keyed local_identity, category, description, origin, translations, each with verdict (pass, fail, uncertain), explanation and source_urls. "
        "For unrequested keys return uncertain, empty source_urls and explanation not requested. Data: "+
        json.dumps([city,country,{k:row.get(k) for k in ("name","category","origin_kind","languages")}],ensure_ascii=False))

    return validate_audit_response(row,result,urls,targets)


def validate_audit_response(row,result,urls,targets=CHECKS):
    """Apply identical evidence gates to live and recovered audit responses."""
    import copy
    result=copy.deepcopy(result)
    cited={canonical(s) for s in urls if canonical(s)}
    checks=result.get("checks") or {}
    # Some web responses omit the outer envelope. Accept only exact known check keys.
    if not checks and result and set(result)<=set(CHECKS):
        checks=result
    if not isinstance(checks,dict): checks={}
    format_errors=[]
    failures=[]
    for key in targets:
        check=checks.get(key) or {}
        if not isinstance(check,dict): check={}
        if isinstance(check.get("source_urls"),str):
            check["source_urls"]=[check["source_urls"]]
        if not isinstance(check.get("source_urls"),list) or not all(isinstance(u,str) for u in check.get("source_urls",[])):
            format_errors.append(key)
            check["source_urls"]=[]
        checks[key]=check
        evidence={canonical(s) for s in (check.get("source_urls") or []) if canonical(s)} & cited
        evidence={s for s in evidence if publisher(s)}
        check["accepted_source_urls"]=sorted(evidence)
        if key in format_errors or check.get("verdict")!="pass" or not check.get("explanation") or (key!="translations" and not evidence):
            failures.append(key)
        elif (key=="local_identity" or (key=="origin" and row.get("origin_kind")!="uncertain")) and len({publisher(s) for s in evidence})<2:
            failures.append(key)
    return {"audit_version":3,"checks":checks,"cited_urls":urls,"failed_checks":failures,"supported":not failures,"format_errors":format_errors}


def check_scope(row,key):
    langs=row.get("languages") or {}
    if key=="local_identity":return (row.get("name"),)
    if key=="category":return (row.get("name"),row.get("category"))
    field={"description":"description","origin":"history"}.get(key)
    return (row.get("name"),row.get("origin_kind") if key=="origin" else None, {k:v.get(field) if field else v for k,v in langs.items()})

def verified_evidence(audit,check):
    cited={canonical(u) for u in audit.get("cited_urls",[]) if canonical(u)}
    return sorted({u for u in check.get("accepted_source_urls",[])+check.get("accumulated_source_urls",[]) if u in cited and publisher(u)})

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
            if old.get("audit_version")!=3 or check_scope(entry.get("record",{}),key)!=check_scope(item,key):continue
            check=old.get("checks",{}).get(key,{})
            if check.get("verdict")=="fail":break
            if key in old.get("failed_checks",[]) or key in old.get("format_errors",[]):continue
            if check.get("verdict")!="pass":continue
            evidence=verified_evidence(old,check)
            if key!="translations" and not evidence:continue
            result["checks"][key]=dict(check,reused_verified_check=True)
            result["cited_urls"]=sorted(set(result.get("cited_urls",[]))|set(evidence))
            result["failed_checks"].remove(key)
            break
    result["supported"]=not result["failed_checks"]
    return result


def editorial_review(row):
    """Independent text-only review; no web tool or new historical research."""
    # Require actionable defects rather than a contradictory free-form verdict.
    schema={"type":"object","properties":{"defects":{"type":"array","items":{"type":"object","properties":{"language":{"type":"string","enum":["es","en","it"]},"field":{"type":"string","enum":["description","history"]},"quote":{"type":"string"},"correction":{"type":"string"}},"required":["language","field","quote","correction"],"additionalProperties":False}}},"required":["defects"],"additionalProperties":False}
    prompt="Review all six texts in ES EN IT for grammar, natural wording, semantic equivalence, ingredients, dates and certainty. Compare against supplied documentary facts for unsupported additions. Empty history in all three languages is allowed. This is a pass/fail proofread, not a rewrite or completeness review. Accept valid synonyms, regional vocabulary, stylistic alternatives and concise summaries. Evaluate each text in its own language; equivalent culinary terms need not share spelling across languages. Never require a parenthetical translation or replacement of a correct native term with a foreign term. A defect must have an identifiable grammatical error, material semantic discrepancy or unsupported factual claim; a preference for another valid word is not a defect. When both formulations are valid, leave the original unchanged. Do not demand any additional facts, dates, etymology or ingredients merely because the evidence mentions them. Flag only actual grammar errors, materially unnatural or misleading translations, contradictions, or unsupported claims already present. Check surrounding words before flagging missing articles. Corrections must preserve existing verified meaning and must not add facts. Return only concrete defects with an exact nonempty quote from the affected text and a specific correction. If there are no defects, return an empty defects array. Do not require optional historical facts. Data: "+json.dumps({"languages":row.get("languages"),"facts":row.get("documentation",{}).get("facts",[])},ensure_ascii=False)
    defects=text_response(prompt,schema,"editorial_defects",1500)["defects"]
    for defect in defects:
        original=row.get("languages",{}).get(defect["language"],{}).get(defect["field"],"")
        if not defect["quote"].strip() or defect["quote"] not in original or not defect["correction"].strip() or defect["quote"].strip()==defect["correction"].strip():
            return {"verdict":"uncertain","explanation":"Editorial defect lacks an exact textual anchor or correction.","source_urls":[]}
    return {"verdict":"fail" if defects else "pass","explanation":json.dumps(defects,ensure_ascii=False) if defects else "No concrete editorial defects identified.","source_urls":[]}


def text_response(prompt,schema,name,max_tokens):
    import os,urllib.request
    payload={"model":"gpt-4.1-mini","input":prompt,"text":{"format":{"type":"json_schema","name":name,"strict":True,"schema":schema}},"max_output_tokens":max_tokens}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as response:raw=json.load(response)
    if raw.get("status")!="completed":raise ValueError("Incomplete editorial response")
    return json.loads("".join(c["text"] for o in raw.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"))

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
            evidence=verified_evidence(old,check)
            if evidence:
                checks[key]=dict(check,accepted_source_urls=evidence,reused_verified_check=True)
                break
    langs=row.get("languages") or {}
    if row.get("origin_kind")=="uncertain" and all(isinstance(langs.get(l,{}).get("history"),str) and not langs[l]["history"].strip() for l in ("es","en","it")):
        checks["origin"]={"verdict":"pass","explanation":"No historical claims supplied; optional history omitted.","source_urls":[],"accepted_source_urls":[],"not_applicable":True}
    return checks

def targeted_audit(city,country,row,history,research,offline=False):
    cached=cached_documentary_checks(row,history)
    targets=tuple(k for k in CHECKS[:-1] if k not in cached)
    result=audit_dish(city,country,row,research,targets) if targets and not offline else {"audit_version":3,"checks":{},"cited_urls":[],"failed_checks":list(targets),"format_errors":[],"supported":not targets}
    result["checks"]={k:v for k,v in result["checks"].items() if k in targets}
    result["checks"].update(cached)
    result["cited_urls"]=sorted(set(result["cited_urls"])|{u for v in cached.values() for u in v["accepted_source_urls"]})
    result["researched_checks"]=[] if offline else list(targets)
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
