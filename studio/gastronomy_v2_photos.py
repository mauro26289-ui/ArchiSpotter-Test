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

def visual_review(row, candidate, transport=None):
    """Review the actual image; never infer a license from appearance."""
    if transport is None:
        from gastronomy_v2 import request
        transport = request
    prompt = ("Compare the actual photograph with the named dish and its approved description. "
              "Reject generic food, visually incompatible ingredients, collages, illustrations, "
              "watermarks and poor presentation. If the dish cannot be identified confidently, "
              "return uncertain. Return only JSON with verdict (pass, fail, uncertain), "
              "score (integer 0-100), and explanation. Data: " +
              json.dumps({"name":row["name"],"description":row["visual_criteria"]}, ensure_ascii=False))
    response = transport({"model":os.environ.get("OPENAI_MODEL","gpt-5"),
        "input":[{"role":"user","content":[{"type":"input_text","text":prompt},
                 {"type":"input_image","image_url":candidate["preview"]}]}]})
    result = dict(candidate, visual_verified=False, visual_response=response)
    try:
        if response.get("status") != "completed":
            return result
        raw = json.loads("".join(p["text"] for item in response.get("output",[])
            if item.get("type")=="message" for p in item.get("content",[])
            if p.get("type")=="output_text"))
        if (raw.get("verdict") in ("pass","fail","uncertain")
            and type(raw.get("score")) is int and 0 <= raw["score"] <= 100
            and isinstance(raw.get("explanation"),str) and raw["explanation"].strip()):
            result["visual_review"] = raw
            result["visual_verified"] = raw["verdict"]=="pass" and raw["score"]>=85
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return result
