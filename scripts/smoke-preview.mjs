/* Dimmi preview smoke test in a real browser.
   Opens every country, city, monument card and food-guide city, and fails on JavaScript errors,
   empty or placeholder texts, missing local photos or monuments without map coordinates.
   Run: node scripts/smoke-preview.mjs [preview folder]   (needs the playwright package) */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
let chromium;
try { ({chromium} = require('playwright')); } catch { ({chromium} = await import('playwright')); }

const root = path.resolve(process.argv[2] || 'preview');
const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml',
  '.mp3': 'audio/mpeg', '.webmanifest': 'application/manifest+json'};
const server = http.createServer((req, res) => {
  const file = path.join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream'});
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const errors = [];
const browser = await chromium.launch();
// The service worker has its own test (offline-preview.mjs); here it would fetch past the route below.
const page = await browser.newPage({viewport: {width: 390, height: 844}, serviceWorkers: 'block'});
page.on('pageerror', e => errors.push(`JavaScript error: ${e.message}`));
page.on('response', r => { if (r.url().startsWith(base) && r.status() === 404) errors.push(`Missing file: ${r.url().slice(base.length)}`); });
// Only the preview itself is tested: remote photos, fonts and maps are not needed for these checks.
await page.route(url => !url.href.startsWith(base), route => route.abort());
await page.goto(base + '/index.html');
await page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 15000});

const report = await page.evaluate(async () => {
  const problems = [], counts = {countries: 0, cities: 0, monuments: 0, foodCities: 0, dishes: 0};
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const text = id => (document.getElementById(id)?.textContent || '').trim();
  const placeholders = Object.values(window.ArchiSpotterData.strings || {}).flatMap(s => [s.metaPending, s.storyPending]).filter(Boolean);
  const markup = /\]\(|\*\*|utm_source/;
  const coordinates = (window.ArchiSpotterMap && window.ArchiSpotterMap.coordinates) || {};
  for (const button of [...document.querySelectorAll('.countries-grid [data-country]')]) {
    const code = button.getAttribute('data-country');
    counts.countries++;
    document.getElementById('country-back')?.click();
    button.click(); await wait(30);
    const cities = window.ArchiSpotterData.countryCitySamples[code] || [];
    if (!cities.length) problems.push(`${code}: country card without cities`);
    const sections = [...document.querySelectorAll('#country-cities .city-section')];
    if (sections.length !== cities.length) problems.push(`${code}: ${sections.length} city sections for ${cities.length} cities`);
    for (let c = 0; c < cities.length; c++) {
      counts.cities++;
      const city = cities[c];
      document.querySelectorAll('#country-cities .city-open')[c]?.click(); await wait(30);
      if (text('city-detail-name') !== city[0]) problems.push(`${city[0]}: city page shows ${text('city-detail-name')}`);
      if (markup.test(text('city-guide-description'))) problems.push(`${city[0]}: city guide contains Markdown or citations`);
      document.getElementById('city-back')?.click(); await wait(10);
      for (let m = 0; m < city[4].length; m++) {
        counts.monuments++;
        const place = city[4][m];
        document.querySelectorAll('#country-cities .city-section')[c].querySelectorAll('.landmark-card')[m]?.click();
        await wait(30);
        // the city's details file can still be loading: wait for the architecture list (up to 3 seconds)
        for (let t = 0; t < 60 && document.querySelectorAll('#monument-architecture-list li').length !== 3; t++) await wait(50);
        const name = text('monument-name'), meta = text('monument-meta'), story = text('monument-story-text');
        if (name !== place[0]) problems.push(`${place[0]}: card shows ${name || 'nothing'}`);
        if (!meta || placeholders.includes(meta)) problems.push(`${place[0]}: no type and period`);
        if (!story || placeholders.includes(story)) problems.push(`${place[0]}: no history`);
        if (markup.test(story)) problems.push(`${place[0]}: history contains Markdown or citations`);
        if (document.querySelectorAll('#monument-architecture-list li').length !== 3) problems.push(`${place[0]}: not 3 architectural details`);
        if (!coordinates[place[0]]) problems.push(`${place[0]}: no map coordinates`);
        document.getElementById('monument-back')?.click(); await wait(10);
        document.getElementById('monument-detail').hidden = true;
        document.getElementById('country-detail').hidden = false;
      }
    }
    document.getElementById('country-back')?.click(); await wait(10);
  }
  // Food guide: every catalog city must render its dishes.
  const catalog = window.ArchiSpotterFoodCatalog || {};
  for (const key of Object.keys(catalog)) {
    const [code] = key.split('|'), cityName = key.slice(code.length + 1), entry = catalog[key];
    const host = document.createElement('div'); document.body.append(host);
    window.ArchiSpotterFood.render(host, 'es');
    window.ArchiSpotterFood.back(); window.ArchiSpotterFood.back(); // start from the country list
    window.ArchiSpotterFood.render(host, 'es');
    const pick = label => [...host.querySelectorAll('button')].find(b => (b.dataset.name || b.textContent.replace(' ›', '')) === label);
    const country = (window.ArchiSpotterData.countryNames[code] || entry.countryNames || {at: ['Austria']}[code] || [code])[0];
    const label = Array.isArray(entry.names) ? entry.names[0] : cityName;
    if (!pick(country)) { problems.push(`${key}: no ${country} button in the food guide`); host.remove(); continue; }
    pick(country).click();
    if (!pick(label)) { problems.push(`${key}: no ${label} button in the food guide`); host.remove(); continue; }
    pick(label).click();
    await wait(200);
    const dishes = host.querySelectorAll('article.food-dish').length;
    const expected = entry.groups.flat().length;
    counts.foodCities++; counts.dishes += dishes;
    if (dishes !== expected) problems.push(`${key}: ${dishes} dishes shown, ${expected} in the catalog`);
    if ((entry.venues || []).length) {  // food map: one pin per place, positions saved in the app
      const open = pick('Abrir mapa');
      if (!open) problems.push(`${key}: no food map button`);
      else {
        open.click(); await wait(400);
        const pins = host.querySelectorAll('.food-map path.leaflet-interactive').length;
        if (pins !== entry.venues.length) problems.push(`${key}: ${pins} pins on the food map for ${entry.venues.length} places`);
      }
    }
    for (const img of host.querySelectorAll('img')) {  // photos are lazy: fetch them instead of waiting for layout
      const src = img.getAttribute('src') || '';
      if (!src.startsWith('./')) continue;
      const r = await fetch(src, {cache: 'no-store'});
      const kind = r.headers.get('content-type') || '';
      if (!r.ok || !kind.startsWith('image/')) problems.push(`${key}: photo does not load: ${src}`);
    }
    host.remove();
  }
  return {problems, counts};
});
errors.push(...report.problems);
await browser.close();
server.close();
console.log(`Smoke test: ${JSON.stringify(report.counts)}`);
for (const e of errors) console.error('ERROR:', e);
if (errors.length) process.exit(1);
console.log('PASS');
