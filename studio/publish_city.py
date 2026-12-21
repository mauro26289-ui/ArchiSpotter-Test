"""Apply a reviewed city-bot package to the mobile preview.

    python studio/publish_city.py <package-folder> [--preview preview] [--replace] [--allow-unverified]

Copies the photos to preview/assets/images/food/<slug>/ and writes the food guide into the city's file in
content/ ("foodCatalog", "foodBy": "city-bot"). When the package has monuments (monument-entry.json), their photos
go to preview/assets/images/monuments/<slug>/ and the monuments ("by": "city-bot") and the city guide
("guideBy": "city-bot") join the same file; a new city or country is added to content/countries.json.
Then the app bundle is rebuilt. Refuses a package the bot did not mark ready unless --allow-unverified is given,
and never replaces what was written by hand: hand-written monuments, guides and food guides stay.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import content_store

BOT = "city-bot"
# fields a person may add to a bot monument by hand (practical info, own photos...): kept on republish
BOT_FIELDS = ("id", "names", "meta", "coordinates", "official", "editorial", "photos", "by")


def validate(package, allow_unverified):
    summary = json.loads((package / "summary.json").read_text(encoding="utf-8"))
    data = json.loads((package / "catalog-entry.json").read_text(encoding="utf-8"))
    if not summary.get("ready_to_publish") and not allow_unverified:
        raise ValueError("Package is not ready: " + "; ".join(summary.get("issues", [])))
    key, slug, entry = data["key"], data["slug"], data["entry"]
    if not re.fullmatch(r"[a-z]{2}\|[^|'\"\\\n]+", key) or not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("Invalid key or slug")
    flat = [d for g in entry["groups"] for d in g]
    if not flat or len(entry["descriptions"]) != len(flat) or len(entry["photos"]) != len(flat):
        raise ValueError("Groups, descriptions and photos are not aligned")
    if not all(len(d) == 3 and all(isinstance(t, str) and t.strip() for t in d) for d in entry["descriptions"]):
        raise ValueError("Every dish needs es, en and it descriptions")
    if entry.get("variableGroups") is not True or len(entry.get("names", [])) != 3:
        raise ValueError("Not a city-bot entry")
    for photo in entry["photos"]:
        if photo is None:
            continue
        name = photo["src"].rsplit("/", 1)[-1]
        if photo["src"] != f"./assets/images/food/{slug}/{name}" or not re.fullmatch(r"\d+\.webp", name):
            raise ValueError("Unexpected photo path")
        if (package / "images" / slug / name).read_bytes()[:4] != b"RIFF":
            raise ValueError(f"Photo {name} is not a WebP file")
        if not all(photo.get(k) for k in ("original", "author", "license", "licenseUrl")):
            raise ValueError(f"Photo {name} lacks attribution")
    return key, slug, entry


LANGS = ("es", "en", "it")


def texts(value, count=None):
    return (isinstance(value, list) and (count is None or len(value) == count)
            and all(isinstance(t, str) and t.strip() for t in value))


MARKUP = re.compile(r"\]\(|\*\*|utm_source|https?://|^\s*(?:[-*•]|\d+\.)\s|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", re.M)


def plain_texts(value, where):
    """The app shows texts as they are: refuse Markdown, links and citations."""
    if isinstance(value, dict):
        for k, v in value.items():
            plain_texts(v, where)
    elif isinstance(value, list):
        for v in value:
            plain_texts(v, where)
    elif isinstance(value, str) and MARKUP.search(value):
        raise ValueError(f"{where}: text contains Markdown, links, citations or control characters: {value[:80]!r}")


def validate_monuments(package, key, slug, preview):
    """Check monument-entry.json; returns the entry or None when the package has no monuments."""
    path = package / "monument-entry.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data["entry"]
    if data["key"] != key or data["slug"] != slug:
        raise ValueError("Monument entry belongs to another city")
    if not texts(entry.get("city"), 3) or not texts(entry.get("countryNames"), 3) or not entry.get("monuments"):
        raise ValueError("Monument entry lacks city names or monuments")
    guide = entry.get("guide")
    if guide is not None and not all(isinstance(guide.get(k), list) and len(guide[k]) == 2 and isinstance(guide[k][0], str)
                                     and guide[k][0].strip() and texts(guide[k][1]) for k in LANGS):
        raise ValueError("City guide needs a text and facts in es, en and it")
    plain_texts(guide, "City guide")
    hand = {m["names"]["es"] for _, c in content_store.cities(preview) for m in c.get("monuments", []) if m.get("by") != BOT}
    for m in entry["monuments"]:
        name = m["names"][0] if texts(m.get("names"), 3) else None
        if not name:
            raise ValueError("Every monument needs es, en and it names")
        if name in hand:
            raise ValueError(f"{name} already has a hand-written card; the bot must not replace it")
        ed = m.get("editorial") or {}
        if not all(isinstance(ed.get(f, {}).get(k), str) and ed[f][k].strip() for f in ("history", "curiosity") for k in LANGS):
            raise ValueError(f"{name}: history and curiosity are needed in es, en and it")
        if not all(texts(ed.get("architecture", {}).get(k), 3) for k in LANGS):
            raise ValueError(f"{name}: three architectural details are needed in es, en and it")
        if not ed.get("sources") or not all(re.fullmatch(r"https?://\S+", s) for s in ed["sources"]):
            raise ValueError(f"{name}: sources are missing")
        plain_texts({f: ed[f] for f in ("history", "curiosity", "architecture")}, name)
        if not texts(m.get("meta"), 3):
            raise ValueError(f"{name}: type and period are missing")
        c = m.get("coordinates")
        if not (isinstance(c, list) and len(c) == 2 and -90 <= c[0] <= 90 and -180 <= c[1] <= 180):
            raise ValueError(f"{name}: invalid coordinates")
        for photo in m.get("photos") or []:
            file = photo["url"].rsplit("/", 1)[-1]
            if photo["url"] != f"./assets/images/monuments/{slug}/{file}" or not re.fullmatch(r"\d+-\d+\.webp", file):
                raise ValueError("Unexpected monument photo path")
            if (package / "images" / slug / "monuments" / file).read_bytes()[:4] != b"RIFF":
                raise ValueError(f"Monument photo {file} is not a WebP file")
            if not all(photo.get(k) for k in ("source", "artist", "license", "licenseUrl")):
                raise ValueError(f"Monument photo {file} lacks attribution")
    cover = entry.get("countryPhoto")
    if cover is not None:
        if cover.get("url") != f"./assets/images/countries/{entry['country']}.webp" or entry["country"] != key.split("|")[0]:
            raise ValueError("Unexpected country cover path")
        if (package / "images" / slug / "country.webp").read_bytes()[:4] != b"RIFF":
            raise ValueError("Country cover is not a WebP file")
        if not all(cover.get(k) for k in ("source", "artist", "license", "licenseUrl")):
            raise ValueError("Country cover lacks attribution")
    return entry


def merge(preview, key, slug, food, monuments, replace):
    """The new content of the city (and of countries.json) with the bot's package in it; nothing is written."""
    code, name = content_store.split_key(key)
    city = content_store.read_city(preview, key)
    names = monuments["city"] if monuments else food["names"]
    if city is None:
        city = {"id": f"{code}/{content_store.slug(name)}", "country": code, "names": content_store.langs(names), "monuments": []}
    if city.get("foodCatalog") and city.get("foodBy") != BOT:
        raise ValueError(f"{key} has a food guide written by hand; edit it by hand")
    if city.get("foodCatalog") and not replace:
        raise ValueError(f"{key} already has a food guide; use --replace to update it")
    city["foodCatalog"], city["foodBy"] = food, BOT
    countries = content_store.read_countries(preview)
    if monuments:
        old = [m for m in city["monuments"] if m.get("by") == BOT]
        if old and not replace:
            raise ValueError(f"{key} already has city-bot monuments; use --replace to update them")
        kept = {m["id"]: m for m in old}
        taken = {m["id"] for m in city["monuments"] if m.get("by") != BOT}
        new = []
        for m in monuments["monuments"]:
            item = {"id": content_store.slug(m["names"][0]), "names": content_store.langs(m["names"]),
                    "meta": content_store.langs(m["meta"]), "coordinates": m["coordinates"]}
            if item["id"] in taken or item["id"] in {n["id"] for n in new}:
                raise ValueError(f"{m['names'][0]}: another monument of {name} has the same id")
            if m.get("official"):
                item["official"] = m["official"]
            item["editorial"] = m["editorial"]
            if m.get("photos"):
                item["photos"] = m["photos"]
            for k, v in kept.get(item["id"], {}).items():  # what was added by hand to the old one
                if k not in BOT_FIELDS:
                    item[k] = v
            item["by"] = BOT
            new.append(item)
        at = next((i for i, m in enumerate(city["monuments"]) if m.get("by") == BOT), len(city["monuments"]))
        rest = [m for m in city["monuments"] if m.get("by") != BOT]
        city["monuments"] = rest[:at] + new + rest[at:]
        if monuments.get("guide") and (not city.get("guide") or city.get("guideBy") == BOT):
            city["guide"], city["guideBy"] = monuments["guide"], BOT
        country = next((c for c in countries["countries"] if c["code"] == code), None)
        if country is None:
            country = {"code": code, "names": content_store.langs(monuments["countryNames"]), "cities": []}
            countries["countries"].append(country)
            countries["listOrder"].append(code)
        if city["id"] not in country["cities"]:
            country["cities"].append(city["id"])
        if monuments.get("countryPhoto"):
            html = (preview / "index.html").read_text(encoding="utf-8") if (preview / "index.html").exists() else ""
            if f'data-country="{code}"' not in html:  # countries with a card in index.html keep their photo
                country["cardPhoto"] = monuments["countryPhoto"]
    return city, countries


def apply(package, preview, replace=False, allow_unverified=False):
    package, preview = Path(package), Path(preview)
    key, slug, entry = validate(package, allow_unverified)
    monuments = validate_monuments(package, key, slug, preview)
    if monuments and monuments.get("countryPhoto") and not (package / "images" / slug / "country.webp").exists():
        raise FileNotFoundError("The package has no country.webp for its country photo")
    city, countries = merge(preview, key, slug, entry, monuments, replace)
    target = preview / "assets" / "images" / "food" / slug
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(package / "images" / slug, target, ignore=shutil.ignore_patterns("monuments", "country.webp"))
    if monuments:
        target = preview / "assets" / "images" / "monuments" / slug
        if target.exists():
            shutil.rmtree(target)
        if (package / "images" / slug / "monuments").exists():
            shutil.copytree(package / "images" / slug / "monuments", target)
        if monuments.get("countryPhoto"):
            covers = preview / "assets" / "images" / "countries"
            covers.mkdir(parents=True, exist_ok=True)
            shutil.copy(package / "images" / slug / "country.webp", covers / f"{monuments['country']}.webp")
    content_store.write_city(preview, city)
    content_store.write_countries(preview, countries)
    content_store.rebuild(preview)
    return key


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("package")
    p.add_argument("--preview", default="preview")
    p.add_argument("--replace", action="store_true")
    p.add_argument("--allow-unverified", action="store_true")
    a = p.parse_args(argv)
    try:
        key = apply(a.package, a.preview, a.replace, a.allow_unverified)
    except (ValueError, OSError, KeyError) as exc:
        print("Not published:", exc, file=sys.stderr)
        return 1
    print("Published", key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
