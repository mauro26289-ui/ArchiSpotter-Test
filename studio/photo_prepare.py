import hashlib, html, io, json, re, sys, unicodedata
from pathlib import Path
from urllib.parse import urlencode, urlparse, unquote
from urllib.request import Request, urlopen
from PIL import Image, ImageOps

UA = "ArchiSpotterStudio/0.2 (https://github.com/mauro26289-ui/ArchiSpotter-Test)"
Image.MAX_IMAGE_PIXELS = 40000000
def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode().lower()).strip("-")
def get(url, host, limit):
    if urlparse(url).scheme != "https" or urlparse(url).hostname != host:
        raise ValueError("Unexpected source host")
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=60) as response:
        if urlparse(response.geturl()).hostname != host:
            raise ValueError("Unexpected redirect")
        data = response.read(limit+1)
    if len(data)>limit:
        raise ValueError("Response too large")
    return data
def plain(s):
    return html.unescape(re.sub(r"<[^>]*>", "", s)).strip()
def metadata(s):
    if s["provider"] != "Wikimedia Commons":
        raise ValueError("Provider not supported for local storage")
    q = urlencode({"action":"query","format":"json","pageids":s["id"],"prop":"imageinfo","iiprop":"url|size|mime|extmetadata"})
    page = json.loads(get("https://commons.wikimedia.org/w/api.php?"+q,"commons.wikimedia.org",2000000))["query"]["pages"][s["id"]]
    if page["ns"] != 6 or unquote(urlparse(s["source"]).path).replace("_"," ") != "/wiki/"+page["title"].replace("_"," "):
        raise ValueError("File identity mismatch")
    info = page["imageinfo"][0]
    meta = info["extmetadata"]
    val = lambda k: plain(meta.get(k,{}).get("value",""))
    license = val("LicenseShortName")
    license_url = val("LicenseUrl")
    if not re.fullmatch(r"CC BY(?:-SA)? [234]\.0",license):
        raise ValueError("License outside pilot allowlist")
    expected = "https://creativecommons.org/licenses/"+("by-sa" if "-SA" in license else "by")+"/"+license.split()[-1]
    if license_url.replace("http:","https:").rstrip("/") != expected or license != s["license"]:
        raise ValueError("License mismatch")
    author = val("Artist")
    if not author or s["author"].casefold() not in author.casefold():
        raise ValueError("Author mismatch; manual review required")
    if val("Restrictions"):
        raise ValueError("Additional restrictions require review")
    if info["mime"] not in ("image/jpeg","image/png"):
        raise ValueError("Unsupported image format")
    return info, {"author":author,"license":license,"license_url":expected,"source":s["source"],"original":info["url"],"title":page["title"],"credit":val("Credit"),"attribution":val("Attribution"),"changes":"Resized if necessary and converted to WebP"}
def check_dimensions(size):
    w,h = size
    if min(w,h)<600 or max(w,h)>2*min(w,h):
        raise ValueError("Image must have both sides >=600px and aspect ratio between 1:2 and 2:1")
def optimize(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("JPEG","PNG"):
            raise ValueError("Unexpected image format")
        im = ImageOps.exif_transpose(im)
        check_dimensions(im.size)
        im.thumbnail((1600,1600),Image.Resampling.LANCZOS)
        check_dimensions(im.size)
        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        out = io.BytesIO()
        im.save(out,"WEBP",quality=85,method=6)
        return out.getvalue(), im.size
def main():
    m=json.loads(Path(sys.argv[1]).read_text())
    root=Path("studio-assets")/slug(m["country"])/slug(m["city"])
    root.mkdir(parents=True,exist_ok=True)
    report={"city":m["city"],"publication_allowed":False,"photos":[]}
    seen={}
    for dish in m["dishes"]:
        row={"dish":dish["name"]}
        try:
            s=dish["editorial_selection"]
            info, rights=metadata(s)
            raw=get(info["url"],"upload.wikimedia.org",35000000)
            digest=hashlib.sha256(raw).hexdigest()
            if digest in seen:
                raise ValueError("Duplicate image: "+seen[digest])
            data,size=optimize(raw)
            name=slug(dish["name"])+".webp"
            (root/name).write_bytes(data)
            seen[digest]=name
            row.update(rights,file=name,width=size[0],height=size[1],bytes=len(data),original_sha256=digest,quality_exception=s.get("quality_exception",False),status="prepared_pending_final_review")
        except Exception as e:
            row.update(status="blocked",error=str(e))
        report["photos"].append(row)
    (root/"credits.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if any(x["status"]=="blocked" for x in report["photos"]):
        raise SystemExit("Some images require review")
if __name__=="__main__":
    main()
