"""Find and save the photo of each museum highlight (the key works of a museum) from Wikidata and Commons.

    python studio/highlight_photos.py studio/manifests/highlights.json --preview preview

The manifest lists, per museum, the works to look for: {"museums": [{"key": "fr/paris/museo-del-louvre",
"match": ["Louvre"], "works": [{"id": "gioconda", "query": "Mona Lisa"}, ...]}]}. For each work the first Wikidata
results for the query are read, and the first one whose collection or location (P195/P276) has a label containing
one of the museum's "match" words is taken: so the work really is in that museum. Its image (P18) is checked on
Commons (public domain, CC0, CC BY or CC BY-SA, with an author and no restrictions), saved as
assets/images/highlights/<museum id>/<work id>.webp (at most 1000 px, no metadata), and recorded with its
Wikidata item, author and license in studio/manifests/highlights-found.json. Works not found are listed there too.
"""
import argparse, io, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

UA = "DimmiHighlights/1.0 (travel guide; museum highlights)"
FREE = re.compile(r"https://creativecommons\.org/(licenses/(by|by-sa)/\d\.\d|publicdomain/(zero/1\.0|mark/1\.0))(/deed\.[\w-]+)?/?$")
MAX = 1000


def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or k == tries - 1:
                raise
            w = e.headers.get("Retry-After", "")
            time.sleep(min(int(w), 90) if w.isdigit() else 15 * (k + 1))


def api(host, **p):
    p["format"] = "json"
    time.sleep(0.7)
    return json.loads(get(f"https://{host}/w/api.php?" + urllib.parse.urlencode(p)))


def labels(ids):
    if not ids:
        return {}
    d = api("www.wikidata.org", action="wbgetentities", ids="|".join(ids), props="labels", languages="en|fr|it|nl|es")
    return {q: " / ".join(v["value"] for v in e.get("labels", {}).values()) for q, e in d.get("entities", {}).items()}


def claim_ids(entity, prop):
    out = []
    for c in entity.get("claims", {}).get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and "id" in v:
            out.append(v["id"])
        elif isinstance(v, str):
            out.append(v)
    return out


def find(work, match):
    hits = api("www.wikidata.org", action="wbsearchentities", search=work["query"], language="en", type="item", limit=7)["search"]
    if work.get("qid"):
        hits = [{"id": work["qid"]}]
    for h in hits:
        ent = api("www.wikidata.org", action="wbgetentities", ids=h["id"], props="claims|labels", languages="en")["entities"][h["id"]]
        images = claim_ids(ent, "P18")
        where = labels(claim_ids(ent, "P195") + claim_ids(ent, "P276"))
        if images and any(m.lower() in " ".join(where.values()).lower() for m in match):
            return h["id"], ent.get("labels", {}).get("en", {}).get("value", ""), images[0], list(where.values())
    return None


def search_id(name):
    hits = api("www.wikidata.org", action="wbsearchentities", search=name, language="en", type="item", limit=1)["search"]
    return hits[0]["id"] if hits else None


def sparql(museum, title, creator=None):
    """The museum's work (collection or location) whose English label contains the title, by that creator."""
    by = f"wdt:P170 wd:{creator}; " if creator else ""
    q = f"""SELECT ?item ?label ?img WHERE {{ ?item {by}wdt:P18 ?img; rdfs:label ?label.
      {{ ?item wdt:P195 wd:{museum} }} UNION {{ ?item wdt:P276 wd:{museum} }}
      FILTER(LANG(?label) = "en" && CONTAINS(LCASE(?label), "{title.lower()}")) }} LIMIT 5"""
    time.sleep(1)
    rows = json.loads(get("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)))["results"]["bindings"]
    if not rows:
        return None
    r = rows[0]
    file = urllib.parse.unquote(r["img"]["value"].rsplit("/", 1)[1]).replace("_", " ")
    return r["item"]["value"].rsplit("/", 1)[1], r["label"]["value"], file, []


def commons(file):
    title = "File:" + file
    d = api("commons.wikimedia.org", action="query", titles=title, prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=MAX)
    info = next(iter(d["query"]["pages"].values()))["imageinfo"][0]
    m = {k: re.sub(r"<[^>]+>", "", str(v.get("value", ""))).strip() for k, v in info.get("extmetadata", {}).items()}
    lic, url = m.get("LicenseShortName", ""), m.get("LicenseUrl", "").replace("http://", "https://")
    pd = lic.lower().startswith("public domain") or lic.upper().startswith("PD")
    if m.get("Restrictions") or not (pd or FREE.match(url)):
        raise ValueError(f"license not free enough: {lic} {url} {m.get('Restrictions', '')}")
    artist = re.sub(r"\s+", " ", m.get("Artist", "") or m.get("Attribution", "") or m.get("Credit", "")).strip() or ("Unknown author" if pd else "")
    if not artist:
        raise ValueError("no author")
    return {"source": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "artist": artist[:120], "license": lic or "Public domain", "licenseUrl": url, "image": info.get("thumburl") or info["url"]}


def webp(data):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    im.thumbnail((MAX, MAX))
    out = io.BytesIO()
    im.convert("RGB").save(out, "WEBP", quality=82)
    return out.getvalue()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("manifest")
    a.add_argument("--preview", default="preview")
    args = a.parse_args()
    man = json.loads(Path(args.manifest).read_text())
    found, missing = {}, []
    report = Path(args.manifest).with_name("highlights-found.json")
    done = json.loads(report.read_text())["found"] if report.exists() else {}  # a rerun only looks for what is missing
    for mus in man["museums"]:
        folder = Path(args.preview) / "assets/images/highlights" / mus["key"].split("/")[-1]
        folder.mkdir(parents=True, exist_ok=True)
        for w in mus["works"]:
            key = mus["key"] + "/" + w["id"]
            if key in done:
                found[key] = done[key]; continue
            try:
                hit = None if w.get("title") else find(w, mus["match"])
                if not hit and w.get("title"):
                    museum = mus.get("qid") or search_id(mus["search"])
                    creator = search_id(w["creator"]) if w.get("creator") else None
                    hit = sparql(museum, w["title"], creator) if museum and (creator or not w.get("creator")) else None
                if not hit:
                    missing.append({"work": key, "why": "no Wikidata item with an image in this museum"}); print("MISS", key); continue
                qid, label, file, where = hit
                photo = commons(file)
                (folder / (w["id"] + ".webp")).write_bytes(webp(get(photo.pop("image"))))
                found[key] = {"wikidata": qid, "label": label, "where": where, "url": f"./assets/images/highlights/{folder.name}/{w['id']}.webp",
                              **photo, "modifications": "Resized and converted to WebP"}
                print("OK  ", key, qid, label, "|", photo["license"])
            except Exception as e:
                missing.append({"work": key, "why": f"{type(e).__name__}: {e}"[:300]}); print("ERR ", key, e)
    Path(args.manifest).with_name("highlights-found.json").write_text(json.dumps({"found": found, "missing": missing}, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
