"""Discover licensed candidates; provider metadata is not final license proof."""
import json, os, urllib.request, urllib.parse, time
BASE="https://api.openverse.org/v1/"
_token=None
_expiry=0
def token():
    global _token,_expiry
    if _token and time.monotonic()<_expiry:return _token
    data=urllib.parse.urlencode({"grant_type":"client_credentials","client_id":os.environ["OPENVERSE_CLIENT_ID"],"client_secret":os.environ["OPENVERSE_CLIENT_SECRET"]}).encode()
    req=urllib.request.Request(BASE+"auth_tokens/token/",data=data)
    with urllib.request.urlopen(req,timeout=30) as r: result=json.load(r)
    _token=result["access_token"]
    _expiry=time.monotonic()+max(0,int(result.get("expires_in",3600))-60)
    return _token
def search_images(query):
    params=urllib.parse.urlencode({"q":query,"license":"by,by-sa,cc0","page_size":20,"category":"photograph"})
    req=urllib.request.Request(BASE+"images/?"+params,headers={"Authorization":"Bearer "+token()})
    with urllib.request.urlopen(req,timeout=30) as r: result=json.load(r)
    return [{"id":x.get("id"),"title":x.get("title"),"source":x.get("foreign_landing_url"),"preview":x.get("url"),"author":x.get("creator"),"license":x.get("license"),"license_url":x.get("license_url"),"provider":x.get("provider"),"width":x.get("width"),"height":x.get("height"),"publication_allowed":False} for x in result.get("results",[])]
def main():
    from pathlib import Path
    manifest=json.loads(Path("studio/barcelona-photo-pilot.json").read_text())
    report={"city":manifest["city"],"publication_allowed":False,"dishes":[]}
    out=Path("studio-city/openverse-results.json")
    out.parent.mkdir(exist_ok=True)
    for dish in manifest["dishes"]:
        row={"name":dish["name"],"candidates":search_images(dish["name"])}
        report["dishes"].append(row)
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
