import json, io, time, urllib.request, urllib.parse
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path("studio-output-photos")
UA = "ArchiSpotter/3.0 (https://github.com/mauro26289-ui/ArchiSpotter-Test)"
DIRECT = {
 "Steak au poivre": "https://live.staticflickr.com/3264/2799950986_06524c686e_b.jpg",
 "Crème brûlée": "https://a0.pickpik.com/images/265/720/close-up-of-creme-brulee-with-raspberries-and-mint.jpg",
 "Crêpes": "https://c.pxhere.com/photos/59/5f/strawberries_pancakes_dessert_breakfast_food_sweet_homemade_fruit-854773.jpg!d",
}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=45) as r:
        return r.read(35_000_001)
def resolve(p):
    url = p["source_url"]
    if "commons.wikimedia.org" in url:
        u = urllib.parse.urlparse(url)
        params = {"action":"query","format":"json","prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1200}
        if "/wiki/File:" in u.path:
            params["titles"] = urllib.parse.unquote(u.path.split("/wiki/",1)[1])
        else:
            params["pageids"] = urllib.parse.parse_qs(u.query)["curid"][0]
        data = json.loads(get("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params)))
        info = next(iter(data["query"]["pages"].values()))["imageinfo"][0]
        meta = info["extmetadata"]
        license = meta.get("LicenseShortName",{}).get("value","")
        if not (license.startswith("CC BY ") or license.startswith("CC BY-SA ") or license.startswith("CC0")):
            raise ValueError("Unexpected Commons license: "+license)
        p["commons_metadata"] = {k:meta.get(k,{}).get("value") for k in ("Artist","LicenseShortName","LicenseUrl","Credit")}
        return info.get("thumburl",info["url"])
    if p["name"] in DIRECT:
        return DIRECT[p["name"]]
    raise ValueError("Exact direct asset URL not yet established; manual download required")
def main():
    ROOT.mkdir(exist_ok=True)
    selection = json.loads(Path("studio/v3-input/paris-photo-selection.json").read_text())
    results = []
    for i,p in enumerate(selection["photos"],1):
        p = dict(p)
        try:
            existing = ROOT / f"{i:02d}.webp"
            if existing.exists():
                with Image.open(existing) as cached:
                    cached.verify()
                p.update(asset=existing.name, status="reused_from_prior_artifact")
                results.append(p)
                print(p["name"],p["status"],flush=True)
                (ROOT/"manifest.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
                continue
            url = resolve(p)
            raw = get(url)
            if len(raw)>35_000_000:
                raise ValueError("Image exceeds size limit")
            with Image.open(io.BytesIO(raw)) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1200,1200))
                dest = ROOT / f"{i:02d}.webp"
                im.save(dest,"WEBP",quality=85)
                p.update(asset=dest.name, image_url=url, dimensions=list(im.size), status="downloaded")
        except Exception as e:
            p.update(status="failed",error=str(e))
        results.append(p)
        print(p["name"],p["status"],p.get("error",""),flush=True)
        (ROOT/"manifest.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
        time.sleep(2)
    if any(p["status"] not in {"downloaded","reused_from_prior_artifact"} for p in results):
        raise SystemExit(1)
if __name__=="__main__":
    main()
