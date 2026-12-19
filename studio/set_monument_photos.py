"""Replace the Commons/Flickr photos of a city-bot monument, or of a hand-added one (key "<country>|<City>|manual",
in preview/assets/data/manual-monuments.js), with free-licensed Commons or Flickr photos.

    python studio/set_monument_photos.py --key "it|Siracusa" --monument "Teatro Greco di Siracusa" \\
        --photo https://commons.wikimedia.org/wiki/File:A.jpg --photo https://commons.wikimedia.org/wiki/File:B.jpg [--publish]

    python studio/set_monument_photos.py --key "it|Roma|manual" --monument "Arco de Constantino" \
        --photo https://commons.wikimedia.org/wiki/File:C.jpg --publish

Our own photos are not set here: studio/own_photos.py keeps them apart, so they survive a republish.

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
MANUAL = "manual-monuments.js"
MANUAL_MARK = "/*manual*/"


def loose(text):
    """Compare names ignoring case, accents and punctuation."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def target(preview, key):
    """The catalog file holding `key` and the mark its line starts with."""
    data = Path(preview) / "assets" / "data"
    if key.endswith("|manual"):
        return data / MANUAL, MANUAL_MARK
    return data / "monument-catalog.js", publish_city.BOT_MARK


def marker(key):
    return publish_city.MONUMENT_PREFIX + json.dumps(key, ensure_ascii=False).replace('"', "'") + "]="


def read_entry(catalog, key, mark=publish_city.BOT_MARK):
    line = next((l for l in catalog.read_text(encoding="utf-8").splitlines() if marker(key) in l), None)
    if not line or not line.startswith(mark):
        raise ValueError(f"{key} is not a {'hand-added' if mark == MANUAL_MARK else 'city-bot'} city in {catalog.name}")
    return json.loads(line.split(marker(key), 1)[1].rstrip().rstrip(";"))


def write_entry(catalog, key, entry, mark):
    lines = catalog.read_text(encoding="utf-8").rstrip("\n").split("\n")
    found = [i for i, l in enumerate(lines) if marker(key) in l and l.startswith(mark)]
    if len(found) != 1:
        raise ValueError(f"{key} must appear once in {catalog.name}")
    lines[found[0]] = mark + marker(key) + json.dumps(entry, ensure_ascii=False) + ";"
    catalog.write_text("\n".join(lines) + "\n", encoding="utf-8")


def bot_entry(catalog, key):
    return read_entry(catalog, key)


def apply(key, monument, infos, preview, images):
    """infos and images: one per photo, the main one first."""
    if not 1 <= len(infos) <= MAX_PHOTOS or len(infos) != len(images):
        raise ValueError(f"Give 1 or {MAX_PHOTOS} photos")
    preview = Path(preview)
    catalog, mark = target(preview, key)
    entry = read_entry(catalog, key, mark)
    items = entry.get("monuments", [])
    index = next((n for n, m in enumerate(items) if loose(monument) in {loose(x) for x in m["names"]}), None)
    if index is None:
        raise ValueError(f"No monument called {monument!r}; there are: " + ", ".join(m["names"][0] for m in items))
    old = items[index].get("photos") or []
    if old:
        folder = old[0]["url"].rsplit("/", 1)[0]  # ./assets/images/monuments/<slug>
    else:  # a hand-added monument without photos yet
        folder = "./assets/images/monuments/manual/" + "-".join(loose(entry["city"][0]).split())
    (preview / folder[2:]).mkdir(parents=True, exist_ok=True)
    if infos[0] == "keep":  # keep the current main photo
        if not old:
            raise ValueError("There is no main photo to keep")
        infos = [{k: old[0][k] for k in ("source", "artist", "license", "licenseUrl")}] + list(infos[1:])
        images = [(preview / old[0]["url"][2:]).read_bytes()] + list(images[1:])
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
    write_entry(catalog, key, entry, mark)
    publish_city.bump_cache(preview / "index.html", catalog.name)
    return items[index]["names"][0]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--key", required=True)
    p.add_argument("--monument", required=True)
    p.add_argument("--photo", action="append", default=[], help="Commons or Flickr page (license checked)")
    p.add_argument("--keep-main", action="store_true", help="Keep the current main photo; the others follow it")
    p.add_argument("--preview", default="preview")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args(argv)
    try:
        infos = [photo_info(u.strip()) for u in a.photo]
        for info in infos:
            print(json.dumps({k: v for k, v in info.items() if k != "image"}, ensure_ascii=False))
        if a.publish:
            images = [to_webp(fetch(i["image"])) for i in infos]
            if a.keep_main:
                infos, images = ["keep"] + infos, [b""] + images
            name = apply(a.key, a.monument, infos, a.preview, images)
            print("Photos set for", name)
    except (ValueError, OSError, KeyError) as exc:
        print("Not applied:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
