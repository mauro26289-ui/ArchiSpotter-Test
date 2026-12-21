"""The app's travel content lives in content/ (one JSON file per city, see content/README.md). The studio scripts
read and write it with these helpers, then rebuild the bundle the app loads (preview/assets/data/content.js).

content/ sits next to the preview folder: <repository>/preview and <repository>/content.
Cities are found by their key "cc|Name" (Name in Spanish, as the city bot and the workflows give it); a final
"|manual" (from the old hand-added catalog) is ignored.
"""
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

LANGS = ("es", "en", "it")
BUILD = Path(__file__).resolve().parent.parent / "scripts" / "content" / "build.mjs"


def slug(text):
    """Same as slug() in scripts/content/store.mjs: lower case, no accents, words joined by "-"."""
    plain = unicodedata.normalize("NFD", str(text))
    plain = re.sub(r"[\u0300-\u036f]", "", plain).lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def loose(text):
    """Compare names ignoring case, accents and punctuation."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


def folder(preview):
    return Path(preview).resolve().parent / "content"


def langs(values):
    """[es, en, it] -> {"es": ..., "en": ..., "it": ...}"""
    return dict(zip(LANGS, values))


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def split_key(key):
    parts = str(key).split("|")
    if len(parts) not in (2, 3) or not re.fullmatch(r"[a-z]{2}", parts[0]) or not parts[1].strip():
        raise ValueError(f"Invalid city key {key!r}: use country|City, like it|Roma")
    return parts[0], parts[1]


def city_path(preview, key):
    code, name = split_key(key)
    return folder(preview) / code / f"{slug(name)}.json"


def read_city(preview, key):
    """The city's content, or None when it has no file yet."""
    path = city_path(preview, key)
    return load(path) if path.exists() else None


def write_city(preview, city):
    save(folder(preview) / f"{city['id']}.json", city)


def cities(preview):
    """Every city file: [(path, content)]."""
    root = folder(preview)
    return [(p, load(p)) for p in sorted(root.glob("*/*.json"))]


def read_countries(preview):
    return load(folder(preview) / "countries.json")


def write_countries(preview, countries):
    save(folder(preview) / "countries.json", countries)


def find_monument(city, name):
    """The monument of `city` called `name` in any language (loose comparison), or None."""
    want = loose(name)
    return next((m for m in city.get("monuments", []) if want in {loose(v) for v in m["names"].values()}), None)


def local_files(preview):
    """Every ./assets/... address used anywhere in content/ (to know which image files are still needed)."""
    used = set()

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str) and value.startswith("./assets/"):
            used.add(value)
    for _, city in cities(preview):
        walk(city)
    walk(read_countries(preview))
    return used


def rebuild(preview):
    """Rebuild preview/assets/data/content.js from content/ (needs Node). Skipped when the preview folder has no
    index.html (some tests use a bare folder)."""
    preview = Path(preview)
    if not (preview / "index.html").exists():
        return
    if not shutil.which("node"):
        raise OSError("Node is needed to rebuild the app bundle (node scripts/content/build.mjs)")
    subprocess.run(["node", str(BUILD), str(folder(preview)), str(preview)], check=True, capture_output=True, text=True)
