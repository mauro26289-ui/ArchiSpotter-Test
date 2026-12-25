/* Dimmi offline test in a real browser (service worker, preview/sw.js).
   1. Opens the app, waits for the service worker to save it.
   2. Online: opens Rome (its texts are kept) and downloads Milan with "Usar sin conexión", with its audio guides.
   3. Without internet: the app opens again, with its splash photo, countries, cities and monuments; Rome and
      Milan (texts, photos and audio guides) work, a city never opened says it needs a connection. The download is removed.
   4. Back online: a newly published index.html shows at the first reopening (no stale copy).
   Run: node scripts/offline-preview.mjs [preview folder]   (needs the playwright package) */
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
let stamp = 'first';
// Offline for real: the browser's offline mode does not always reach the service worker's own requests, so the
// server also stops answering while the test is offline.
let down = false;
const server = http.createServer((req, res) => {
  if (down) { res.destroy(); return; }
  let name = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (name.endsWith('/')) name += 'index.html';
  const file = path.join(root, name);
  if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'max-age=600'});
  if (name.endsWith('/index.html')) { res.end(fs.readFileSync(file, 'utf8').replace('</body>', `<!--version:${stamp}--></body>`)); return; }
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const errors = [];
const fail = message => { errors.push(message); };
const browser = await chromium.launch();
const context = await browser.newContext({viewport: {width: 390, height: 844}});
/* The older audio guides live on raw.githubusercontent.com, which CI sometimes cannot reach: the test gets a local MP3 in
   their place (same headers as GitHub), so a failure means the app, not the network. */
const stand = fs.readFileSync(path.join(path.dirname(new URL(import.meta.url).pathname), '..', 'preview', 'audio', 'ponte-vecchio-es.mp3'));
await context.route(/^https:\/\/raw\.githubusercontent\.com\/.*\/audio\/.*\.mp3$/, route => route.fulfill({status: 200, body: stand,
  headers: {'Content-Type': 'audio/mpeg', 'Access-Control-Allow-Origin': '*', 'Content-Length': String(stand.length)}}));
const page = await context.newPage();
page.on('pageerror', e => fail(`JavaScript error: ${e.message}`));
const inApp = () => page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});

await page.goto(base + '/index.html');
await inApp();
await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, {timeout: 30000})
  .catch(() => fail('The service worker did not take control of the page'));
const saved = await page.evaluate(async () => {
  const names = await caches.keys(), shell = names.find(n => /^[a-z]+-shell-/.test(n));
  return shell ? (await (await caches.open(shell)).keys()).map(r => r.url) : [];
});
for (const needed of ['/index.html', '/assets/js/app.js', '/assets/data/content.js', '/assets/data/splash.js', '/assets/images/splash/01.webp'])
  if (!saved.some(u => new URL(u).pathname === needed)) fail(`Not saved for offline use: ${needed}`);
console.log(`Saved for offline use: ${saved.length} files`);

// Helpers in the page: open a city page or a monument as the app does, and wait for a condition.
const inPage = `
  window.__wait = async (test, ms = 5000) => { for (let i = 0; i < ms / 50; i++) { if (test()) return true; await new Promise(r => setTimeout(r, 50)); } return false; };
  window.__city = name => { for (const [cc, list] of Object.entries(ArchiSpotterData.countryCitySamples)) { const c = list.find(x => x[0] === name); if (c) return [cc, c]; } };
  window.__openCity = name => { const [cc, c] = __city(name); ArchiSpotterExplore.openCityPage(cc, c); };
  // the public builds rename the cache and the list of downloads (dimmi-offline, dimmibeta-offline, …)
  window.__offlineKey = () => Object.keys(localStorage).find(k => /-offline-cities$/.test(k));
  window.__offlineCache = () => __offlineKey().replace(/-cities$/, '');
  window.__guide = name => (ArchiSpotterCityGuides[name] || {es: []}).es[0];
  window.__openMonument = (cityName, index = 0) => { const [cc, c] = __city(cityName); ArchiSpotterMap.openMonument(c[4][index], c, cc); return c[4][index][0]; };`;
const setup = () => page.evaluate(inPage);

// Online: a city that is opened keeps its texts; a city can be downloaded to use offline.
await setup();
const online = await page.evaluate(async () => {
  const problems = [], guide = () => document.getElementById('city-guide-description').textContent;
  __openCity('Roma');
  if (!await __wait(() => guide() === __guide('Roma'))) problems.push('Online: the Rome guide did not load');
  __openCity('Milán');
  const button = await __wait(() => document.querySelector('#city-offline .city-offline-button')) && document.querySelector('#city-offline .city-offline-button');
  if (!button) { problems.push('Online: no download button on the city page'); return {problems}; }
  // the audio guides are offered, on by default, with their size once the texts of Milan are there
  const label = () => (document.querySelector('#city-offline .city-offline-audio') || {}).textContent || '';
  if (!await __wait(() => /Incluir audioguías en español \(unos \d+ MB\)/.test(label()))) problems.push('Online: no audio guide option with its size: ' + label());
  if (!document.querySelector('#city-offline .city-offline-audio input')?.checked) problems.push('Online: the audio guides are not included by default');
  document.querySelector('#city-offline .city-offline-button').click();
  if (!await __wait(() => document.getElementById('city-offline').classList.contains('is-saved'), 20000)) problems.push('Online: Milan was not downloaded');
  const entry = ArchiSpotterOffline.list()['it/milan'], cache = await caches.open(__offlineCache());
  const urls = ArchiSpotterOffline.urls('it/milan', 'es'), saved = await Promise.all(urls.map(u => cache.match(u)));
  const audios = ArchiSpotterOffline.audioUrls('it/milan', 'es');
  if (!entry || entry.audio !== 'es') problems.push('Online: Milan was not saved with its audio guides in Spanish');
  if (audios.length !== DimmiContentAdapter.city('it/milan').monuments.length || audios.some(u => urls.indexOf(u) < 0)) problems.push('Online: the download does not include the audio guides of Milan');
  if (!entry || entry.missing) problems.push('Online: the download is not recorded or has missing files: ' + JSON.stringify(entry && entry.missing));
  if (saved.some(r => !r)) problems.push(`Online: ${saved.filter(r => !r).length} of ${urls.length} files of Milan are not in the offline cache`);
  if (!/assets\/data\/cities\/it-milan\.js\?v=/.test(urls[0])) problems.push('Online: the download does not include the texts of Milan');
  // the cities of My trip are loaded while online (and so kept for offline use)
  ArchiSpotterStorage.write(ArchiSpotterStorage.keys.trip, ['Siracusa|' + __city('Siracusa')[1][4][0][0]]);
  const kept = await ArchiSpotterOffline.keepSaved();
  if (kept.join() !== 'it/siracusa' || !DimmiContentAdapter.isLoaded('Siracusa')) problems.push('Online: the cities of My trip were not loaded: ' + kept.join());
  // a downloaded city that changed in a new version of the app is downloaded again by itself
  const list = JSON.parse(localStorage.getItem(__offlineKey()));
  list['it/milan'].v = 'old'; localStorage.setItem(__offlineKey(), JSON.stringify(list));
  const again = await ArchiSpotterOffline.refresh();
  if (again.join() !== 'it/milan' || ArchiSpotterOffline.list()['it/milan'].v !== DimmiContentAdapter.city('it/milan').details) problems.push('Online: a changed downloaded city was not downloaded again');
  return {problems, files: urls.length, text: document.getElementById('city-offline').innerText};
});
online.problems.forEach(fail);
console.log(`Downloaded Milan: ${online.files} files (${(online.text || '').replace(/\s+/g, ' ')})`);

// Offline: the app opens and its screens work.
await context.setOffline(true); down = true;
const opened = await page.reload().then(inApp).then(() => true, () => false);
if (!opened) fail('Offline: the app did not open');
if (opened) await setup();
const offline = !opened ? [] : await page.evaluate(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const problems = [];
  const hero = document.getElementById('explore-hero-img');
  for (let i = 0; i < 20 && !(hero.complete && hero.naturalWidth); i++) await wait(100);
  if (!hero.naturalWidth) problems.push('Offline: no photo on the first screen');
  if (!window.ArchiSpotterSplashPhoto || !hero.src.endsWith(window.ArchiSpotterSplashPhoto.url.slice(1))) problems.push('Offline: first screen photo differs from the splash');
  const country = document.querySelector('.countries-grid [data-country="it"]');
  if (!country) problems.push('Offline: no countries'); else { country.click(); await wait(100); }
  const open = document.querySelector('#country-cities .city-open');
  if (!open) problems.push('Offline: no cities'); else { open.click(); await wait(100); }
  if (!(document.getElementById('city-detail-name')?.textContent || '').trim()) problems.push('Offline: city page is empty');
  document.getElementById('city-back')?.click(); await wait(50);
  const card = document.querySelector('#country-cities .landmark-card');
  if (!card) problems.push('Offline: no monuments'); else { card.click(); await wait(100); }
  if (!(document.getElementById('monument-story-text')?.textContent || '').trim()) problems.push('Offline: monument page has no history');
  return problems;
});
offline.forEach(fail);
const cities = !opened ? [] : await page.evaluate(async () => {
  const problems = [], story = () => document.getElementById('monument-story-text').textContent;
  const loading = () => /Cargando|Loading|Caricamento/.test(story());
  for (const [city, index] of [['Roma', 0], ['Milán', 1]]) {
    const name = __openMonument(city, index);
    await __wait(() => !loading());
    if (!ArchiSpotterEditorial[name] || story() !== ArchiSpotterEditorial[name].history.es) problems.push(`Offline: ${name} (${city}) has no history`);
    const img = document.getElementById('monument-photo');
    await __wait(() => img.complete && img.naturalWidth > 0, 3000);
    if (city === 'Milán' && !img.naturalWidth) problems.push(`Offline: no photo for ${name}, in a downloaded city`);
  }
  __openCity('Milán');
  if (!(await __wait(() => document.getElementById('city-guide-description').textContent === __guide('Milán')))) problems.push('Offline: the Milan guide is missing');
  if (!/Milán está guardada en tu teléfono, con audioguías en español/.test(document.getElementById('city-offline').innerText)) problems.push('Offline: Milan does not show as saved: ' + document.getElementById('city-offline').innerText.replace(/\s+/g, ' '));
  __openCity('Roma');
  if (!(await __wait(() => document.getElementById('city-guide-description').textContent === __guide('Roma')))) problems.push('Offline: the guide of Rome, opened before, is missing');
  const trip = __openMonument('Siracusa', 0);
  await __wait(() => !loading());
  if (!ArchiSpotterEditorial[trip] || story() !== ArchiSpotterEditorial[trip].history.es) problems.push(`Offline: ${trip}, in My trip, has no history`);
  __openMonument('Florencia', 0);
  if (!(await __wait(() => /Sin conexión/.test(story())))) problems.push('Offline: a city never opened does not say it needs a connection: ' + story().slice(0, 60));
  __openCity('Florencia');
  if (!(await __wait(() => /Sin conexión/.test(document.getElementById('city-guide-description').textContent)))) problems.push('Offline: the guide of a city never opened does not say it needs a connection');
  // the audio guide of a downloaded city plays from the phone
  __openMonument('Milán', 1);
  const audio = () => document.querySelector('#monument-detail .audio-action');
  if (!(await __wait(() => audio() && audio().dataset.source === 'offline'))) problems.push('Offline: the audio guide of a downloaded monument is not taken from the phone: ' + (audio() && audio().dataset.source));
  const playable = await new Promise(resolve => {
    ArchiSpotterOffline.audioSource(ArchiSpotterOffline.audioUrls('it/milan', 'es')[1]).then(src => {
      if (!src) { resolve(false); return; }
      const a = new Audio(); a.preload = 'metadata'; a.onloadedmetadata = () => resolve(a.duration > 10); a.onerror = () => resolve(false); a.src = src;
      setTimeout(() => resolve(false), 8000);
    });
  });
  if (!playable) problems.push('Offline: the saved audio guide cannot be played');
  // removing the download empties its files
  const urls = ArchiSpotterOffline.urls('it/milan', 'es');
  await ArchiSpotterOffline.remove('it/milan');
  const cache = await caches.open(__offlineCache()), left = (await Promise.all(urls.map(u => cache.match(u)))).filter(Boolean).length;
  if (left || ArchiSpotterOffline.list()['it/milan']) problems.push(`Removing the download left ${left} files`);
  return problems;
});
cities.forEach(fail);

// Back online: a new version shows at the first reopening, even though the server allows caching.
await context.setOffline(false); down = false;
stamp = 'second';
await page.reload();
await inApp();
const html = await page.content();
if (!html.includes('version:second')) fail('Online: the new version did not show at the first reopening');

await browser.close();
server.close();
for (const e of errors) console.error('ERROR:', e);
if (errors.length) process.exit(1);
console.log('PASS: the app opens offline and updates when online');
