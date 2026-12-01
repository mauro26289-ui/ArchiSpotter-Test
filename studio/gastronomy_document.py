import json,os,urllib.request,re
from city_evidence import canonical
from city_discovery import search
from gastronomy_audit import publisher

DOCUMENT_SCHEMA={"type":"object","properties":{"category":{"type":"string","enum":["restaurant","street_food"]},"origin_kind":{"type":"string","enum":["documented","legend","uncertain"]},"facts":{"type":"array","items":{"type":"object","properties":{"text":{"type":"string"},"sources":{"type":"array","items":{"type":"string"}}},"required":["text","sources"],"additionalProperties":False}}},"required":["category","origin_kind","facts"],"additionalProperties":False}

def document_search(prompt):
    return search(prompt,schema=DOCUMENT_SCHEMA)

def normalize_document(data,urls,row):
    allowed={canonical(u) for u in urls if canonical(u)}
    facts=[]
    for f in data.get("facts",[]):
        if not isinstance(f,dict) or not isinstance(f.get("text"),str):continue
        raw=f.get("sources") or f.get("source") or []
        if isinstance(raw,str):raw=[raw]
        if not isinstance(raw,list):continue
        candidates=[]
        for u in raw:
            if not isinstance(u,str):continue
            links=re.findall(r"\]\((https://[^\s)]+)\)",u)
            candidates.extend(links or [u])
        sources=sorted({canonical(u) for u in candidates if canonical(u)} & allowed)
        sources=[u for u in sources if publisher(u)]
        text=re.sub(r"\s*\(?\[[^\]]+\]\(https://[^\s)]+\)\)?","",f["text"]).strip()
        if text and sources and not any(x["text"].strip().casefold()==text.casefold() for x in facts):facts.append({"text":text,"sources":sources})
    kind=data.get("origin_kind")
    return {"category":data.get("category") if data.get("category") in ("restaurant","street_food") else row.get("category"),"facts":facts,"origin_kind":kind if kind in ("documented","legend","uncertain") else "uncertain","cited_urls":urls}

def document(city,country,row,research=document_search):
    data,urls=research("Research facts only, no translations. Start with official city and regional tourism and culinary institutions using the local dish name. Supplement with independent reputable local publications. No particular provider is mandatory. Do not attempt automated extraction from restricted sites. Prioritize cultural tradition, family customs, celebrations and culinary heritage over invention dates or exact birthplace. Do not search repeatedly for an unknown origin. A century or approximate period still requires evidence. If origins are unclear, classify as uncertain and document cultural tradition instead. Prioritize official tourism, culinary institutions and independent reputable publications; avoid mirrors. Never use Wikipedia, Wikimedia, Wiktionary or encyclopedia mirrors as evidence. Search using the local language and exclude those domains. Seek at least two independent publishers. Return category (restaurant or street_food), classify by typical serving context, not portability. Return origin_kind (documented, legend, uncertain), facts array of objects with text and sources (exact URLs actually retrieved), covering ingredients, local tradition and origin only when supported. Do not invent dates or legends. A documented tradition does not establish a documented origin; use uncertain when origin is unknown. Data: "+json.dumps([city,country,row],ensure_ascii=False))
    return normalize_document(data,urls,row)

def editorial(prompt):
    payload={"model":"gpt-4.1-mini","input":prompt,"text":{"format":{"type":"json_schema","name":"gastronomy_editorial","strict":True,"schema":{"type":"object","properties":{"languages":{"type":"object","properties":{lang:{"type":"object","properties":{"description":{"type":"string"},"history":{"type":"string"}},"required":["description","history"],"additionalProperties":False} for lang in ("es","en","it")},"required":["es","en","it"],"additionalProperties":False}},"required":["languages"],"additionalProperties":False}}},"max_output_tokens":3000}
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as response:raw=json.load(response)
    if raw.get("status")!="completed":raise ValueError("Incomplete editorial response")
    return json.loads("".join(c["text"] for o in raw.get("output",[]) if o.get("type")=="message" for c in o.get("content",[]) if c.get("type")=="output_text"))

def draft(row,doc,write=editorial):
    failed=(row.get("revision_context") or {}).get("failed_checks",[])
    history_policy=("REVISION REQUIREMENT: write only a short documented cultural tradition. Omit all origin theories, invention claims, dates and causal historical narratives. If no distinct supported tradition remains, leave history empty in ES, EN and IT. Do not change the description unless separately flagged. " if "origin" in failed else "")
    result=write(history_policy+"Return JSON with exactly this structure: {\"languages\":{\"es\":{\"description\":\"\",\"history\":\"\"},\"en\":{\"description\":\"\",\"history\":\"\"},\"it\":{\"description\":\"\",\"history\":\"\"}}}. Use only supplied facts. Preserve correct previous text where revision_context is supplied; fix only unsupported claims and maintain equivalent meaning in all languages. Never infer ingredients or dates. Distinguish first written mention from origin. Description: ingredients and presentation, 25-55 words. History: distinct brief cultural history or tradition, no repetition. Exact dates, birthplace and inventor are optional. When revision_context reports a failed origin check, DELETE disputed optional origin theories, dates and inventor claims rather than rephrasing them. Use only undisputed documented cultural customs or heritage; if none remain, return an empty history in all three languages rather than inventing content. If origin is unclear, explain documented cultural heritage instead; never infer a century. Spanish uses ti, not vos. If unknown say so; label legends explicitly. Natural native language, no URLs, citations or Markdown in text. Data: "+json.dumps([row,doc],ensure_ascii=False))
    languages=result.get("languages")
    kind=doc["origin_kind"]
    if "origin" in failed or (isinstance(languages,dict) and all(not languages.get(l,{}).get("history","").strip() for l in ("es","en","it"))):kind="uncertain"
    return {**{k:v for k,v in row.items() if k!="revision_context"},"origin_kind":kind,"languages":languages,"sources":sorted({u for f in doc["facts"] for u in f["sources"]}),"cited_urls":doc["cited_urls"],"documentation":doc}
