"""Card-size copies of the app's photos (preview/assets/thumbs/...).

Cards show a photo about 110-180 px wide, but the photos are 1200-1400 px wide, so a screen with 20 cards
downloaded several megabytes. Each photo under images/countries, images/cities, images/monuments, images/food and photos/pexels gets a
copy 480 px wide (sharp on a 3x phone screen) in assets/thumbs/ with the same path. The app asks for the copy first and falls back to
the full photo if a copy is missing (assets/js/thumbs.js). Run after adding photos; --check only reports.
Run: python3 scripts/make-thumbs.py [--check]
"""
import os, sys
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'preview', 'assets')
FOLDERS = ['images/countries', 'images/cities', 'images/monuments', 'images/food', 'images/splendor', 'images/highlights', 'photos/pexels']
WIDTH, QUALITY = 480, 72


def wanted():
    for folder in FOLDERS:
        for base, _, files in os.walk(os.path.join(ROOT, folder)):
            for name in sorted(files):
                if name.lower().endswith(('.webp', '.jpg', '.jpeg', '.png')):
                    src = os.path.join(base, name)
                    rel = os.path.relpath(src, ROOT)
                    yield src, os.path.join(ROOT, 'thumbs', os.path.splitext(rel)[0] + '.webp')


def main():
    check = '--check' in sys.argv
    missing, made = [], 0
    for src, dst in wanted():
        # Remade when the photo changed after its copy; a fresh checkout gives both nearly the same time, hence the minute.
        if os.path.exists(dst) and (check or os.path.getmtime(src) - os.path.getmtime(dst) < 60):
            continue
        if check:
            missing.append(os.path.relpath(src, ROOT)); continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with Image.open(src) as im:
            im = im.convert('RGB')
            if im.width > WIDTH:
                im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
            im.save(dst, 'WEBP', quality=QUALITY, method=6)
        made += 1
    if check:
        if missing:
            print(f'FAIL: {len(missing)} photos have no card-size copy, e.g. {missing[:3]}; run python3 scripts/make-thumbs.py')
            sys.exit(1)
        print('PASS: every photo has a card-size copy')
    else:
        print(f'made {made} card-size copies')


main()
