import json,sys
from pathlib import Path
from gastronomy_v4 import parse,save,report_warnings,clean_description,words,LANGS,CATEGORIES,bind,consulted
from gastronomy_v4_sources import output_json

def recover(path):
    path=Path(path)
    r=json.loads(path.read_text())
    done={d["name"]:d for d in r["dishes"]}
    drafts=r.setdefault("saved_description_drafts",{})
    for raw in sorted(path.parent.glob("raw-describe-*.json"),key=lambda p:int(p.stem.rsplit("-",1)[1])):
        response=json.loads(raw.read_text())
        for item in output_json(response).get("dishes",[]):
            name=item.get("name")
            if name not in r["entries"]: continue
            texts={k:clean_description(str(item.get(k,""))) for k in LANGS}
            bound,unbound=bind(item.get("sources") or [],consulted(response))
            if item.get("category") in CATEGORIES and all(25<=words(t)<=65 for t in texts.values()):
                drafts.setdefault(name,[])
                draft={"raw_file":raw.name,"descriptions":texts,"category":item["category"],"sources":bound,"unbound_sources":unbound,"story":{k:item.get("story_"+k,"") for k in LANGS},"story_source":item.get("story_source"),"publication_allowed":False}
                if draft not in drafts[name]: drafts[name].append(draft)
            if name in done: continue
            e=r["entries"][name]
            result,reason=parse(response,[e])[0]
            if result is None:
                if reason not in {"no_story", "story_source_unconsulted", "story_source_weak", "story_length"}: continue
                draft=next((d for d in reversed(drafts.get(name,[])) if d["raw_file"]==raw.name and d["sources"]),None)
                if not draft: continue
                result={"category":draft["category"],"languages":{k:{"description":draft["descriptions"][k],"history":""} for k in LANGS},"sources":draft["sources"],"sources_unbound":draft["unbound_sources"],"story_type":None,"story_source":"","story_keywords":[],"warnings":[reason,"description_evidence_manual_review"]}
            result["story_check"]="manual_review_required"
            result["warnings"].append("recovered_from_saved_response")
            done[name]={"name":name,"english_name":e["english_name"],"origin":e["origin"],"presence":e["presence"],"selection_sources":e["selection_sources"],**result,"image":None,"image_status":"pending_photo_selection"}
    for name, bucket in drafts.items():
        if name in done or name not in r["entries"]: continue
        valid=[d for d in bucket if d["sources"] and d["category"] in CATEGORIES and all(25<=words(d["descriptions"].get(k,""))<=65 for k in LANGS)]
        if not valid: continue
        draft=max(valid,key=lambda d:len(set(d["sources"])))
        e=r["entries"][name]
        done[name]={"name":name,"english_name":e["english_name"],"origin":e["origin"],"presence":e["presence"],"selection_sources":e["selection_sources"],"category":draft["category"],"languages":{k:{"description":draft["descriptions"][k],"history":""} for k in LANGS},"sources":draft["sources"],"sources_unbound":draft["unbound_sources"],"story_type":None,"story_source":"","story_keywords":[],"story_check":"manual_review_required","warnings":["description_evidence_manual_review","history_hidden_pending_review"],"image":None,"image_status":"pending_photo_selection"}
    original=list(r.setdefault("recovery_original_active",r["active"][:]))
    for replacement in reversed(r.get("replacements",[])):
        if replacement["by"] in original:
            original[original.index(replacement["by"])]=replacement["replaced"]
    original=list(dict.fromkeys(original))
    order=[n for n in original if n in done]
    order+= [n for n in r["active"] if n in done and n not in order]
    order=list(dict.fromkeys(order+list(done)))[:10]
    r["recovery_previous_active"]=r["active"]
    r["active"]=order+[n for n in original if n not in order][:10-len(order)]
    r["dishes"]=[dict(done[n],rank=i+1) for i,n in enumerate(r["active"]) if n in done]
    assert len(r["active"])==len(set(r["active"]))
    assert len(r["dishes"])==len({d["name"] for d in r["dishes"]})
    r["reserves"]=[n for n in r["entries"] if n not in r["active"]]
    for d in r["dishes"]:
        if d.get("story_check") != "keywords_found":
            d.setdefault("archived_history", {k:d["languages"][k].get("history","") for k in LANGS})
            for k in LANGS: d["languages"][k]["history"]=""
        if d["name"]=="Eton Mess":
            for k,old,new in [("es","una textura suave","una mezcla de texturas cremosas y crujientes"),("en","until smooth","to combine creamy and crunchy textures"),("it","una consistenza liscia","un contrasto tra consistenze cremose e croccanti")]:
                d["languages"][k]["description"]=d["languages"][k]["description"].replace(old,new)
        if d["name"]=="Spotted Dick":
            d["languages"]["it"]["description"]=d["languages"]["it"]["description"].replace("suet","grasso di rognone").replace("uvetta o ribes","uvetta o uva di Corinto")
            d["languages"]["es"]["description"]=d["languages"]["es"]["description"].replace("pasas o grosellas","pasas o pasas de Corinto")
    r["status"]="recovered_pending_editorial_review"
    r["publication_allowed"]=False
    r["warnings"]=report_warnings(r)
    save(path,r)
    print("Recovered",len(r["dishes"]),"of 10 dishes; no paid requests")
    print("Saved independent description drafts:",len(drafts),sorted(drafts))
    return r

if __name__=="__main__":
    recover(sys.argv[1])
