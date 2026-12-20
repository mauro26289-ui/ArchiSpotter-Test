/* ArchiSpotter offline test in a real browser (service worker, preview/sw.js).
   1. Opens the app, waits for the service worker to save it.
   2. Without internet: the app opens again, with its splash photo, countries, cities and monuments.
   3. Back online: a newly published index.html shows at the first reopening (no stale copy).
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
const server = http.createServer((req, res) => {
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
const page = await context.newPage();
page.on('pageerror', e => fail(`JavaScript error: ${e.message}`));
const inApp = () => page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});

await page.goto(base + '/index.html');
await inApp();
await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, {timeout: 30000})
  .catch(() => fail('The service worker did not take control of the page'));
const saved = await page.evaluate(async () => {
  const names = await caches.keys(), shell = names.find(n => n.startsWith('archispotter-shell-'));
  return shell ? (await (await caches.open(shell)).keys()).map(r => r.url) : [];
});
for (const needed of ['/index.html', '/assets/js/app.js', '/assets/data/cities.js', '/assets/data/splash.js', '/assets/images/splash/01.webp'])
  if (!saved.some(u => new URL(u).pathname === needed)) fail(`Not saved for offline use: ${needed}`);
console.log(`Saved for offline use: ${saved.length} files`);

// Offline: the app opens and its screens work.
await context.setOffline(true);
const opened = await page.reload().then(inApp).then(() => true, () => false);
if (!opened) fail('Offline: the app did not open');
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

// Back online: a new version shows at the first reopening, even though the server allows caching.
await context.setOffline(false);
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
