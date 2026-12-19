"""Download the splash photos listed in studio/splash-photos.json, crop them for a phone screen and
write preview/assets/images/splash/NN.webp plus preview/assets/data/splash.js (labels and credits).

    python studio/splash_photos.py            # check the licenses only
    python studio/splash_photos.py --publish  # download, crop and write

Each entry: {"label": [es, en, it], "page": Commons file page or Flickr photo page, "focus": 0..1}
or, for a photo whose license is checked by hand (Unsplash), {"label", "image", "source", "artist",
"license", "licenseUrl", "focus"}, or one of ArchiSpotter's own photos: {"label", "own": "./assets/...webp"}. `focus` is the horizontal point kept when a wide photo is cropped
to the portrait screen (0 = left edge, 0.5 = centre, 1 = right edge).
"""
import argparse
import io
import json
import re
import sys
import time
import urllib.error
from pathlib import Path

from set_country_cover import fetch, photo_info

MANIFEST = Path(__file__).with_name("splash-photos.json")
FOLDER = "assets/images/splash"
DATA = "assets/data/splash.js"
HEIGHT = 1600
RATIO = 0.6  # width / height kept from wide photos: a phone screen with some room to spare
HEADER = ("/* Splash photos, one picked at random each time the app opens (see index.html). Written by\n"
          "   studio/splash_photos.py from studio/splash-photos.json; do not edit by hand. */\n")


def crop(data, focus=0.5):
    from PIL import Image, ImageOps
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    w, h = image.size
    if w > h * RATIO:
        width = int(h * RATIO)
        left = min(max(int(w * focus - width / 2), 0), w - width)
        image = image.crop((left, 0, left + width, h))
    if image.height > HEIGHT:
        image = image.resize((round(image.width * HEIGHT / image.height), HEIGHT), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "WEBP", quality=80)
    return out.getvalue()


STANDARD_WIDTHS = (500, 960, 1280, 1920, 3840)  # Wikimedia serves only these thumbnail sizes to bots


def standard_thumb(image, width, height):
    """Ask Commons for a standard thumbnail tall enough for the screen (other sizes get HTTP 429)."""
    if "/thumb/" not in image or not width or not height:
        return image
    need = HEIGHT * min(width / height, 1 / RATIO) if width > height * RATIO else HEIGHT * width / height
    size = next((w for w in STANDARD_WIDTHS if w >= need), STANDARD_WIDTHS[-1])
    if size >= width:
        return image
    return re.sub(r"/\d+px-([^/]+)$", lambda m: f"/{size}px-{m.group(1)}", image)


def credit(entry, get=fetch):
    if not (isinstance(entry.get("label"), list) and len(entry["label"]) == 3 and all(entry["label"])):
        raise ValueError(f"Entry needs three labels: {entry}")
    if entry.get("own"):  # our own photo, already in the app: credited "Foto: ArchiSpotter"
        return {"image": entry["own"], "source": "", "artist": "ArchiSpotter", "license": "", "licenseUrl": ""}
    if entry.get("page"):
        info = photo_info(entry["page"], get)
        return {"image": standard_thumb(info["image"], info["width"], info["height"]), "source": info["source"],
                "artist": entry.get("artist") or info["artist"],  # an override for authors written as a sentence
                "license": info["license"], "licenseUrl": info["licenseUrl"]}
    if not all(entry.get(k) for k in ("image", "source", "artist", "license")):
        raise ValueError(f"Entry without page needs image, source, artist and license: {entry['label'][0]}")
    return {k: entry.get(k, "") for k in ("image", "source", "artist", "license", "licenseUrl")}


def patient(get, tries=8, wait=30, pause=4):
    """Wikimedia answers 429 to quick series of downloads: pause between requests and wait on refusals."""
    def fetch_slowly(url):
        for attempt in range(tries):
            time.sleep(pause)
            try:
                return get(url)
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                    raise
                print(f"HTTP {exc.code}, waiting", file=sys.stderr)
                time.sleep(wait * (attempt + 1))
    return fetch_slowly


def write_data(preview, photos):
    path = Path(preview) / DATA
    path.write_text(HEADER + "window.ArchiSpotterSplash=" + json.dumps(photos, ensure_ascii=False, indent=1) + ";\n",
                    encoding="utf-8")


def read_data(preview):
    path = Path(preview) / DATA
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8").split("window.ArchiSpotterSplash=", 1)[1].strip().rstrip(";"))


def run(preview, publish, get=None, manifest=MANIFEST):
    get = get or patient(fetch)
    entries = json.loads(Path(manifest).read_text(encoding="utf-8"))
    done = {(p["url"], p["source"] or p.get("own", "")): p for p in read_data(preview)}
    photos = []
    for n, entry in enumerate(entries, 1):
        url = f"./{FOLDER}/{n:02d}.webp"
        key = (url, entry.get("page") or entry.get("source") or "")
        if publish and key in done and (Path(preview) / url[2:]).exists() and not entry.get("own"):
            photos.append(dict(done[key], label=entry["label"]))  # downloaded by an earlier run
            print(f"{n:02d} {entry['label'][0]}: kept")
            continue
        try:
            info = credit(entry, get)
        except Exception:
            if publish:
                write_data(preview, photos)  # keep what is done, so a new run continues from here
            raise
        print(f"{n:02d} {entry['label'][0]}: {info['artist']} · {info['license']}")
        if not publish:
            continue
        target = Path(preview) / url[2:]
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = (Path(preview) / info["image"][2:]).read_bytes() if entry.get("own") else get(info["image"])
        except Exception:
            write_data(preview, photos)
            raise
        target.write_bytes(crop(data, float(entry.get("focus", 0.5))))
        photos.append({"url": url, "label": entry["label"], "source": info["source"], "artist": info["artist"],
                       "license": info["license"], "licenseUrl": info["licenseUrl"]})
    if publish:
        for old in (Path(preview) / FOLDER).glob("*.webp"):  # photos taken off the list
            if f"./{FOLDER}/{old.name}" not in {p["url"] for p in photos}:
                old.unlink()
        write_data(preview, photos)
    return photos


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--preview", default="preview")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args(argv)
    try:
        run(a.preview, a.publish)
    except (ValueError, OSError, KeyError) as exc:
        print("Not done:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
