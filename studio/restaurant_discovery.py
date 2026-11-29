import json, os, sys, urllib.request
from pathlib import Path

def main():
    manifest=json.loads(Path(sys.argv[1]).read_text())
    out=Path("studio-restaurants");out.mkdir(exist_ok=True)
    report={"city":manifest["city"],"publication_allowed":False,"dishes":[]}
    for dish in manifest["dishes"]:
        row={"name":dish["name"],"status":"pending_menu_and_location_review"}
        prompt=("Find up to three restaurants in "+manifest["city"]+" currently offering "+dish["name"]+". Search official restaurant menus and websites. Give name, street address, official menu URL, short menu evidence, and official contact page. Do not invent coordinates or ratings. If evidence is missing omit the restaurant. Search variants: "+json.dumps(dish["queries"],ensure_ascii=False))
        payload={"model":"gpt-4.1-mini","tools":[{"type":"web_search_preview","search_context_size":"medium"}],"tool_choice":{"type":"web_search_preview"},"input":prompt,"max_output_tokens":2000}
        try:
            req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
            messages=[c for o in data.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"]
            urls=sorted({a["url"] for c in messages for a in c.get("annotations",[]) if a.get("type")=="url_citation" and a.get("url","").startswith("https://")})
            searches=sum(o.get("type")=="web_search_call" for o in data.get("output",[]))
            row.update(research=messages,cited_urls=urls,search_calls=searches,usage=data.get("usage",{}))
            if data.get("status")!="completed" or not searches: row["status"]="blocked"
            elif not urls: row["status"]="insufficient_evidence"
        except Exception as exc:
            row.update(status="blocked",error=str(exc))
        report["dishes"].append(row)
        (out/"milan-restaurants.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(row["name"],row["status"],flush=True)
        if row["status"]=="blocked": break
    if len(report["dishes"])!=len(manifest["dishes"]) or any(x["status"]=="blocked" for x in report["dishes"]): raise SystemExit("Discovery blocked; inspect artifact")
if __name__=="__main__": main()
