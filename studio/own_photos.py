"""Add a photo taken by ArchiSpotter itself to any monument of the app (hand-written or city-bot).

    python studio/own_photos.py --monument "Coliseo" --file foto.jpg --at 1
    python studio/own_photos.py --monument "Arco del Triunfo" --file foto.jpg --at 2 --blur 215,1488,335,1530

Own photos live in preview/assets/data/own-photos.js and preview/assets/images/monuments/own/, apart
from the city bot's catalog, so republishing a city never drops them. assets/js/own-photos.js puts
each one into the monument's gallery at position `at` (0 = main photo). The image is turned upright,
resized and saved as WebP without EXIF (no GPS, no camera data); --blur hides areas such as number
plates or faces (pixel box x0,y0,x1,y1 of the original image).
"""
import argparse
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

import publish_city

DATA = Path("assets/data/own-photos.js")
FOLDER = "assets/images/monuments/own"
PREFIX = "window.ArchiSpotterOwnPhotos="
HEADER = ("/* Photos taken by ArchiSpotter itself, added with studio/own_photos.py. Kept apart from the city bot's\n"
          "   catalog so republishing a city never drops them; at = position in the gallery (0 = main photo). */\n")
MAX_SIDE = 1600
ARTIST = "ArchiSpotter"


def slug(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def read(preview):
    path = Path(preview) / DATA
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    return json.loads(text.split(PREFIX, 1)[1].strip().rstrip(";"))


def write(preview, photos):
    path = Path(preview) / DATA
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + PREFIX + json.dumps(photos, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")


def to_webp(data, blur=()):
    from PIL import Image, ImageFilter, ImageOps
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    for box in blur:
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
            raise ValueError(f"Blur box {box} is outside the {image.width}x{image.height} image")
        area = image.crop(box)
        radius = max(8, min(x1 - x0, y1 - y0) // 3)
        image.paste(area.filter(ImageFilter.GaussianBlur(radius)), box[:2])
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.save(out, "WEBP", quality=84)  # a fresh file: no EXIF, GPS or camera data is written
    return out.getvalue()


def add(preview, monument, image, at):
    """Store the WebP `image` as the next own photo of `monument`, shown at gallery position `at`."""
    if image[:4] != b"RIFF":
        raise ValueError("Conversion failed")
    if not isinstance(at, int) or at < 0:
        raise ValueError("at must be 0 or more")
    preview = Path(preview)
    photos = read(preview)
    entries = photos.setdefault(monument, [])
    base = slug(monument)
    used = {e["url"] for entries_ in photos.values() for e in entries_}
    n = 1
    while f"./{FOLDER}/{base}-{n}.webp" in used or (preview / FOLDER / f"{base}-{n}.webp").exists():
        n += 1
    url = f"./{FOLDER}/{base}-{n}.webp"
    (preview / FOLDER).mkdir(parents=True, exist_ok=True)
    (preview / url[2:]).write_bytes(image)
    entries.append({"url": url, "artist": ARTIST, "at": at})
    write(preview, photos)
    publish_city.bump_cache(preview / "index.html", DATA.name)  # phones fetch the new list
    return url


def box(text):
    parts = [int(p) for p in text.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("use x0,y0,x1,y1")
    return tuple(parts)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--monument", required=True, help="The monument's Spanish name, as the app shows it")
    p.add_argument("--file", required=True)
    p.add_argument("--at", type=int, required=True, help="Gallery position, 0 = main photo")
    p.add_argument("--blur", type=box, action="append", default=[], metavar="X0,Y0,X1,Y1")
    p.add_argument("--preview", default="preview")
    a = p.parse_args(argv)
    try:
        url = add(a.preview, a.monument, to_webp(Path(a.file).read_bytes(), a.blur), a.at)
    except (ValueError, OSError) as exc:
        print("Not added:", exc, file=sys.stderr)
        return 1
    print("Added", url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
