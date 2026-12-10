"""Source hygiene for the autonomous pipeline.

A URL written by the model is only accepted if the web search really consulted or
cited it, so invented links never reach the report.
"""
import json
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

EXCLUDED_HOSTS = ("tasteatlas.com", "wikipedia.org", "wikiwand.com", "centipedia.org", "dbpedia.org", "alchetron.com",
                  "wikimili.com", "everybodywiki.com", "justapedia.org", "infogalactic.com", "fandom.com", "reddit.com",
                  "quora.com")


def loose(text):
    """Case-, accent- and punctuation-insensitive key for comparing names."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def clean_url(url):
    """Drop tracking parameters and fragments."""
    parts = urlsplit(str(url).strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_")]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def host(url):
    name = (urlsplit(str(url)).hostname or "").lower()
    return name[4:] if name.startswith("www.") else name


def canon(url):
    """Host plus path, ignoring scheme, www, query, fragment and a trailing slash."""
    return host(url) + urlsplit(clean_url(url)).path.rstrip("/")


def excluded(url):
    name = host(url)
    return any(name == bad or name.endswith("." + bad) for bad in EXCLUDED_HOSTS)


def output_json(response):
    """Parse the JSON object the model wrote in its message output."""
    parts = [p.get("text", "") for item in response.get("output", []) if item.get("type") == "message"
             for p in item.get("content", []) if p.get("type") == "output_text"]
    raw = "".join(parts).strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError("Model output is not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("Model output is not a JSON object")
    return data


def consulted(response):
    """Canonical URLs the search consulted (action sources) or the answer cited (annotations)."""
    known = set()
    for item in response.get("output", []):
        if item.get("type") == "web_search_call":
            for source in (item.get("action") or {}).get("sources") or []:
                if isinstance(source, dict) and isinstance(source.get("url"), str):
                    known.add(canon(source["url"]))
        elif item.get("type") == "message":
            for part in item.get("content", []):
                for note in part.get("annotations") or []:
                    if note.get("type") == "url_citation" and isinstance(note.get("url"), str):
                        known.add(canon(note["url"]))
    return known


def bind(values, known):
    """Split the URLs found in `values` into (bound, unbound).

    bound   = http(s), not an excluded site, and present in `known`.
    unbound = everything else (invented, excluded or malformed), kept for transparency.
    """
    found = [u.rstrip(".,;") for value in values if isinstance(value, str)
             for u in re.findall(r"https?://[^\s)\]\"'<>]+", value)]
    bound, unbound = [], []
    for url in dict.fromkeys(clean_url(u) for u in found):
        (bound if host(url) and not excluded(url) and canon(url) in known else unbound).append(url)
    return bound, unbound


# Pages that can show a dish is sold somewhere but cannot support a claim about its history.
WEAK_LABELS = {"opentable", "restaurantguru", "tripadvisor", "yelp", "thefork", "ubereats", "deliveroo", "justeat",
               "just-eat", "zomato", "foursquare", "resy", "toasttab", "sevenrooms", "facebook", "instagram",
               "tiktok", "pinterest"}
WEAK_PATH_WORDS = {"menu", "menus", "recipe", "recipes", "restaurant", "restaurants", "booking", "book",
                   "reservations", "order"}


def weak_source(url):
    """True for restaurant, menu, booking, review, delivery, recipe and social pages."""
    parts = urlsplit(str(url))
    labels = (parts.hostname or "").lower().split(".")
    if WEAK_LABELS & set(labels):
        return True
    if "google" in labels and parts.path.lower().startswith("/maps"):
        return True
    return bool(WEAK_PATH_WORDS & {seg for seg in re.split(r"[/_-]+", parts.path.lower()) if seg})


def independent_hosts(urls):
    return len({host(u) for u in urls if host(u)})
