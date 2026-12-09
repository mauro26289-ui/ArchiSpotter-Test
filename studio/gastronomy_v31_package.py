"""Offline packaging of explicitly approved photos; never calls paid research."""
import json, hashlib, io, urllib.request, html, re, base64
from pathlib import Path
from PIL import Image
def package(report_path, approvals_path, output, fetch=None):
    report=json.loads(Path(report_path).read_text())
    approvals=json.loads(Path(approvals_path).read_text())
    if (report["city"],report["country"])!=(approvals["city"],approvals["country"]):
        raise ValueError("Destination mismatch")
    dishes=report["dishes"]
    if len(dishes)!=10 or [d["rank"] for d in dishes]!=list(range(1,11)):
        raise ValueError("Incomplete ranking")
    approved=approvals["photos"]
    if set(approved)!=set(d["name"] for d in dishes):
        raise ValueError("All ten photos must be explicitly approved")
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    def download(url):
        req=urllib.request.Request(url,headers={"User-Agent":"ArchiSpotter/3.1 (https://github.com/mauro26289-ui/ArchiSpotter-Test)"})
        with urllib.request.urlopen(req,timeout=45) as r:
            data=r.read(30_000_001)
        if len(data)>30_000_000:raise ValueError("Image too large")
        return data
    fetch=fetch or download
    cards=[]; manifest=[]
    for d in dishes:
        p=approved[d["name"]]
        if p.get("approved") is not True or not all(p.get(k) for k in ("image_url","page","license","license_url","author")):
            raise ValueError("Incomplete approval: "+d["name"])
        if p["license"] not in {"CC0","Public Domain"} | {f"CC {kind} {version}" for kind in ("BY","BY-SA") for version in ("1.0","2.0","2.5","3.0","4.0")}:
            raise ValueError("Unsupported license")
        if not all(p[k].startswith("https://") for k in ("image_url","page","license_url")):raise ValueError("HTTPS required")
        key=hashlib.sha256(p["image_url"].encode()).hexdigest()[:20]
        asset=output/(key+".webp")
        try:
            with Image.open(asset) as im:im.verify()
        except (OSError,ValueError):
            with Image.open(io.BytesIO(fetch(p["image_url"]))) as im:
                im.load();im.thumbnail((1000,1000))
                tmp=asset.with_suffix(".tmp")
                im.convert("RGB").save(tmp,format="WEBP",quality=85)
                tmp.replace(asset)
        with Image.open(asset) as im:im.verify()
        manifest.append(dict(name=d["name"],asset=asset.name,**p))
        esc=html.escape
        src="data:image/webp;base64,"+base64.b64encode(asset.read_bytes()).decode()
        texts="".join('<p lang="'+k+'">'+esc(d["languages"][k]["description"])+'</p>' for k in ("es","en","it"))
        links=" ".join('<a href="'+esc(u,quote=True)+'">Fuente / Source / Fonte</a>' for u in d["sources"] if u.startswith("https://"))
        cards.append('<article><h2>'+esc(d["name"])+'</h2><img src="'+src+'" alt="'+esc(d["name"],quote=True)+'">'+texts+links+'<p><a href="'+esc(p["page"],quote=True)+'">'+esc(p["author"])+'</a> · <a href="'+esc(p["license_url"],quote=True)+'">'+esc(p["license"])+'</a> · WebP resized</p></article>')
    (output/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    (output/"preview.html").write_text('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(report["city"])+'</title><style>body{font:16px system-ui;max-width:720px;margin:auto;padding:16px}img{width:100%;max-height:420px;object-fit:contain}article{margin-bottom:32px}p[lang]{display:none}body[data-lang=es] p[lang=es],body[data-lang=en] p[lang=en],body[data-lang=it] p[lang=it]{display:block}</style><body data-lang="es"><h1>'+html.escape(report["city"])+'</h1><select onchange="document.body.dataset.lang=this.value"><option>es</option><option>en</option><option>it</option></select>'+''.join(cards)+'</body></html>')
    return manifest
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    for k in ("report","approvals","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();package(a.report,a.approvals,a.output)
