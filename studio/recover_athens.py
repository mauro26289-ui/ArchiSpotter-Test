import json,re
from pathlib import Path
p=Path("studio-output-v3/gastronomy-v3.json")
r=json.loads(p.read_text())
categories={"Galaktoboureko":"street_food","Kleftiko":"restaurant","Melomakarona":"street_food","Giouvetsi":"restaurant"}
names=list(categories)
for file in sorted(p.parent.glob("raw-batch-*.json")):
    response=json.loads(file.read_text())
    raw="".join(c["text"] for o in response["output"] if o["type"]=="message" for c in o["content"] if c["type"]=="output_text").strip()
    if raw.startswith("```"):raw=raw.split("\n",1)[1].rsplit("```",1)[0]
    for d in json.loads(raw)["dishes"]:
        n=d["name"]
        if n not in categories or any(x["name"]==n for x in r["dishes"]):continue
        assert all(len(d[k].split())>=25 for k in ("es","en","it"))
        assert d["sources"] and all(u.startswith("https://") for u in d["sources"])
        r["dishes"].append(dict(rank=7+names.index(n),name=n,category=categories[n],languages={k:{"description":d[k]} for k in ("es","en","it")},sources=d["sources"],image=None,image_status="pending_license_verification",editorial_status="pending_source_and_length_review"))
r["dishes"].sort(key=lambda d:d["rank"])
assert len(r["dishes"])==10
r["publication_allowed"]=False
p.write_text(json.dumps(r,ensure_ascii=False,indent=2))
print("Recovered 10 dishes without paid calls")
