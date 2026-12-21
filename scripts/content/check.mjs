/* Checks content/ (one file per city):
   1. every file follows the rules: names in es/en/it, unique ids, coordinates and photos where the app needs them;
   2. nothing is lost or changed: the old structures rebuilt from content/ (legacy.mjs) are compared, field by field,
      with the data of the live app; the order of countries and cities is compared too.
   Run: node scripts/content/check.mjs [preview folder] [content folder]   (needs the playwright package) */
import path from 'node:path';
import {readApp} from './runtime.mjs';
import {toLegacy, LANGS} from './legacy.mjs';
import {read} from './extract.mjs';

const [root = 'preview', dir = 'content'] = process.argv.slice(2);
const content = read(path.resolve(dir));
const problems = [];
const bad = (where, what) => problems.push(`${where}: ${what}`);
const full = (o, where, what) => { if (!o || LANGS.some(l => typeof o[l] !== 'string' || !o[l].trim())) bad(where, `${what} needs es, en and it`); };
const km = (a, b) => { const r = Math.PI / 180, x = (b[1] - a[1]) * r * Math.cos((a[0] + b[0]) * r / 2), y = (b[0] - a[0]) * r; return Math.hypot(x, y) * 6371; };

// 1. rules
const listed = new Set(content.countries.countries.flatMap(c => c.cities));
const cityIds = new Set();
for (const c of content.cities) {
  if (cityIds.has(c.id)) bad(c.id, 'two files with this id');
  cityIds.add(c.id);
  if (c.id !== `${c.country}/${c.id.split('/')[1]}` || !/^[a-z]{2}\/[a-z0-9-]+$/.test(c.id)) bad(c.id, 'id must be country/city-slug');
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
    if (!Array.isArray(m.coordinates) || m.coordinates.length !== 2 || m.coordinates.some(v => typeof v !== 'number')) bad(where, 'no coordinates');
    else if (middle && km(middle, m.coordinates) > 40) bad(where, `coordinates ${km(middle, m.coordinates).toFixed(0)} km from the rest of the city`);
    if (m.editorial) { full(m.editorial.history, where, 'history'); full(m.editorial.curiosity, where, 'curiosity'); }
    for (const p of m.photos || []) if (!p.url) bad(where, 'photo without url');
  }
}
for (const country of content.countries.countries) for (const id of country.cities) if (!cityIds.has(id)) bad(country.code, `lists ${id}, which has no file`);

// 2. nothing lost or changed
const live = await readApp(path.resolve(root));
let rebuilt;
try { rebuilt = toLegacy(content.countries, content.cities, content.routes); } catch (e) { bad('content', e.message); }
const differences = [];
function compare(a, b, where) {
  if (differences.length > 40) return;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) { differences.push(`${where}: ${JSON.stringify(a)?.slice(0, 80)} ≠ ${JSON.stringify(b)?.slice(0, 80)}`); return; }
    a.forEach((v, i) => compare(v, b[i], `${where}[${i}]`)); return;
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      if (!(k in b)) differences.push(`${where}.${k}: lost (not in content/)`);
      else if (!(k in a)) differences.push(`${where}.${k}: in content/ but not in the app`);
      else compare(a[k], b[k], `${where}.${k}`);
    }
    return;
  }
  if (a !== b) differences.push(`${where}: ${JSON.stringify(a)?.slice(0, 80)} ≠ ${JSON.stringify(b)?.slice(0, 80)}`);
}
if (rebuilt) {
  compare(live, rebuilt, 'app');
  for (const k of ['countryNames', 'countryCitySamples']) {
    const x = Object.keys(live[k]).join(' '), y = Object.keys(rebuilt[k]).join(' ');
    if (x !== y) differences.push(`order of ${k}: app ${x} ≠ content ${y}`);
  }
}

const monuments = content.cities.reduce((n, c) => n + c.monuments.length, 0);
problems.forEach(p => console.error('CONTENT:', p));
differences.forEach(d => console.error('DIFFERENT:', d));
if (problems.length || differences.length) {
  console.error(`FAIL: ${problems.length} rule problems, ${differences.length}${differences.length > 40 ? '+' : ''} differences with the app`);
  console.error('If the old data files changed on purpose, run: node scripts/content/extract.mjs');
  process.exit(1);
}
console.log(`PASS: content/ holds all the app's data (${content.cities.length} cities, ${monuments} monuments) and follows the rules`);
