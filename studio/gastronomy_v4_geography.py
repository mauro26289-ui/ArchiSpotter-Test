"""Offline geographic gate. Unknown destinations require editorial evidence, not guesses."""
from gastronomy_v4_sources import loose

REGIONS = {
    "madrid": {"madrid", "comunidad de madrid", "community of madrid"},
    "paris": {"paris", "ile de france"},
    "london": {"london", "greater london", "londres"},
    "buenos aires": {"buenos aires", "ciudad autonoma de buenos aires"},
}
# Explicit editorial exclusions; not a comprehensive geographic database.
EXCLUSIONS = {"madrid": {"tarta de santiago", "cochinillo asado"}}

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
    if report.get("pending_reserve_candidates"):
        return report
    excluded = list(dict.fromkeys(report["active"] + report["reserves"] + list(report.get("archived_dishes", {}))))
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
