"""Stage 5: turn the research into a package the app can load, plus a review page.

package/
  catalog-entry.json   {"key": "at|Viena", "entry": {...}} in the food-catalog format
  images/<slug>/N.webp the photos, resized and converted, in the entry's dish order
  monument-entry.json  {"key", "slug", "entry"} the city's monuments and guide, in the
                       format of preview/assets/data/monument-catalog.js
  images/<slug>/monuments/N-K.webp  photo K of monument N
  review.html          everything a person needs to approve or reject the city
  summary.json         readiness and the list of open issues
Nothing here publishes: publish.py applies an approved package to preview/.
"""
import hashlib
import shutil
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


def issues(city, report, photo_files, expected=EXPECTED_DISHES):
    out = []
    dishes = report.get("dishes", [])
    if len(dishes) != expected:
        out.append(f"{len(dishes)} of {expected} dishes completed")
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


MIN_MONUMENTS = 3


def active_monuments(monuments):
    return [m for m in (monuments or {}).get("monuments", []) if not m.get("dropped")]


def monument_photos(m):
    return [p for p in [m.get("photo")] + list(m.get("extra_photos") or []) if p]


def plain(value, drop=()):
    """clean_text over every string of a card, also for runs saved before texts were cleaned."""
    from .monuments import clean_text
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return clean_text(value, drop) if isinstance(value, str) else value


def plain_guide(guide):
    if not guide:
        return guide
    out = {}
    for k, (text, facts) in guide.items():
        facts = plain(facts)
        out[k] = [plain(text, facts), facts]
    return out


def build_monument_entry(city, monuments, slug, files):
    g = (monuments or {}).get("guide") or {}
    items = []
    for n, m in enumerate(active_monuments(monuments), 1):
        text = m.get("text") or {}
        photos = [{"url": f"./assets/images/monuments/{slug}/{f}", "source": p["page"], "artist": p["author"],
                   "license": p["license"], "licenseUrl": p["license_url"], "modifications": "Resized and converted to WebP"}
                  for p, f in files.get(n, [])]
        items.append({"names": [m["names"][k] for k in LANGS], "meta": [m["meta"][k] for k in LANGS],
                      "coordinates": m["coordinates"], "official": m.get("official", ""),
                      "editorial": {"history": plain(text.get("history")), "curiosity": plain(text.get("curiosity")),
                                    "architecture": plain(text.get("architecture")), "sources": m.get("sources", [])},
                      "photos": photos})
    return {"country": city["country_code"], "countryNames": [city["country_names"][k] for k in LANGS],
            "city": [city["names"][k] for k in LANGS], "center": [city["latitude"], city["longitude"]],
            "guide": plain_guide(g.get("guide")) if g.get("status") != "kept_hand_written" else None, "monuments": items,
            "countryPhoto": country_photo_entry(city, files)}


def country_photo_entry(city, files):
    p = files.get("country")
    if not p:
        return None
    return {"url": f"./assets/images/countries/{city['country_code']}.webp", "source": p["page"], "artist": p["author"],
            "license": p["license"], "licenseUrl": p["license_url"], "modifications": "Resized and converted to WebP"}


def monument_issues(monuments, files, errors):
    out = []
    if monuments is None:
        return out
    active = active_monuments(monuments)
    if len(active) < MIN_MONUMENTS:
        out.append(f"only {len(active)} monuments, at least {MIN_MONUMENTS} needed")
    elif len(active) < 5:
        out.append(f"{len(active)} of 5 monuments (optional)")
    for n, m in enumerate(active, 1):
        name = m["names"]["es"]
        status = m.get("text_status")
        if status != "checked":
            out.append(f"{name}: text " + {"needs_sources": f"has sources from fewer than 2 websites",
                                            "check_failed": "fact check failed",
                                            "failed": "could not be written"}.get(status, status or "not written"))
        if m.get("photo_status") not in FINAL:
            label = {"low_quality": "only a low-quality match found (see alternatives)"}.get(m.get("photo_status"),
                                                                                       m.get("photo_status") or "not searched")
            out.append(f"{name}: photo {label}")
        elif not files.get(n) or files[n][0][0] is not m["photo"]:
            out.append(f"{name}: photo download failed")
        if len(monument_photos(m)) < 2:
            out.append(f"{name}: only one photo (optional)")
    cover = monuments.get("country_photo")
    if cover and cover.get("photo_status") not in FINAL:
        out.append("country cover photo " + (cover.get("photo_status") or "not searched")
                   + ", the first monument photo is used instead (optional)")
    elif cover and not files.get("country"):
        out.append("country cover photo download failed (optional)")
    status = (monuments.get("guide") or {}).get("status")
    if status not in ("checked", "kept_hand_written"):
        out.append("city guide " + {"needs_sources": "has sources from fewer than 2 websites",
                                    "check_failed": "fact check failed", "failed": "could not be written"}
                   .get(status, status or "not written"))
    return out


def download_monument_photos(monuments, folder, download, convert):
    """{monument number: [(photo, file name)] for the photos on disk, primary first}, {name: error}."""
    folder.mkdir(parents=True, exist_ok=True)
    files, errors = {}, {}
    for n, m in enumerate(active_monuments(monuments), 1):
        names = files[n] = []
        for k, p in enumerate(monument_photos(m), 1):
            target = folder / f"{n}-{k}.webp"
            done = m.setdefault("photo_files", {})
            try:
                if not target.exists() or done.get(target.name) != p["image_url"]:
                    target.write_bytes(convert(download(p["image_url"])))
                    done[target.name] = p["image_url"]
                    for other in monuments.get("monuments", []):  # the file is this monument's now
                        if other is not m:
                            (other.get("photo_files") or {}).pop(target.name, None)
                names.append((p, target.name))
            except (OSError, ValueError) as exc:
                errors[f"{m['names']['es']} {k}"] = type(exc).__name__
    cover = monuments.get("country_photo") or {}
    p = cover.get("photo") if cover.get("photo_status") in FINAL else None
    if p:
        target = folder.parent / "country.webp"
        try:
            if not target.exists() or cover.get("photo_file") != p["image_url"]:
                target.write_bytes(convert(download(p["image_url"])))
                cover["photo_file"] = p["image_url"]
            files["country"] = p
        except (OSError, ValueError) as exc:
            errors["country cover"] = type(exc).__name__
    return files, errors


def blocking(problem):
    return not problem.endswith("(optional)")


MIN_AUTO_DISHES = 3


def leave_out_monuments(monuments, problems):
    """For unattended runs: monuments with a blocking problem are dropped while MIN_MONUMENTS remain.
    Returns a note per monument left out (none when nothing changed)."""
    active = active_monuments(monuments)
    bad = []
    for m in active:
        names = set(m["names"].values())
        why = [p.split(": ", 1)[1] for p in problems if blocking(p) and p.split(": ", 1)[0] in names]
        if why:
            bad.append((m, why))
    if not bad or len(active) - len(bad) < MIN_MONUMENTS:
        return []
    for m, _ in bad:
        m["dropped"] = m["auto_dropped"] = True
    return [f"{m['names']['es']}: left out, {'; '.join(why)} (optional)" for m, why in bad]


def leave_out_unready(city, report, photo_files):
    """For unattended runs: the dishes with a blocking problem (no verified photo, local identity not
    confirmed, ...) are left out of the package, so long as MIN_AUTO_DISHES good ones remain. Returns
    the report to export and {dish: [problems]} for the dishes left out."""
    dishes = report.get("dishes", [])
    bad = {}
    for problem in issues(city, report, photo_files, len(dishes)):
        for d in dishes:
            if blocking(problem) and problem.startswith(f"{d['name']}: "):
                bad.setdefault(d["name"], []).append(problem[len(d["name"]) + 2:])
    keep = [d for d in dishes if d["name"] not in bad]
    if not bad or len(keep) < MIN_AUTO_DISHES:
        return report, {}
    view = dict(report, dishes=keep, active=[n for n in report.get("active", []) if n not in bad])
    return view, bad


def export(state, report, out_dir, download=fetch_bytes, convert=to_webp, monuments=None, leave_out=False):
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
    left_out = {}
    if leave_out:
        report, left_out = leave_out_unready(city, report, photo_files)
        for name in left_out:  # files keep the numbers of the full ranking; publish none that is unused
            if name in photo_files:
                (images / photo_files.pop(name)).unlink(missing_ok=True)
    entry = build_entry(city, report, slug, photo_files)
    problems = issues(city, report, photo_files, len(report.get("dishes", [])) if left_out else EXPECTED_DISHES)
    problems += [f"{name}: left out, {'; '.join(why)} (optional)" for name, why in left_out.items()]
    monument_files, monument_errors = ({}, {})
    if monuments is not None:
        earlier = [m for m in monuments.get("monuments", []) if m.pop("auto_dropped", None)]
        if earlier:  # an earlier unattended export left these out: judge them again, files numbered afresh
            for m in earlier:
                m["dropped"] = False
            for m in monuments.get("monuments", []):
                m.pop("photo_files", None)
            shutil.rmtree(images / "monuments", ignore_errors=True)
        monument_files, monument_errors = download_monument_photos(monuments, images / "monuments", download, convert)
        found = monument_issues(monuments, monument_files, monument_errors)
        notes = leave_out_monuments(monuments, found) if leave_out else []
        if notes:  # files are numbered by position: number them again without the monuments left out
            shutil.rmtree(images / "monuments", ignore_errors=True)
            for m in monuments.get("monuments", []):
                m.pop("photo_files", None)
            monument_files, monument_errors = download_monument_photos(monuments, images / "monuments", download, convert)
            found = monument_issues(monuments, monument_files, monument_errors) + notes
        problems += found
        save_json(out_dir / "monument-entry.json", {"key": city["catalog_key"], "slug": slug,
                                                     "entry": build_monument_entry(city, monuments, slug, monument_files)})
    photo_errors.update(monument_errors)
    summary = {"city": city["names"]["en"], "key": city["catalog_key"], "slug": slug,
               "ready_to_publish": not any(blocking(p) for p in problems), "issues": problems,
               "left_out": sorted(left_out),
               "photo_errors": photo_errors, "paid_requests": state.get("paid_requests")}
    save_json(out_dir / "catalog-entry.json", {"key": city["catalog_key"], "slug": slug, "entry": entry})
    save_json(out_dir / "summary.json", summary)
    (out_dir / "review.html").write_text(review_html(city, report, entry, summary, slug, monuments, monument_files),
                                         encoding="utf-8")
    return summary


def review_html(city, report, entry, summary, slug, monuments=None, monument_files=None):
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
            + "<h2>Platos</h2>" + "".join(cards) + monuments_html(monuments, monument_files or {}, slug, e) + "</html>")


def alternatives_html(dish, e, label=None):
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
            + e(label or dish["name"]) + "=ID</code>. Para pedir otra automáticamente: redo_photos: <code>" + e(label or dish["name"])
            + "</code></p></details>")


def monuments_html(monuments, files, slug, e):
    if monuments is None:
        return ""
    out = ["<h2>Monumentos</h2>"]
    preview = monuments.get("preview") or {}
    if preview.get("here"):
        out.append("<p class=meta>Ya en la app (no se repiten): " + e(", ".join(preview["here"])) + "</p>")
    for n, m in enumerate(active_monuments(monuments), 1):
        text = m.get("text") or {}
        pics = "".join(f"<img src=\"images/{e(slug)}/monuments/{e(f)}\" alt=\"\">" for _, f in files.get(n, []))
        shown = monument_photos(m)
        credits = " · ".join(f"<a href=\"{e(p['page'])}\">{e(p['author'])}</a> {e(p['license'])}"
                             + (f" calidad {e(p['visual'].get('quality'))}/100" if p.get("visual") else "")
                             + f" <code>{e(p['id'])}</code>" for p in shown)
        lat, lon = m["coordinates"]
        out.append(
            "<article><h2>" + e(m["names"]["es"]) + " <small>" + e(m["names"]["local"]) + " · " + e(m["meta"]["es"]) +
            "</small></h2>" + (pics or f"<p class=warn>Sin foto ({e(m.get('photo_status'))})</p>") +
            f"<p class=meta>Foto: {e(m.get('photo_status'))} · {credits}</p>" +
            f"<p class=meta>Ubicación: <a href=\"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}\">"
            f"{lat}, {lon}</a>" + (f" · sitio oficial: <a href=\"{e(m['official'])}\">{e(m['official'])}</a>" if m.get("official") else "")
            + "</p>" +
            "".join(f"<h3>{k.upper()} · {e(m['meta'][k])}</h3><p>{e((text.get('history') or {}).get(k))}</p>"
                    f"<p class=story>{e((text.get('curiosity') or {}).get(k))}</p><ul>"
                    + "".join(f"<li>{e(d)}</li>" for d in (text.get('architecture') or {}).get(k, [])) + "</ul>"
                    for k in LANGS) +
            f"<p class=meta>Texto: {e(m.get('text_status'))}</p>" +
            ("<p class=meta>Corregido por la verificación: " + e(" | ".join(m["check_changes"])) + "</p>"
             if m.get("check_changes") else "") +
            "<p class=meta>Fuentes: " + " · ".join(f"<a href=\"{e(u)}\">{e(u)}</a>" for u in m.get("sources", [])) + "</p>"
            + alternatives_html(m, e, label=m["names"]["es"]) + "</article>")
    cover = monuments.get("country_photo")
    if cover:
        out.append("<h2>Portada del país</h2><article>")
        if files.get("country"):
            p = files["country"]
            out.append(f"<img src=\"images/{e(slug)}/country.webp\" alt=\"\"><p class=meta>{e(cover.get('photo_status'))} · "
                       f"<a href=\"{e(p['page'])}\">{e(p['author'])}</a> {e(p['license'])}"
                       + (f" · calidad {e(p['visual'].get('quality'))}/100" if p.get("visual") else "")
                       + f" · ID <code>{e(p['id'])}</code></p>")
        else:
            out.append(f"<p class=warn>Sin portada ({e(cover.get('photo_status'))}): se usa la foto del primer monumento</p>")
        out.append(alternatives_html(cover, e, label=cover["english_name"]) + "</article>")
    rejected = monuments.get("rejected_monuments") or []
    if rejected:
        out.append("<p class=meta>Descartados: " + e("; ".join(f"{r['name']} ({r['reason']})" for r in rejected)) + "</p>")
    g = monuments.get("guide") or {}
    out.append("<h2>Guía de la ciudad</h2>")
    if g.get("status") == "kept_hand_written":
        out.append("<p class=meta>La app ya tiene una guía escrita a mano para esta ciudad; se mantiene.</p>")
    elif g.get("guide"):
        out.append("<article>" + "".join(f"<h3>{k.upper()}</h3><p>{e(g['guide'][k][0])}</p><ul>"
                                         + "".join(f"<li>{e(f)}</li>" for f in g["guide"][k][1]) + "</ul>" for k in LANGS)
                   + f"<p class=meta>Estado: {e(g.get('status'))}</p>"
                   + ("<p class=meta>Corregido por la verificación: " + e(" | ".join(g["changes"])) + "</p>" if g.get("changes") else "")
                   + "<p class=meta>Fuentes: " + " · ".join(f"<a href=\"{e(u)}\">{e(u)}</a>" for u in g.get("sources", []))
                   + "</p></article>")
    else:
        out.append(f"<p class=warn>Sin guía ({e(g.get('status'))})</p>")
    return "".join(out)
