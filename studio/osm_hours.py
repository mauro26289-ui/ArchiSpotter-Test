"""Fetch the OpenStreetMap opening_hours of every monument with paid entry.

For each monument of content/ whose practical.entry is ticket, book or must, asks the Overpass API for the
named features with opening_hours within 350 m, and writes them all to one JSON file (the raw answer per
monument). The choice of feature and the reading of the hours happen later, by hand, in the repository.
"""
import glob, json, os, sys, time, urllib.parse, urllib.request

out = sys.argv[1]
# resume: monuments already answered (from the last run) are kept and not asked again
result = json.load(open(out)) if os.path.exists(out) else {}
start = time.time()
for f in sorted(glob.glob('content/*/*.json')):
    if f.endswith('countries.json'):
        continue
    try:
        city = json.load(open(f))
    except ValueError:
        continue
    for m in city.get('monuments', []):
        if (m.get('practical') or {}).get('entry') not in ('ticket', 'book', 'must') or not m.get('coordinates'):
            continue
        if city['id'] + '/' + m['id'] in result and result[city['id'] + '/' + m['id']]['elements'] is not None:
            continue
        if time.time() - start > 25 * 60:
            break
        lat, lon = m['coordinates']
        q = f'[out:json][timeout:25];nwr(around:350,{lat},{lon})["opening_hours"]["name"];out tags center;'
        req = urllib.request.Request('https://overpass-api.de/api/interpreter',
                                     data=urllib.parse.urlencode({'data': q}).encode(),
                                     headers={'User-Agent': 'travel-guide-builder/1.0'})
        for attempt in range(3):
            try:
                answer = json.load(urllib.request.urlopen(req, timeout=45))
                break
            except Exception as e:  # busy server: wait and retry
                print('retry', m['id'], e, flush=True)
                time.sleep(15 * (attempt + 1))
        else:
            continue
        result[city['id'] + '/' + m['id']] = {'names': m['names'], 'at': m['coordinates'],
                                               'elements': answer.get('elements', [])}
        print(m['id'], len(answer.get('elements', [])), flush=True)
        json.dump(result, open(out, 'w'), ensure_ascii=False, indent=1)
        time.sleep(2)
json.dump(result, open(out, 'w'), ensure_ascii=False, indent=1)
