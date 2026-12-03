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
