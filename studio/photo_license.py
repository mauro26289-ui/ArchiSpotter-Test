import json,re,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from html.parser import HTMLParser
class Meta(HTMLParser):
    def __init__(self):
        super().__init__();self.scripts=[];self.active=False
    def handle_starttag(self,tag,attrs):
        if tag=="script" and dict(attrs).get("type")=="application/ld+json": self.active=True;self.scripts.append("")
    def handle_endtag(self,tag):
        if tag=="script":self.active=False
    def handle_data(self,data):
        if self.active:self.scripts[-1]+=data
def objects(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from objects(v)
    elif isinstance(x,list):
        for v in x:yield from objects(v)
def photo_id(url):
    p=urlsplit(url)
    m=re.fullmatch(r"/photos/[^/]+/(\d+)/?",p.path)
    return m.group(1) if p.hostname in ("flickr.com","www.flickr.com") and m else None
def inspect(row):
    pid=photo_id(row["source"])
    if not pid or not re.search(r"/"+pid+r"_",row.get("preview","")):return {"status":"exact_photo_required"}
    req=urllib.request.Request(row["source"],headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=20) as r:
        if photo_id(r.geturl())!=pid:return {"status":"redirect_mismatch"}
        parser=Meta();parser.feed(r.read(3000000).decode("utf-8","replace"))
    for s in parser.scripts:
        try:data=json.loads(s)
        except ValueError:continue
        for obj in objects(data):
            if obj.get("@type")!="ImageObject":continue
            image=obj.get("contentUrl") or obj.get("url") or ""
            if not isinstance(image,str) or not re.search(r"/"+pid+r"_",image):continue
            license=obj.get("license")
            if not isinstance(license,str):continue
            p=urlsplit(license)
            reusable=p.hostname=="creativecommons.org" and bool(re.fullmatch(r"/(?:licenses/(?:by|by-sa)/[234]\.0|publicdomain/(?:zero|mark)/1\.0)/?",p.path))
            return {"status":"license_candidate" if reusable else "restricted_or_unknown","license_url":license,"author":obj.get("creator") or obj.get("author"),"evidence":row["source"]}
    return {"status":"no_exact_license_metadata"}
def main():
    path=Path("studio-city/web-photo-review.json")
    report=json.loads(path.read_text())
    for dish in report["dishes"]:
        for row in dish["candidates"]:
            if not row.get("visual_pass"):continue
            try:row["license_check"]=inspect(row)
            except Exception as e:row["license_check"]={"status":"error","error":type(e).__name__}
            row["publication_allowed"]=False
    Path("studio-city/web-photo-licenses.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
