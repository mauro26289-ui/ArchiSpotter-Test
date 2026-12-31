/* Checks content/ (one file per city), the source of the app's travel content:
   1. every file follows the rules: names in es/en/it, unique ids, coordinates and photos where the app needs them,
      author marks (by, guideBy, foodBy) the studio scripts understand;
   2. the adapter of the app (preview/assets/js/content.js) builds its structures from it without an error;
   3. the bundle the app loads (preview/assets/data/content.js and cities/) is up to date.
   Run: node scripts/content/check.mjs [content folder] [preview folder] */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {read} from './store.mjs';
import {files} from './build.mjs';

const [dir = 'content', root = 'preview'] = process.argv.slice(2);
const content = read(path.resolve(dir));
const LANGS = ['es', 'en', 'it'], MARKS = ['city-bot', 'manual'];
const problems = [];
const bad = (where, what) => problems.push(`${where}: ${what}`);
const full = (o, where, what) => { if (!o || LANGS.some(l => typeof o[l] !== 'string' || !o[l].trim())) bad(where, `${what} needs es, en and it`); };
const km = (a, b) => { const r = Math.PI / 180, x = (b[1] - a[1]) * r * Math.cos((a[0] + b[0]) * r / 2), y = (b[0] - a[0]) * r; return Math.hypot(x, y) * 6371; };

// 1. rules
const themeIds = new Set();
for (const t of content.themes || []) {
  if (!/^[a-z]+$/.test(t.id || '') || themeIds.has(t.id)) bad('themes.json', `bad or repeated id ${t.id}`);
  themeIds.add(t.id); full(t.names, 'themes.json ' + t.id, 'theme name');
  if (!Array.isArray(t.words) || !t.words.length) bad('themes.json ' + t.id, 'needs search words');
}
for (const r of content.routes) for (const t of r.themes || []) if (!themeIds.has(t)) bad('routes.json ' + r.id, `theme "${t}" is not in themes.json`);
const listed = new Set(content.countries.countries.flatMap(c => c.cities));
// a collection (the seven wonders) gathers places from all over the world in one "city": no distance rule for it
const collected = new Set(content.countries.countries.filter(c => c.collection).flatMap(c => c.cities));
const cityIds = new Set(), codes = new Set();
for (const country of content.countries.countries) {
  if (codes.has(country.code)) bad(country.code, 'two countries with this code');
  codes.add(country.code);
  full(country.names, country.code, 'country name');
}
for (const code of content.countries.listOrder) if (!codes.has(code)) bad('countries.json', `listOrder names ${code}, which is not a country`);
for (const code of codes) if (!content.countries.listOrder.includes(code)) bad('countries.json', `${code} is missing from listOrder`);
for (const c of content.cities) {
  if (cityIds.has(c.id)) bad(c.id, 'two files with this id');
  cityIds.add(c.id);
  if (c.id !== `${c.country}/${c.id.split('/')[1]}` || !/^[a-z]{2}\/[a-z0-9-]+$/.test(c.id)) bad(c.id, 'id must be country/city-slug');
  for (const k of ['guideBy', 'foodBy']) if (c[k] !== undefined && !MARKS.includes(c[k])) bad(c.id, `${k} must be ${MARKS.join(' or ')}`);
  if (!Array.isArray(c.monuments)) { bad(c.id, 'monuments must be a list (empty for a food guide only)'); continue; }
  if (!listed.has(c.id)) { if (c.monuments.length) bad(c.id, 'has monuments but no country lists it'); continue; }
  full(c.names, c.id, 'city name');
  const ids = new Set(), points = c.monuments.map(m => m.coordinates).filter(Boolean);
  const middle = points.length ? [0, 1].map(i => points.map(p => p[i]).sort((a, b) => a - b)[points.length >> 1]) : null;
  for (const m of c.monuments) {
    const where = `${c.id}/${m.id}`;
    if (ids.has(m.id)) bad(where, 'two monuments with this id');
    ids.add(m.id);
    if (!/^[a-z0-9-]+$/.test(m.id)) bad(where, 'id must be a slug');
    full(m.names, where, 'name');
    if (m.by !== undefined && !MARKS.includes(m.by)) bad(where, `by must be ${MARKS.join(' or ')}`);
    if (!Array.isArray(m.coordinates) || m.coordinates.length !== 2 || m.coordinates.some(v => typeof v !== 'number')) bad(where, 'no coordinates');
    else if (middle && !collected.has(c.id) && km(middle, m.coordinates) > 40) bad(where, `coordinates ${km(middle, m.coordinates).toFixed(0)} km from the rest of the city`);
    if (m.editorial) { full(m.editorial.history, where, 'history'); full(m.editorial.curiosity, where, 'curiosity'); }
    else bad(where, 'no texts (editorial)');
    for (const p of m.photos || []) if (!p.url) bad(where, 'photo without url');
    if (m.closed !== undefined) {
      const c = m.closed, days = ['mo', 'tu', 'we', 'th', 'fr', 'sa', 'su'];
      if (!c || !Array.isArray(c.days) || !c.days.length || c.days.length > 3 || !c.days.every(d => days.includes(d))) bad(where, 'closed.days must list one to three of mo tu we th fr sa su');
      if (!c || typeof c.source !== 'string' || !/^https:\/\/www\.openstreetmap\.org\/(node|way|relation)\/\d+$/.test(c.source) && !/^https:\/\//.test(c.source)) bad(where, 'closed.source must be a link');
    }
    if (m.practical && m.practical.entry !== undefined && !['open', 'free', 'ticket', 'book', 'must'].includes(m.practical.entry)) bad(where, `practical.entry "${m.practical.entry}" is not open, free, ticket, book or must`);
    if (m.tags !== undefined) {
      if (!Array.isArray(m.tags) || !m.tags.length) bad(where, 'tags must be a list of themes');
      else for (const t of m.tags) if (!themeIds.has(t)) bad(where, `tag "${t}" is not in themes.json`);
    }
    for (const p of m.ownPhotos || []) if (!/^\.\/assets\/images\/monuments\/own\/[a-z0-9-]+\.webp$/.test(p.url || '') || !Number.isInteger(p.at)) bad(where, 'own photo needs its file and position (at)');
  }
}
for (const country of content.countries.countries) for (const id of country.cities) if (!cityIds.has(id)) bad(country.code, `lists ${id}, which has no file`);
const spanish = content.cities.flatMap(c => c.monuments.filter(m => !m.ref).map(m => m.names.es));   // a collection's copies (ref) share the name
for (const n of new Set(spanish.filter((n, i) => spanish.indexOf(n) !== i))) bad(n, 'two monuments with this Spanish name (the app finds them by it)');

// the app speaks to the traveller with "tú": no voseo in the Spanish texts
const VOSEO = /(?<![\p{L}])(vos|podés|tenés|querés|sabés|mirás|recorrés|observás|pasás|fijate|detenete|mirá|imaginá|observá|descubrí|empezá|entrá|bajá|salí|bordeá|seguí|llevá|pensá|probá|abrí|ajustá|tocá|elegí|cruzá|subí|caminá|tomá|girá|deslizá)(?![\p{L}])/iu;
const spanishTexts = (v, where, es) => {
  if (Array.isArray(v)) { if (v.length === 3 && v.every(s => typeof s === 'string')) spanishTexts(v[0], where, true); else v.forEach(x => spanishTexts(x, where, es)); }
  else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) spanishTexts(x, where, es || k === 'es');
  else if (es && typeof v === 'string' && VOSEO.test(v)) bad(where, `voseo in a Spanish text ("${v.match(VOSEO)[0]}"): use tú`);
};
for (const c of content.cities) spanishTexts(c, c.id, false);
spanishTexts(content.routes, 'routes.json', false);

// 2. the app's adapter
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(root, 'assets/js/content.js'), 'utf8'), sandbox);
try { sandbox.DimmiContentAdapter.toLegacy(content.countries, content.cities, content.routes, content.themes); } catch (e) { bad('content', e.message); }

// 3. the bundle
const wanted = files(content), dataDir = path.join(root, 'assets/data');
const citiesDir = path.join(dataDir, 'cities');
const stale = Object.keys(wanted).some(f => { const p = path.join(dataDir, f); return !fs.existsSync(p) || fs.readFileSync(p, 'utf8') !== wanted[f]; })
  || (fs.existsSync(citiesDir) && fs.readdirSync(citiesDir).some(f => !wanted['cities/' + f]));

const monuments = content.cities.reduce((n, c) => n + c.monuments.length, 0);
problems.forEach(p => console.error('CONTENT:', p));
if (stale) console.error('BUNDLE: preview/assets/data (content.js, cities/) is not up to date. Run: node scripts/content/build.mjs');
if (problems.length || stale) { console.error(`FAIL: ${problems.length} rule problems${stale ? ', old bundle' : ''}`); process.exit(1); }
console.log(`PASS: content/ follows the rules and the app bundle is up to date (${content.cities.length} cities, ${monuments} monuments)`);
