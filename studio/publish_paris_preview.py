import json,re,sys,html
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode
from PIL import Image
sys.path.insert(0,'studio')
from apply_paris_selection import merge
report=merge(json.loads(Path('input-report/gastronomy-v3.json').read_text()),json.loads(Path('studio/v3-input/paris-photo-selection.json').read_text()))
manifest={p['name']:p for p in json.loads(Path('input-photos/manifest.json').read_text())}
old={p['name']:p for p in json.loads(Path('old-photos/manifest.json').read_text())}
street={'Croissant','Crêpes','Galette de Bretagne','Kouign-amann'}
def clean(t):
    return re.sub(r'\s*\(?\[([^\]]+)\]\(https?://[^\s)]+\)\)?','',t).strip()
def urls(values):
    result=[]
    for v in values:
        for u in re.findall(r'https?://[^\s)\]]+',str(v)):
            p=urlsplit(u); u=urlunsplit((p.scheme,p.netloc,p.path,urlencode([(k,v) for k,v in parse_qsl(p.query) if not k.startswith('utm_')]),p.fragment))
            if u not in result: result.append(u)
    return result
groups=[[],[]]; desc=[]; photos=[]; sources=[]
dest=Path('preview/assets/images/food/paris');dest.mkdir(parents=True,exist_ok=True)
for d in sorted(report['dishes'],key=lambda d:d['name'] not in street):
    name=d['name']; groups[int(name not in street)].append(name)
    desc.append([clean(d['languages'][k]['description']) for k in ('es','en','it')]);sources.append(urls(d['sources']))
    p=manifest[name]; prior=old.get(name,{}); meta=prior.get('commons_metadata',{})
    src=Path('input-photos')/p['asset']
    with Image.open(src) as im: im.verify()
    (dest/src.name).write_bytes(src.read_bytes())
    lic=p['license']; lu=meta.get('LicenseUrl') or ('https://creativecommons.org/publicdomain/zero/1.0/' if lic.startswith('CC0') else 'https://www.pickpik.com/terms' if lic.startswith('PickPik') else 'https://creativecommons.org/licenses/'+('by-sa' if 'BY-SA' in lic else 'by')+'/'+lic.split()[-1]+'/')
    author=p.get('author') or html.unescape(re.sub('<[^>]+>','',meta.get('Artist') or '')) or ('PickPik' if lic.startswith('PickPik') else 'CC0')
    photos.append(dict(src='./assets/images/food/paris/'+src.name,original=p['source_url'],author=author,license=lic,licenseUrl=lu))
assert list(map(len,groups))==[4,6] and len(photos)==10 and all(all(t for t in row) for row in desc)
entry=dict(groups=groups,descriptions=desc,photos=photos,sources=sources,variableGroups=True,venues=[],tags=[],fixed=[],city='Paris',address='Paris, France',cache='archi-food-paris-v3')
path=Path('preview/assets/data/food-catalog.js')
s=path.read_text(); marker="window.ArchiSpotterFoodCatalog['fr|París']="
assert marker not in s
path.write_text(s.rsplit('})();',1)[0]+marker+json.dumps(entry,ensure_ascii=False)+';\n})();\n')
print('Paris: 4 + 6 dishes, 30 descriptions, 10 verified image files')
