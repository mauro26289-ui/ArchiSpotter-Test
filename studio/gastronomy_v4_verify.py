"""Local, free check that a story's key facts really appear on the page it cites.

This is a heuristic, not proof: a page that mentions the same names and dates can still
disagree with the story. It catches stories whose cited page says nothing about them.
Page text is only searched, never shown to a model, so it cannot give instructions.
"""
import html
import ipaddress
import re
import urllib.request
from urllib.parse import urlsplit

from gastronomy_v4_sources import loose

MAX_BYTES = 1_500_000
TIMEOUT = 15
MIN_FOUND = 2
PASS_RATIO = 0.6
STOP_WORDS = {"and", "the", "of", "de", "la", "el", "los", "las", "y", "e", "di", "del", "da", "a", "in", "at"}


def safe_host(name):
    """Reject hosts that point at the machine itself or a private network."""
    name = (name or "").lower().rstrip(".")
    if not name or name == "localhost" or "." not in name.strip("[]") and ":" not in name:
        return False
    if name.endswith((".local", ".internal", ".localhost", ".lan")):
        return False
    try:
        ip = ipaddress.ip_address(name.strip("[]"))
    except ValueError:
        return True
    return ip.is_global


def page_text(raw, charset="utf-8"):
    text = raw.decode(charset or "utf-8", "replace")
    text = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return html.unescape(text)


def fetch_page(url):
    """Download a public web page as plain text. Raises OSError or ValueError on any problem."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not safe_host(parts.hostname):
        raise ValueError("URL not allowed")
    req = urllib.request.Request(url, headers={"User-Agent": "ArchiSpotter/4.1 (source check)",
                                               "Accept": "text/html,text/plain;q=0.9"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        if not safe_host(urlsplit(response.geturl()).hostname):
            raise ValueError("Redirected to a disallowed host")
        kind = response.headers.get_content_type()
        if kind not in ("text/html", "text/plain", "application/xhtml+xml"):
            raise ValueError("Not a text page")
        data = response.read(MAX_BYTES + 1)[:MAX_BYTES]
        charset = response.headers.get_content_charset()
    return page_text(data, charset)


def tokens(text):
    return [t for t in loose(text).split() if t not in STOP_WORDS]


def clean_keywords(keywords, story_text):
    """Keywords must be 2-5 distinct short strings whose words all occur in the story itself."""
    out, seen = [], set()
    story_words = set(tokens(story_text))
    for item in keywords if isinstance(keywords, list) else []:
        word = " ".join(str(item).split())
        toks = tokens(word)
        if not (2 <= len(word) <= 40) or not toks or tuple(toks) in seen:
            continue
        if not set(toks) <= story_words:
            continue
        seen.add(tuple(toks))
        out.append(word)
    return out if 2 <= len(out) <= 5 else []


GENERIC_CAPS = {"london", "england", "britain", "british", "english", "uk", "united", "kingdom", "the", "a", "an", "in",
                "it", "its", "this", "that", "they", "he", "she", "one", "some", "when", "while", "after", "before", "by",
                "for", "from", "with", "as", "at", "on", "of", "and", "but", "or", "legend", "according", "today", "now",
                "eastern", "european", "jewish", "working", "class"}


def derive_keywords(story, dish_name="", limit=5):
    """Checkable facts taken from the story itself: years, decades and capitalised names (never from the model)."""
    story = str(story or "")
    skip = set(loose(dish_name).split())
    found = []
    for m in re.finditer(r"\b(1[0-9]{3}s?|20[0-2][0-9]s?)\b", story):
        found.append(m.group(1))
    for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)*)", story):
        words = [w for w in m.group(1).split() if loose(w) not in GENERIC_CAPS and loose(w) not in skip]
        if words:
            found.append(" ".join(words))
    out, seen = [], set()
    for item in found:
        key = loose(item)
        if key and key not in seen and len(item) <= 40:
            seen.add(key)
            out.append(item)
    return out[:limit] if len(out) >= 2 else []


def check_keywords(keywords, text):
    """Returns (passed, found, missing) for keywords searched in a page's text."""
    words = set(tokens(text))
    normalized = " " + " ".join(tokens(text)) + " "
    found = [k for k in keywords if (t := tokens(k)) and (" " + " ".join(t) + " ") in normalized]
    missing = [k for k in keywords if k not in found]
    passed = len(found) >= MIN_FOUND and len(found) / len(keywords) >= PASS_RATIO
    return passed, found, missing
