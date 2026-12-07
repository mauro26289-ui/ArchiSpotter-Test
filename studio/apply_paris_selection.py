"""Merge manually selected Paris photos without API calls."""
import argparse
import json
from pathlib import Path
from copy import deepcopy

def merge(report, selection):
    result = deepcopy(report)
    if result["city"].casefold() != "paris" or result["country"].casefold() != "france":
        raise ValueError("Expected Paris, France")
    dishes = result["dishes"]
    if len(dishes) != 10:
        raise ValueError("Expected ten saved dishes")
    replacement = selection["replacement"]
    photos = {p["name"]: p for p in selection["photos"]}
    if len(photos) != 10:
        raise ValueError("Expected ten distinct photo selections")
    expected = [replacement["to"] if d["name"] == replacement["from"] else d["name"] for d in dishes]
    if len(set(expected)) != 10 or set(expected) != set(photos):
        raise ValueError("Selection does not match saved dishes")
    for i, dish in enumerate(dishes):
        if dish["name"] == replacement["from"]:
            dish = {"rank": dish["rank"], "name": replacement["to"],
                    "languages": {k: {"description": replacement["descriptions"][k]} for k in ("es","en","it")},
                    "sources": [], "description_status": replacement["description_status"]}
            dishes[i] = dish
        dish["selected_photo"] = deepcopy(photos[dish["name"]])
        dish["image_status"] = "manual_selection_pending_asset_integration"
    result["ranking_source"] = "TasteAtlas Best rated with user-approved onion soup substitution"
    result["publication_allowed"] = False
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--selection", default="studio/v3-input/paris-photo-selection.json")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source, target = Path(args.input), Path(args.output)
    if source.resolve() == target.resolve():
        raise ValueError("Use a separate output to preserve the original")
    result = merge(json.loads(source.read_text()), json.loads(Path(args.selection).read_text()))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
