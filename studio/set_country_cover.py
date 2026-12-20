"""Use a free-licensed Flickr or Wikimedia Commons photo as the cover of a country published by the city bot.

    python studio/set_country_cover.py --key "cz|Praga" --flickr https://www.flickr.com/photos/USER/ID            # check only
    python studio/set_country_cover.py --key "cz|Praga" --flickr https://www.flickr.com/photos/USER/ID --publish  # apply

Title, author, license and image come from Flickr's public oEmbed answer or from the Commons
file's own metadata (--flickr accepts both kinds of page). Only CC BY, CC BY-SA, CC0 and Public
Domain Mark photos are accepted; anything else is refused.
"""
import argparse
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import publish_city

FREE = re.compile(r"https?://creativecommons\.org/(?:licenses/(?:by|by-sa)/\d\.\d|publicdomain/(?:zero/1\.0|mark/1\.0))(?:/(?:deed\.\w+)?)?$")
COMMONS = re.compile(r"https://commons\.wikimedia\.org/wiki/(File:[^?#]+)$")
PHOTO = re.compile(r"https://(?:www\.)?flickr\.com/photos/[\w@-]+/\d+/?$")
USER_AGENT = "ArchiSpotterCityBot/1.0 (travel guide prototype)"
MAX_SIDE = 1400


def fetch(url, limit=15_000_000, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(limit)
        except urllib.error.HTTPError as error:
            # Wikimedia answers 429 when too many images are asked in a short time: wait and try again.
            if error.code != 429 or attempt == tries - 1:
                raise
            wait = error.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 90) if wait.isdigit() else 20 * (attempt + 1))


def commons_info(page, get=fetch):
    title = urllib.parse.unquote(COMMONS.fullmatch(page)[1]).replace("_", " ")
    query = urllib.parse.urlencode({"action": "query", "format": "json", "titles": title, "prop": "imageinfo",
                                    "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1920})
    pages = json.loads(get("https://commons.wikimedia.org/w/api.php?" + query))["query"]["pages"]
    info = next(iter(pages.values()))["imageinfo"][0]
    meta = {k: re.sub(r"<[^>]+>", "", str(v.get("value", ""))).strip() for k, v in info.get("extmetadata", {}).items()}
    out = {"title": title, "artist": re.sub(r"\s+", " ", meta.get("Artist", "")), "license": meta.get("LicenseShortName", ""),
           "licenseUrl": meta.get("LicenseUrl", "").replace("http://", "https://"), "source": page,
           "image": info.get("thumburl") or info.get("url", ""), "width": int(info.get("width") or 0),
           "height": int(info.get("height") or 0)}
    if meta.get("Restrictions"):
        raise ValueError(f"The file has restrictions: {meta['Restrictions']}")
    if not FREE.match(out["licenseUrl"]):
        raise ValueError(f"License is not free enough to publish: {out['license'] or 'none'} {out['licenseUrl']}")
    if not out["artist"] or not out["image"].startswith("https://"):
        raise ValueError("Commons did not return an author or an image")
    return out


def photo_info(page, get=fetch):
    return commons_info(page, get) if COMMONS.fullmatch(page) else flickr_info(page, get)


def flickr_info(page, get=fetch):
    if not PHOTO.fullmatch(page):
        raise ValueError("Not a Flickr photo page URL")
    query = urllib.parse.urlencode({"url": page, "format": "json", "maxwidth": 2048})
    data = json.loads(get("https://www.flickr.com/services/oembed/?" + query))
    license_url = str(data.get("license_url") or "").strip()
    info = {"title": str(data.get("title") or "").strip(), "artist": str(data.get("author_name") or "").strip(),
            "license": str(data.get("license") or "").strip(), "licenseUrl": license_url, "source": page.rstrip("/"),
            "image": str(data.get("url") or ""), "width": int(data.get("width") or 0), "height": int(data.get("height") or 0)}
    if not FREE.match(license_url):
        raise ValueError(f"License is not free enough to publish: {info['license'] or 'none'} {license_url}")
    if not info["artist"] or not info["image"].startswith("https://"):
        raise ValueError("Flickr did not return an author or an image")
    return info


def to_webp(data):
    from PIL import Image
    from PIL import ImageOps
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))  # upright; EXIF (GPS included) is not kept
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.convert("RGB").save(out, "WEBP", quality=86)
    return out.getvalue()


def apply(key, info, preview, image_bytes):
    preview = Path(preview)
    catalog = preview / "assets" / "data" / "monument-catalog.js"
    marker = publish_city.MONUMENT_PREFIX + json.dumps(key, ensure_ascii=False).replace('"', "'") + "]="
    line = next((l for l in catalog.read_text(encoding="utf-8").splitlines() if marker in l), None)
    if not line or not line.startswith(publish_city.BOT_MARK):
        raise ValueError(f"{key} is not a city-bot country in monument-catalog.js")
    entry = json.loads(line.split(marker, 1)[1].rstrip().rstrip(";"))
    code = key.split("|")[0]
    entry["countryPhoto"] = {"url": f"./assets/images/countries/{code}.webp", "source": info["source"],
                             "artist": info["artist"], "license": info["license"], "licenseUrl": info["licenseUrl"],
                             "modifications": "Resized and converted to WebP"}
    folder = preview / "assets" / "images" / "countries"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{code}.webp").write_bytes(image_bytes)
    catalog.write_text(publish_city.write_line(catalog, publish_city.MONUMENT_PREFIX, key, entry, True), encoding="utf-8")
    publish_city.bump_cache(preview / "index.html", "monument-catalog.js")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--key", required=True)
    p.add_argument("--flickr", required=True)
    p.add_argument("--preview", default="preview")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args(argv)
    try:
        info = photo_info(a.flickr.strip())
        print(json.dumps({k: v for k, v in info.items() if k != "image"}, ensure_ascii=False, indent=1))
        if a.publish:
            data = to_webp(fetch(info["image"]))
            if data[:4] != b"RIFF":
                raise ValueError("Conversion failed")
            apply(a.key, info, a.preview, data)
            print("Cover set for", a.key)
    except (ValueError, OSError, KeyError) as exc:
        print("Not applied:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
