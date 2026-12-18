"""Apply a reviewed city-bot package to the mobile preview.

    python studio/publish_city.py <package-folder> [--preview preview] [--replace] [--allow-unverified]

Copies the photos to preview/assets/images/food/<slug>/ and writes the catalog entry
as one line in preview/assets/data/food-catalog.js. Refuses a package the bot did not
mark ready unless --allow-unverified is given, and never overwrites a city that was
not written by this script.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

LINE_PREFIX = "window.ArchiSpotterFoodCatalog["
BOT_MARK = "/*city-bot*/"
FOOTER = "})();"


def validate(package, allow_unverified):
    summary = json.loads((package / "summary.json").read_text(encoding="utf-8"))
    data = json.loads((package / "catalog-entry.json").read_text(encoding="utf-8"))
    if not summary.get("ready_to_publish") and not allow_unverified:
        raise ValueError("Package is not ready: " + "; ".join(summary.get("issues", [])))
    key, slug, entry = data["key"], data["slug"], data["entry"]
    if not re.fullmatch(r"[a-z]{2}\|[^|'\"\\\n]+", key) or not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("Invalid key or slug")
    flat = [d for g in entry["groups"] for d in g]
    if not flat or len(entry["descriptions"]) != len(flat) or len(entry["photos"]) != len(flat):
        raise ValueError("Groups, descriptions and photos are not aligned")
    if not all(len(d) == 3 and all(isinstance(t, str) and t.strip() for t in d) for d in entry["descriptions"]):
        raise ValueError("Every dish needs es, en and it descriptions")
    if entry.get("variableGroups") is not True or len(entry.get("names", [])) != 3:
        raise ValueError("Not a city-bot entry")
    for photo in entry["photos"]:
        if photo is None:
            continue
        name = photo["src"].rsplit("/", 1)[-1]
        if photo["src"] != f"./assets/images/food/{slug}/{name}" or not re.fullmatch(r"\d+\.webp", name):
            raise ValueError("Unexpected photo path")
        if (package / "images" / slug / name).read_bytes()[:4] != b"RIFF":
            raise ValueError(f"Photo {name} is not a WebP file")
        if not all(photo.get(k) for k in ("original", "author", "license", "licenseUrl")):
            raise ValueError(f"Photo {name} lacks attribution")
    return key, slug, entry


def apply(package, preview, replace=False, allow_unverified=False):
    package, preview = Path(package), Path(preview)
    key, slug, entry = validate(package, allow_unverified)
    catalog = preview / "assets" / "data" / "food-catalog.js"
    text = catalog.read_text(encoding="utf-8")
    marker = LINE_PREFIX + json.dumps(key, ensure_ascii=False).replace('"', "'") + "]="
    line = BOT_MARK + marker + json.dumps(entry, ensure_ascii=False) + ";"
    lines = text.rstrip().split("\n")
    existing = [i for i, l in enumerate(lines) if marker in l]
    if existing:
        if not replace:
            raise ValueError(f"{key} is already in the catalog; use --replace to update it")
        if len(existing) != 1 or not lines[existing[0]].startswith(BOT_MARK):
            raise ValueError(f"{key} was not written by the city bot; edit it by hand")
        lines[existing[0]] = line
    else:
        if lines[-1].strip() != FOOTER:
            raise ValueError("Unexpected end of food-catalog.js")
        lines.insert(len(lines) - 1, line)
    target = preview / "assets" / "images" / "food" / slug
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(package / "images" / slug, target)
    catalog.write_text("\n".join(lines) + "\n", encoding="utf-8")
    bump_cache(preview / "index.html")
    return key


def bump_cache(index):
    """Raise the ?v= of food-catalog.js so installed phones fetch the new catalog."""
    if not index.exists():
        return
    html = index.read_text(encoding="utf-8")
    html, n = re.subn(r"food-catalog\.js\?v=(\d+)", lambda m: f"food-catalog.js?v={int(m.group(1)) + 1}", html)
    if n:
        index.write_text(html, encoding="utf-8")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("package")
    p.add_argument("--preview", default="preview")
    p.add_argument("--replace", action="store_true")
    p.add_argument("--allow-unverified", action="store_true")
    a = p.parse_args(argv)
    try:
        key = apply(a.package, a.preview, a.replace, a.allow_unverified)
    except (ValueError, OSError, KeyError) as exc:
        print("Not published:", exc, file=sys.stderr)
        return 1
    print("Published", key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
