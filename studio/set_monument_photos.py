"""Replace the photos of a monument with free-licensed Commons or Flickr photos.

    python studio/set_monument_photos.py --key "it|Siracusa" --monument "Teatro Greco di Siracusa" \\
        --photo https://commons.wikimedia.org/wiki/File:A.jpg --photo https://commons.wikimedia.org/wiki/File:B.jpg [--publish]

The city is found by its key (country|City in Spanish; a final "|manual" is accepted and ignored) in content/,
the monument by any of its names. Each photo's license is checked the same way as a country cover (CC BY,
CC BY-SA, CC0, Public Domain Mark); the first photo is the main one. Files are saved as
assets/images/monuments/<folder>/<monument id>-<n>.webp and the photos the monument no longer uses are deleted.

Our own photos are not set here: studio/own_photos.py keeps them apart (ownPhotos), so they survive.
"""
import argparse
import json
import sys
from pathlib import Path

import content_store
from set_country_cover import fetch, photo_info, to_webp

MAX_PHOTOS = 2
loose = content_store.loose


def apply(key, monument, infos, preview, images):
    """infos and images: one per photo, the main one first ("keep" as first info keeps the current main photo)."""
    if not 1 <= len(infos) <= MAX_PHOTOS or len(infos) != len(images):
        raise ValueError(f"Give 1 or {MAX_PHOTOS} photos")
    preview = Path(preview)
    city = content_store.read_city(preview, key)
    if city is None:
        raise ValueError(f"{key} has no file in content/")
    item = content_store.find_monument(city, monument)
    if item is None:
        raise ValueError(f"No monument called {monument!r}; there are: " + ", ".join(m["names"]["es"] for m in city.get("monuments", [])))
    old = item.get("photos") or []
    local = [p for p in old if p["url"].startswith("./assets/images/monuments/")]
    if local:
        folder = local[0]["url"].rsplit("/", 1)[0]  # ./assets/images/monuments/<slug>
    else:
        folder = "./assets/images/monuments/manual/" + city["id"].split("/")[1]
    (preview / folder[2:]).mkdir(parents=True, exist_ok=True)
    if infos[0] == "keep":
        if not old:
            raise ValueError("There is no main photo to keep")
        main = old[0]
        infos = list(infos[1:])
        images = list(images[1:])
    else:
        main = None
    photos = [main] if main else []
    for k, (info, data) in enumerate(zip(infos, images), len(photos) + 1):
        if data[:4] != b"RIFF":
            raise ValueError("Conversion failed")
        url = f"{folder}/{item['id']}-{k}.webp"
        if main and url == main["url"]:
            url = f"{folder}/{item['id']}-{k}b.webp"
        (preview / url[2:]).write_bytes(data)
        photos.append({"url": url, "source": info["source"], "artist": info["artist"], "license": info["license"],
                       "licenseUrl": info["licenseUrl"], "modifications": "Resized and converted to WebP"})
    item["photos"] = photos
    content_store.write_city(preview, city)
    used = content_store.local_files(preview)
    for p in old:  # files of the old photos nobody uses any more
        if p["url"].startswith("./assets/images/") and p["url"] not in used:
            (preview / p["url"][2:]).unlink(missing_ok=True)
    content_store.rebuild(preview)
    return item["names"]["es"]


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
