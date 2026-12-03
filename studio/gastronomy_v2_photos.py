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
    response = transport({"model":os.environ.get("OPENAI_MODEL","gpt-4.1-mini"),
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

def license_review(candidate, get=fetch, env=None):
    """Confirm provider identity and record terms; reserve publication approval."""
    env = os.environ if env is None else env
    result = dict(candidate, provider_identity_verified=False, license_verified=False, publication_allowed=False)
    result.pop("usage_policy", None)
    provider = candidate.get("provider")
    ident = str(candidate.get("id", ""))
    if not ident or not all(c.isascii() and (c.isalnum() or c in "-_") for c in ident):
        return result
    try:
        if provider == "unsplash" and env.get("UNSPLASH_ACCESS_KEY"):
            p = get("https://api.unsplash.com/photos/" + ident,
                    {"Authorization":"Client-ID " + env["UNSPLASH_ACCESS_KEY"]})
            actual = (str(p["id"]), p["links"]["html"], p["urls"]["regular"], p["user"]["name"])
            terms = "https://unsplash.com/license"
            obligations = ["Review API attribution and hotlinking requirements", "Review third-party rights"]
        elif provider == "pexels" and env.get("PEXELS_API_KEY"):
            p = get("https://api.pexels.com/v1/photos/" + ident,
                    {"Authorization":env["PEXELS_API_KEY"]})
            actual = (str(p["id"]), p["url"], p["src"]["large"], p["photographer"])
            terms = "https://www.pexels.com/license/"
            obligations = ["Review API attribution requirements", "Review third-party rights"]
        else:
            return result
        expected = (ident, candidate["source"], candidate["preview"], candidate["author"])
        if actual == expected and candidate["author"].strip():
            result["usage_policy"] = provider_policy(provider)
            result["attribution"] = {"author":candidate["author"], "provider":provider,
                "source_url":candidate["source"], "license_url":terms,
                "provider_photo_id":ident, "credit_text":candidate["author"] + " / " + provider,
                "rights_status":"pending", "publication_allowed":False}
            result.update(provider_identity_verified=True, license_url=terms,
                          license_status="provider_confirmed_terms_pending",
                          usage_obligations=obligations)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return result

def process_photos(manifest, path, discover_fn=discover, license_fn=license_review,
                   visual_fn=visual_review, budget=8, retry_failed=False):
    """Persist provider and visual results separately; no automatic retries."""
    from pathlib import Path
    from gastronomy_v2 import save_report
    import hashlib
    path = Path(path)
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "city":manifest["city"], "country":manifest["country"], "records":{}}
    if (state["city"],state["country"]) != (manifest["city"],manifest["country"]):
        raise ValueError("Photo registry destination mismatch")
    used = set()
    for row in manifest["dishes"]:
        key = hashlib.sha256(json.dumps({k:v for k,v in row.items() if k!="approval_key"},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        record = state["records"].setdefault(key, {"approval_key":row["approval_key"],"reviews":{}})
        record["approval_key"] = row["approval_key"]
        if "discovery" not in record or (retry_failed and not record["discovery"].get("candidates") and record["discovery"].get("errors")):
            if "discovery" in record:
                record.setdefault("discovery_history", []).append(record["discovery"])
            record["discovery"] = discover_fn(row)
            save_report(path,state)
        for candidate in record["discovery"]["candidates"]:
            ident = candidate["provider"] + ":" + candidate["id"]
            if ident in used:
                continue
            review = record["reviews"].get(ident)
            if review is None or (retry_failed and not review.get("provider_identity_verified")):
                if review is not None:
                    record.setdefault("review_history", {}).setdefault(ident, []).append(review)
                review = license_fn(candidate)
                record["reviews"][ident] = review
                save_report(path,state)
            if not review.get("provider_identity_verified"):
                continue
            if not review.get("usage_policy", {}).get("automated_visual_review_authorized", False):
                continue
            if "visual_response" not in review or (retry_failed and not review.get("visual_review") and not review.get("visual_verified")):
                if budget <= 0:
                    continue
                budget -= 1
                if "visual_response" in review:
                    record.setdefault("review_history", {}).setdefault(ident, []).append(review)
                review = visual_fn(row,review)
                record["reviews"][ident] = review
                save_report(path,state)
            if review.get("visual_verified"):
                used.add(ident)
                record["selected_candidate"] = ident
                break
        else:
            record.pop("selected_candidate",None)
        save_report(path,state)
    return state

def provider_policy(provider):
    """Conservative policy snapshot; not a grant of rights or provider permission."""
    policies = {
        "rawpixel": {
            "terms":"https://www.rawpixel.com/services/user-terms",
            "license":"https://creativecommons.org/publicdomain/zero/1.0/",
            "guidelines":"https://www.rawpixel.com/services/faq/licensing-usage",
            "required_item_license":"CC0",
            "automated_discovery_authorized":False,
            "automated_download_authorized":False,
            "automated_visual_review_authorized":False,
            "permission_required_for_automated_workflow":True,
            "exclude_ai_generated":True,"exclude_editorial_only":True,
        },
        "unsplash": {
            "terms":"https://unsplash.com/api-terms",
            "guidelines":"https://help.unsplash.com/en/articles/2511245-unsplash-api-guidelines",
            "license":"https://unsplash.com/license",
            "hotlink_required":True,"attribution_required":True,
            "download_event_required":True,
            "automated_visual_review_authorized":False,
            "permission_required_for_automated_workflow":True,
        },
        "pexels": {
            "terms":"https://www.pexels.com/terms-of-service/",
            "guidelines":"https://www.pexels.com/api/documentation/",
            "license":"https://www.pexels.com/license/",
            "attribution_required_by_project":True,
            "automated_visual_review_authorized":False,
            "permission_required_for_automated_workflow":True,
        },
    }
    return dict(policies[provider], policy_snapshot_date="2026-12-03",
                third_party_rights_review_required=True, publication_allowed=False)
