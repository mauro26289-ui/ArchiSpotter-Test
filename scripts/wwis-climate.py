"""Download climate normals from the WMO World Weather Information Service (worldweather.wmo.int).

  python scripts/wwis-climate.py list COUNTRIES OUT_DIR   -> OUT_DIR/city-list.txt (cities of those countries)
  python scripts/wwis-climate.py fetch IDS OUT_DIR        -> OUT_DIR/<id>.json (the service's own JSON, unchanged)

The data stays as the service publishes it; the "climate" of each city in content/ is written from it after
review, so every number in the app can be traced to its WMO page."""
import json
import os
import sys
import time
import urllib.request

BASE = 'https://worldweather.wmo.int/en/json/'
HEADERS = {'User-Agent': 'travel-guide-climate/1.0'}


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=40) as r:
                return r.read()
        except Exception as e:  # network hiccups: retry with backoff
            print('retry', url, e, file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise SystemExit('could not download ' + url)


def main():
    mode, arg, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    if mode == 'list':
        wanted = [c.strip().lower() for c in arg.split(',') if c.strip()]
        text = get(BASE + 'full_city_list.txt').decode('utf-8', 'replace')
        lines = [l for l in text.splitlines() if l.split(';')[0].strip('"').lower() in wanted]
        open(os.path.join(out, 'city-list.txt'), 'w').write('\n'.join(lines) + '\n')
        print(len(lines), 'cities')
    elif mode == 'fetch':
        for cid in arg.split(','):
            cid = cid.strip()
            if not cid.isdigit():
                raise SystemExit('bad id ' + cid)
            data = json.loads(get(BASE + cid + '_en.json'))
            json.dump(data, open(os.path.join(out, cid + '.json'), 'w'), ensure_ascii=False, indent=1)
            months = (data.get('city', {}).get('climate', {}) or {}).get('climateMonth') or []
            print(cid, data.get('city', {}).get('cityName'), len(months), 'months')
            time.sleep(1)
    else:
        raise SystemExit('mode is list or fetch')


main()
