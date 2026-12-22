/* What the app shows, screen by screen: the home grid, every country, city and monument page, the map, the
   food guide of every city and the routes (texts, photo addresses, links). Used to prove that a change of how
   the data is stored changes nothing on screen: run it before and after, then compare the two files.
   Run: node scripts/content/screens.mjs [preview folder] [output.json]   (needs the playwright package) */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
let chromium;
try { ({chromium} = require('playwright')); } catch { ({chromium} = await import('playwright')); }
const root = path.resolve(process.argv[2] || 'preview'), out = process.argv[3] || 'screens.json';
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
const context = await browser.newContext({serviceWorkers: 'block', viewport: {width: 390, height: 844}});
await context.route(url => !url.href.startsWith(base), route => route.abort());
const errors = [];
const shot = {};
async function worker(jobs) {
  const ctx = await browser.newContext({serviceWorkers: 'block', viewport: {width: 390, height: 844}});
  await ctx.route(url => !url.href.startsWith(base), route => route.abort());
  if (jobs[0]) await ctx.addInitScript(l => { try { localStorage.setItem('archispotter_language', l); } catch (_) {} }, jobs[0].lang);
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(e.message));
  const dump = sel => page.evaluate(sel => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const visible = e => !e.closest('[hidden]') && getComputedStyle(e).display !== 'none';
    return {
      text: el.innerText.replace(/\s+/g, ' ').trim(),
      images: [...el.querySelectorAll('img')].filter(visible).map(i => i.getAttribute('src')),
      links: [...el.querySelectorAll('a[href]')].filter(visible).map(a => a.getAttribute('href')),
      backgrounds: [...el.querySelectorAll('[style*="background"]')].filter(visible).map(e => e.style.backgroundImage).filter(Boolean),
    };
  }, sel);
  const open = async query => {
    await page.goto(base + 'index.html' + query);
    await page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});
    await page.waitForTimeout(250);
    // the texts of a city arrive with its own file (assets/data/cities/): wait until they are on screen
    await page.waitForFunction(() => !/Cargando|Loading|Caricamento/.test((document.getElementById('monument-story-text')?.textContent || '') + (document.getElementById('city-guide-description')?.textContent || '')), null, {timeout: 5000}).catch(() => {});
  };
  for (const job of jobs) {
    await open(job.query || '');
    if (job.click) { await page.evaluate(sel => document.querySelector(sel).click(), job.click); await page.waitForTimeout(job.wait || 300); }
    shot[job.name] = await dump(job.read);
  }
  await ctx.close();
}
// the list of countries, cities and monuments, read once
const first = await context.newPage();
await first.goto(base + 'index.html');
await first.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});
const plan = await first.evaluate(() => ({
  countries: [...document.querySelectorAll('.countries-grid [data-country]')].map(b => b.dataset.country),
  cities: Object.entries(window.ArchiSpotterData.countryCitySamples).flatMap(([cc, list]) => list.map(c => ({cc, city: c[0], monuments: c[4].map(p => p[0])}))),
}));
await first.close();
const jobs = [];
for (const lang of ['es', 'en', 'it']) {
  jobs.push({name: `${lang} home`, lang, read: '#view-explore'});
  for (const cc of plan.countries) jobs.push({name: `${lang} ${cc}`, lang, click: `.countries-grid [data-country="${cc}"]`, read: '#country-detail'});
  for (const c of plan.cities) {
    jobs.push({name: `${lang} ${c.cc}/${c.city}`, lang, query: `?c=${encodeURIComponent(c.cc + '/' + c.city)}`, read: '#city-detail'});
    for (const m of c.monuments)   // every monument in every language
      jobs.push({name: `${lang} ${c.cc}/${c.city}/${m}`, lang, query: `?m=${encodeURIComponent(c.cc + '/' + c.city + '/' + m)}`, read: '#monument-detail'});
  }
  for (const t of ['food', 'history', 'plan'])
    jobs.push({name: `${lang} travel ${t}`, lang, click: `[data-travel="${t}"]`, wait: 600, read: '#travel-preview'});
}
const WORKERS = 6;
// each worker keeps one language (switching language reloads the page)
const groups = Array.from({length: WORKERS}, () => []);
jobs.forEach((j, i) => groups[(['es', 'en', 'it'].indexOf(j.lang) * 2 + (i % 2))].push(j));
await Promise.all(groups.map(g => worker(g)));
fs.writeFileSync(out, JSON.stringify(shot, null, 1));
await browser.close();
server.close();
if (errors.length) { console.error('JavaScript errors:', errors.slice(0, 5)); process.exit(1); }
console.log(`${Object.keys(shot).length} screens written to ${out}`);
