import json, os, sys, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

def is_directory(url):
    host=(urlsplit(url).hostname or '').lower()
    labels=host.split(".")
    brands={"google","tripadvisor","thefork","yelp","ubereats","deliveroo","just-eat"}
    blocked=("maps.app.goo.gl","piatti.menu","ordina-online-ristoranti.it")
    return not host or any(label in brands for label in labels) or any(host==d or host.endswith("."+d) for d in blocked)


def main():
    manifest=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-restaurants");out.mkdir(exist_ok=True)
    report={"city":manifest["city"],"country":manifest.get("country"),"publication_allowed":False,"dishes":[]}
    destination=out/(sys.argv[2] if len(sys.argv)>2 else "restaurants.json")
    previous={}
    if destination.exists():
        saved=json.loads(destination.read_text())
        if (saved.get("city"),saved.get("country"))!=(report["city"],report["country"]):
            raise ValueError("Restaurant report city/country mismatch")
        previous={r["name"]:r for r in saved["dishes"]}
    for dish in manifest["dishes"]:
        prior=previous.get(dish["name"])
        if prior and prior.get("status")=="pending_menu_and_location_review" and prior.get("candidates") and prior.get("eligible_source_urls") and prior.get("queries")==dish["queries"]:
            report["dishes"].append(prior)
            continue
        if prior and prior.get("status")=="pending_menu_and_location_review" and prior.get("eligible_source_urls") and prior.get("queries")==dish["queries"]:
            report["dishes"].append(dict(prior,needs_structuring=True))
            continue
        row={"name":dish["name"],"queries":dish["queries"],"status":"pending_menu_and_location_review"}
        prompt=("Find up to three restaurants in "+manifest["city"]+", "+str(manifest.get("country") or "")+" currently offering "+dish["name"]+". Search official restaurant menus and websites. Give name, street address, official menu URL, short menu evidence, and official contact page. Do not return map search links, directories or delivery aggregators as menu evidence. Prefer traditional versions over reinterpretations. Return a JSON object with a candidates array. Each candidate must contain name, verified_address, official_menu_url, menu_excerpt and location_source (official contact URL). Do not use Markdown fences. Do not invent coordinates, prices or ratings. If evidence is missing omit the restaurant. Search variants: "+json.dumps(dish["queries"],ensure_ascii=False))
        payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"tool_choice":{"type":"web_search_preview"},"input":prompt,"max_output_tokens":2000}
        try:
            req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
            messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
            urls=sorted({a["url"] for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation" and a.get("url","").startswith("https://")})
            searches=sum(o.get("type")=="web_search_call" for o in data.get("output",[]))
            eligible=[u for u in urls if not is_directory(u)]
            row.update(research=messages,cited_urls=urls,eligible_source_urls=eligible,rejected_directory_urls=[u for u in urls if is_directory(u)],search_calls=searches,usage=data.get("usage",{}))
            try:
                parsed=json.loads("".join(c["text"] for c in messages))
                candidates=parsed["candidates"]
                if not isinstance(candidates,list): raise ValueError("Expected candidates list")
                row["candidates"]=[dict(c,dishes=[dish["name"]],menu_reviewed=False,location_reviewed=False) for c in candidates if isinstance(c,dict) and all(isinstance(c.get(k),str) and c[k].strip() for k in ("name","verified_address","official_menu_url","menu_excerpt","location_source")) and c["official_menu_url"] in eligible and c["location_source"] in eligible]
            except (ValueError,KeyError,TypeError):
                row["candidates"]=[]
            if data.get("status")!="completed" or not searches: row["status"]="blocked"
            elif not eligible or not row["candidates"]: row["status"]="insufficient_evidence"
        except Exception as exc:
            row.update(status="blocked",error=str(exc))
        report["dishes"].append(row)
        destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(row["name"],row["status"],flush=True)
        if row["status"]=="blocked":
            report["dishes"].extend(previous[d["name"]] for d in manifest["dishes"] if d["name"] in previous and d["name"] not in {x["name"] for x in report["dishes"]})
            break
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    candidates={}
    for dish in report["dishes"]:
        for c in dish.get("candidates",[]):
            key=(c["name"].strip().casefold(),c["verified_address"].strip().casefold())
            if key not in candidates:
                candidates[key]=dict(c,dishes=[],menu_evidence={})
            item=candidates[key]
            if dish["name"] not in item["dishes"]:
                item["dishes"].append(dish["name"])
            item["menu_evidence"][dish["name"]]={"url":c["official_menu_url"],"excerpt":c["menu_excerpt"]}
    (out/"restaurant-candidates.json").write_text(json.dumps({"city":report["city"],"country":report["country"],"publication_allowed":False,"candidates":list(candidates.values())},ensure_ascii=False,indent=2))
    if len(report["dishes"])!=len(manifest["dishes"]) or any(x["status"]=="blocked" for x in report["dishes"]): raise SystemExit("Discovery blocked; inspect artifact")
if __name__=="__main__": main()
