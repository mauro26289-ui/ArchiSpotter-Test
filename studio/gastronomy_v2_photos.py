"""Provider-backed photo candidates; no automatic license or visual approval."""
import json
import os
import urllib.request
from urllib.parse import urlencode, urlsplit

def fetch(url, headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)

def discover(row, get=fetch, env=None):
    env = os.environ if env is None else env
    candidates, errors, seen = [], [], set()
    for provider in row["providers"]:
        key = env.get({"unsplash":"UNSPLASH_ACCESS_KEY", "pexels":"PEXELS_API_KEY"}[provider])
        if not key:
            errors.append(provider + ":missing_key")
            continue
        for query in row["queries"]:
            params = urlencode({"query":query, "per_page":5})
            try:
                if provider == "unsplash":
                    data = get("https://api.unsplash.com/search/photos?" + params,
                               {"Authorization":"Client-ID " + key})
                    records = [(p["id"], p["width"], p["height"], p["links"]["html"],
                                p["urls"]["regular"], p["user"]["name"]) for p in data["results"]]
                else:
                    data = get("https://api.pexels.com/v1/search?" + params, {"Authorization":key})
                    records = [(p["id"], p["width"], p["height"], p["url"],
                                p["src"]["large"], p["photographer"]) for p in data["photos"]]
                for ident, width, height, source, preview, author in records:
                    identity = (provider, str(ident))
                    if identity in seen or min(width,height) < row["minimum_short_edge"]:
                        continue
                    if not all(urlsplit(u).scheme == "https" and urlsplit(u).hostname
                               for u in (source, preview)):
                        continue
                    seen.add(identity)
                    candidates.append({"provider":provider,"id":str(ident),"width":width,"height":height,
                                       "source":source,"preview":preview,"author":author,
                                       "license_verified":False,"visual_verified":False})
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append(provider + ":" + type(exc).__name__)
    return {"approval_key":row["approval_key"],"candidates":candidates,"errors":errors}
