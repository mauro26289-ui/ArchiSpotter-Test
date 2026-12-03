"""Openverse metadata discovery only; original host rights remain unverified."""
from urllib.parse import urlencode,urlsplit
from gastronomy_v2_photos import fetch

def discover_openverse(query, get=fetch):
    params=urlencode({"q":query,"license":"cc0,by","category":"photograph",
                      "excluded_source":"wikimedia","page_size":10})
    rows=[]
    data=get("https://api.openverse.org/v1/images/?"+params,{"Accept":"application/json"})
    for p in data.get("results",[]):
        if p.get("license") not in ("cc0","by") or p.get("category")!="photograph":
            continue
        urls=[p.get("foreign_landing_url"),p.get("url"),p.get("license_url")]
        if not all(isinstance(u,str) and urlsplit(u).scheme=="https" and urlsplit(u).hostname for u in urls):
            continue
        if any("wiki" in str(p.get(k,"")).lower() for k in ("provider","source")) or any("wiki" in urlsplit(u).hostname.lower() for u in urls):
            continue
        if not all(type(p.get(k)) is int and p[k]>=600 for k in ("width","height")):
            continue
        rows.append({"id":p["id"],"provider":"openverse","original_provider":p.get("provider"),
                     "source":urls[0],"preview":urls[1],"license_url":urls[2],
                     "claimed_license":p["license"],"author":p.get("creator"),
                     "attribution":p.get("attribution"),"license_verified":False,
                     "visual_verified":False,"publication_allowed":False})
    return rows

def verify_original_license(candidate, get=fetch, env=None):
    """Verify Flickr's item-level license metadata via its official API.
    License evidence alone does not authorize automated image processing.
    """
    import os
    import re
    env=os.environ if env is None else env
    result=dict(candidate,license_verified=False,publication_allowed=False,
                original_license_confirmed=False)
    if candidate.get("original_provider")!="flickr" or not env.get("FLICKR_API_KEY"):
        return result
    source=urlsplit(candidate.get("source",""))
    if source.scheme!="https" or source.hostname not in ("www.flickr.com","flickr.com"):
        return result
    match=re.fullmatch(r"/photos/[^/]+/(\d+)/?",source.path)
    if not match:
        return result
    ident=match.group(1)
    try:
        data=get("https://www.flickr.com/services/rest/?"+urlencode({
            "method":"flickr.photos.getInfo","api_key":env["FLICKR_API_KEY"],
            "photo_id":ident,"format":"json","nojsoncallback":1}),{"Accept":"application/json"})
        p=data["photo"]
        if data.get("stat")!="ok" or str(p["id"])!=ident:
            return result
        catalog=get("https://www.flickr.com/services/rest/?"+urlencode({
            "method":"flickr.photos.licenses.getInfo","api_key":env["FLICKR_API_KEY"],
            "format":"json","nojsoncallback":1}),{"Accept":"application/json"})
        if catalog.get("stat")!="ok":
            return result
        license_row=next((x for x in catalog["licenses"]["license"] if str(x["id"])==str(p["license"])),{})
        url=license_row.get("url","")
        pattern={"cc0":r"/publicdomain/zero/1\.0/?","by":r"/licenses/by/(?:2\.0|2\.5|3\.0|4\.0)/?"}.get(candidate.get("claimed_license"))
        parsed=urlsplit(url)
        if not pattern or parsed.hostname!="creativecommons.org" or parsed.scheme not in ("http","https") or not re.fullmatch(pattern,parsed.path):
            return result
        result.update(original_license_confirmed=True,original_license_url=url,
                      original_photo_id=ident,original_author=p["owner"].get("realname") or p["owner"].get("username"),
                      original_license_evidence=license_row,
                      automated_visual_review_authorized=False)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        pass
    return result

def process_openverse(manifest, path, discover_fn=discover_openverse,
                      verify_fn=verify_original_license, budget=10, retry_failed=False):
    """Persist metadata only; never download or publish images."""
    import json
    import hashlib
    from pathlib import Path
    from gastronomy_v2 import save_report
    path=Path(path)
    state=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "city":manifest["city"],"country":manifest["country"],"records":{},"verifications":{}}
    if (state["city"],state["country"])!=(manifest["city"],manifest["country"]):
        raise ValueError("Openverse registry destination mismatch")
    for row in manifest["dishes"]:
        key=hashlib.sha256(json.dumps([row["name"],manifest["city"],manifest["country"]],
                                      ensure_ascii=False).encode()).hexdigest()
        record=state["records"].setdefault(key,{"name":row["name"]})
        record["approval_key"]=row["approval_key"]
        if "candidates" not in record and ("error" not in record or retry_failed):
            try:
                record["candidates"]=discover_fn(row["name"]+" "+manifest["city"])
                record.pop("error",None)
            except (OSError,ValueError,KeyError,TypeError) as exc:
                record["error"]=type(exc).__name__
            save_report(path,state)
        for candidate in record.get("candidates",[]):
            ident=hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            prior=state["verifications"].get(ident)
            if prior is not None and (prior.get("original_license_confirmed") or not retry_failed):
                continue
            if budget<=0:
                break
            budget-=1
            if prior is not None:
                state.setdefault("verification_history",{}).setdefault(ident,[]).append(prior)
            state["verifications"][ident]=verify_fn(candidate)
            save_report(path,state)
        save_report(path,state)
    return state
