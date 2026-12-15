import json,re,urllib.request,os,argparse,hashlib
from urllib.parse import quote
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
def author_name(value):
    if isinstance(value,str):return value.strip()
    if isinstance(value,dict):return author_name(value.get("name"))
    if isinstance(value,list):return "; ".join(dict.fromkeys(filter(None,map(author_name,value))))
    return ""

def photo_id(url):
    p=urlsplit(url)
    m=re.fullmatch(r"/photos/[^/]+/(\d+)/?",p.path)
    return m.group(1) if p.hostname in ("flickr.com","www.flickr.com") and m else None
def inspect_provider(row):
    provider=row["provider"]
    pid=str(row.get("id",""))
    if not re.fullmatch(r"[A-Za-z0-9_-]+",pid):return {"status":"exact_photo_required"}
    if provider=="Pexels":
        if not pid.isdigit():return {"status":"exact_photo_required"}
        url="https://api.pexels.com/v1/photos/"+pid
        key=os.getenv("PEXELS_API_KEY","").strip()
        headers={"Authorization":key}
    else:
        url="https://api.unsplash.com/photos/"+quote(pid,safe="")
        key=os.getenv("UNSPLASH_ACCESS_KEY","").strip()
        headers={"Authorization":"Client-ID "+key}
    if not key:return {"status":"missing_key"}
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=20) as response:
        data=json.load(response)
    if provider=="Pexels":
        source,author,images,license=data["url"],data["photographer"],data["src"],"https://www.pexels.com/license/"
    else:
        source,author,images,license=data["links"]["html"],data["user"]["name"],data["urls"],"https://unsplash.com/license"
    if str(data["id"])!=pid or source!=row.get("source") or row.get("preview") not in images.values() or not author or author!=row.get("author"):
        return {"status":"exact_photo_mismatch"}
    return {"status":"license_candidate","license_url":license,"author":author,"evidence":source,"provider_api":url}

def inspect(row):
    if row.get("provider") in ("Unsplash","Pexels"):return inspect_provider(row)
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
            reusable=p.scheme in ("http","https") and p.hostname=="creativecommons.org" and bool(re.fullmatch(r"/(?:licenses/(?:by|by-sa)/[234]\.0|publicdomain/(?:zero|mark)/1\.0)/?",p.path))
            author=author_name(obj.get("creator") or obj.get("author"))
            return {"status":"license_candidate" if reusable and author else "restricted_or_unknown","license_url":license,"author":author,"evidence":row["source"]}
    return {"status":"no_exact_license_metadata"}
def license_scope(row):
    return hashlib.sha256(json.dumps([row.get(k) for k in ("provider","id","source","preview","author","license_url")],ensure_ascii=False).encode()).hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",default="studio-city/web-photo-review.json")
    parser.add_argument("--output",default="studio-city/web-photo-licenses.json")
    args=parser.parse_args()
    path=Path(args.input)
    report=json.loads(path.read_text())
    output=Path(args.output)
    prior=json.loads(output.read_text()) if output.exists() else {}
    approved={}
    if (prior.get("city"),prior.get("country"))==(report.get("city"),report.get("country")):
        for dish in prior.get("dishes",[]):
            for row in dish.get("candidates",[]):
                check=row.get("license_check",{})
                if check.get("status")=="license_candidate" and check.get("scope")==license_scope(row):
                    approved[(dish["name"],check["scope"])]=check
    for dish in report["dishes"]:
        for row in dish["candidates"]:
            if not (row.get("visual_pass") or row.get("review_status")=="visual_candidate"):continue
            scope=license_scope(row)
            saved=approved.get((dish["name"],scope))
            try:row["license_check"]=dict(saved) if saved else dict(inspect(row),scope=scope)
            except Exception as e:row["license_check"]={"status":"error","error":type(e).__name__}
            row["publication_allowed"]=False
    report["publication_allowed"]=False
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
