"""Conservative delivery summary; never authorizes publication."""
import json
from gastronomy_v2 import approval_key, eligible_dishes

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
        approved = key in eligible and report.get("reviews",{}).get(key,{}).get("approved") is True
        cards.append({"approval_key":key,"dish":dish,"text_approved":approved})
    return {"city":report["city"],"country":report["country"],"cards":cards,
            "text_approved_count":sum(c["text_approved"] for c in cards),
            "photo_registry":photos,"restaurant_registry":restaurants,
            "openverse_registry":load("openverse"),
            "module_errors":report.get("module_errors",{}),
            "publication_allowed":False,"status":"review_required"}
