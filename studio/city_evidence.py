from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

def canonical(value):
    if not isinstance(value,str): return ""
    p=urlsplit(value)
    if p.scheme!="https" or not p.hostname: return ""
    query=urlencode(sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith("utm_")))
    return urlunsplit(("https",p.netloc.lower(),p.path.rstrip("/") or "/",query,""))

def platform(value, kind):
    if not canonical(value): return False
    host=urlsplit(value).hostname.lower()
    if kind=="google": return host in ("maps.google.com","www.google.com","google.com","maps.app.goo.gl") and ("maps" in value or host=="maps.app.goo.gl")
    return host in ("tripadvisor.com","www.tripadvisor.com","tripadvisor.es","www.tripadvisor.es","tripadvisor.it","www.tripadvisor.it","tripadvisor.co.uk","www.tripadvisor.co.uk")
