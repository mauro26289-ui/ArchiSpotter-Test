"""Contact sheet of free-licensed Wikimedia Commons photos for a search, to choose a photo by eye.

    python studio/photo_candidates.py "Teatro Greco Siracusa" --out candidates/teatro

Writes <out>.jpg (numbered thumbnails) and <out>.json (number, Commons page, author, license, size).
Only CC BY, CC BY-SA, CC0 and Public Domain Mark files without restrictions, landscape, at least
1600 px wide.
"""
import argparse
import io
import json
import re
import urllib.parse
from pathlib import Path

from set_country_cover import FREE, fetch

THUMB = 360
COLUMNS = 4


def search(query, limit=40, get=fetch):
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": limit,
        "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata",
        "iiurlwidth": THUMB * 2})
    pages = json.loads(get("https://commons.wikimedia.org/w/api.php?" + params)).get("query", {}).get("pages", {})
    out = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = {k: re.sub(r"<[^>]+>", "", str(v.get("value", ""))).strip() for k, v in info.get("extmetadata", {}).items()}
        license_url = meta.get("LicenseUrl", "").replace("http://", "https://")
        width, height = int(info.get("width") or 0), int(info.get("height") or 0)
        if not FREE.match(license_url) or meta.get("Restrictions") or width < 1600 or width < height * 1.2:
            continue
        out.append({"page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
                    "title": page["title"], "artist": re.sub(r"\s+", " ", meta.get("Artist", ""))[:80],
                    "license": meta.get("LicenseShortName", ""), "size": [width, height], "thumb": info.get("thumburl", "")})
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
    a = p.parse_args(argv)
    items = []
    for query in a.query:
        for item in search(query):
            if item["page"] not in {i["page"] for i in items}:
                items.append(item)
    items = items[:32]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet(items).save(out.with_suffix(".jpg"), quality=82)
    out.with_suffix(".json").write_text(json.dumps([{"n": n + 1, **i} for n, i in enumerate(items)],
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(items), "candidates")


if __name__ == "__main__":
    main()
