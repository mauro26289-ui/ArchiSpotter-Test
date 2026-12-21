"""Add a photo taken by Dimmi itself to any monument of the app (hand-written or city-bot).

    python studio/own_photos.py --monument "Coliseo" --file foto.jpg --at 1
    python studio/own_photos.py --monument "Arco del Triunfo" --file foto.jpg --at 2 --blur 215,1488,335,1530

Own photos are listed in the monument's "ownPhotos" in content/ (files in preview/assets/images/monuments/own/),
apart from its other photos, so republishing a city never drops them. assets/js/own-photos.js puts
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

import content_store

FOLDER = "assets/images/monuments/own"
MAX_SIDE = 1600
ARTIST = "Dimmi"


def slug(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def read(preview):
    """{monument's Spanish name: [own photos]} for every monument that has some."""
    return {m["names"]["es"]: m["ownPhotos"] for _, c in content_store.cities(preview)
            for m in c.get("monuments", []) if m.get("ownPhotos")}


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
    found = [(c, m) for _, c in content_store.cities(preview) for m in c.get("monuments", []) if m["names"]["es"] == monument]
    if len(found) != 1:
        raise ValueError(f"No monument called {monument!r} (use its Spanish name, as the app shows it)")
    city, item = found[0]
    used = {e["url"] for entries in read(preview).values() for e in entries}
    base = slug(monument)
    n = 1
    while f"./{FOLDER}/{base}-{n}.webp" in used or (preview / FOLDER / f"{base}-{n}.webp").exists():
        n += 1
    url = f"./{FOLDER}/{base}-{n}.webp"
    (preview / FOLDER).mkdir(parents=True, exist_ok=True)
    (preview / url[2:]).write_bytes(image)
    item.setdefault("ownPhotos", []).append({"url": url, "artist": ARTIST, "at": at})
    content_store.write_city(preview, city)
    content_store.rebuild(preview)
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
