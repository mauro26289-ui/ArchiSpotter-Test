"""Download the plain text of a few Wikipedia pages, to check facts written for the app against them.

Usage: python studio/wiki_extracts.py studio/manifests/wiki-check.json studio/manifests/wiki-extracts.json
The manifest is a list of {"id", "pages": ["https://en.wikipedia.org/wiki/…", …]}. Only en/it/es Wikipedia pages
are read, one request every 2 seconds, through the MediaWiki API (text extract, coordinates and the page's final
title after redirects). A page that does not exist is searched by its title and the best hit is read instead.
Pages already in the output are skipped, so it can run again.
"""
import json, sys, time, urllib.parse, urllib.request

UA = 'DimmiFactCheck/1.0 (travel guide content review; https://github.com/mauro26289-ui/ArchiSpotter-Test)'
HOSTS = {'en.wikipedia.org', 'it.wikipedia.org', 'es.wikipedia.org'}


def api(host, params):
    params = dict(params, format='json', formatversion=2)
    url = 'https://%s/w/api.php?%s' % (host, urllib.parse.urlencode(params))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            time.sleep(30 * (attempt + 1))
        finally:
            time.sleep(2)


def page(url):
    p = urllib.parse.urlparse(url)
    if p.netloc not in HOSTS or not p.path.startswith('/wiki/'):
        return {'url': url, 'error': 'not a Wikipedia page'}
    title = urllib.parse.unquote(p.path[len('/wiki/'):]).replace('_', ' ')
    d = api(p.netloc, {'action': 'query', 'redirects': 1, 'prop': 'extracts|coordinates', 'explaintext': 1, 'titles': title})
    pg = d['query']['pages'][0]
    found = title
    if pg.get('missing'):
        s = api(p.netloc, {'action': 'query', 'list': 'search', 'srsearch': title, 'srlimit': 1})
        hits = s['query']['search']
        if not hits:
            return {'url': url, 'missing': True}
        found = hits[0]['title']
        d = api(p.netloc, {'action': 'query', 'redirects': 1, 'prop': 'extracts|coordinates', 'explaintext': 1, 'titles': found})
        pg = d['query']['pages'][0]
    final = pg.get('title', found)
    return {'url': url, 'asked': title, 'title': final, 'searched': final != title and found != title,
            'final_url': 'https://%s/wiki/%s' % (p.netloc, urllib.parse.quote(final.replace(' ', '_'))),
            'coordinates': pg.get('coordinates'), 'text': (pg.get('extract') or '')[:30000]}


def main(manifest, out):
    items = json.load(open(manifest, encoding='utf-8'))
    try:
        done = json.load(open(out, encoding='utf-8'))
    except (OSError, ValueError):
        done = {}
    for it in items:
        got = done.setdefault(it['id'], {})
        for url in it['pages']:
            if url in got and not got[url].get('error'):
                continue
            try:
                got[url] = page(url)
            except Exception as e:  # keep going; the error is written down
                got[url] = {'url': url, 'error': str(e)}
            print(it['id'], url, '->', got[url].get('title') or got[url].get('error') or 'missing', len(got[url].get('text', '')))
        json.dump(done, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
