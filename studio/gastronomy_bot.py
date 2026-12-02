"""Research, audit and export local gastronomy manifests."""
import argparse,json,copy
from pathlib import Path
from city_discovery import search as raw_search

def search(prompt, *, schema=None):
    options={"schema":schema} if schema is not None else {}
    try:
        return raw_search(prompt,**options)
    except ValueError as exc:
        if not any(s in str(exc) for s in ("invalid or ambiguous JSON","No web evidence returned")): raise
        return raw_search(prompt+"\nPerform a targeted web search and include retrieved source URLs. Return exactly one compact JSON object. Escape quotes inside strings. Do not include Markdown, inline citations or additional objects; put source URLs only in the requested source arrays.",**options)
from city_evidence import canonical
from gastronomy_audit import audit_dish,publisher,AUDIT_SCHEMA,editorial_review,verified_evidence
from gastronomy_document import document,draft,editorial,DOCUMENT_SCHEMA
from functools import partial

def structured_research(research,schema):
    return partial(research,schema=schema) if research is search else research

def validate_dish(row, urls):
    errors=[]
    if row.get("category") not in ("restaurant","street_food"): errors.append("category")
    if row.get("origin_kind") not in ("documented","legend","uncertain"): errors.append("origin_kind")
    languages=row.get("languages") or {}
    for lang in ("es","en","it"):
        t=languages.get(lang)
        if not isinstance(t,dict) or not all(isinstance(t.get(k),str) for k in ("description","history")): errors.append("text_"+lang)
    if not errors:
        if any(not languages[l]["description"].strip() for l in ("es","en","it")):errors.append("missing_description")
        present=[bool(languages[l]["history"].strip()) for l in ("es","en","it")]
        if any(present) and not all(present):errors.append("inconsistent_history")
    for lang in ("es","en","it"):
        t=languages.get(lang)
        if isinstance(t,dict) and isinstance(t.get("description"),str) and isinstance(t.get("history"),str):
            if t["description"].strip().casefold()==t["history"].strip().casefold():errors.append("repeated_text_"+lang)
            if any("http" in t[k] for k in ("description","history")):errors.append("inline_url_"+lang)
    if not errors and len({languages[l]["description"].strip().casefold() for l in ("es","en","it")})<3: errors.append("duplicate_translations")
    cited={canonical(s) for s in urls if canonical(s)}
    evidence=sorted({canonical(s) for s in (row.get("sources") or []) if canonical(s)} & cited)
    if len({publisher(s) for s in evidence if publisher(s)})<2: errors.append("independent_source_hosts")
    if row.get("origin_kind")=="legend":
        markers={"es":("leyenda","tradición oral"),"en":("legend","oral tradition"),"it":("leggenda","tradizione orale")}
        for lang,words in markers.items():
            t=languages.get(lang) or {}
            if not any(w in str(t.get("history","")).casefold() for w in words):errors.append("legend_label_"+lang)
    return errors,evidence

def research_card(city,country,row):
    """One web-assisted research and writing request, with traceable facts."""
    from gastronomy_document import normalize_document
    schema=copy.deepcopy(DOCUMENT_SCHEMA)
    schema["properties"]["languages"]={"type":"object","properties":{lang:{"type":"object","properties":{"description":{"type":"string"},"history":{"type":"string"}},"required":["description","history"],"additionalProperties":False} for lang in ("es","en","it")},"required":["es","en","it"],"additionalProperties":False}
    schema["required"].append("languages")
    data,urls=search("Act as a knowledgeable local culinary guide. Use your knowledge to orient a web search, then verify the actual claims against official tourism, cultural institutions and reputable independent publications. Use at least two independent publishers, excluding Wikipedia and mirrors. Write a natural concise description and optional distinct history in Spanish, English and Italian, with equivalent meaning. Use only supported claims, label legends, omit unknown history. Classify by typical seated or takeaway consumption. Return category, origin_kind, facts with exact retrieved source URLs, and languages with description and history. No inline citations in the texts. Data: "+json.dumps([city,country,row],ensure_ascii=False),schema=schema)
    doc=normalize_document(data,urls,row)
    return {**row,"category":doc["category"],"origin_kind":doc["origin_kind"],"languages":data.get("languages"),"sources":sorted({u for f in doc["facts"] for u in f["sources"]}),"cited_urls":urls,"documentation":doc}

def evidence_count(doc):
    cited={canonical(u) for u in doc.get('cited_urls',[]) if canonical(u)}
    return len({publisher(canonical(u)) for f in doc.get('facts',[]) for u in f.get('sources',[]) if canonical(u) in cited and publisher(canonical(u))})

def accumulate_identity(item,audit,history):
    # Identity is scoped to the same dish and city (history belongs to this run/report).
    # Never pool description, origin or translation evidence across changed texts.
    check=audit.get("checks",{}).get("local_identity",{})
    if check.get("verdict")!="pass" or not check.get("explanation"):return audit
    evidence=set()
    for entry in reversed(history+[{"record":item,"audit":audit}]):
        if entry.get("record",{}).get("name")!=item.get("name"):continue
        a=entry.get("audit",{})
        k=a.get("checks",{}).get("local_identity",{})
        if k.get("verdict")=="fail":break
        if k.get("verdict")!="pass" or not k.get("explanation") or "local_identity" in a.get("format_errors",[]):continue
        evidence.update(verified_evidence(a,k))
    if len({publisher(u) for u in evidence})<2:return audit
    result=copy.deepcopy(audit)
    result["checks"]["local_identity"]["accumulated_source_urls"]=sorted(evidence)
    result["cited_urls"]=sorted(set(result.get("cited_urls",[]))|evidence)
    result["failed_checks"]=[k for k in audit["failed_checks"] if k!="local_identity" or k in audit.get("format_errors",[])]
    result["supported"]=not result["failed_checks"]
    return result

def recover_verified_description(item,history):
    """Restore exact previously verified descriptions, never transfer approval to new text."""
    from gastronomy_audit import cached_documentary_checks
    if "description" in cached_documentary_checks(item,history):
        return item
    for entry in reversed(history):
        old=entry.get("record",{})
        if old.get("name")!=item.get("name") or old.get("documentation")!=item.get("documentation"):
            continue
        langs=old.get("languages") or {}
        if not all(isinstance(langs.get(l,{}).get("description"),str) and langs[l]["description"].strip() for l in ("es","en","it")):
            continue
        candidate=copy.deepcopy(item)
        if not all(isinstance(candidate.get("languages",{}).get(l),dict) for l in ("es","en","it")):
            return item
        for lang in ("es","en","it"):
            candidate["languages"][lang]["description"]=langs[lang]["description"]
        if "description" in cached_documentary_checks(candidate,history):
            return candidate
    return item

def apply_editorial_defects(item,check):
    """Apply only unambiguous, non-overlapping quoted corrections; never transfer approval."""
    if check.get("verdict")!="fail":return None
    try:
        defects=json.loads(check.get("explanation",""))
        if not isinstance(defects,list) or not defects:return None
        result=copy.deepcopy(item)
        edits={}
        for defect in defects:
            lang,field,quote,correction=(defect[k] for k in ("language","field","quote","correction"))
            if lang not in ("es","en","it") or field not in ("description","history"):return None
            original=item["languages"][lang][field]
            if not quote.strip() or not correction.strip() or quote==correction or original.count(quote)!=1:return None
            start=original.index(quote)
            edits.setdefault((lang,field),[]).append((start,start+len(quote),correction))
        for (lang,field),changes in edits.items():
            original=item["languages"][lang][field]
            end=len(original)
            for start,stop,replacement in sorted(changes,reverse=True):
                if stop>end:return None
                original=original[:start]+replacement+original[stop:]
                end=start
            result["languages"][lang][field]=original
        return result
    except (ValueError,KeyError,TypeError,AttributeError):
        return None

def correct_and_audit(city,country,item,research=search,write=editorial,allow_research=True,review=None):
    from gastronomy_audit import preserve_checks,apply_editorial_review,targeted_audit,cached_editorial_review
    if is_closed(item,require_editorial=review is not None):
        return copy.deepcopy(item)
    history=list(item.get("audit_history",[]))
    item=copy.deepcopy(item)
    archived={k:item.pop(k) for k in ("pending_editorial_languages","pending_editorial_audit","pending_editorial_error") if k in item}
    if archived:
        history.append({"record":{"name":item["name"]},"archived_editorial_proposal":archived,"audit":{}})
    if review is not None:
        item=recover_verified_description(item,history)
    # In reuse-only mode, omit optional unverified history rather than repeatedly
    # drafting origin claims that cannot be independently checked offline.
    if not allow_research and review is not None:
        from gastronomy_audit import cached_documentary_checks
        cached=cached_documentary_checks(item,history)
        langs=item.get("languages") or {}
        if item.get("origin_kind")=="uncertain" and "origin" not in cached and all(isinstance(langs.get(l,{}).get("history"),str) for l in ("es","en","it")):
            item=copy.deepcopy(item)
            for lang in ("es","en","it"):
                item["languages"][lang]["history"]=""
    omit_history=item.get("origin_kind")=="uncertain" and all((item.get("languages") or {}).get(l,{}).get("history")=="" for l in ("es","en","it"))
    for attempt in range(2):
        errors,evidence=validate_dish(item,item["cited_urls"])
        item.update(errors=errors,verified_source_overlap=evidence)
        try:
            integrated_review=research is search and allow_research and not history and review is not None
            audit=(targeted_audit(city,country,item,history,structured_research(research,AUDIT_SCHEMA),offline=not allow_research) if review is not None and not integrated_review else audit_dish(city,country,item,structured_research(research,AUDIT_SCHEMA))) if not errors else {"supported":False,"failed_checks":errors}
            audit=accumulate_identity(item,preserve_checks(item,audit,history),history)
            if not errors and review is not None and not integrated_review:
                # Do not pay for editorial review while documentary checks are unresolved.
                # Keep any exact-scope editorial approval already obtained.
                editorial=cached_editorial_review(item,history)
                if editorial is not None:
                    audit=apply_editorial_review(audit,editorial)
                elif not audit["failed_checks"]:
                    audit=apply_editorial_review(audit,review(item))
        except Exception as exc:
            history.append({"record":{k:v for k,v in item.items() if k!="audit_history"},"audit":{"supported":False,"failed_checks":["processing_error"],"error":str(exc)}})
            return dict(item,status="processing_error",error=str(exc),audit_history=history)
        history.append({"record":{k:v for k,v in item.items() if k!="audit_history"},"audit":audit})
        if audit["supported"]:
            return dict(item,status="audited_candidate",audit_history=history)
        # Production review is a verdict, not an automatic rewriting loop.
        if research is search:
            break
        if attempt==0:
            if review is not None and set(audit["failed_checks"])=={"translations"}:
                # Keep the approved snapshot until the exact correction can be revalidated.
                proposed=apply_editorial_defects(item,audit.get("checks",{}).get("translations",{}))
                if proposed is not None:
                    item["pending_editorial_languages"]=proposed["languages"]
                    # Revalidate only changed scopes through the existing exact-scope cache.
                    # Offline mode must never trigger documentary research.
                    try:
                        errors,evidence=validate_dish(proposed,proposed["cited_urls"])
                        if not errors:
                            revised=targeted_audit(city,country,proposed,history,structured_research(research,AUDIT_SCHEMA),offline=not allow_research)
                            revised=accumulate_identity(proposed,preserve_checks(proposed,revised,history),history)
                            if not revised["failed_checks"]:
                                revised=apply_editorial_review(revised,review(proposed))
                            if revised["supported"]:
                                proposed.pop("pending_editorial_languages",None)
                                proposed.update(errors=errors,verified_source_overlap=evidence)
                                history.append({"record":{k:v for k,v in proposed.items() if k!="audit_history"},"audit":revised})
                                return dict(proposed,status="audited_candidate",audit_history=history)
                            item["pending_editorial_audit"]=revised
                    except Exception as exc:
                        item["pending_editorial_error"]=str(exc)
                break
            if review is not None and set(audit["failed_checks"]) <= {"local_identity","translations"}:
                # Neither an identity evidence gap nor editorial rejection authorizes a documentary rewrite.
                break
            if not allow_research:
                # Only editorial defects can be corrected without documentary research.
                if not any(e.startswith(("text_","repeated_text_","legend_label_","inline_url_","duplicate_translations")) for e in errors) and "translations" not in audit["failed_checks"]:
                    break
                doc=item.get("documentation") or {}
                if not doc.get("facts"):
                    break
            else:
                doc=item.get("pending_documentation") or {}
                if not doc.get("facts") or evidence_count(doc)<2:
                    doc=document(city,country,{"name":item["name"],"category":item.get("category"),"failed_checks":audit["failed_checks"]},structured_research(research,DOCUMENT_SCHEMA))
            old_doc=item.get("documentation") or {}
            if not doc.get("facts") or (evidence_count(old_doc)>=2 and evidence_count(doc)<2):
                history[-1]["revision_rejected"]="insufficient independent publishers in replacement documentation"
                break
            category=doc.get("category",item.get("category"))
            try:
                previous_item=item
                item=draft({"name":item["name"],"category":category,"revision_context":{"previous_languages":item.get("languages"),"failed_checks":audit["failed_checks"],"audit":audit.get("checks",{})}},doc,write)
                if review is not None:
                    item=lock_verified_fields(previous_item,item,audit)
                if omit_history:
                    item["origin_kind"]="uncertain"
                    for lang in ("es","en","it"):
                        item["languages"][lang]["history"]=""
            except Exception as exc:
                return dict(item,status="processing_error",error=str(exc),pending_documentation=doc,audit_history=history)
    return dict(item,status="needs_review",audit_history=history)

def is_closed(row, require_editorial=False):
    if not row or row.get("status")!="audited_candidate" or row.get("errors"):return False
    history=row.get("audit_history") or []
    audit=history[-1].get("audit",{}) if history else {}
    return audit.get("supported") is True and (not require_editorial or audit.get("checks",{}).get("translations",{}).get("verdict")=="pass")

def reuse_rows(previous):
    aliases={"dessert":"restaurant"}
    return [{"name":d["name"],"category":aliases.get(d["category"],"restaurant" if d["category"].startswith("sopa tradicional ") else d["category"])} for d in previous["dishes"]]

def export_manifests(report,out):
    city,country=report["city"],report["country"]
    out.mkdir(parents=True,exist_ok=True)
    approved=[d for d in report["dishes"] if is_closed(d,require_editorial=True)]
    manifest={"city":city,"country":country,"publication_allowed":False,"dishes":[{"name":d["name"],"category":d["category"],"queries":[d["name"]]} for d in approved]}
    (out/"restaurant-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    photos=[]
    for d in approved:
        name=d["name"]
        queries=[name,name+" "+city]
        photos.append({"name":name,"queries":queries,"visual_criteria":d.get("languages",{}).get("en",{}).get("description",""),"visual_confusers":[]})
    photo_manifest=dict(manifest,dishes=photos)
    (out/"photo-manifest.json").write_text(json.dumps(photo_manifest,ensure_ascii=False,indent=2))

def run(city,country,count,live=False,research=search,out=Path("studio-gastronomy"),audit_enabled=True,write=editorial,selection=None,resume=None,only_dish=None,replacement_name=None,replacement_url=None,reuse_only=False):
    out.mkdir(parents=True,exist_ok=True)
    report={"schema_version":1,"city":city,"country":country,"requested_dishes":count,"publication_allowed":False,"status":"planned","dishes":[]}
    def save():
        (out/"gastronomy.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        export_manifests(report,out)
    save()
    if not live:
        if resume is not None:
            if (resume["city"],resume["country"])!=(city,country):raise ValueError("Previous city/country mismatch")
            report=copy.deepcopy(resume)
            report["publication_allowed"]=False
            save()
        return report
    Path("studio-city").mkdir(exist_ok=True)
    if resume is not None:
        if any(str(resume.get(k,"")).strip().casefold()!=v.strip().casefold() for k,v in (("city",city),("country",country))): raise ValueError("Previous city/country mismatch")
        city,country=resume["city"],resume["country"]
        selected={"dishes":reuse_rows(resume)}
        if only_dish:
            if sum(d["name"].casefold()==only_dish.strip().casefold() for d in selected["dishes"])!=1: raise ValueError("Dish not present in previous report")
        urls=resume.get("selection_sources",[])
    else:
        selected,urls=selection if selection is not None else research("Start discovery with official city and regional tourism, public cultural institutions and culinary associations. Use reputable local publications as supplementary sources. No single provider is required. Select exactly the requested number of distinctive traditional local dishes, covering restaurant and street food when supported. Distinguish local origin from popularity. Return dishes array with name and category (restaurant or street_food). No venues or photos. Data: "+json.dumps([city,country,count],ensure_ascii=False))
    rows=selected["dishes"]
    if len(rows)!=count or any(not isinstance(r.get("name"),str) or not r["name"].strip() for r in rows) or len({r["name"].strip().casefold() for r in rows})!=count: raise ValueError("Invalid dish selection")
    if any(r.get("category") not in ("restaurant","street_food") for r in rows):raise ValueError("Invalid selected category before research")
    report["selection_sources"]=urls
    report["status"]="researching"
    save()
    previous={d["name"].casefold():d for d in resume.get("dishes",[])} if resume else {}
    if replacement_name and (not resume or not only_dish or not audit_enabled):raise ValueError("Explicit replacement requires resumed targeted audit")
    processed=0
    for row in rows:
        prior=previous.get(row["name"].casefold())
        if only_dish and row["name"].casefold()!=only_dish.strip().casefold():
            report["dishes"].append(prior);save()
            continue
        if is_closed(prior,require_editorial=research is search):
            report["dishes"].append(prior);save()
            continue
        if resume and processed>=5:
            report["dishes"].append(prior);save()
            continue
        processed+=1
        if replacement_name:
            report["dishes"].append(prior);save()
            continue
        stored_doc=prior.get("documentation") if prior else None
        usable_doc=bool(isinstance(stored_doc,dict) and stored_doc.get("facts") and stored_doc.get("cited_urls"))
        if reuse_only and (not usable_doc or evidence_count(stored_doc)<2):
            report['dishes'].append(prior or dict(row,status='needs_review'));save();continue
        doc=stored_doc if usable_doc else None
        integrated=None
        try:
            if not usable_doc and research is search:
                integrated=research_card(city,country,row)
                doc=integrated["documentation"]
            elif not usable_doc:
                doc=document(city,country,row,structured_research(research,DOCUMENT_SCHEMA))
            elif not reuse_only and evidence_count(doc)<2:
                fresh=document(city,country,row,structured_research(research,DOCUMENT_SCHEMA))
                if evidence_count(fresh)>evidence_count(doc):doc=fresh
            if not doc.get("facts"):
                report["dishes"].append(dict(prior or row,status="needs_review",errors=["missing_documented_facts"],pending_documentation=doc))
                save()
                continue
            item=integrated if integrated is not None else (dict(prior) if usable_doc and audit_enabled and prior.get("languages") else draft(row,doc,write))
            if usable_doc and doc != stored_doc and item.get("documentation")==stored_doc:
                # Existing text remains tied to its original evidence; retain new facts for targeted revision.
                item["pending_documentation"]=doc
                doc=stored_doc
            citations=doc["cited_urls"]
        except Exception as exc:
            report["dishes"].append(dict(prior or row,status="processing_error",error=str(exc),pending_documentation=doc))
            save()
            continue
        errors,evidence=validate_dish(item,citations)
        item.pop("error",None)
        item.update(errors=errors,verified_source_overlap=evidence,status="needs_review" if errors else "pending_independent_review")
        report["dishes"].append(item);save()
        if audit_enabled:
            try:
                report["dishes"][-1]=correct_and_audit(city,country,item,research,write,allow_research=not reuse_only,review=editorial_review if research is search else None)
            except Exception as exc:
                report["dishes"][-1]=dict(item,status="processing_error",error=str(exc))
            save()
    # Explicit targeted replacement; never replace API errors.
    if resume:
        report["discarded_dishes"]=list(resume.get("discarded_dishes",[]))
        report["replacement_attempts"]=list(resume.get("replacement_attempts",[]))
    if resume and audit_enabled and not reuse_only and only_dish and replacement_name:
        for i,item in enumerate(list(report["dishes"])):
            if only_dish and item["name"].casefold()!=only_dish.strip().casefold():continue
            if item.get("status")!="needs_review":continue
            prior=previous.get(item["name"].casefold(),{})
            if prior.get("status")!="needs_review":continue
            try:
                name=replacement_name.strip()
                if not name or any(d["name"].strip().casefold()==name.casefold() for d in report["dishes"]):continue
                candidate={"name":name,"category":"restaurant","source_hint":replacement_url}
                def targeted_research(prompt):
                    return structured_research(research,DOCUMENT_SCHEMA)(prompt+("\nRetrieve and verify this source lead independently: "+replacement_url if replacement_url else ""))
                saved=next((d for d in reversed(report["replacement_attempts"]) if d.get("name")==name and d.get("languages") and d.get("documentation")),None)
                if saved:
                    replacement=copy.deepcopy(saved)
                    replacement=correct_and_audit(city,country,replacement,research,write,review=editorial_review if research is search else None)
                    if replacement.get("status")=="audited_candidate":
                        report["discarded_dishes"].append(dict(item,replacement=name,discard_reason="Explicit replacement"))
                        report["dishes"][i]=replacement
                    else:report["replacement_attempts"].append(replacement)
                    save();continue
                doc=document(city,country,candidate,targeted_research)
                if not doc.get("facts") or evidence_count(doc)<2:
                    report["replacement_attempts"].append(dict(candidate,status="needs_review",errors=["independent_source_hosts"],documentation=doc));save();continue
                replacement=correct_and_audit(city,country,draft(dict(candidate,category=doc.get("category",candidate["category"])),doc,write),research,write,review=editorial_review if research is search else None)
                if replacement.get("status")=="audited_candidate":
                    report["discarded_dishes"].append(dict(item,replacement=name,discard_reason="Explicit replacement"))
                    report["dishes"][i]=replacement
                else:
                    report.setdefault("replacement_attempts",[]).append(replacement)
            except Exception as exc:
                report.setdefault("replacement_errors",[]).append({"name":item["name"],"error":str(exc)})
            save()
    complete=all(is_closed(d,require_editorial=research is search) for d in report["dishes"]) if audit_enabled else all(d.get("status") in ("audited_candidate","pending_independent_review") for d in report["dishes"])
    report["status"]=("audited_candidates" if audit_enabled else "pending_independent_review") if complete else "needs_review"
    save()
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--city",required=True);p.add_argument("--country",required=True)
    p.add_argument("--reuse-selection",type=Path)
    p.add_argument("--resume-report",type=Path)
    p.add_argument("--only-dish")
    p.add_argument("--replacement-name")
    p.add_argument("--replacement-url")
    p.add_argument("--reuse-only",action="store_true")
    p.add_argument("--editorial-only",action="store_true")
    p.add_argument("--count",type=int,default=5);p.add_argument("--live",action="store_true")
    a=p.parse_args()
    if not 1<=a.count<=12 or not a.city.strip() or not a.country.strip():p.error("Invalid input")
    if not a.resume_report and not a.reuse_selection and a.count>5:p.error("New batches are limited to five dishes")
    selection=None
    if a.reuse_selection:
        previous=json.loads(a.reuse_selection.read_text())
        if previous["city"]!=a.city or previous["country"]!=a.country: p.error("Previous city/country mismatch")
        selection=({"dishes":reuse_rows(previous)},previous["selection_sources"])
    resume=json.loads(a.resume_report.read_text()) if a.resume_report else None
    if a.only_dish and not resume:p.error("--only-dish requires --resume-report")
    if a.reuse_only and not resume:p.error('--reuse-only requires --resume-report')
    run(a.city,a.country,a.count,a.live,selection=selection,resume=resume,only_dish=a.only_dish,audit_enabled=not a.editorial_only,replacement_name=a.replacement_name,replacement_url=a.replacement_url,reuse_only=a.reuse_only)
def lock_verified_fields(previous,revised,audit):
    """Preserve approved documentary text fields; translation failures require explicit targeted review."""
    result=copy.deepcopy(revised)
    failed=set(audit.get("failed_checks",[]))
    for check,field in (("description","description"),("origin","history")):
        if check in failed or audit.get("checks",{}).get(check,{}).get("verdict")!="pass":continue
        for lang,values in (previous.get("languages") or {}).items():
            if lang in (result.get("languages") or {}) and field in values:
                result["languages"][lang][field]=values[field]
    if "category" not in failed and audit.get("checks",{}).get("category",{}).get("verdict")=="pass":
        result["category"]=previous["category"]
    if "origin" not in failed and audit.get("checks",{}).get("origin",{}).get("verdict")=="pass":
        result["origin_kind"]=previous["origin_kind"]
    return result

if __name__=="__main__":main()

