import argparse,base64,html,json
from pathlib import Path
from urllib.parse import urlsplit

def render(path,output):
    path=Path(path)
    report=json.loads(path.read_text())
    esc=lambda v:html.escape(str(v),quote=True)
    def link(url,label):
        return '<a href="'+esc(url)+'" rel="noopener noreferrer">'+esc(label)+'</a>' if isinstance(url,str) and urlsplit(url).scheme=="https" else ""
    sections=[]
    for lang in ("es","en","it"):
        cards=[]
        for d in report["dishes"]:
            content=d.get("languages",{}).get(lang,{})
            photo=d.get("image") or d.get("ai_image") or {}
            if not isinstance(photo,dict): photo={}
            picture=""
            asset=photo.get("asset")
            if asset:
                root=path.parent.resolve()
                file=(root/asset).resolve()
                if file.is_relative_to(root) and file.is_file() and file.suffix==".webp":
                    picture='<img src="data:image/webp;base64,'+base64.b64encode(file.read_bytes()).decode()+'" alt="'+esc(d["name"])+'">'
            label=photo.get("labels",{}).get(lang,"")
            sources=d.get("sources",[])
            links=" ".join(link(u if isinstance(u,str) else u.get("url"),"Fuente" if lang=="es" else "Source" if lang=="en" else "Fonte") for u in sources if isinstance(u,(str,dict)))
            candidates=" ".join(link(c.get("page"),c.get("alt") or "Candidate") for c in d.get("image_candidates",[]))
            cards.append('<article><h2>'+esc(d["name"])+'</h2>'+picture+'<p>'+esc(label)+'</p><p>'+esc(content.get("description",""))+'</p><p>'+esc(content.get("history",""))+'</p><small>'+esc(photo.get("credit") or photo.get("author") or "")+' '+link(photo.get("page"),"Original")+' '+link(photo.get("license_url"),"License")+'</small><p>'+links+'</p><p>'+esc(d.get("image_status",""))+'</p><p>'+candidates+'</p></article>')
        sections.append('<section id="'+lang+'" '+('hidden' if lang!="es" else '')+'>'+''.join(cards)+'</section>')
    result='<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(report["city"])+'</title><style>body{font:16px system-ui;max-width:1000px;margin:auto;padding:20px;background:#faf8f4;color:#222}article{background:white;padding:20px;margin:16px 0;border-radius:12px}img{width:100%;max-width:600px;border-radius:8px}a{color:#365c70}button{padding:10px;margin:4px}</style><h1>'+esc(report["city"])+' — '+esc(report["country"])+'</h1><p>Review preview / No publication approval</p>'+''.join('<button onclick="show(\''+l+'\')">'+l.upper()+'</button>' for l in ("es","en","it"))+''.join(sections)+'<script>function show(l){document.querySelectorAll("section").forEach(s=>s.hidden=s.id!==l);document.documentElement.lang=l}</script></html>'
    Path(output).write_text(result,encoding="utf-8")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("output")
    a=p.parse_args()
    render(a.report,a.output)
