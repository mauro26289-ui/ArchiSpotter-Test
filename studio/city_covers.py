"""Download the city cover photos listed in studio/city-covers.json, crop them to 3:2 and write
preview/assets/images/cities/<slug>.webp plus preview/assets/data/city-covers.js (credits).

    python studio/city_covers.py            # check the licenses only
    python studio/city_covers.py --publish  # download, crop and write

Each entry: {"city": name as in cities.js (Spanish), "page": Commons file page or Flickr photo page,
"focus": 0..1 horizontal point kept when a wide photo is cropped, "artist": optional override}.
Cities not listed keep the cover from cities.js.
"""
import argparse
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

from set_country_cover import fetch, photo_info
from splash_photos import STANDARD_WIDTHS, patient

MANIFEST = Path(__file__).with_name("city-covers.json")
FOLDER = "assets/images/cities"
DATA = "assets/data/city-covers.js"
WIDTH, HEIGHT = 1200, 800
HEADER = ("/* City cover photos with their credits (see assets/js/city-covers.js). Written by\n"
          "   studio/city_covers.py from studio/city-covers.json; do not edit by hand. */\n")


def slug(name):
    plain = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def crop(data, focus=0.5):
    from PIL import Image, ImageOps
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    w, h = image.size
    ratio = WIDTH / HEIGHT
    if w > h * ratio:  # too wide: keep a 3:2 window around the focus point
        width = int(h * ratio)
        left = min(max(int(w * focus - width / 2), 0), w - width)
        image = image.crop((left, 0, left + width, h))
    elif w < h * ratio:  # too tall: keep the middle band, a little above centre
        height = int(w / ratio)
        top = min(max(int(h * 0.45 - height / 2), 0), h - height)
        image = image.crop((0, top, w, top + height))
    if image.width > WIDTH:
        image = image.resize((WIDTH, round(image.height * WIDTH / image.width)), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "WEBP", quality=80)
    return out.getvalue()


def thumb(image, width, height):
    """A standard Wikimedia thumbnail wide enough for the crop (other sizes get HTTP 429)."""
    if "/thumb/" not in image or not width or not height:
        return image
    need = WIDTH * max(1, (width / height) / (WIDTH / HEIGHT))
    size = next((w for w in STANDARD_WIDTHS if w >= need), STANDARD_WIDTHS[-1])
    if size >= width:
        return image
    return re.sub(r"/\d+px-([^/]+)$", lambda m: f"/{size}px-{m.group(1)}", image)


def write_data(preview, covers):
    path = Path(preview) / DATA
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + "window.ArchiSpotterCityCovers=" + json.dumps(covers, ensure_ascii=False, indent=1) + ";\n",
                    encoding="utf-8")


def read_data(preview):
    path = Path(preview) / DATA
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8").split("window.ArchiSpotterCityCovers=", 1)[1].strip().rstrip(";"))


def run(preview, publish, get=None, manifest=MANIFEST):
    get = get or patient(fetch)
    entries = json.loads(Path(manifest).read_text(encoding="utf-8"))
    names = [e.get("city") for e in entries]
    if not all(names) or len(set(names)) != len(names) or not all(e.get("page") for e in entries):
        raise ValueError("Every entry needs a different city and a page")
    done = read_data(preview)
    covers = {}
    for entry in entries:
        city = entry["city"]
        url = f"./{FOLDER}/{slug(city)}.webp"
        old = done.get(city)
        if publish and old and old.get("source") == entry["page"] and (Path(preview) / url[2:]).exists():
            covers[city] = old  # downloaded by an earlier run
            print(f"{city}: kept")
            continue
        try:
            info = photo_info(entry["page"], get)
            print(f"{city}: {entry.get('artist') or info['artist']} · {info['license']}")
            if publish:
                data = get(thumb(info["image"], info["width"], info["height"]))
                target = Path(preview) / url[2:]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(crop(data, float(entry.get("focus", 0.5))))
        except Exception:
            if publish:
                write_data(preview, {**{k: v for k, v in done.items() if k in names}, **covers})
            raise
        covers[city] = {"url": url, "source": entry["page"], "artist": entry.get("artist") or info["artist"],
                        "license": info["license"], "licenseUrl": info["licenseUrl"]}
    if publish:
        keep = {c["url"] for c in covers.values()}
        for stale in (Path(preview) / FOLDER).glob("*.webp"):  # covers taken off the list
            if f"./{FOLDER}/{stale.name}" not in keep:
                stale.unlink()
        write_data(preview, covers)
    return covers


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
