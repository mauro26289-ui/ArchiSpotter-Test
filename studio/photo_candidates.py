"""Contact sheet of free-licensed Wikimedia Commons photos for a search, to choose a photo by eye.

    python studio/photo_candidates.py "Teatro Greco Siracusa" --out candidates/teatro
    python studio/photo_candidates.py https://example.org/photo.jpg --out candidates/look   # an image URL is shown as is

Writes <out>.jpg (numbered thumbnails) and <out>.json (number, Commons page, author, license, size).
Only CC BY, CC BY-SA, CC0 and Public Domain Mark files without restrictions, landscape, at least
1600 px wide.
"""
import argparse
import io
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

from set_country_cover import FREE, fetch

THUMB = 360
COLUMNS = 4


def api(params, get=fetch, tries=4, wait=5):
    """Commons answers busy or rate-limited clients with an error instead of results: wait and ask again."""
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"format": "json", **params})
    for attempt in range(tries):
        try:
            data = json.loads(get(url))
        except OSError as exc:  # HTTP 429/5xx and network errors
            data = {"error": {"info": str(exc)}}
        if "error" not in data:
            return data
        print("Commons:", data["error"].get("info", data["error"]), "- retrying", file=sys.stderr)
        time.sleep(wait * (attempt + 1))
    return {}


def gps(meta):
    """Where the photo was taken, when the file says: a hint for placing the monument on the map."""
    try:
        return {"gps": [round(float(meta["GPSLatitude"]), 5), round(float(meta["GPSLongitude"]), 5)]}
    except (KeyError, ValueError):
        return {}


def search(query, limit=50, get=fetch, skipped=None, portrait=False):
    """Free, large files for a search (landscape only unless `portrait`), in Commons' ranking. Image details are asked in small
    batches: with thumbnails, one big request returns details for only a few files."""
    skipped = skipped if skipped is not None else {}
    hits = api({"action": "query", "list": "search", "srnamespace": 6, "srlimit": limit,
                "srsearch": f"{query} filetype:bitmap"}, get).get("query", {}).get("search", [])
    titles = [h["title"] for h in hits]
    out = []
    for start in range(0, len(titles), 10):
        batch = titles[start:start + 10]
        pages = api({"action": "query", "titles": "|".join(batch), "prop": "imageinfo",
                     "iiprop": "url|size|extmetadata", "iiurlwidth": THUMB * 2}, get).get("query", {}).get("pages", {})
        by_title = {p.get("title"): p for p in pages.values()}
        for title in batch:
            info = ((by_title.get(title) or {}).get("imageinfo") or [{}])[0]
            meta = {k: re.sub(r"<[^>]+>", "", str(v.get("value", ""))).strip() for k, v in info.get("extmetadata", {}).items()}
            license_url = meta.get("LicenseUrl", "").replace("http://", "https://")
            width, height = int(info.get("width") or 0), int(info.get("height") or 0)
            reason = ("no details" if not info else "license" if not FREE.match(license_url) or meta.get("Restrictions")
                      else "small" if max(width, height) < 1400 or min(width, height) < 900 or (not portrait and width < 1400)
                      else "portrait" if not portrait and width < height * 1.15 else "")
            if reason:
                skipped[reason] = skipped.get(reason, 0) + 1
                continue
            out.append({"page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"), safe=":"),
                        "title": title, "artist": re.sub(r"\s+", " ", meta.get("Artist", ""))[:80],
                        "license": meta.get("LicenseShortName", ""), "size": [width, height],
                        "thumb": info.get("thumburl", ""), **gps(meta)})
    return out


def sheet(items, get=fetch):
    from PIL import Image, ImageDraw
    rows = (len(items) + COLUMNS - 1) // COLUMNS
    w, h = THUMB, int(THUMB * 0.66)
    canvas = Image.new("RGB", (COLUMNS * (w + 8), rows * (h + 8)), "white")
    draw = ImageDraw.Draw(canvas)
    for n, item in enumerate(items):
        x, y = (n % COLUMNS) * (w + 8), (n // COLUMNS) * (h + 8)
        try:
            image = Image.open(io.BytesIO(get(item["thumb"])))
            image.thumbnail((w, h))
            canvas.paste(image.convert("RGB"), (x, y))
        except Exception as exc:  # a missing thumbnail leaves an empty cell
            item["error"] = type(exc).__name__
        draw.rectangle([x, y, x + 34, y + 24], fill="black")
        draw.text((x + 6, y + 5), str(n + 1), fill="white")
    return canvas


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("query", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--portrait", action="store_true", help="Also accept upright photos (towers, facades)")
    a = p.parse_args(argv)
    items, skipped = [], {}
    searches = [q for q in a.query if not q.startswith("https://")]
    share = -(-32 // max(1, len(searches)))  # several searches share the sheet evenly
    for query in a.query:
        if query.startswith("https://"):  # an image to look at as it is, e.g. the photo in use now
            items.append({"page": query, "title": query, "artist": "", "license": "", "size": [0, 0], "thumb": query})
            continue
        added = 0
        for item in search(query, skipped=skipped, portrait=a.portrait):
            if added < share and item["page"] not in {i["page"] for i in items}:
                items.append(item)
                added += 1
    items = items[:32]
    if not items:
        raise SystemExit(f"No free photo found; skipped: {skipped}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet(items).save(out.with_suffix(".jpg"), quality=82)
    out.with_suffix(".json").write_text(json.dumps([{"n": n + 1, **i} for n, i in enumerate(items)],
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(items), "candidates; skipped:", skipped)


if __name__ == "__main__":
    main()
