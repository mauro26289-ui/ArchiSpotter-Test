"""Offline candidate filtering; original license verification remains mandatory."""
import json,re,sys,unicodedata
from pathlib import Path
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c))
def filter_rows(report):
    for dish in report["dishes"]:
        accepted=[]; rejected=[]; seen=set()
        for row in sorted(dish["candidates"],key=lambda r:(r.get("provider")!="flickr",r.get("license")!="by",-(r.get("width") or 0)*(r.get("height") or 0))):
            title=norm(row.get("title") or "")
            reason=None
            if min(row.get("width") or 0,row.get("height") or 0)<600:reason="resolution"
            elif not row.get("author"):reason="missing_author"
            elif row.get("license") not in ("by","by-sa","cc0"):reason="license"
            elif re.search(r"museu|museo|museum|ceramica|esmalt|segle|siglo|medieval|arqueologic|reflex daurat",title):reason="non_food"
            elif dish["name"]=="Pa amb tomàquet" and not any(x in title for x in ("tomaquet","tomate","tomato","tumaca")):reason="title_mismatch"
            elif dish["name"]=="Escudella i carn d\'olla" and not any(x in title for x in ("escudella","galets")):reason="title_mismatch"
            key=(norm(row.get("author") or "").replace(" ",""),title)
            if not reason and key in seen:reason="possible_duplicate"
            if reason:rejected.append(dict(row,filter_reason=reason))
            else:
                seen.add(key);accepted.append(dict(row,publication_allowed=False))
        dish["candidates"]=accepted
        dish["rejected"]=rejected
    return report
if __name__=="__main__":
    source=Path(sys.argv[1])
    out=Path(sys.argv[2])
    out.write_text(json.dumps(filter_rows(json.loads(source.read_text())),ensure_ascii=False,indent=2))
