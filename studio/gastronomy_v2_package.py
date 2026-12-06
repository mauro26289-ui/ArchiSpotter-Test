"""Conservative delivery summary; never authorizes publication."""
import json
from gastronomy_v2 import current_text_approval, approval_key, eligible_dishes

def build_package(report, folder):
    from pathlib import Path
    folder = Path(folder)
    def load(name):
        path = folder / (name + ".json")
        if not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data.get("city"),data.get("country")) != (report["city"],report["country"]):
            raise ValueError("Package destination mismatch: " + name)
        return data
    photos, restaurants = load("photos"), load("restaurants")
    cards = []
    eligible = {approval_key(report["city"],report["country"],d) for d in eligible_dishes(report)}
    for dish in report.get("dishes",[]):
        key = approval_key(report["city"],report["country"],dish)
        approved = key in eligible and current_text_approval(report, dish)
        cards.append({"approval_key":key,"dish":dish,"text_approved":approved})
    active_keys = {c["approval_key"] for c in cards if c["text_approved"]}
    active_dishes = {c["dish"]["name"]: c["dish"].get("category") for c in cards if c["text_approved"]}
    openverse = load("openverse")
    # Keep original registry files intact; export only the active records.
    for registry in (photos, openverse):
        if "records" in registry:
            registry["records"] = {k:v for k,v in registry["records"].items()
                                   if v.get("approval_key") in active_keys}
    if "candidates" in restaurants:
        restaurants["candidates"] = [r for r in restaurants["candidates"]
            if r.get("dishes") and all(active_dishes.get(n) == r.get("category")
                                      and n in active_dishes for n in r["dishes"])]
    # Discovery and audit histories remain on disk, not in the active package.
    for field in ("discoveries", "discovery_scopes", "discovery_history", "audit_history"):
        restaurants.pop(field, None)
    if "audits" in restaurants:
        active_audits = {r.get("audit_key") for r in restaurants.get("candidates", [])}
        restaurants["audits"] = {k:v for k,v in restaurants["audits"].items() if k in active_audits}
    if "verifications" in openverse:
        import hashlib
        active_verifications = {hashlib.sha256(json.dumps(c,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                                for r in openverse.get("records", {}).values() for c in r.get("candidates", [])}
        openverse["verifications"] = {k:v for k,v in openverse["verifications"].items() if k in active_verifications}
        openverse.pop("verification_history", None)
    return {"city":report["city"],"country":report["country"],"cards":cards,
            "text_approved_count":sum(c["text_approved"] for c in cards),
            "photo_registry":photos,"restaurant_registry":restaurants,
            "openverse_registry":openverse,
            "module_errors":report.get("module_errors",{}),
            "publication_allowed":False,"status":"review_required"}
