import json,os,urllib.request
from city_evidence import canonical
from city_discovery import search
from gastronomy_audit import publisher

def document(city,country,row,research=search):
    data,urls=research("Research facts only, no translations. Start with a targeted search for the dish on site:tasteatlas.com using its local name. If available, use TasteAtlas as a discovery lead for ingredients and regional identity, then search independent official tourism, culinary institutions and local publications to corroborate each claim. If TasteAtlas has no entry, continue with local sources. TasteAtlas alone is insufficient and must not be treated as proof of historical origin. Prioritize cultural tradition, family customs, celebrations and culinary heritage over invention dates or exact birthplace. Do not search repeatedly for an unknown origin. A century or approximate period still requires evidence. If origins are unclear, classify as uncertain and document cultural tradition instead. Prioritize official tourism, culinary institutions and independent reputable publications; avoid mirrors. Never use Wikipedia, Wikimedia, Wiktionary or encyclopedia mirrors as evidence. Search using the local language and exclude those domains. Seek at least two independent publishers. Return category (restaurant or street_food), classify by typical serving context, not portability. Return origin_kind (documented, legend, uncertain), facts array of objects with text and sources (exact URLs actually retrieved), covering ingredients, local tradition and origin only when supported. Do not invent dates or legends. A documented tradition does not establish a documented origin; use uncertain when origin is unknown. Data: "+json.dumps([city,country,row],ensure_ascii=False))
    allowed={canonical(u) for u in urls if canonical(u)}
    facts=[]
    for f in data.get("facts",[]):
        if not isinstance(f,dict) or not isinstance(f.get("text"),str) or not f["text"].strip():continue
        sources=sorted({canonical(u) for u in (f.get("sources") or []) if canonical(u)} & allowed)
        sources=[u for u in sources if publisher(u)]
        if sources and not any(x["text"].strip().casefold()==f["text"].strip().casefold() for x in facts):facts.append({"text":f["text"],"sources":sources})
    kind=data.get("origin_kind")
    return {"category":data.get("category") if data.get("category") in ("restaurant","street_food") else row.get("category"),"facts":facts,"origin_kind":kind if kind in ("documented","legend","uncertain") else "uncertain","cited_urls":urls}

def editorial(prompt):
    payload={"model":"gpt-4.1-mini","input":prompt,"text":{"format":{"type":"json_schema","name":"gastronomy_editorial","strict":True,"schema":{"type":"object","properties":{"languages":{"type":"object","properties":{lang:{"type":"object","properties":{"description":{"type":"string"},"history":{"type":"string"}},"required":["description","history"],"additionalProperties":False} for lang in ("es","en","it")},"required":["es","en","it"],"additionalProperties":False}},"required":["languages"],"additionalProperties":False}}},"max_output_tokens":3000}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as response:raw=json.load(response)
    if raw.get("status")!="completed":raise ValueError("Incomplete editorial response")
    return json.loads("".join(c["text"] for o in raw.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"))

def draft(row,doc,write=editorial):
    result=write("Return JSON with exactly this structure: {\"languages\":{\"es\":{\"description\":\"\",\"history\":\"\"},\"en\":{\"description\":\"\",\"history\":\"\"},\"it\":{\"description\":\"\",\"history\":\"\"}}}. Use only supplied facts. Preserve correct previous text where revision_context is supplied; fix only unsupported claims and maintain equivalent meaning in all languages. Never infer ingredients or dates. Distinguish first written mention from origin. Description: ingredients and presentation, 25-55 words. History: distinct brief cultural history or tradition, no repetition. Exact dates, birthplace and inventor are optional. If origin is unclear, explain documented cultural heritage instead; never infer a century. Spanish uses ti, not vos. If unknown say so; label legends explicitly. Natural native language, no URLs, citations or Markdown in text. Data: "+json.dumps([row,doc],ensure_ascii=False))
    return {**{k:v for k,v in row.items() if k!="revision_context"},"origin_kind":doc["origin_kind"],"languages":result.get("languages"),"sources":sorted({u for f in doc["facts"] for u in f["sources"]}),"cited_urls":doc["cited_urls"],"documentation":doc}
