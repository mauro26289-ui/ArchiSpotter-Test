import json, os, sys, hashlib, urllib.request
from pathlib import Path

def extract_findings(messages, urls, pending):
    try:
        data=json.loads("".join(c["text"] for c in messages))
    except (ValueError,KeyError,TypeError):
        return {}
    if not isinstance(data,dict) or not isinstance(data.get("findings"),dict):
        return {}
    findings={}
    for check in pending:
        entry=data["findings"].get(check)
        if not isinstance(entry,dict): continue
        sources=entry.get("source_urls")
        evidence=entry.get("evidence")
        if entry.get("verdict") not in ("pass","fail","unknown"): continue
        if not isinstance(sources,list) or not sources or not all(isinstance(u,str) and u in urls for u in sources): continue
        if not isinstance(evidence,str) or not evidence.strip(): continue
        findings[check]=entry
    return findings

def research(task, city, country):
    prompt=("Independently verify only the pending checks in this restaurant record. "
            "Use official menus for dishes, reliable location sources for coordinates and actual review platforms for ratings. "
            "Do not invent evidence or treat the supplied claims as verified. "
            "Return JSON with a findings object keyed by exact requested check. Each entry contains verdict (pass/fail/unknown), source_urls (array), evidence (string), and value (verified data if available). "
            "Include rating scale and review count where available. Do not use markdown fences. "
            +json.dumps({"city":city,"country":country,"task":task},ensure_ascii=False))
    payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"tool_choice":{"type":"web_search_preview"},"input":prompt,"max_output_tokens":3000}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as response:
        data=json.load(response)
    messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
    urls=sorted({a["url"] for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation" and a.get("url","").startswith("https://")})
    if data.get("status")!="completed" or not urls or not any(o.get("type")=="web_search_call" for o in data.get("output",[])):
        raise ValueError("Incomplete independent evidence")
    return {"status":"pending_evidence_review","response":messages,"cited_urls":urls,"findings":extract_findings(messages,urls,task["pending_checks"]),"usage":data.get("usage",{})}

def valid_proposal(check, entry):
    from urllib.parse import urlsplit
    from restaurant_discovery import is_directory
    value=entry.get("value")
    sources=entry.get("source_urls",[])
    if entry.get("verdict")!="pass" or not isinstance(sources,list) or not sources or not isinstance(entry.get("evidence"),str) or not entry["evidence"].strip():
        return False
    for source in sources:
        if not isinstance(source,str):
            return False
        try:
            parsed=urlsplit(source)
            if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
                return False
        except ValueError:
            return False
    if check in ("official_menu_url","official_menu_source","location_source"):
        if not isinstance(value,str) or value not in sources:
            return False
        url=urlsplit(value)
        return url.scheme=="https" and bool(url.hostname) and not url.username and not url.password and (check=="location_source" or not is_directory(value))
    if check in ("coordinates","city_coordinates"):
        return isinstance(value,dict) and type(value.get("latitude")) in (int,float) and type(value.get("longitude")) in (int,float) and -90<=value["latitude"]<=90 and -180<=value["longitude"]<=180
    if check=="city_bounds":
        return isinstance(value,dict) and all(type(value.get(k)) in (int,float) for k in ("south","north","west","east")) and -90<=value["south"]<value["north"]<=90 and -180<=value["west"]<value["east"]<=180
    if check=="verified_ratings":
        if not isinstance(value,list) or not value:
            return False
        platforms=set()
        for rating in value:
            if not isinstance(rating,dict):
                return False
            score,platform,source=rating.get("score"),rating.get("platform"),rating.get("source_url")
            if type(score) not in (int,float) or not 0<score<=5 or not isinstance(platform,str) or not platform.strip() or not isinstance(source,str) or source not in sources:
                return False
            url=urlsplit(source)
            if url.scheme!="https" or not url.hostname or url.username or url.password or platform.strip().casefold() in platforms:
                return False
            platforms.add(platform.strip().casefold())
        return True
    if check in ("verified_address","menu_excerpt"):
        return isinstance(value,str) and bool(value.strip())
    if check.startswith("menu_evidence:"):
        return isinstance(value,dict) and isinstance(value.get("url"),str) and value["url"] in sources and not is_directory(value["url"]) and isinstance(value.get("excerpt"),str) and bool(value["excerpt"].strip())
    return False

def apply_proposals(task, proposals):
    from copy import deepcopy
    candidate=deepcopy(task)
    for check, entry in proposals.items():
        value=deepcopy(entry["value"])
        if check in ("official_menu_url","location_source","verified_address","menu_excerpt"):
            candidate["address" if check=="verified_address" else check]=value
        elif check=="official_menu_source":
            candidate["official_menu_url"]=value
        elif check in ("coordinates","city_coordinates"):
            candidate.update(latitude=value["latitude"],longitude=value["longitude"])
        elif check.startswith("menu_evidence:"):
            dish=check.split(":",1)[1]
            if dish in candidate["dishes"]:
                if not isinstance(candidate.get("menu_evidence"),dict):
                    candidate["menu_evidence"]={}
                candidate["menu_evidence"][dish]=value
        elif check=="verified_ratings":
            candidate["proposed_ratings"]=[dict(rating,verified=False) for rating in value]
        elif check=="city_bounds":
            candidate["proposed_bounds"]=value
    candidate["publication_allowed"]=False
    return candidate

def certify_draft(draft, proposals, findings, citations, bounds):
    from copy import deepcopy
    from restaurant_validate import review
    candidate=deepcopy(draft)
    candidate["verified_address"]=candidate.get("address")
    candidate["ratings"]=candidate.get("existing_ratings",[])
    # A cited model verdict is a candidate-level audit, not publication approval.
    def supported(check):
        entry=findings.get(check,{})
        return entry.get("verdict")=="pass" and bool(entry.get("evidence")) and bool(entry.get("source_urls")) and all(u in citations for u in entry["source_urls"])
    if "verified_ratings" in proposals:
        candidate["ratings"]=[dict(r,verified=True) for r in candidate["proposed_ratings"]]
    if supported("menu_review") and not any(k in proposals for k in ("official_menu_url","official_menu_source","menu_excerpt")) and not any(k.startswith("menu_evidence:") for k in proposals):
        candidate["menu_reviewed"]=True
    if supported("location_review") and not any(k in proposals for k in ("verified_address","location_source","coordinates","city_coordinates")):
        candidate["location_reviewed"]=True
    # Changed claims require another independent review.
    if any(k in proposals for k in ("official_menu_url","official_menu_source","menu_excerpt")) or any(k.startswith("menu_evidence:") for k in proposals):
        candidate["menu_reviewed"]=False
    if any(k in proposals for k in ("verified_address","location_source","coordinates","city_coordinates")):
        candidate["location_reviewed"]=False
    validation=review(candidate,bounds)
    return candidate,validation

def consolidate(plan, report):
    candidates=[]
    for task in plan["tasks"]:
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        findings=report["results"].get(key,{}).get("findings",{})
        citations=report["results"].get(key,{}).get("cited_urls",[])
        proposals={check:{"value":entry["value"],"source_urls":entry["source_urls"],"evidence":entry["evidence"]}
                   for check,entry in findings.items()
                   if check in task["pending_checks"] and valid_proposal(check,entry) and all(url in citations for url in entry["source_urls"])}
        draft=apply_proposals(task,proposals)
        draft,validation=certify_draft(draft,proposals,findings,citations,plan.get("bounds"))
        candidates.append({"original":task,"proposed_updates":proposals,"draft":draft,"validation":validation,
                           "findings":findings,"status":validation["status"],"publication_allowed":False})
    return {"city":plan["city"],"country":plan["country"],"bounds":plan.get("bounds"),"city_boundary_evidence":report.get("city_boundary_evidence"),"publication_allowed":False,"candidates":candidates}

def main():
    plan=json.loads(Path(sys.argv[1]).read_text())
    destination=Path("studio-restaurant-review/audit-results.json")
    destination.parent.mkdir(parents=True,exist_ok=True)
    report={"city":plan["city"],"country":plan["country"],"publication_allowed":False,"results":{}}
    if destination.exists():
        old=json.loads(destination.read_text())
        if (old["city"],old["country"])!=(report["city"],report["country"]):
            raise ValueError("Audit city/country mismatch")
        report=old
    # City boundaries are a shared claim, not a restaurant-specific search.
    if not plan.get("bounds") and any("city_bounds" in t["pending_checks"] for t in plan["tasks"]):
        shared=report.get("city_boundary_evidence",{})
        entry=shared.get("findings",{}).get("city_bounds",{})
        if not valid_proposal("city_bounds",entry) or not all(u in shared.get("cited_urls",[]) for u in entry.get("source_urls",[])):
            shared=research({"name":plan["city"],"pending_checks":["city_bounds"]},plan["city"],plan["country"])
            report["city_boundary_evidence"]=shared
            destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        entry=shared.get("findings",{}).get("city_bounds",{})
        if valid_proposal("city_bounds",entry) and all(u in shared.get("cited_urls",[]) for u in entry["source_urls"]):
            plan["bounds"]=entry["value"]
        for task in plan["tasks"]:
            task["pending_checks"]=[check for check in task["pending_checks"] if check!="city_bounds"]
    for task in plan["tasks"]:
        if not task["pending_checks"]:
            continue
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        saved=report["results"].get(key,{})
        # Only positive, cited findings are locked. Unknown or rejected checks remain pending.
        findings={check:entry for check,entry in saved.get("findings",{}).items()
                  if check in task["pending_checks"] and entry.get("verdict")=="pass"
                  and entry.get("evidence") and entry.get("source_urls")
                  and all(u in saved.get("cited_urls",[]) for u in entry["source_urls"])
                  and (check in ("menu_review","location_review") or valid_proposal(check,entry))}
        remaining=[check for check in task["pending_checks"] if check not in findings]
        if not remaining:
            continue
        try:
            result=research(dict(task,pending_checks=remaining),plan["city"],plan["country"])
            if findings:
                result["prior_findings"]=findings
                result["response"]=saved.get("response",[])+result.get("response",[])
                result["cited_urls"]=sorted(set(saved.get("cited_urls",[])+result.get("cited_urls",[])))
                result["findings"]={**findings,**result["findings"]}
        except Exception as exc:
            report["results"][key]={**report["results"].get(key,{}),"task":task,"status":"pending_evidence_review" if findings else "blocked","findings":findings,"error":type(exc).__name__}
            destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
            raise
        report["results"][key]=dict(result,task=task)
        destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    active=[]
    for task in plan["tasks"]:
        key=hashlib.sha256(json.dumps(task,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        result=report["results"].get(key,{})
        findings=result.get("findings",{})
        active.append({"name":task["name"],"address":task.get("address"),"dishes":task["dishes"],"findings":findings,"unresolved":[check for check in task["pending_checks"] if findings.get(check,{}).get("verdict")!="pass"],"publication_allowed":False})
    (destination.parent/"audit-evidence.json").write_text(json.dumps({"city":plan["city"],"country":plan["country"],"publication_allowed":False,"candidates":active},ensure_ascii=False,indent=2))

    (destination.parent/"consolidated-evidence.json").write_text(json.dumps(consolidate(plan,report),ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
