"""Photos and source checks for a food guide written by hand (lines marked /*manual-food*/ in
preview/assets/data/food-catalog.js).

    python studio/set_food_photos.py photos --key "it|Milán" \\
        --photo "Risotto alla milanese=https://commons.wikimedia.org/wiki/File:A.jpg" [--photo ...] [--publish]
    python studio/set_food_photos.py sources --key "it|Milán"

photos: each Commons/Flickr page is license-checked like a country cover (CC BY, CC BY-SA, CC0, PDM),
resized to WebP (EXIF dropped) and stored in assets/images/food/<city>/<n>.webp, n = the dish's place in
the guide. sources: every source link of the guide must answer HTTP 200 (after redirects); the run fails if not.
"""
import argparse
import json
import sys
import unicodedata
import urllib.request
from pathlib import Path

import publish_city
from set_country_cover import USER_AGENT, fetch, photo_info, to_webp

MARK = "/*manual-food*/"
CATALOG = Path("assets") / "data" / "food-catalog.js"


def loose(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def marker(key):
    return "window.ArchiSpotterFoodCatalog[" + json.dumps(key, ensure_ascii=False).replace('"', "'") + "]="


def read(preview, key):
    path = Path(preview) / CATALOG
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    found = [i for i, l in enumerate(lines) if l.startswith(MARK + marker(key))]
    if len(found) != 1:
        raise ValueError(f"{key} must appear once as a hand-written guide ({MARK}) in {path.name}")
    entry = json.loads(lines[found[0]].split(marker(key), 1)[1].rstrip().rstrip(";"))
    return path, lines, found[0], entry


def write(path, lines, i, key, entry):
    lines[i] = MARK + marker(key) + json.dumps(entry, ensure_ascii=False) + ";"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def set_photos(preview, key, pairs, publish):
    path, lines, i, entry = read(preview, key)
    dishes = [d for g in entry["groups"] for d in g]
    photos = list(entry.get("photos") or [None] * len(dishes))
    photos += [None] * (len(dishes) - len(photos))
    slug = "-".join(loose(entry["names"][1]).split())
    folder = f"./assets/images/food/{slug}"
    for dish, page in pairs:
        n = next((k for k, d in enumerate(dishes) if loose(d) == loose(dish)), None)
        if n is None:
            raise ValueError(f"No dish called {dish!r}; there are: " + ", ".join(dishes))
        info = photo_info(page.strip())
        print(dish, json.dumps({k: v for k, v in info.items() if k != "image"}, ensure_ascii=False))
        if not publish:
            continue
        data = to_webp(fetch(info["image"]))
        if data[:4] != b"RIFF":
            raise ValueError("Conversion failed")
        url = f"{folder}/{n + 1}.webp"
        (Path(preview) / url[2:]).parent.mkdir(parents=True, exist_ok=True)
        (Path(preview) / url[2:]).write_bytes(data)
        photos[n] = {"src": url, "original": info["source"], "author": info["artist"], "license": info["license"],
                     "licenseUrl": info["licenseUrl"], "modifications": "Resized and converted to WebP"}
    if publish:
        entry["photos"] = photos
        write(path, lines, i, key, entry)
        publish_city.bump_cache(Path(preview) / "index.html", "food-catalog.js")


def check_sources(preview, key):
    _, _, _, entry = read(preview, key)
    bad = []
    for dish, links in zip([d for g in entry["groups"] for d in g], entry.get("sources") or []):
        for url in links or []:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=30) as r:
                    status = r.status
            except Exception as exc:  # 404, DNS, timeout
                status = getattr(exc, "code", type(exc).__name__)
            print(status, dish, url)
            if status != 200:
                bad.append(url)
    if bad:
        raise ValueError(f"{len(bad)} source link(s) do not answer: " + " ".join(bad))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["photos", "sources"])
    p.add_argument("--key", required=True)
    p.add_argument("--photo", action="append", default=[], help='"Dish=Commons or Flickr page"')
    p.add_argument("--preview", default="preview")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.mode == "photos":
            pairs = [x.split("=", 1) for x in a.photo]
            if not pairs or any(len(x) != 2 for x in pairs):
                raise ValueError('Give --photo "Dish=page"')
            set_photos(a.preview, a.key, pairs, a.publish)
        else:
            check_sources(a.preview, a.key)
    except (ValueError, OSError, KeyError) as exc:
        print("Not applied:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
