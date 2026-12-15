import json,re,urllib.request,urllib.parse,html
from pathlib import Path
def inspect(row):
    source=urllib.parse.urlsplit(row["source"])
    ids=urllib.parse.parse_qs(source.query).get("curid",[])
    if source.hostname!="commons.wikimedia.org" or source.scheme!="https":
        return {"status":"invalid_source"}
    params={"action":"query","prop":"imageinfo","iiprop":"url|extmetadata|user|comment","format":"json"}
    if len(ids)==1 and ids[0].isdigit():
        params["pageids"]=ids[0]
    elif not ids and source.path.startswith("/wiki/File:"):
        params["titles"]=urllib.parse.unquote(source.path[len("/wiki/"):])
    else:
        return {"status":"invalid_source"}
    req=urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode(params),headers={"User-Agent":"ArchiSpotterStudio/1.0 (https://github.com/mauro26289-ui/ArchiSpotter-Test)","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as r: data=json.load(r)
    pages=list(data["query"]["pages"].values())
    if len(pages)!=1 or not pages[0].get("imageinfo"):
        return {"status":"no_exact_license_metadata"}
    info=pages[0]["imageinfo"][0]
    meta=info["extmetadata"]
    def value(k):return meta.get(k,{}).get("value","")
    def clean(s):return html.unescape(re.sub(r"<[^>]+>","",s)).strip()
    license_url=value("LicenseUrl").replace("http://","https://").rstrip("/")
    author=clean(value("Artist"))
    if not author:
        # Credit is not necessarily authorship. Only use an explicitly named author.
        credit=clean(value("Credit"))
        match=re.fullmatch(r"(?:Author|Photographer|Creator|Autor|Fotógrafo):\s*(.+)",credit,re.I)
        if match:
            author=match.group(1).strip()
    if author.casefold() in ("unknown","anonymous","own work","desconocido","unbekannt"):
        author=""
    author_basis="metadata"
    if not author:
        comment=clean(info.get("comment",""))
        uploader=info.get("user","")
        if isinstance(uploader,str) and uploader.strip() and re.search(r"\b(?:the photograph was taken by me|I took (?:this|the) (?:photo|photograph))\b",comment,re.I):
            author=uploader.strip()
            author_basis="explicit_self_authorship_in_file_comment"
    def image_key(url):
        p=urllib.parse.urlsplit(url)
        if p.hostname!="upload.wikimedia.org" or p.scheme not in ("http","https"):return None
        return urllib.parse.unquote(p.path)
    original=image_key(info["url"])
    same=bool(original and original==image_key(row["preview"]))
    allowed=bool(re.fullmatch(r"https://creativecommons.org/(licenses/(by|by-sa)/(2\.0|2\.5|3\.0|4\.0)|publicdomain/zero/1\.0)",license_url))
    ok=same and allowed and bool(author) and license_url==row["license_url"].replace("http://","https://").rstrip("/") and not value("Restrictions")
    return {"status":"license_candidate" if ok else "restricted_or_unknown","author":author,"author_basis":author_basis,"license_url":license_url,"evidence":info.get("descriptionurl"),"image_matches":same,"official_image_url":info["url"],"restrictions":value("Restrictions")}
def main():
    p=Path("studio-city/web-photos.json")
    report=json.loads(p.read_text())
    for dish in report["dishes"]:
        for row in dish["candidates"]:
            if row.get("provider")!="wikimedia":continue
            try:row["license_check"]=inspect(row)
            except Exception as exc:row["license_check"]={"status":"error","error":type(exc).__name__}
    p.write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
