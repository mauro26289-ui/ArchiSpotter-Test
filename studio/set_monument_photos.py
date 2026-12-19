"""Replace the photos of a monument published by the city bot with free-licensed Commons or Flickr photos.

    python studio/set_monument_photos.py --key "it|Siracusa" --monument "Teatro Greco di Siracusa" \\
        --photo https://commons.wikimedia.org/wiki/File:A.jpg --photo https://commons.wikimedia.org/wiki/File:B.jpg [--publish]

The monument is found by any of its names. Each photo's license is checked the same way as a
country cover (CC BY, CC BY-SA, CC0, Public Domain Mark); the first photo is the main one.
"""
import argparse
import json
import sys
from pathlib import Path

import unicodedata

import publish_city
from set_country_cover import fetch, photo_info, to_webp

MAX_PHOTOS = 2


def loose(text):
    """Compare names ignoring case, accents and punctuation."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def bot_entry(catalog, key):
    marker = publish_city.MONUMENT_PREFIX + json.dumps(key, ensure_ascii=False).replace('"', "'") + "]="
    line = next((l for l in catalog.read_text(encoding="utf-8").splitlines() if marker in l), None)
    if not line or not line.startswith(publish_city.BOT_MARK):
        raise ValueError(f"{key} is not a city-bot city in monument-catalog.js")
    return json.loads(line.split(marker, 1)[1].rstrip().rstrip(";"))


def apply(key, monument, infos, preview, images):
    """infos and images: one per photo, the main one first."""
    if not 1 <= len(infos) <= MAX_PHOTOS or len(infos) != len(images):
        raise ValueError(f"Give 1 or {MAX_PHOTOS} photos")
    preview = Path(preview)
    catalog = preview / "assets" / "data" / "monument-catalog.js"
    entry = bot_entry(catalog, key)
    items = entry.get("monuments", [])
    index = next((n for n, m in enumerate(items) if loose(monument) in {loose(x) for x in m["names"]}), None)
    if index is None:
        raise ValueError(f"No monument called {monument!r}; there are: " + ", ".join(m["names"][0] for m in items))
    old = items[index]["photos"]
    folder = old[0]["url"].rsplit("/", 1)[0]  # ./assets/images/monuments/<slug>
    photos = []
    for k, (info, data) in enumerate(zip(infos, images), 1):
        if data[:4] != b"RIFF":
            raise ValueError("Conversion failed")
        url = f"{folder}/{index + 1}-{k}.webp"
        (preview / url[2:]).write_bytes(data)
        photos.append({"url": url, "source": info["source"], "artist": info["artist"], "license": info["license"],
                       "licenseUrl": info["licenseUrl"], "modifications": "Resized and converted to WebP"})
    for p in old[len(photos):]:  # fewer photos than before: drop the extra file
        (preview / p["url"][2:]).unlink(missing_ok=True)
    items[index]["photos"] = photos
    catalog.write_text(publish_city.write_line(catalog, publish_city.MONUMENT_PREFIX, key, entry, True), encoding="utf-8")
    publish_city.bump_cache(preview / "index.html", "monument-catalog.js")
    return items[index]["names"][0]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--key", required=True)
    p.add_argument("--monument", required=True)
    p.add_argument("--photo", action="append", required=True)
    p.add_argument("--preview", default="preview")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args(argv)
    try:
        infos = [photo_info(u.strip()) for u in a.photo]
        for info in infos:
            print(json.dumps({k: v for k, v in info.items() if k != "image"}, ensure_ascii=False))
        if a.publish:
            name = apply(a.key, a.monument, infos, a.preview, [to_webp(fetch(i["image"])) for i in infos])
            print("Photos set for", name)
    except (ValueError, OSError, KeyError) as exc:
        print("Not applied:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
