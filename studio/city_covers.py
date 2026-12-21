"""Download the city cover photos listed in studio/city-covers.json, crop them to 3:2 and write
preview/assets/images/cities/<slug>.webp; the credits go to the city's "cover" in content/.

    python studio/city_covers.py            # check the licenses only
    python studio/city_covers.py --publish  # download, crop and write

Each entry: {"city": the city's Spanish name, "page": Commons file page or Flickr photo page,
"focus": 0..1 horizontal point kept when a wide photo is cropped, "artist": optional override}.
Cities not listed keep their list photo (listPhoto). An entry with "country" (a country code such as "it")
in place of "city" sets the photo of that country's card on the home screen
(preview/assets/images/countries/<code>.webp, credits in the country's "cover" in content/countries.json).
"""
import argparse
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

import content_store
from set_country_cover import fetch, photo_info
from splash_photos import STANDARD_WIDTHS, patient

MANIFEST = Path(__file__).with_name("city-covers.json")
FOLDER = "assets/images/cities"
COUNTRY_FOLDER = "assets/images/countries"
WIDTH, HEIGHT = 1200, 800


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


def write_data(preview, covers, countries=None):
    """Store the covers in content/: "cover" of each city (by Spanish name) and of each country (by code).
    Cities and countries not listed lose their cover."""
    countries = countries or {}
    for path, city in content_store.cities(preview):
        cover = covers.get(city["names"]["es"])
        if cover != city.get("cover"):
            if cover:
                city["cover"] = cover
            else:
                city.pop("cover", None)
            content_store.save(path, city)
    known = {city["names"]["es"] for _, city in content_store.cities(preview)}
    missing = [name for name in covers if name not in known]
    if missing:
        raise ValueError("No city in content/ called: " + ", ".join(missing))
    data = content_store.read_countries(preview)
    for country in data["countries"]:
        if countries.get(country["code"]):
            country["cover"] = countries[country["code"]]
        else:
            country.pop("cover", None)
    content_store.write_countries(preview, data)
    content_store.rebuild(preview)


def _read(preview):
    cities = {c["names"]["es"]: c["cover"] for _, c in content_store.cities(preview) if c.get("cover")}
    countries = {c["code"]: c["cover"] for c in content_store.read_countries(preview)["countries"] if c.get("cover")}
    return cities, countries


def read_data(preview):
    return _read(preview)[0]


def read_countries(preview):
    return _read(preview)[1]


def run(preview, publish, get=None, manifest=MANIFEST):
    get = get or patient(fetch)
    entries = json.loads(Path(manifest).read_text(encoding="utf-8"))
    names = [e.get("city") or ("country:" + str(e.get("country") or "")) for e in entries]
    countries_ok = all(re.fullmatch(r"[a-z]{2}", str(e["country"])) for e in entries if "country" in e)
    if (not all(n and n != "country:" for n in names) or len(set(names)) != len(names) or not countries_ok
            or any("city" in e and "country" in e for e in entries) or not all(e.get("page") for e in entries)):
        raise ValueError("Every entry needs a different city (or country code) and a page")
    done_cities, done_countries = _read(preview)
    done = {**done_cities, **{"country:" + k: v for k, v in done_countries.items()}}
    covers = {}
    countries = {}
    for entry in entries:
        city = entry.get("city") or "country:" + entry["country"]
        url = f"./{FOLDER}/{slug(city)}.webp" if "city" in entry else f"./{COUNTRY_FOLDER}/{entry['country']}.webp"
        old = done.get(city)
        if publish and old and old.get("source") == entry["page"] and (Path(preview) / url[2:]).exists():
            (covers if "city" in entry else countries)[city.replace("country:", "")] = old  # downloaded earlier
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
                write_data(preview, {**{k: v for k, v in done_cities.items() if k in names}, **covers},
                           {**{k: v for k, v in done_countries.items() if "country:" + k in names}, **countries})
            raise
        (covers if "city" in entry else countries)[city.replace("country:", "")] = {"url": url, "source": entry["page"], "artist": entry.get("artist") or info["artist"],
                        "license": info["license"], "licenseUrl": info["licenseUrl"]}
    if publish:
        keep = {c["url"] for c in covers.values()}
        for stale in (Path(preview) / FOLDER).glob("*.webp"):  # covers taken off the list
            if f"./{FOLDER}/{stale.name}" not in keep:
                stale.unlink()
        for code, old in done_countries.items():  # country photos taken off the list (bot countries' own stay)
            if code not in countries and (Path(preview) / old["url"][2:]).exists():
                (Path(preview) / old["url"][2:]).unlink()
        write_data(preview, covers, countries)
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
