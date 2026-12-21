/* Dimmi text contrast test, light and dark theme (Chromium, iPhone size).
   Visits every kind of screen and measures each piece of text against the colours really behind it
   (translucent layers are blended). WCAG AA: 4.5:1 for normal text, 3:1 for large text (24px, or 18.7px bold).
   Text drawn over a photo or a gradient cannot be measured this way: it is counted and listed apart, for a visual
   check, and does not fail the test.
   Run: node scripts/contrast-preview.mjs [preview folder] [--verbose]   (needs the playwright package) */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';

const require = createRequire(import.meta.url);
let chromium, devices;
try { ({chromium, devices} = require('playwright')); } catch { ({chromium, devices} = await import('playwright')); }

const root = path.resolve(process.argv.slice(2).find(a => !a.startsWith('--')) || 'preview');
const verbose = process.argv.includes('--verbose');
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

// Measured in the page: every element that holds text of its own and can be seen.
function measure() {
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p[3] === undefined ? 1 : p[3]]; };
  const over = (top, under) => { const a = top[3]; return [0, 1, 2].map(i => top[i] * a + under[i] * (1 - a)).concat(1); };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const name = e => { let s = e.tagName.toLowerCase(); if (e.id) return s + '#' + e.id; if (e.classList.length) s += '.' + [...e.classList].slice(0, 2).join('.'); const p = e.parentElement; return (p && p.id ? '#' + p.id + ' ' : p && p.classList.length ? '.' + p.classList[0] + ' ' : '') + s; };
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION', 'svg'].includes(el.tagName) || el.closest('svg')) continue;
    const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' ').trim();
    const isField = (el.tagName === 'INPUT' && !['checkbox', 'radio', 'range', 'hidden'].includes(el.type)) || el.tagName === 'TEXTAREA';
    const text = isField ? (el.value || '') : own;
    if (!text || !/[\p{L}\p{N}]/u.test(text)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || el.closest('[hidden]') || el.closest('[aria-hidden="true"]')) continue;
    // WCAG leaves inactive controls out
    if (el.closest(':disabled, [aria-disabled="true"]')) continue;
    let opacity = 1; for (let e = el; e; e = e.parentElement) opacity *= +getComputedStyle(e).opacity;
    if (opacity < .05) continue;
    // the element actually drawn on top at its centre must be it or inside it (not covered by a sheet)
    const hit = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + Math.min(r.height / 2, 10))));
    if (hit && !el.contains(hit) && !hit.contains(el)) continue;
    let fg = parse(cs.color); if (!fg) continue;
    const layers = []; let image = false;
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== 'none' || e.tagName === 'IMG' || e.tagName === 'VIDEO' || e.tagName === 'CANVAS' || e.classList.contains('leaflet-container')) { image = true; break; }
      const bg = parse(s.backgroundColor);
      if (bg && bg[3] > 0) { layers.push(bg); if (bg[3] >= 1) break; }
      // a photo placed behind this text by a positioned sibling
      if (e !== el && e.parentElement && [...e.parentElement.children].some(c => c !== e && (c.tagName === 'IMG' || getComputedStyle(c).backgroundImage.startsWith('url')) && (() => { const q = c.getBoundingClientRect(); return q.left <= r.left && q.right >= r.right && q.top <= r.top && q.bottom >= r.bottom; })())) { image = true; break; }
    }
    if (image) { out.push({where: name(el), text: text.slice(0, 40), image: true}); continue; }
    let bg = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    fg = over([fg[0], fg[1], fg[2], fg[3] * opacity], bg);
    const size = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    out.push({where: name(el), text: text.slice(0, 40), ratio: Math.round(ratio(fg, bg) * 100) / 100, need: large ? 3 : 4.5,
      fg: fg.slice(0, 3).map(Math.round).join(','), bg: bg.slice(0, 3).map(Math.round).join(',')});
  }
  return out;
}

const browser = await chromium.launch();
const failures = [], imageTexts = new Set(), errors = [];
let measured = 0;
for (const theme of ['light', 'dark']) {
  const context = await browser.newContext({...devices['iPhone 13'], serviceWorkers: 'block', colorScheme: theme});
  await context.route(url => !url.href.startsWith(base), route => route.abort());
  const page = await context.newPage();
  page.on('pageerror', e => errors.push(`${theme}: ${e.message}`));
  const open = async query => {
    await page.goto(base + 'index.html' + query);
    await page.waitForFunction(() => document.body.classList.contains('is-in-app'), null, {timeout: 20000});
    await page.waitForTimeout(500);
  };
  const run = async (fn, arg) => { await page.evaluate(fn, arg); await page.waitForTimeout(400); };
  const check = async label => {
    const got = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
    if (got !== theme) { console.error(`ERROR: the app shows the ${got} theme when the phone asks for ${theme}`); process.exit(1); }
    // wait for screen fades to end: half-faded text would read as low contrast
    await page.waitForFunction(() => [...document.querySelectorAll('.screen, .app-view, #splendor-view')].every(e => getComputedStyle(e).opacity === '1' || e.hidden || !e.offsetParent), null, {timeout: 5000}).catch(() => {});
    await page.waitForTimeout(300);
    // measure the whole screen, one viewport at a time
    const scroller = await page.evaluateHandle(() => [...document.querySelectorAll('.app-content, #splendor-view, .settings-page, .travel-preview, [data-scroll]')].find(e => e.offsetParent && e.scrollHeight > e.clientHeight + 4) || document.scrollingElement);
    const seen = new Set();
    for (let step = 0; step < 40; step++) {
      for (const m of await page.evaluate(measure)) {
        const key = m.where + '|' + m.text;
        if (seen.has(key)) continue; seen.add(key);
        if (m.image) { imageTexts.add(`${label}: ${m.where} «${m.text}»`); continue; }
        measured++;
        if (m.ratio < m.need) failures.push(`${theme} · ${label}: ${m.where} «${m.text}» ${m.ratio}:1 (needs ${m.need}) text ${m.fg} on ${m.bg}`);
      }
      const moved = await scroller.evaluate(e => { const before = e.scrollTop; e.scrollTop += e.clientHeight * .8; return e.scrollTop !== before; });
      if (!moved) break;
      await page.waitForTimeout(250);
    }
    await scroller.evaluate(e => { e.scrollTop = 0; });
  };
  const tab = name => run(n => document.querySelector(`[data-tab="${n}"]`).click(), name);

  await open(''); await check('home');
  await run(() => document.querySelector('.countries-grid [data-country="it"]').click()); await check('country');
  await open('?c=it/Roma'); await check('city');
  await open('?m=it/Roma/Coliseo'); await check('monument');
  await run(() => { document.getElementById('monument-favorite').click(); document.getElementById('monument-trip').click(); });
  await run(() => document.getElementById('monument-splendor')?.click()); await check('splendor');
  await open('?m=ch/Montreux/Casino de Montreux'); await check('monument (manual)');
  await open('');
  for (const travel of ['plan', 'food', 'history', 'favorites']) {
    await open('');
    await run(t => document.querySelector(`[data-travel="${t}"]`).click(), travel); await check('travel · ' + travel);
    const first = await page.evaluate(() => { const b = document.querySelector('#travel-preview button[data-name], #travel-preview .route-card, #travel-preview li button'); if (b) { b.click(); return true; } return false; });
    if (first) { await page.waitForTimeout(500); await check('travel · ' + travel + ' › detail'); }
  }
  await open(''); await run(() => { const i = document.getElementById('travel-search'); i.value = 'Rom'; i.dispatchEvent(new Event('input', {bubbles: true})); }); await check('search');
  await tab('map'); await check('map');
  await tab('trip'); await check('trip');
  await tab('favorites'); await check('favorites');
  await tab('settings'); await check('settings');
  for (const p of ['about', 'credits', 'privacy']) {
    await run(n => document.querySelector(`[data-settings-page="${n}"]`).click(), p); await check('settings · ' + p);
    await run(() => document.getElementById('settings-page-back').click());
  }
  if (theme === 'dark') {
    // Ajustes > Apariencia: a choice beats the phone, survives a reload, and Automático follows the phone again
    const shows = () => page.evaluate(() => document.documentElement.getAttribute('data-theme'));
    await run(() => document.querySelector('[data-theme-choice="light"]').click());
    if (await shows() !== 'light') { console.error('ERROR: Claro does not switch the app to the light theme'); process.exit(1); }
    await open('');
    if (await shows() !== 'light') { console.error('ERROR: the Claro choice is lost when the app opens again'); process.exit(1); }
    await tab('settings');
    await run(() => document.querySelector('[data-theme-choice="auto"]').click());
    if (await shows() !== 'dark') { console.error('ERROR: Automático does not follow the phone (dark)'); process.exit(1); }
  }
  await context.close();
}
await browser.close();
server.close();

if (verbose) [...imageTexts].sort().forEach(t => console.log('over photo:', t));
console.log(`Measured ${measured} texts in both themes; ${imageTexts.size} over photos or gradients (check them visually).`);
if (errors.length) { errors.forEach(e => console.error('JavaScript error:', e)); process.exit(1); }
if (failures.length) { failures.forEach(f => console.error('LOW CONTRAST:', f)); console.error(`FAIL: ${failures.length} texts below WCAG AA`); process.exit(1); }
console.log('PASS: every measured text meets WCAG AA contrast in the light and the dark theme');
