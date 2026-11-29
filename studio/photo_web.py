"""Web-first photo discovery. Unverified licenses never enter the approved pool."""
import json,re,urllib.request
from urllib.parse import urljoin,urlsplit
from html.parser import HTMLParser
from city_discovery import search
class Metadata(HTMLParser):
    def __init__(self):
        super().__init__(); self.meta={}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta":
            k=a.get("property") or a.get("name")
            if k and a.get("content"): self.meta[k]=a["content"]
def discover_pages(city,dish):
    result,urls=search("Find photographs of the actual prepared dish "+json.dumps(dish["name"],ensure_ascii=False)+" associated with "+json.dumps(city,ensure_ascii=False)+". Search ordinary recipe, tourism and food photography websites. Prioritize individual Flickr photo pages explicitly marked Creative Commons Attribution or Attribution-ShareAlike, or CC0. Exclude albums, groups, tags, galleries and restaurant review pages. Return JSON object with pages array of source page URLs only, not invented image URLs. Include at most six pages.")
    from city_evidence import canonical
    allowed={canonical(u) for u in urls}
    return list(dict.fromkeys(u for u in result.get("pages",[]) if isinstance(u,str) and canonical(u) in allowed))[:6]
def inspect_page(url):
    if urlsplit(url).scheme!="https": raise ValueError("HTTPS required")
    req=urllib.request.Request(url,headers={"User-Agent":"ArchiSpotterStudio/0.1"})
    with urllib.request.urlopen(req,timeout=15) as response:
        parser=Metadata();parser.feed(response.read(1500000).decode("utf-8",errors="replace"))
    m=parser.meta
    preview=urljoin(url,m.get("og:image") or m.get("twitter:image") or "")
    return {"source":url,"preview":preview if preview!=url and urlsplit(preview).scheme=="https" else None,"description":m.get("og:title",""),"license_status":"unverified","publication_allowed":False}
def main():
    from pathlib import Path
    manifest=json.loads(Path("studio-city/photo-manifest.json").read_text())
    report={"city":manifest["city"],"dishes":[],"publication_allowed":False}
    out=Path("studio-city/web-photos.json")
    for dish in manifest["dishes"]:
        row={"name":dish["name"],"candidates":[],"errors":[]};report["dishes"].append(row)
        try:
            for url in discover_pages(manifest["city"],dish):
                try:
                    candidate=inspect_page(url)
                    from photo_license import inspect,photo_id
                    if not photo_id(url) or not candidate.get("preview"): continue
                    candidate["license_check"]=inspect(candidate)
                    row["candidates"].append(candidate)
                except Exception as exc: row["errors"].append({"source":url,"error":type(exc).__name__})
        except Exception as exc: row["errors"].append({"error":type(exc).__name__})
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
