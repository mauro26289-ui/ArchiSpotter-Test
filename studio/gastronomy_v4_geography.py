"""Offline geographic gate. Unknown destinations require editorial evidence, not guesses."""
from gastronomy_v4_sources import loose

REGIONS = {
    "madrid": {"madrid", "comunidad de madrid", "community of madrid"},
    "paris": {"paris", "ile de france"},
    "london": {"london", "greater london", "londres"},
    "buenos aires": {"buenos aires", "ciudad autonoma de buenos aires"},
}
# Explicit editorial exclusions; not a comprehensive geographic database.
EXCLUSIONS = {"madrid": {"tarta de santiago", "cochinillo asado"}, "vienna": {"bosna"}, "wien": {"bosna"}, "viena": {"bosna"}}
REGIONS.update({k: {"vienna", "wien", "viena"} for k in ("vienna", "wien", "viena")})

def geographic_status(entry, city, country):
    name, origin = loose(entry.get("name", "")), loose(entry.get("origin", ""))
    city, country = loose(city), loose(country)
    if name in EXCLUSIONS.get(city, set()):
        return "excluded"
    if not entry.get("selection_sources"):
        return "pending_evidence"
    if origin in REGIONS.get(city, {city}):
        return "local_claim"
    if origin == country:
        return "pending_local_tradition"
    return "pending_geography"

def replenish(report, candidates):
    """Merge only independently approved, sourced reserves; never modify active dishes."""
    used = {loose(n) for n in report["active"] + report["reserves"]}
    used.update(loose(n) for n in report.get("archived_dishes", {}))
    for entry in report["entries"].values():
        used.add(loose(entry.get("english_name", "")))
    for entry in candidates:
        if len(report["reserves"]) >= 2:
            break
        name = entry.get("name", "")
        keys = {loose(name), loose(entry.get("english_name", name))}
        if not name or keys & used:
            continue
        if geographic_status(entry, report["city"], report["country"]) == "excluded":
            continue
        # Approval must be supplied by independent editorial verification.
        evidence = entry.get("geographic_evidence")
        if not evidence or evidence not in entry.get("selection_sources", []):
            continue
        if entry.get("geographic_approval") != "approved":
            continue
        report["entries"][name] = entry
        report["reserves"].append(name)
        used.update(keys)
    report["reserve_deficit"] = max(0, 2-len(report["reserves"]))
    return report


def discover_reserves(report, search, budget=0):
    """Search only the deficit; discovered candidates require independent approval."""
    if budget not in (0, 1):
        raise ValueError("Reserve search budget must be zero or one")
    replenish(report, report.get("approved_reserve_candidates", []))
    report["reserve_search_calls_last_run"] = 0
    if not budget or not report["reserve_deficit"]:
        return report
    pending = report.get("pending_reserve_candidates", [])
    rejected = [e for e in pending if geographic_status(e, report["city"], report["country"]) == "excluded" or e.get("geographic_approval") == "rejected"]
    if rejected:
        report.setdefault("rejected_reserve_candidates", []).extend(rejected)
        report["pending_reserve_candidates"] = [e for e in pending if e not in rejected]
    if report.get("pending_reserve_candidates"):
        return report
    excluded = list(dict.fromkeys(report["active"] + report["reserves"] + list(report.get("archived_dishes", {})) + [e["name"] for e in report.get("rejected_reserve_candidates", [])]))
    report["reserve_search_calls_last_run"] = 1
    candidates = search(report["city"], report["country"], report["reserve_deficit"], excluded)
    used = {loose(n) for n in excluded}
    pending = []
    for entry in candidates:
        name = loose(entry.get("name", ""))
        if not name or name in used or geographic_status(entry, report["city"], report["country"]) in ("excluded", "pending_evidence"):
            continue
        used.add(name)
        pending.append(entry)
    report["pending_reserve_candidates"] = pending
    return report


def audit_geography(entry, city, country, fetch):
    """Free evidence screening, not semantic proof; never auto-approve ambiguous claims."""
    import re
    status = geographic_status(entry, city, country)
    if status in ("excluded", "pending_evidence"):
        return {"status": status}
    names = {loose(entry.get("name", "")), loose(entry.get("english_name", ""))} - {""}
    places = REGIONS.get(loose(city), {loose(city)})
    markers = ("originated in", "originario de", "originaria de", "tipico de", "tipica de",
               "traditional dish of", "traditional specialty of", "specialite de", "tipico di")
    for url in entry.get("selection_sources", []):
        try:
            page = fetch(url)
        except (OSError, ValueError):
            continue
        for sentence in re.split(r"[.!?\n]+", page):
            s = loose(sentence)
            if any(n in s for n in names) and any(p in s for p in places) and any(m in s for m in markers):
                return {"status":"evidence_found_review_required","source":url,"excerpt":sentence.strip()[:500]}
    return {"status":"manual_review_required"}


def audit_selection(report, fetch):
    """Cache checks by destination, identity and sources; preserve editorial decisions."""
    import hashlib
    import json
    cache = report.setdefault("geographic_source_cache", {})
    results = {}
    entries = [report["entries"][n] for n in report["active"] + report["reserves"]]
    entries += report.get("pending_reserve_candidates", [])
    for entry in entries:
        key = hashlib.sha256(json.dumps([report["city"], report["country"], entry.get("name"), entry.get("english_name"), entry.get("origin"), entry.get("selection_sources", [])], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if key not in cache:
            cache[key] = audit_geography(entry, report["city"], report["country"], fetch)
        results[entry["name"]] = cache[key]
    report["geographic_source_audit"] = results
    return report


def auto_approve_selection(report, fetch):
    """Conservative exact affirmative statements from two distinct hosts.
    This is heuristic corroboration, not a guarantee of historical origin.
    """
    import re
    from gastronomy_v4_sources import host
    import hashlib
    import json
    cache = report.setdefault("geographic_approval_cache", {})
    entries = [report["entries"][n] for n in report["active"] + report["reserves"]]
    entries += report.get("pending_reserve_candidates", [])
    for entry in entries:
        if entry.get("geographic_approval") or geographic_status(entry, report["city"], report["country"]) in ("excluded", "pending_evidence"):
            continue
        name = loose(entry["name"])
        city = loose(report["city"])
        patterns = [name+" is a traditional dish of "+city, name+" originated in "+city,
                    name+" es un plato tipico de "+city, name+" es originario de "+city]
        patterns += [name+" is a traditional specialty of "+city, name+" is a traditional street food in "+city, name+" es una especialidad tradicional de "+city]
        # Exact affirmative alternatives: tradition does not imply birthplace.
        patterns += [name+" is a traditional dish in "+city,
                     name+" is a traditional specialty in "+city,
                     name+" is a classic dish in "+city,
                     name+" es un plato tradicional de "+city,
                     name+" es un plato tradicional en "+city,
                     name+" e un piatto tradizionale di "+city,
                     name+" e un piatto tipico di "+city]
        if geographic_status(entry, report["city"], report["country"]) != "local_claim":
            patterns = [p for p in patterns if "originated in" not in p and "originario de" not in p]
        key = hashlib.sha256(json.dumps([report["city"], report["country"], name, entry.get("origin"), entry.get("selection_sources", [])], ensure_ascii=False).encode()).hexdigest()
        matches = dict(cache.get(key, {}))
        for url in entry.get("selection_sources", []):
            if host(url) in matches:
                continue
            try:
                page = fetch(url)
            except (OSError, ValueError):
                continue
            for sentence in re.split(r"[.!?\n]+", page):
                if loose(sentence) in patterns:
                    matches[host(url)] = url
        cache[key] = matches
        if len(matches) >= 2:
            entry["geographic_approval"] = "approved"
            entry["geographic_evidence"] = next(iter(matches.values()))
            entry["geographic_corroboration"] = list(matches.values())
            entry["geographic_approval_basis"] = "local culinary tradition; birthplace not certified"
    replenish(report, report.get("pending_reserve_candidates", []))
    report["pending_reserve_candidates"] = [e for e in report.get("pending_reserve_candidates", []) if e["name"] not in report["reserves"]]
    return report
