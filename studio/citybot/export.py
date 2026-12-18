"""Stage 5: turn the research into a package the app can load, plus a review page.

package/
  catalog-entry.json   {"key": "at|Viena", "entry": {...}} in the food-catalog format
  images/<slug>/N.webp the photos, resized and converted, in the entry's dish order
  review.html          everything a person needs to approve or reject the city
  summary.json         readiness and the list of open issues
Nothing here publishes: publish.py applies an approved package to preview/.
"""
import hashlib
import html
import io
import json
import urllib.request
from pathlib import Path

from .common import save_json, slugify
from .photos import FINAL, USER_AGENT, alternatives

LANGS = ("es", "en", "it")
MAX_SIDE = 1400
EXPECTED_DISHES = 5


def fetch_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read(15_000_000)


def to_webp(data):
    from PIL import Image
    image = Image.open(io.BytesIO(data))
    image.load()
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.convert("RGB").save(out, "WEBP", quality=86)
    return out.getvalue()


def ordered_dishes(report):
    """Street food first, then seated meals, keeping the bot's ranking inside each group."""
    dishes = sorted(report.get("dishes", []), key=lambda d: d.get("rank", 99))
    return ([d for d in dishes if d.get("category") == "street_food"],
            [d for d in dishes if d.get("category") != "street_food"])


def build_entry(city, report, slug, photo_files):
    street, seated = ordered_dishes(report)
    flat = street + seated
    names = city["names"]
    photos = []
    for dish in flat:
        p, file = dish.get("photo"), photo_files.get(dish["name"])
        photos.append({"src": f"./assets/images/food/{slug}/{file}", "original": p["page"], "author": p["author"],
                       "license": p["license"], "licenseUrl": p["license_url"],
                       "modifications": "Resized and converted to WebP"} if p and file else None)
    return {"groups": [[d["name"] for d in street], [d["name"] for d in seated]],
            "descriptions": [[d["languages"][k]["description"] for k in LANGS] for d in flat],
            "stories": [[d["languages"][k].get("history", "") for k in LANGS]
                        if all(d["languages"][k].get("history") for k in LANGS) else None for d in flat],
            "photos": photos, "sources": [d.get("sources", []) for d in flat],
            "variableGroups": True, "venues": [], "tags": [], "fixed": [],
            "city": names["es"], "names": [names[k] for k in LANGS],
            "country": city["country_code"], "countryNames": [city["country_names"][k] for k in LANGS],
            "address": f"{names['es']}, {city['country_names']['es']}",
            "center": [city["latitude"], city["longitude"]], "cache": f"archi-food-{slug}-bot-v1"}


def issues(city, report, photo_files):
    out = []
    dishes = report.get("dishes", [])
    if len(dishes) != EXPECTED_DISHES:
        out.append(f"{len(dishes)} of {EXPECTED_DISHES} dishes completed")
    for d in dishes:
        if not all(d.get("languages", {}).get(k, {}).get("description") for k in LANGS):
            out.append(f"{d['name']}: missing description")
        status = d.get("photo_status")
        if status not in FINAL:
            label = {"low_quality": "only a low-quality match found (see alternatives)"}.get(status, status or "not searched")
            out.append(f"{d['name']}: photo {label}")
        elif d["name"] not in photo_files:
            out.append(f"{d['name']}: photo download failed")
        if d.get("history_publication_status") == "withheld_pending_evidence":
            out.append(f"{d['name']}: story withheld (optional)")
    from .local import unconfirmed
    for name in unconfirmed(report):
        verdict = report.get("local_identity", {}).get(name, {}).get("verdict", "not checked")
        out.append(f"{name}: local identity {verdict.replace('_', ' ')}")
    return out


def blocking(problem):
    return not problem.endswith("(optional)")


def export(state, report, out_dir, download=fetch_bytes, convert=to_webp):
    city = state["city"]
    slug = slugify(city["names"]["en"])
    out_dir = Path(out_dir)
    images = out_dir / "images" / slug
    images.mkdir(parents=True, exist_ok=True)
    street, seated = ordered_dishes(report)
    photo_files, photo_errors = {}, {}
    for n, dish in enumerate(street + seated, 1):
        p = dish.get("photo")
        if not p:
            continue
        target = images / f"{n}.webp"
        try:
            if not target.exists() or dish.get("photo_file_source") != p["image_url"]:
                data = convert(download(p["image_url"]))
                target.write_bytes(data)
                dish["photo_file_source"] = p["image_url"]
                dish["photo_sha256"] = hashlib.sha256(data).hexdigest()
            photo_files[dish["name"]] = target.name
        except (OSError, ValueError) as exc:
            photo_errors[dish["name"]] = type(exc).__name__
    entry = build_entry(city, report, slug, photo_files)
    problems = issues(city, report, photo_files)
    summary = {"city": city["names"]["en"], "key": city["catalog_key"], "slug": slug,
               "ready_to_publish": not any(blocking(p) for p in problems), "issues": problems,
               "photo_errors": photo_errors, "paid_requests": state.get("paid_requests")}
    save_json(out_dir / "catalog-entry.json", {"key": city["catalog_key"], "slug": slug, "entry": entry})
    save_json(out_dir / "summary.json", summary)
    (out_dir / "review.html").write_text(review_html(city, report, entry, summary, slug), encoding="utf-8")
    return summary


def review_html(city, report, entry, summary, slug):
    e = lambda v: html.escape(str(v or ""))
    street, seated = ordered_dishes(report)
    cards = []
    for n, dish in enumerate(street + seated):
        photo = entry["photos"][n]
        langs = dish.get("languages", {})
        check = dish.get("story_model_check", {})
        quality = ((dish.get("photo") or {}).get("visual") or {}).get("quality")
        cards.append(
            "<article><h2>" + e(dish["name"]) + " <small>" + e(dish.get("english_name")) + " · " + e(dish.get("category")) +
            "</small></h2>" +
            (f"<img src=\"images/{e(slug)}/{e(photo['src'].rsplit('/', 1)[-1])}\" alt=\"{e(dish['name'])}\">"
             f"<p class=meta>Foto: {e(dish.get('photo_status'))} · <a href=\"{e(photo['original'])}\">{e(photo['author'])}</a>"
             f" · {e(photo['license'])}" + (f" · calidad {quality}/100" if quality is not None else "") +
             f" · ID <code>{e(dish['photo']['id'])}</code>" +
             (f" · revisión visual: {e(dish['photo']['visual']['reason'])}" if (dish.get("photo") or {}).get("visual") else "") +
             "</p>" if photo else f"<p class=warn>Sin foto ({e(dish.get('photo_status'))})</p>") +
            "".join(f"<h3>{k.upper()}</h3><p>{e(langs.get(k, {}).get('description'))}</p>"
                    f"<p class=story>{e(langs.get(k, {}).get('history')) or '<i>Sin historia publicada</i>'}</p>"
                    for k in LANGS) +
            f"<p class=meta>Historia: {e(dish.get('story_type'))} · {e(dish.get('history_publication_status') or dish.get('story_check'))}"
            + (f" · fuente: <a href=\"{e(dish.get('story_source'))}\">{e(dish.get('story_source'))}</a>" if dish.get("story_source") else "")
            + (f" · verificación: {e(check.get('explanation'))}" if check.get("explanation") else "") + "</p>"
            "<p class=meta>Fuentes: " + " · ".join(f"<a href=\"{e(u)}\">{e(u)}</a>" for u in dish.get("sources", [])) + "</p>"
            + ("<p class=warn>Avisos: " + e(", ".join(dish.get("warnings", []))) + "</p>" if dish.get("warnings") else "")
            + alternatives_html(dish, e)
            + "</article>")
    status = "Lista para publicar" if summary["ready_to_publish"] else "Necesita revisión"
    return ("<!DOCTYPE html><html lang=es><meta charset=utf-8><meta name=viewport content=\"width=device-width,initial-scale=1\">"
            f"<title>Revisión · {e(city['names']['es'])}</title><style>"
            "body{font:16px/1.5 system-ui,sans-serif;max-width:920px;margin:auto;padding:1rem;color:#222}"
            "article{border:1px solid #ddd;border-radius:12px;padding:1rem;margin:1rem 0}img{max-width:100%;border-radius:8px}"
            "small{color:#777;font-weight:normal}.meta{color:#555;font-size:.85em;word-break:break-all}.story{font-style:italic}"
            ".warn{color:#a40}.ok{color:#070}.alts{display:flex;gap:.5rem;overflow-x:auto}"
            ".alts figure{margin:0;flex:0 0 200px;font-size:.75em}.alts img{height:140px;object-fit:cover;width:200px}</style>"
            f"<h1>{e(city['names']['es'])} <small>{e(city['names']['local'])} · {e(city['country_names']['es'])} · {e(city['catalog_key'])}</small></h1>"
            f"<p class={'ok' if summary['ready_to_publish'] else 'warn'}><b>{status}</b></p>"
            + ("<ul>" + "".join(f"<li>{e(p)}</li>" for p in summary["issues"]) + "</ul>" if summary["issues"] else "")
            + f"<p class=meta>Llamadas pagas usadas: {e(summary.get('paid_requests'))}</p>"
            + "".join(cards) + "</html>")


def alternatives_html(dish, e):
    alts = alternatives(dish)
    if not alts:
        return ""
    figures = "".join(
        f"<figure><a href=\"{e(c['page'])}\"><img src=\"{e(c['image_url'])}\" loading=lazy alt=\"\"></a>"
        f"<figcaption><code>{e(c['id'])}</code><br>"
        + (f"calidad {e(c['visual'].get('quality'))}/100 · {e(c['visual'].get('verdict'))}" if c.get("visual") else "sin revisar")
        + ("<br>★ calidad Commons" if c.get("community_quality") else "") + "</figcaption></figure>" for c in alts)
    return ("<details open><summary>Otras fotos posibles</summary><div class=alts>" + figures + "</div>"
            "<p class=meta>Para usar una, volvé a correr el bot con use_photos: <code>"
            + e(dish["name"]) + "=ID</code>. Para pedir otra automáticamente: redo_photos: <code>" + e(dish["name"])
            + "</code></p></details>")
