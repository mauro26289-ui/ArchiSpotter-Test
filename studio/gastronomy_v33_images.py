"""Targeted image review queue; Google links are discovery only."""
import json,html,urllib.parse
from pathlib import Path
QUERIES={
"Pastel de Belém":"pastéis de Belém pastelaria original Lisboa",
"Pastel de nata":"pastel de nata português massa folhada creme",
"Carne de porco à Alentejana":"carne de porco à alentejana amêijoas batatas fritas",
"Frango assado com piri piri":"frango assado na brasa molho piri piri português",
"Polvo à Lagareiro":"polvo à lagareiro batatas a murro azeite",
"Prego":"prego no pão bife alho português",
"Bacalhau à brás":"bacalhau à brás batata palha ovo azeitonas",
"Bitoque":"bitoque português bife ovo estrelado batatas fritas",
"Pão com chouriço":"pão com chouriço português forno cortado",
"Bacalhau":"bacalhau salgado seco inteiro português"}
def queue(report):
    return [{"name":d["name"],"rank":d["rank"],"query":QUERIES.get(d["name"],d["name"]+" "+report["country"]+" traditional food"),
             "rejected_urls":sorted({u for c in d.get("image_candidates",[]) for u in (c.get("page"),c.get("image_url")) if u}),
             "status":"pending_visual_and_license_review"} for d in report["dishes"]]
def google_link(query):
    return "https://www.google.com/search?"+urllib.parse.urlencode({"q":query,"tbm":"isch"})
def render(rows):
    esc=lambda x:html.escape(str(x),quote=True)
    return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Photo review</title><style>body{font:16px system-ui;max-width:800px;margin:24px auto;padding:16px}section{border-bottom:1px solid #ddd;padding:12px}</style><h1>Lisboa — nueva búsqueda</h1>'+''.join('<section><h2>'+esc(r["rank"])+'. '+esc(r["name"])+'</h2><p>'+esc(r["query"])+'</p><a href="'+esc(google_link(r["query"]))+'">Google Imágenes</a></section>' for r in rows)
if __name__=="__main__":
    import sys
    rows=queue(json.loads(Path(sys.argv[1]).read_text()))
    Path("photo-review-queue.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    Path("lisboa-nueva-busqueda.html").write_text(render(rows))
