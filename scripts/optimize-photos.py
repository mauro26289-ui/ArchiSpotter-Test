#!/usr/bin/env python3
"""Makes the app's own photos light enough for a phone: any photo under preview/assets/photos or
preview/assets/images whose longest side is over 1600 px, or that weighs over 450 KB (700 KB for a WebP, which is not compressed twice for little), is resized to at most
1600 px and saved as WebP (quality 80), without its metadata (EXIF, GPS). A photo is only replaced when the new
file saves at least 15 %. A JPEG or PNG becomes a .webp with the same name: every reference to it in content/
and in the app's own files is updated, and the old file deleted. Then the app bundle is rebuilt.

Run: python3 scripts/optimize-photos.py [--dry-run]      (needs Pillow; run from the repository root)
The audit (scripts/audit-preview.mjs) fails when a photo over the limit is added, so new photos come through here."""
import io
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
PREVIEW = ROOT / "preview"
FOLDERS = [PREVIEW / "assets" / "photos", PREVIEW / "assets" / "images"]
MAX_SIDE, MAX_BYTES, WEBP_MAX_BYTES, QUALITY, MIN_SAVING = 1600, 450 * 1024, 700 * 1024, 80, 0.15
TYPES = (".jpg", ".jpeg", ".png", ".webp")
# where photos are named: content/ and the app's hand-written files (not the generated bundle)
REFERENCES = [ROOT / "content", PREVIEW / "index.html", PREVIEW / "assets" / "js", PREVIEW / "assets" / "css",
              PREVIEW / "assets" / "data"]


def encode(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)       # keep the orientation the camera recorded, then drop EXIF
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        if max(image.size) > MAX_SIDE:
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "WEBP", quality=QUALITY, method=6)
        return out.getvalue(), image.size


def needs_work(path):
    # a WebP within the size is left alone: compressing it again would lose quality for little
    limit = WEBP_MAX_BYTES if path.suffix.lower() == ".webp" else MAX_BYTES
    if path.stat().st_size > limit:
        return True
    with Image.open(path) as image:
        return max(image.size) > MAX_SIDE


GENERATED = [PREVIEW / "assets" / "data" / "content.js", PREVIEW / "assets" / "data" / "cities"]   # rebuilt after


def text_files():
    for place in REFERENCES:
        for f in ([place] if place.is_file() else place.rglob("*")):
            if f.is_file() and f.suffix in (".json", ".js", ".html", ".css") \
                    and not any(f == g or g in f.parents for g in GENERATED):
                yield f


def main():
    dry = "--dry-run" in sys.argv
    renamed, before_total, after_total, changed = {}, 0, 0, 0
    for folder in FOLDERS:
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() not in TYPES or not needs_work(path):
                continue
            old = path.stat().st_size
            data, size = encode(path)
            if len(data) > old * (1 - MIN_SAVING):
                continue
            target = path.with_suffix(".webp")
            if target != path and target.exists():
                print(f"skip {path.relative_to(ROOT)}: {target.name} already exists", file=sys.stderr)
                continue
            before_total += old
            after_total += len(data)
            changed += 1
            print(f"{path.relative_to(PREVIEW)}: {old // 1024} KB -> {len(data) // 1024} KB ({size[0]}x{size[1]})")
            if dry:
                continue
            target.write_bytes(data)
            if target != path:
                path.unlink()
                renamed[path.relative_to(PREVIEW).as_posix()] = target.relative_to(PREVIEW).as_posix()
    if renamed and not dry:
        for f in text_files():
            text = f.read_text(encoding="utf-8")
            new = text
            for a, b in renamed.items():
                new = new.replace(a, b).replace('"' + Path(a).name + '"', '"' + Path(b).name + '"')
            if new != text:
                f.write_text(new, encoding="utf-8")
    print(f"{changed} photos: {before_total / 1048576:.1f} MB -> {after_total / 1048576:.1f} MB"
          + (f", {len(renamed)} renamed to .webp" if renamed else "") + (" (dry run)" if dry else ""))
    if changed and not dry and (PREVIEW / "index.html").exists():
        subprocess.run(["node", str(ROOT / "scripts" / "content" / "build.mjs"), str(ROOT / "content"), str(PREVIEW)], check=True)


if __name__ == "__main__":
    main()
