"""Discover licensed candidates; provider metadata is not final license proof."""
import json, os, urllib.request, urllib.parse, urllib.error, time
BASE="https://api.openverse.org/v1/"
_token=None
_expiry=0
def token():
    global _token,_expiry
    if _token and time.monotonic()<_expiry:return _token
    data=urllib.parse.urlencode({"grant_type":"client_credentials","client_id":os.environ["OPENVERSE_CLIENT_ID"],"client_secret":os.environ["OPENVERSE_CLIENT_SECRET"]}).encode()
    if not all(os.environ.get(k,"").strip() for k in ("OPENVERSE_CLIENT_ID","OPENVERSE_CLIENT_SECRET")):
        raise RuntimeError("Openverse repository secrets missing or empty")
    req=urllib.request.Request(BASE+"auth_tokens/token/",data=data,headers={"User-Agent":"ArchiSpotterStudio/1.0","Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req,timeout=30) as r: result=json.load(r)
    except urllib.error.HTTPError as exc:
        from pathlib import Path
        raw=exc.read(4096)
        try:
            parsed=json.loads(raw)
            code=parsed.get("error") if isinstance(parsed,dict) else None
        except ValueError:
            code=None
        allowed={"invalid_client","invalid_grant","unauthorized_client","invalid_request","unsupported_grant_type","access_denied"}
        report={"stage":"token","status":exc.code,"oauth_error":code if isinstance(code,str) and code in allowed else None,"content_type":exc.headers.get_content_type(),"edge_challenge":exc.headers.get("cf-mitigated")=="challenge"}
        Path("studio-city").mkdir(exist_ok=True)
        Path("studio-city/openverse-error.json").write_text(json.dumps(report,indent=2))
        raise RuntimeError("Openverse authentication failed: "+str(report)) from None
    _token=result["access_token"]
    _expiry=time.monotonic()+max(0,int(result.get("expires_in",3600))-60)
    return _token
def search_images(query):
    params=urllib.parse.urlencode({"q":query,"license":"by,by-sa,cc0","page_size":20})
    req=urllib.request.Request(BASE+"images/?"+params,headers={"Authorization":"Bearer "+token(),"User-Agent":"ArchiSpotterStudio/1.0","Accept":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=30) as r: result=json.load(r)
    except urllib.error.HTTPError as exc:
        from pathlib import Path
        report={"stage":"images","status":exc.code,"token_obtained":True,"content_type":exc.headers.get_content_type(),"edge_challenge":exc.headers.get("cf-mitigated")=="challenge"}
        Path("studio-city/openverse-error.json").write_text(json.dumps(report,indent=2))
        raise RuntimeError(str(report)) from None
    return [{"id":x.get("id"),"title":x.get("title"),"source":x.get("foreign_landing_url"),"preview":x.get("url"),"author":x.get("creator"),"license":x.get("license"),"license_url":x.get("license_url"),"provider":x.get("provider"),"width":x.get("width"),"height":x.get("height"),"publication_allowed":False} for x in result.get("results",[])]
def main():
    from pathlib import Path
    import sys
    manifest=json.loads(Path(sys.argv[1] if len(sys.argv)>1 else "studio/barcelona-photo-pilot.json").read_text())
    report={"city":manifest["city"],"publication_allowed":False,"dishes":[]}
    out=Path("studio-city/openverse-results.json")
    out.parent.mkdir(exist_ok=True)
    registry_path=Path("studio/barcelona-photo-approved.json")
    registry=json.loads(registry_path.read_text()) if manifest["city"]=="Barcelona" and registry_path.exists() else {}
    approved={a["dish"] for a in registry.get("approved",[]) if a.get("user_approved")}
    for dish in manifest["dishes"]:
        if dish["name"] in approved:
            report["dishes"].append({"name":dish["name"],"candidates":[],"queries":[],"status":"retained_editorial_selection"})
            out.write_text(json.dumps(report,ensure_ascii=False,indent=2))
            continue
        aliases={"Pa amb tomàquet":["pa amb tomaquet","pan con tomate","pan tumaca","Catalan tomato bread"],"Escudella i carn d'olla":["escudella","escudella catalana","sopa de galets","Catalan meat stew"]}
        queries=list(dict.fromkeys([dish["name"]]+aliases.get(dish["name"],[])+[q for q in dish.get("queries",[]) if isinstance(q,str)]))
        row={"name":dish["name"],"candidates":[],"queries":[]}
        seen=set()
        for query in queries[:5]:
            try:
                candidates=search_images(query)
            except Exception as exc:
                row["queries"].append({"query":query,"error":type(exc).__name__})
                break
            row["queries"].append({"query":query,"count":len(candidates)})
            for candidate in candidates:
                key=candidate["id"] or candidate["source"]
                if key not in seen:
                    seen.add(key)
                    row["candidates"].append(candidate)
            if len(seen)>=20:break
            time.sleep(1)
        report["dishes"].append(row)
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
