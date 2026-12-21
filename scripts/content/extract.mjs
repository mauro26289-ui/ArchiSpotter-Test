/* Writes the app's data as one file per city (content/<country>/<city>.json), plus content/countries.json and
   content/routes.json. Step 1 of the data restructuring: the app still reads its old files, and check.mjs proves
   that content/ holds the same data. Run it after changing the old data files, until step 4 makes content/ the
   source. Format: see legacy.mjs.
   Run: node scripts/content/extract.mjs [preview folder] [content folder] */
import fs from 'node:fs';
import path from 'node:path';
import {readApp} from './runtime.mjs';
import {LANGS} from './legacy.mjs';

/** Stable id from a name: lower case, no accents, words joined by "-" (Panteón de Agripa → panteon-de-agripa). */
export function slug(text) {
  return String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}
const langs = list => Object.fromEntries(LANGS.map((l, i) => [l, list[i]]));
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== ''));

export function fromLegacy(s) {
  const cities = [], countries = [];
  const listed = new Set();
  for (const cc of Object.keys(s.countryNames)) {
    const ids = (s.countryCitySamples[cc] || []).map(c => `${cc}/${slug(c[0])}`);
    countries.push(clean({code: cc, names: langs(s.countryNames[cc]), intro: s.countryIntros[cc] && langs(s.countryIntros[cc]),
      cover: s.countryCovers[cc], cities: ids}));
  }
  for (const [cc, list] of Object.entries(s.countryCitySamples)) for (const c of list) {
    const name = c[0], key = cc + '|' + name;
    listed.add(key);
    const seen = new Set();
    const monuments = c[4].map(p => {
      const n = p[0], id = slug(n);
      if (seen.has(id)) throw new Error(`two monuments of ${name} would share the id ${id}`);
      seen.add(id);
      const audioId = s.audioIds[n];
      return clean({id, names: langs(p), listPhoto: p[3], meta: s.meta[n] && langs(s.meta[n][0]), coordinates: s.coordinates[n],
        official: s.official[n], editorial: s.editorial[n], practical: s.practical[n], visitMinutes: s.visitMinutes[key + '|' + n],
        photos: s.photoPairs[n], ownPhotos: s.ownPhotos[n], photoTitle: s.photoTitles[n], splendor: s.splendor[n],
        audio: audioId && clean({id: audioId, recent: s.newAudioIds[audioId] || undefined})});
    });
    cities.push(clean({id: `${cc}/${slug(name)}`, country: cc, names: langs(c), listPhoto: c[3], cover: s.cityCovers[name],
      caption: s.captions[name] && langs(s.captions[name]), guide: s.cityGuides[name], food: s.cityFood[name],
      foodCatalog: s.foodCatalog[key], foodPlaces: s.foodPlaces[key], climate: s.climate[key], hotelPrices: s.hotelPrices[key],
      provisionalSeason: s.provisionalSeason[key], measuredSeason: s.measuredSeason[key], monuments}));
  }
  // cities known only to the food guide (no monuments yet)
  for (const key of Object.keys(s.foodCatalog)) if (!listed.has(key)) {
    const [cc, name] = key.split('|');
    cities.push(clean({id: `${cc}/${slug(name)}`, country: cc, names: {es: name}, foodCatalog: s.foodCatalog[key],
      foodPlaces: s.foodPlaces[key], climate: s.climate[key], monuments: []}));
  }
  return {countries: {countries, listOrder: Object.keys(s.countryCitySamples)}, cities, routes: s.routes};
}

export function write(dir, content) {
  fs.rmSync(dir, {recursive: true, force: true});
  const save = (file, data) => { fs.mkdirSync(path.dirname(file), {recursive: true}); fs.writeFileSync(file, JSON.stringify(data, null, 1) + '\n'); };
  save(path.join(dir, 'countries.json'), content.countries);
  save(path.join(dir, 'routes.json'), content.routes);
  for (const c of content.cities) save(path.join(dir, c.id + '.json'), c);
}

/** Reads content/ back: {countries, cities, routes}. */
export function read(dir) {
  const cities = [];
  for (const cc of fs.readdirSync(dir).filter(f => fs.statSync(path.join(dir, f)).isDirectory()).sort())
    for (const f of fs.readdirSync(path.join(dir, cc)).filter(f => f.endsWith('.json')).sort())
      cities.push(JSON.parse(fs.readFileSync(path.join(dir, cc, f), 'utf8')));
  return {countries: JSON.parse(fs.readFileSync(path.join(dir, 'countries.json'), 'utf8')), cities,
    routes: JSON.parse(fs.readFileSync(path.join(dir, 'routes.json'), 'utf8'))};
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [root = 'preview', out = 'content'] = process.argv.slice(2);
  const content = fromLegacy(await readApp(path.resolve(root)));
  write(path.resolve(out), content);
  const monuments = content.cities.reduce((n, c) => n + c.monuments.length, 0);
  console.log(`content/: ${content.countries.countries.length} countries, ${content.cities.length} cities, ${monuments} monuments`);
}
