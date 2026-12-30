/* Dimmi navigation test on a touch phone (Chromium, iPhone size).
   Checks the system back (Android button, browser back), the edge swipe, scroll memory, tabs that
   keep their place and sections (food guide) that start again after being closed.
   Run: node scripts/navigation-preview.mjs [preview folder]   (needs the playwright package) */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
let chromium, devices;
try { ({chromium, devices} = require('playwright')); } catch { ({chromium, devices} = await import('playwright')); }

const root = path.resolve(process.argv[2] || 'preview');
const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.webp': 'image/webp', '.jpg': 'image/jpeg',
  '.png': 'image/png', '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg', '.webmanifest': 'application/manifest+json', '.glb': 'model/gltf-binary'};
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

const errors = [];
const browser = await chromium.launch();
const context = await browser.newContext({...devices['iPhone 13'], serviceWorkers: 'block'});
await context.route(url => !url.href.startsWith(base), route => route.abort());
const page = await context.newPage();
page.on('pageerror', e => errors.push(`JavaScript error: ${e.message}`));
const cdp = await context.newCDPSession(page);
await page.goto(base + 'index.html');
await page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});
await page.waitForTimeout(300);

const pause = ms => page.waitForTimeout(ms);
const run = async fn => { await page.evaluate(fn); await pause(350); };
const tap = async selector => run(new Function(`document.querySelector(${JSON.stringify(selector)}).click();`));
const pick = async label => run(new Function(`[...document.querySelectorAll('#travel-preview button')].find(b => (b.dataset.name || b.textContent.replace(' ›','').trim()) === ${JSON.stringify(label)})?.click();`));
const systemBack = async () => {
  await page.goBack({waitUntil: 'commit'}).catch(() => {}); await pause(450);
  if (!page.url().startsWith(base)) { console.error('ERROR: the system back left the app instead of going back one screen'); process.exit(1); }
};
const swipe = async () => {
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: 8, y: 420}]});
  for (let i = 1; i <= 10; i++) { await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: 8 + 26 * i, y: 420}]}); await pause(16); }
  await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  await pause(500);
};
const where = () => page.evaluate(() => {
  const shown = id => { const e = document.getElementById(id); return !!e && !e.hidden; };
  const tab = [...document.querySelectorAll('.app-view')].find(v => !v.hidden)?.id.replace('view-', '');
  const explore = ['monument-detail', 'city-detail', 'country-detail', 'country-overview'].find(shown);
  return {tab, explore, food: window.ArchiSpotterFood?.level?.() ?? -1, back: document.getElementById('travel-preview-close')?.textContent,
    top: document.querySelector('.app-content').scrollTop};
});
const expect = async (label, want) => {
  const now = await where();
  for (const [k, v] of Object.entries(want)) if (now[k] !== v) errors.push(`${label}: ${k} is ${JSON.stringify(now[k])}, expected ${JSON.stringify(v)}`);
};

// Food guide: one level per tap, back by the top button, the system back and the swipe; starts again after closing.
await tap('[data-travel="food"]');
await expect('Food guide opened', {tab: 'travel', food: 0, back: '← Volver al inicio'});
{
  const start = await page.evaluate(() => ({today: document.querySelector('#travel-preview .food-today .food-today-name')?.textContent,
    cards: [...document.querySelectorAll('#travel-preview .food-cards .food-card')].map(b => ({name: b.dataset.name, meta: b.querySelector('.food-card-meta')?.textContent, img: !!b.querySelector('img')}))}));
  if (!start.today) errors.push('The food guide has no dish of the day');
  if (start.cards.length < 10 || start.cards.some(c => !c.img || !/\d+ ciudad(es)? · \d+ platos?/.test(c.meta || ''))) errors.push(`Food country cards: ${JSON.stringify(start.cards.slice(0, 3))}`);
  await tap('#travel-preview .food-today');
  const opened = await page.evaluate(() => document.querySelector('#travel-preview .food-dish.is-open strong')?.textContent);
  if (opened !== start.today) errors.push(`The dish of the day opened ${opened}, expected ${start.today}`);
  await tap('#travel-preview-close'); await tap('#travel-preview-close');
}
await expect('Food guide back at the start', {tab: 'travel', food: 0});
await pick('Italia'); await pick('Roma');
await expect('Food guide city', {food: 2, back: '← Volver a ciudades'});
// Dish rows: category chips and the search box filter them; a tap opens one (sources and credit inside).
{
  const dishes = await page.evaluate(() => {
    const all = () => [...document.querySelectorAll('#travel-preview .food-dish')];
    const shown = () => all().filter(c => !c.hidden).length, total = all().length;
    const chip = document.querySelector('#travel-preview .food-chip[data-group="1"]'), search = document.querySelector('#travel-preview .food-search');
    if (!chip || !search) return {error: 'no chips or search box'};
    chip.click(); const table = shown();
    search.value = 'carciofi'; search.dispatchEvent(new Event('input')); const found = shown();
    search.value = 'zzzz'; search.dispatchEvent(new Event('input')); const none = shown(), message = !document.querySelector('#travel-preview .food-no-match').hidden;
    search.value = ''; search.dispatchEvent(new Event('input')); document.querySelector('#travel-preview .food-chip[data-group="-1"]').click();
    const card = all()[0], toggle = card.querySelector('.food-dish-toggle'), closedExtra = card.querySelector('.food-dish-extra').hidden;
    toggle.click();
    return {total, table, found, none, message, back: shown(), closedExtra, open: toggle.getAttribute('aria-expanded'), extra: !card.querySelector('.food-dish-extra').hidden};
  });
  if (dishes.error) errors.push('Food dishes: ' + dishes.error);
  else {
    if (!(dishes.table > 0 && dishes.table < dishes.total)) errors.push(`Food chip "A la mesa" shows ${dishes.table} of ${dishes.total}`);
    if (dishes.found !== 1) errors.push(`Food search "carciofi" shows ${dishes.found} dishes`);
    if (dishes.none !== 0 || !dishes.message) errors.push('Food search with no match does not say so');
    if (dishes.back !== dishes.total) errors.push('Food filters do not reset');
    if (!dishes.closedExtra || dishes.open !== 'true' || !dishes.extra) errors.push('A dish row does not open on tap');
  }
}
await systemBack(); await expect('System back in the food guide', {tab: 'travel', food: 1, back: '← Volver a países'});
await pick('Roma'); await swipe(); await expect('Swipe in the food guide', {tab: 'travel', food: 1});
await pick('Roma'); await tap('#travel-preview-close'); await expect('Top back button in the food guide', {food: 1});
await pick('Roma');
await run(() => document.querySelector('[data-tab="explore"]').click());
await expect('Explore tab while in the food guide', {tab: 'explore', explore: 'country-overview'});
await tap('[data-travel="food"]'); await expect('Food guide opened again', {tab: 'travel', food: 0});
await systemBack(); await expect('System back from the food guide', {tab: 'explore', explore: 'country-overview'});

// Historia y patrimonio: route list, route page, a stop's monument page and back to the route.
const route = () => page.evaluate(() => ({level: window.ArchiSpotterRoutes?.level?.() ?? -1, cards: document.querySelectorAll('.route-card').length,
  stops: document.querySelectorAll('.route-stop-card').length, monument: !document.getElementById('monument-detail').hidden,
  name: document.getElementById('monument-name').textContent, back: document.getElementById('travel-preview-close')?.textContent}));
await tap('[data-travel="history"]');
let r = await route();
if (r.cards < 1) errors.push('Historia y patrimonio shows no route');
await tap('.route-card');
r = await route();
if (r.level !== 1 || r.stops < 3 || r.back !== '← Volver a las rutas') errors.push(`Route page did not open: ${JSON.stringify(r)}`);
await run(() => { document.querySelectorAll('.route-stop-card')[2].scrollIntoView(); });
const routeTop = (await where()).top;
await run(() => document.querySelectorAll('.route-stop-card')[2].click());
r = await route();
if (!r.monument || !r.name) errors.push(`A route stop did not open its monument page: ${JSON.stringify(r)}`);
await systemBack();
r = await route();
if (r.monument || r.level !== 1) errors.push(`System back from a stop did not return to the route: ${JSON.stringify(r)}`);
await expect('Back on the route', {tab: 'travel', top: routeTop});
await run(() => document.querySelectorAll('.route-stop-card')[0].click());
await tap('#monument-back');
r = await route();
if (r.monument || r.level !== 1) errors.push(`Monument back button did not return to the route: ${JSON.stringify(r)}`);
await swipe(); r = await route();
if (r.level !== 0) errors.push(`Swipe on the route page did not return to the list: ${JSON.stringify(r)}`);
await tap('.route-card'); await tap('#travel-preview-close'); r = await route();
if (r.level !== 0) errors.push('Top back button on the route page did not return to the list');
await systemBack(); await expect('System back from the routes', {tab: 'explore', explore: 'country-overview'});

// Explore: system back and swipe, each returning to where the list was scrolled.
await tap('[data-country="it"]');
await run(() => { document.querySelector('.app-content').scrollTop = 700; });
const top = (await where()).top;
await run(() => document.querySelectorAll('#country-cities .city-open')[1].click());
await expect('City opened', {explore: 'city-detail', top: 0});
await systemBack(); await expect('System back from a city', {explore: 'country-detail', top});
await run(() => document.querySelectorAll('#country-cities .city-open')[0].click());
await swipe(); await expect('Swipe back from a city', {explore: 'country-detail', top});
await run(() => document.querySelector('#country-cities .landmark-card').click());
await expect('Monument opened from the country', {explore: 'monument-detail'});
await systemBack(); await expect('System back from a monument', {explore: 'country-detail', top});
await systemBack(); await expect('System back from a country', {explore: 'country-overview'});

// "Esplendor": only for monuments with a reconstruction; opens over the monument and the system back closes it.
await tap('[data-country="it"]');
{
  const open = name => run(new Function(`[...document.querySelectorAll('#country-cities .landmark-card')].find(c => c.querySelector('h4')?.textContent === ${JSON.stringify(name)})?.click();`));
  await open('Fontana di Trevi');
  if (await page.evaluate(() => !document.getElementById('monument-splendor').hidden)) errors.push('The splendor button shows on a monument without reconstruction');
  await systemBack();
  await open('Coliseo');
  await expect('Coliseo opened', {explore: 'monument-detail'});
  if (await page.evaluate(() => document.getElementById('monument-splendor').hidden)) errors.push('The Coliseo has no splendor button');
  await tap('#monument-splendor');
  const view = await page.evaluate(() => ({open: !document.getElementById('splendor-view').hidden, tabs: document.querySelectorAll('.splendor-tabs button').length,
    then: document.querySelector('.splendor-then')?.getAttribute('src'), text: document.querySelector('.splendor-text')?.textContent.length || 0}));
  if (!view.open || view.tabs !== 2 || !/coliseo-80-exterior/.test(view.then || '') || view.text < 100) errors.push(`Splendor screen: ${JSON.stringify(view)}`);
  const box = await page.locator('.splendor-compare').boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2); await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.85, box.y + box.height / 2, {steps: 4}); await page.mouse.up();
  const split = await page.evaluate(() => parseInt(document.querySelector('.splendor-compare').style.getPropertyValue('--split'), 10));
  if (!(split > 75)) errors.push(`Dragging the comparison moved it to ${split}%`);
  // full screen: the comparison fills the screen and the system back leaves full screen, not the splendor screen
  await tap('.splendor-full-open');
  const full = await page.locator('.splendor-compare').boundingBox();
  if (!(full && full.width >= 380)) errors.push(`Full screen comparison is ${JSON.stringify(full)}`);
  await systemBack();
  if (await page.evaluate(() => document.getElementById('splendor-view').classList.contains('is-full') || document.getElementById('splendor-view').hidden))
    errors.push('The system back from full screen did not return to the splendor screen');
  await tap('.splendor-tabs button:nth-child(2)');
  if (!/coliseo-80-interior/.test(await page.evaluate(() => document.querySelector('.splendor-then').getAttribute('src')))) errors.push('The second splendor view did not change the pictures');
  await systemBack();
  if (await page.evaluate(() => !document.getElementById('splendor-view').hidden)) errors.push('The system back did not close the splendor screen');
  await expect('Back from the splendor screen', {explore: 'monument-detail'});
  await systemBack(); await systemBack();
  await expect('Back home after the splendor screen', {explore: 'country-overview'});
  // the Parthenon, in Greece, has its own reconstruction
  await tap('[data-country="gr"]');
  await open('Partenón');
  await expect('Partenón opened', {explore: 'monument-detail'});
  if (await page.evaluate(() => document.getElementById('monument-splendor').hidden)) errors.push('The Partenón has no splendor button');
  await tap('#monument-splendor');
  if (!/partenon-400-exterior/.test(await page.evaluate(() => document.querySelector('.splendor-then')?.getAttribute('src') || ''))) errors.push('The Partenón splendor screen shows other pictures');
  await systemBack(); await systemBack(); await systemBack();
  await expect('Back home after the Partenón', {explore: 'country-overview'});
  // the Pantheon, in Rome, too
  await tap('[data-country="it"]');
  await open('Panteón de Agripa');
  await expect('Panteón opened', {explore: 'monument-detail'});
  if (await page.evaluate(() => document.getElementById('monument-splendor').hidden)) errors.push('The Panteón has no splendor button');
  await tap('#monument-splendor');
  if (!/panteon-125-exterior/.test(await page.evaluate(() => document.querySelector('.splendor-then')?.getAttribute('src') || ''))) errors.push('The Panteón splendor screen shows other pictures');
  await systemBack(); await systemBack(); await systemBack();
  await expect('Back home after the Panteón', {explore: 'country-overview'});
  // and the Roman Forum
  await tap('[data-country="it"]');
  await open('Foro Romano');
  await expect('Foro Romano opened', {explore: 'monument-detail'});
  if (await page.evaluate(() => document.getElementById('monument-splendor').hidden)) errors.push('The Foro Romano has no splendor button');
  await tap('#monument-splendor');
  if (!/foro-320-exterior/.test(await page.evaluate(() => document.querySelector('.splendor-then')?.getAttribute('src') || ''))) errors.push('The Foro Romano splendor screen shows other pictures');
  await systemBack(); await systemBack(); await systemBack();
  await expect('Back home after the Foro Romano', {explore: 'country-overview'});
  // and the Temple of Olympian Zeus, in Athens
  await tap('[data-country="gr"]');
  await open('Templo de Zeus Olímpico');
  await expect('Templo de Zeus opened', {explore: 'monument-detail'});
  if (await page.evaluate(() => document.getElementById('monument-splendor').hidden)) errors.push('The Templo de Zeus has no splendor button');
  await tap('#monument-splendor');
  if (!/zeus-132-exterior/.test(await page.evaluate(() => document.querySelector('.splendor-then')?.getAttribute('src') || ''))) errors.push('The Templo de Zeus splendor screen shows other pictures');
  await systemBack(); await systemBack(); await systemBack();
  await expect('Back home after the Templo de Zeus', {explore: 'country-overview'});
}

// Tabs keep their place; tapping the current tab goes to its start; the system back returns to Explore.
await tap('[data-country="fr"]');
await run(() => document.querySelector('#country-cities .city-open').click());
await tap('[data-tab="map"]'); await expect('Map tab', {tab: 'map'});
await systemBack(); await expect('System back from the map', {tab: 'explore', explore: 'city-detail'});
await tap('[data-tab="favorites"]'); await tap('[data-tab="explore"]');
await expect('Explore tab keeps the city', {tab: 'explore', explore: 'city-detail'});
await tap('[data-tab="explore"]'); await expect('Explore tab tapped again', {explore: 'country-overview'});
await tap('[data-tab="settings"]'); await systemBack(); await expect('System back from settings', {tab: 'explore'});
await tap('#explore-hero');
if (await page.evaluate(() => document.getElementById('photo-viewer').hidden)) errors.push('Photo viewer did not open');
await systemBack();
if (!(await page.evaluate(() => document.getElementById('photo-viewer').hidden))) errors.push('System back did not close the photo viewer');
await expect('After closing the photo viewer', {tab: 'explore', explore: 'country-overview'});
// Ajustes > Créditos: every photo the app carries is credited; the system back returns to Ajustes.
await tap('[data-tab="settings"]'); await tap('[data-settings-page="credits"]');
const credits = await page.evaluate(() => {
  const count = obj => Object.values(obj || {}).reduce((n, list) => n + list.length, 0);
  const food = Object.values(window.ArchiSpotterFoodCatalog || {}).reduce((n, e) => n + (e.photos || []).filter(Boolean).length, 0);
  const want = count(window.ArchiSpotterPhotoPairs) + (window.ArchiSpotterSplash || []).length + Object.keys(window.ArchiSpotterCityCovers || {}).length + Object.keys(window.ArchiSpotterCountryCovers || {}).length +
    Object.keys(window.ArchiSpotterCountryCardPhotos || {}).length + food +
    ((window.DimmiContent || {}).cities || []).reduce((n, c) => n + (c.monuments || []).reduce((k, m) => k + (m.highlightPhotos || []).length, 0), 0);
  const lines = [...document.querySelectorAll('#settings-page .info-list li')];
  return {want, got: lines.length - 8 /* fonts and programs */, empty: lines.filter(li => !li.textContent.replace(/[·\s]/g, '')).length};
});
if (credits.got !== credits.want) errors.push(`Credits list ${credits.got} photos, the app carries ${credits.want}`);
if (credits.empty) errors.push(`${credits.empty} empty credit lines`);
await systemBack();
if (!(await page.evaluate(() => document.getElementById('settings-page').hidden))) errors.push('System back did not close the credits page');
await expect('System back from the credits page', {tab: 'settings'});
await tap('[data-settings-page="about"]');
if ((await page.evaluate(() => document.querySelectorAll('#settings-page-body .about-text').length)) !== 2) errors.push('About page is empty');
await page.goBack(); await page.waitForTimeout(300);
await tap('[data-settings-page="privacy"]');
if ((await page.evaluate(() => document.querySelectorAll('#settings-page-body h4').length)) < 5) errors.push('Privacy page is empty');
await systemBack(); await systemBack(); await expect('System back from Ajustes', {tab: 'explore'});
if (await page.evaluate(() => history.state?.archispotter) !== 0) errors.push('History is not back at the first screen');

// Explorar <-> Gastronomía: a dish on a city page opens it in the food guide; back returns to the city.
await tap('[data-tab="explore"]');
await tap('.countries-grid [data-country="pt"]'); await tap('#country-cities .city-open');
const cityFood = await page.evaluate(() => ({rows: document.querySelectorAll('#city-food .city-food-dish').length, more: !!document.querySelector('#city-food .city-food-more'),
  name: document.querySelectorAll('#city-food .city-food-dish strong')[1]?.textContent}));
if (cityFood.rows < 2 || !cityFood.more) errors.push(`City page food from the guide: ${JSON.stringify(cityFood)}`);
await tap('#city-food .city-food-dish:nth-of-type(2)');
await expect('Dish from a city page', {tab: 'travel', food: 2, back: '← Volver a Lisboa'});
const openDish = await page.evaluate(() => document.querySelector('#travel-preview .food-dish.is-open strong')?.textContent);
if (openDish !== cityFood.name) errors.push(`The food guide opened ${openDish}, expected ${cityFood.name}`);
await systemBack(); await expect('System back to the city page', {tab: 'explore', explore: 'city-detail'});
await tap('#city-food .city-food-more'); await tap('#travel-preview-close');
await expect('Top back to the city page', {tab: 'explore', explore: 'city-detail'});
await tap('[data-tab="explore"]'); await tap('[data-travel="food"]'); await pick('España'); await pick('Granada');
await tap('#travel-preview .food-explore-link');
await expect('Food guide to the city page', {tab: 'explore', explore: 'city-detail'});
if (await page.evaluate(() => document.getElementById('city-detail-name').textContent) !== 'Granada') errors.push('The food guide link did not open Granada');
await tap('[data-tab="explore"]');
// The home search placeholder fits in its box on a phone.
const fits = await page.evaluate(() => { const el = document.getElementById('travel-search'), st = getComputedStyle(el), ctx = document.createElement('canvas').getContext('2d');
  ctx.font = `${st.fontWeight} ${st.fontSize} ${st.fontFamily}`;
  return ctx.measureText(el.placeholder).width <= el.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight); });
if (!fits) errors.push('The home search placeholder does not fit in the box');

// Home search: dishes, civilizations and monuments are found, and each result opens its page.
const searchFor = async q => { await page.fill('#travel-search', q); await pause(250);
  return page.evaluate(() => [...document.querySelectorAll('#travel-search-results .search-group')].map(g => ({title: g.querySelector('h3').textContent,
    items: [...g.querySelectorAll('.search-result b')].map(b => b.textContent)}))); };
let found = await searchFor('carbonara');
if (!found.some(g => g.items.includes('Carbonara'))) errors.push('Search did not find the dish Carbonara');
await tap('#travel-search-results .search-dish');
await expect('Dish from the search', {tab: 'travel', food: 2});
if (!(await page.evaluate(() => [...document.querySelectorAll('#travel-preview .food-dish')].some(c => c.textContent.includes('Carbonara'))))) errors.push('The dish page does not show Carbonara');
await tap('[data-tab="explore"]');
found = await searchFor('griegos');
if (found[0]?.title !== 'Rutas y temas' || !found[0].items.includes('Griegos')) errors.push(`Search for griegos starts with ${JSON.stringify(found[0])}`);
if (!found.some(g => g.items.includes('Partenón'))) errors.push('Search for griegos does not list the Parthenon');
await tap('#travel-search-results .search-theme');
await pause(400);
const themed = await page.evaluate(() => ({map: !document.getElementById('view-map').hidden, theme: document.querySelector('#map-themes [aria-pressed="true"]')?.textContent,
  pins: [...document.querySelectorAll('#archi-map .leaflet-marker-icon')].reduce((n, i) => n + (i.classList.contains('archi-cluster') ? +i.textContent : 1), 0), status: document.getElementById('map-status').textContent}));
const contentDir = path.join(path.dirname(new URL(import.meta.url).pathname), '..', 'content');
const greekPins = fs.readdirSync(contentDir, {withFileTypes: true}).filter(d => d.isDirectory())
  .flatMap(d => fs.readdirSync(path.join(contentDir, d.name)).filter(f => f.endsWith('.json')).map(f => JSON.parse(fs.readFileSync(path.join(contentDir, d.name, f), 'utf8'))))
  .flatMap(c => c.monuments || []).filter(m => (m.tags || []).includes('greeks')).length;
if (!themed.map || themed.theme !== 'Griegos' || themed.pins !== greekPins) errors.push(`Theme from the search: ${JSON.stringify(themed)}`);
// "Todos" shows every monument on the map again
await tap('#map-themes .map-theme');
// monuments on the map: single pins plus the number written on each group of nearby pins
const all = await page.evaluate(() => [...document.querySelectorAll('#archi-map .leaflet-marker-icon')].reduce((n, i) => n + (i.classList.contains('archi-cluster') ? +i.textContent : 1), 0));
if (all < 150) errors.push(`"Todos" on the map leaves ${all} monuments`);
await tap('[data-tab="explore"]');
found = await searchFor('colosseum');
await tap('#travel-search-results .search-monument');
await expect('Monument from the search', {tab: 'explore', explore: 'monument-detail'});
await tap('[data-tab="explore"]');
found = await searchFor('xyzzy');
if (found.length || !(await page.evaluate(() => !!document.querySelector('#travel-search-results .search-empty')))) errors.push('Search with no match shows no message');
await page.fill('#travel-search', ''); await pause(250);
if (await page.evaluate(() => !document.getElementById('travel-search-results').hidden || document.querySelector('.countries-grid').offsetParent === null)) errors.push('Clearing the search does not bring the home screen back');

// Planear mi viaje: every country by its name, and "1 ciudad" in the singular.
await tap('[data-tab="explore"]'); await tap('[data-travel="plan"]');
// It opens on the world map: a dot per city; a city found by the search is added from its card and shows in the bar.
{
  const cityCount = await page.evaluate(() => Object.values(window.ArchiSpotterData.countryCitySamples).reduce((n, list) => n + list.length, 0));
  const m = await page.evaluate(() => ({tab: document.querySelector('#travel-preview .planner-modes [aria-pressed="true"]')?.textContent,
    dots: document.querySelectorAll('#travel-preview .trip-dot').length}));
  if (m.tab !== 'Mapa' || m.dots < cityCount - 2) errors.push(`Planear mi viaje does not open on the map with every city: ${JSON.stringify(m)} of ${cityCount}`);
  await page.fill('#travel-preview .trip-map-search input', 'atenas'); await pause(250);
  await run(() => document.querySelector('#travel-preview .trip-map-results button')?.click());
  await run(() => document.querySelector('#travel-preview .trip-card-add')?.click());
  const added = await page.evaluate(() => ({bar: [...document.querySelectorAll('#travel-preview .trip-bar-cities li')].map(li => li.textContent),
    on: document.querySelectorAll('#travel-preview .trip-dot.is-on').length, next: document.querySelector('#travel-preview .planner-next')?.disabled}));
  if (added.bar.length !== 1 || !/Atenas/.test(added.bar[0]) || added.on !== 1 || added.next) errors.push(`Adding a city on the map failed: ${JSON.stringify(added)}`);
  await run(() => document.querySelector('#travel-preview .trip-bar-remove')?.click());
  if (await page.evaluate(() => document.querySelectorAll('#travel-preview .trip-bar-cities li').length)) errors.push('Removing a city from the trip bar failed');
  // Pinch out, lift one finger, the other moves a little and lifts: the map keeps the zoom the pinch left.
  const pinch = await page.evaluate(async () => {
    const st = document.querySelector('#travel-preview .trip-map-stage'), r = st.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height * 0.65;
    const w = () => +document.querySelector('#travel-preview .trip-map-svg').getAttribute('viewBox').split(' ')[2];
    const f = (t, id, x, y) => st.dispatchEvent(new PointerEvent(t, {pointerId: id, clientX: x, clientY: y, bubbles: true, pointerType: 'touch', isPrimary: id === 1}));
    f('pointerdown', 1, cx - 30, cy); f('pointerdown', 2, cx + 30, cy);
    for (let i = 1; i <= 6; i++) { f('pointermove', 1, cx - 30 - i * 10, cy); f('pointermove', 2, cx + 30 + i * 10, cy); }   // zoom in first
    f('pointerup', 1, cx - 90, cy); f('pointerup', 2, cx + 90, cy);
    const zoomed = w();
    f('pointerdown', 1, cx - 80, cy); f('pointerdown', 2, cx + 80, cy);
    for (let i = 1; i <= 8; i++) { f('pointermove', 1, cx - 80 + i * 8, cy); f('pointermove', 2, cx + 80 - i * 8, cy); }
    const pinched = w();
    f('pointerup', 1, cx - 16, cy); f('pointermove', 2, cx + 20, cy + 3); f('pointermove', 2, cx + 24, cy + 4); f('pointerup', 2, cx + 24, cy + 4);
    await new Promise(res => setTimeout(res, 50));
    return {zoomed, pinched, after: w()};
  });
  if (!(pinch.pinched > pinch.zoomed * 1.5) || Math.abs(pinch.after - pinch.pinched) > 1) errors.push(`The map does not keep the zoom after a pinch: ${JSON.stringify(pinch)}`);
  await run(() => [...document.querySelectorAll('#travel-preview .planner-modes button')].find(b => b.textContent === 'Países').click());
}
const planner = await page.evaluate(() => [...document.querySelectorAll('#travel-preview .planner-country-toggle')].map(b => b.textContent));
if (!planner.length) errors.push('Planear mi viaje lists no country');
for (const line of planner) {
  if (/^[a-z]{2} ·/.test(line)) errors.push(`Planear mi viaje shows a country code: ${line}`);
  if (/(^|\D)1 ciudades/.test(line)) errors.push(`Planear mi viaje says: ${line}`);
}
await tap('[data-tab="explore"]');

// Planner itinerary: a city map with every stop, neighbours on the same day, and a monument page that comes back.
await tap('[data-travel="plan"]');
await run(() => [...document.querySelectorAll('#travel-preview .planner-country-toggle')].find(b => b.textContent.startsWith('Grecia')).click());
await run(() => [...document.querySelectorAll('#travel-preview .planner-city')].find(b => b.textContent.startsWith('Atenas')).click());
await run(() => document.querySelector('#travel-preview .planner-next').click());
// Dates step: no empty rows, one flights link, Athens climate shown.
const dates = await page.evaluate(() => ({empty: [...document.querySelectorAll('#travel-preview .planner-calendar dd')].filter(d => d.textContent === 'Sin datos verificados').length,
  flights: document.querySelectorAll('#travel-preview .planner-flights').length, climate: /°C/.test(document.querySelector('#travel-preview .planner-calendar')?.textContent || '')}));
if (dates.empty || dates.flights !== 1 || !dates.climate) errors.push(`Dates step: ${JSON.stringify(dates)}`);
// Each figure sits next to its own label, also in a city without season data (Atenas may lack that row).
const rows = await page.evaluate(() => [...document.querySelectorAll('#travel-preview .planner-calendar-city dt')].map(d => [d.textContent, d.nextElementSibling?.textContent || '']));
const kinds = {Temporada: /^(Baja|Media|Alta)/, Alojamiento: /USD/, Clima: /°C/};
for (const [label, value] of rows) if (!kinds[label]?.test(value)) errors.push(`Dates step: "${label}" shows "${value}"`);
if (!rows.some(r => r[0] === 'Alojamiento')) errors.push('Dates step: Atenas shows no hotel price');
await run(() => document.querySelector('#travel-preview .planner-next').click());
await run(() => document.querySelector('#travel-preview .plan-route-add')?.click());
const picked = await page.evaluate(() => ({cards: document.querySelectorAll('#travel-preview .plan-pick').length, on: document.querySelectorAll('#travel-preview .plan-pick[aria-pressed="true"]').length}));
if (picked.cards < 9 || picked.on !== 9) errors.push(`Route button in the planner picked ${picked.on} of ${picked.cards} monuments, expected the 9 stops`);
await run(() => [...document.querySelectorAll('#travel-preview .planner-modes button')].filter(b => b.textContent === 'Seleccionar todos').forEach(b => b.click()));
await run(() => [...document.querySelectorAll('#travel-preview .planner-next')].pop().click());
const itinerary = await page.evaluate(() => {
  const days = [...document.querySelectorAll('#travel-preview .itin-stops')].map(d => [...d.querySelectorAll('.itin-text b')].map(b => b.textContent));
  return {pins: document.querySelectorAll('#travel-preview .itin-map .leaflet-marker-icon').length, stops: days.flat().length, days,
    links: document.querySelectorAll('#travel-preview .itin-gmaps').length};
});
if (!itinerary.stops || itinerary.pins !== itinerary.stops) errors.push(`Itinerary map: ${itinerary.pins} pins for ${itinerary.stops} stops`);
if (!itinerary.days.some(d => d.includes('Partenón') && d.includes('Erecteión'))) errors.push(`Partenón and Erecteión on different days: ${JSON.stringify(itinerary.days)}`);
if (itinerary.links < itinerary.days.length) errors.push('A day of the itinerary has no Google Maps link');
const itineraryTop = (await where()).top;
await run(() => document.querySelectorAll('#travel-preview .itin-open')[1].click());
await expect('Monument from the itinerary', {tab: 'explore', explore: 'monument-detail'});
if (await page.evaluate(() => document.getElementById('monument-back').textContent) !== '← Volver al itinerario') errors.push('The monument page does not offer the way back to the itinerary');
await systemBack();
await expect('System back to the itinerary', {tab: 'travel', top: itineraryTop});
if (!(await page.evaluate(() => document.querySelector('#travel-preview .itin-city')?.getClientRects().length))) errors.push('System back did not return to the itinerary');
await tap('[data-tab="explore"]');

// Quick taps: history.go() is asynchronous, and the app must never step back past its first screen.
const fresh = await context.newPage();
await fresh.goto(base + 'index.html');
await fresh.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 15000});
try {
  await fresh.evaluate(async () => {
    const wait = ms => new Promise(r => setTimeout(r, ms));
    for (let k = 0; k < 25; k++) for (const b of document.querySelectorAll('.countries-grid [data-country]')) {
      document.getElementById('country-back').click(); b.click(); await wait(k % 3 * 8);
      const open = document.querySelector('#country-cities .city-open');
      if (open) { open.click(); await wait(k % 2 * 5); document.getElementById('city-back').click(); }
    }
  });
  await fresh.waitForTimeout(800);
  if (!(await fresh.evaluate(() => location.pathname.endsWith('index.html') || location.pathname.endsWith('/')))) errors.push('Quick taps left the app');
} catch (e) { errors.push(`Quick taps left the app: ${e.message.split('\n')[0]}`); }

// Ajustes > Enviar comentarios: an email to Dimmi that says where the tester was before Ajustes.
{
  const fb = await context.newPage();
  await fb.goto(base + 'index.html');
  await fb.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 15000});
  const step = async fn => { await fb.evaluate(fn); await fb.waitForTimeout(350); };
  await step(() => document.querySelector('[data-country="it"]').click());
  await step(() => [...document.querySelectorAll('#country-cities .landmark-card')].find(c => c.querySelector('h4')?.textContent === 'Panteón de Agripa')?.click());
  await step(() => document.getElementById('monument-splendor').click());
  await step(() => document.querySelector('[data-tab="settings"]').click());
  const mail = await fb.evaluate(() => ({shown: !!document.getElementById('feedback-link')?.offsetParent,
    label: document.getElementById('feedback-link')?.textContent, url: window.ArchiSpotterFeedback?.url() || ''}));
  const body = decodeURIComponent(mail.url.split('&body=')[1] || '');
  if (!mail.shown || mail.label !== 'Enviar comentarios ›') errors.push(`Feedback button in Ajustes: ${JSON.stringify(mail)}`);
  if (!mail.url.startsWith('mailto:contact.dimmi.dev@gmail.com?subject=')) errors.push(`Feedback email address: ${mail.url.slice(0, 60)}`);
  if (!/Pantalla: Monumento · Panteón de Agripa · Esplendor/.test(body) || !/Versión: Dimmi/.test(body) || !/Dispositivo: iPhone/.test(body))
    errors.push(`Feedback email body: ${JSON.stringify(body)}`);
  await fb.close();
}

// Compartir: the link of a monument opens that monument; each country has its own introduction.
{
  const sh = await context.newPage();
  sh.on('pageerror', e => errors.push(`JavaScript error (share): ${e.message}`));
  await sh.goto(base + 'index.html?m=' + ['gr', 'Atenas', 'Partenón'].map(encodeURIComponent).join('/'));
  await sh.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 15000});
  await sh.waitForTimeout(700);
  const got = await sh.evaluate(() => ({open: !document.getElementById('monument-detail').hidden, name: document.getElementById('monument-name').textContent,
    query: location.search, share: !!document.getElementById('monument-share')}));
  if (!got.open || got.name !== 'Partenón' || got.query || !got.share) errors.push(`Shared monument link: ${JSON.stringify(got)}`);
  const practical = await sh.evaluate(() => { const e = document.getElementById('monument-practical'); return e.hidden ? '' : e.innerText; });
  if (!/Antes de ir/.test(practical) || !/2–3 h/.test(practical) || !/Reserva imprescindible/.test(practical) || !/Akropoli/.test(practical))
    errors.push(`Antes de ir on the Partenón: ${JSON.stringify(practical.slice(0, 200))}`);
  const sent = await sh.evaluate(() => { let d = null; navigator.share = x => { d = x; return Promise.resolve(); }; document.getElementById('monument-share').click(); return d; });
  if (!sent || !/\?m=gr\/Atenas\/Partenón|\?m=gr\/Atenas\/Partenón|\?m=gr\/Atenas\/Parten%C3%B3n/.test(sent.url) || !/Partenón/.test(sent.text)) errors.push(`Share data: ${JSON.stringify(sent)}`);
  await sh.goBack({waitUntil: 'commit'}).catch(() => {}); await sh.waitForTimeout(500);
  if (!sh.url().startsWith(base)) errors.push('The system back left the app after a shared link');
  await sh.evaluate(() => { document.querySelector('[data-tab="explore"]').click(); });
  const intros = await sh.evaluate(async () => {
    const out = {};
    for (const cc of ['it', 'cz']) { document.getElementById('country-back')?.click(); document.querySelector(`.countries-grid [data-country="${cc}"]`).click();
      await new Promise(r => setTimeout(r, 300)); out[cc] = document.querySelector('#country-detail .country-intro').textContent; }
    return out;
  });
  if (!/Roma/.test(intros.it) || !/Praga/.test(intros.cz)) errors.push(`Country introductions: ${JSON.stringify(intros)}`);
  await sh.close();
}

// Safari's edge swipe: the page follows the touches while the browser goes back on its own. Whatever the order,
// Explorar must land on the country, never on an empty screen.
for (const [moves, browserFirst] of [[[20, 40, 60, 80], true], [[40, 100, 160, 220], true], [[40, 100, 160, 220], false], [[20, 40, 60, 80], false]]) {
  await page.evaluate(() => document.querySelector('[data-tab="explore"]').click()); await page.evaluate(() => document.querySelector('[data-tab="explore"]').click());
  await pause(200);
  await page.evaluate(() => document.querySelector('.countries-grid [data-country="it"]').click()); await pause(250);
  await page.evaluate(() => document.querySelector('#country-cities .city-open').click()); await pause(400);
  const t = (type, x) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: type === 'touchEnd' ? [] : [{x, y: 400}]});
  await t('touchStart', 5); for (const x of moves) await t('touchMove', x);
  if (browserFirst) { await page.evaluate(() => history.back()); await pause(100); await t('touchEnd'); }
  else { await t('touchEnd'); await pause(60); await page.evaluate(() => history.back()); }  // during the gesture's last 190 ms
  await pause(500);
  const shownNow = await page.evaluate(() => ['country-overview', 'country-detail', 'city-detail', 'monument-detail'].filter(id => !document.getElementById(id).hidden));
  if (shownNow.join() !== 'country-detail') errors.push(`Edge swipe with the browser's back (${moves.at(-1)} px, browser ${browserFirst ? 'before' : 'right after'} the touch ends) leaves ${JSON.stringify(shownNow)}`);
}

await browser.close();
server.close();
for (const e of errors) console.error('ERROR:', e);
if (errors.length) process.exit(1);
console.log('PASS: system back, swipe, scroll memory, tabs and sections behave');
