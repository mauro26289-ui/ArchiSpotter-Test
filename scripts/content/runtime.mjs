/* Reads the app's data exactly as the app sees it once every script has run: the data files, the merges done
   by the loaders (monument catalog, restored monuments, own photos) and the tables kept inside the modules
   (subtitles, official sites, audio, photo titles, tourism figures). Used by extract.mjs and check.mjs.
   Opens the app in Chromium (needs the playwright package). */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);

// Tables written inside the modules: [file, variable].
const INTERNAL = {
  metas: ['monuments.js', 'metas'],
  officialSites: ['monuments.js', 'officialSites'],
  audioIds: ['monuments.js', 'existingAudioIds'],
  newAudioIds: ['monuments.js', 'newAudioIds'],
  photoTitles: ['photos.js', 'titles'],
  captions: ['travel-welcome.js', 'captions'],
  hotelPrices: ['travel-welcome.js', 'hotelPrices'],
  provisionalSeason: ['travel-welcome.js', 'provisionalSeason'],
  measuredSeason: ['travel-welcome.js', 'measuredSeason'],
  visitMinutes: ['travel-welcome.js', 'visitMinutes'],
};

/** The object literal assigned to `var name=` in a script, evaluated on its own. */
export function literal(source, name) {
  const m = new RegExp(`var\\s+${name}\\s*=\\s*`).exec(source);
  if (!m) throw new Error(`table ${name} not found`);
  let i = m.index + m[0].length, depth = 0, quote = null;
  const start = i;
  for (; i < source.length; i++) {
    const c = source[i];
    if (quote) { if (c === '\\') i++; else if (c === quote) quote = null; continue; }
    if (c === '"' || c === "'" || c === '`') quote = c;
    else if (c === '{' || c === '[') depth++;
    else if (c === '}' || c === ']') { depth--; if (depth === 0) break; }
  }
  return vm.runInNewContext('(' + source.slice(start, i + 1) + ')');
}

export async function readApp(root) {
  let chromium;
  try { ({chromium} = require('playwright')); } catch { ({chromium} = await import('playwright')); }
  const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json'};
  const server = http.createServer((req, res) => {
    let name = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (name.endsWith('/')) name += 'index.html';
    const file = path.join(root, name);
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream'});
    fs.createReadStream(file).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    await context.route(url => !url.href.startsWith(base), route => route.abort());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + 'index.html');
    await page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});
    if (errors.length) throw new Error('JavaScript error while loading the app: ' + errors[0]);
    const state = await page.evaluate(() => {
      const w = window, d = w.ArchiSpotterData || {};
      return JSON.parse(JSON.stringify({
        countryNames: d.countryNames, countryIntros: d.countryIntros, countryCitySamples: d.countryCitySamples,
        countryCovers: w.ArchiSpotterCountryCovers, editorial: w.ArchiSpotterEditorial, practical: w.ArchiSpotterPractical,
        photoPairs: w.ArchiSpotterPhotoPairs, ownPhotos: w.ArchiSpotterOwnPhotos, meta: w.ArchiSpotterMonumentMeta,
        coordinates: (w.ArchiSpotterMap || {}).coordinates, officialExtra: w.ArchiSpotterOfficialSites,
        cityGuides: w.ArchiSpotterCityGuides, cityFood: w.ArchiSpotterCityFood, cityCovers: w.ArchiSpotterCityCovers,
        climate: w.ArchiSpotterClimate, foodCatalog: w.ArchiSpotterFoodCatalog, foodPlaces: w.ArchiSpotterFoodPlaces,
        splendor: w.ArchiSpotterSplendorData, routes: w.ArchiSpotterRouteData,
      }));
    });
    for (const [key, [file, name]] of Object.entries(INTERNAL))
      state[key] = literal(fs.readFileSync(path.join(root, 'assets/js', file), 'utf8'), name);
    // official sites: the module's own table wins over the catalog's, as in monuments.js
    state.official = {...state.officialExtra, ...state.officialSites};
    delete state.officialExtra; delete state.officialSites;
    // subtitles: the module's own table is shown first, the merged global one after (monuments.js renderMonument)
    state.meta = {...state.meta, ...state.metas};
    delete state.metas;
    return JSON.parse(JSON.stringify(state));
  } finally {
    await browser.close();
    server.close();
  }
}
