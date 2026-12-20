/* Looks up once the map position of every food-guide place (preview/assets/data/food-catalog.js) and
   writes preview/assets/data/food-places.js, so the phone never asks a geocoding service.
   Uses OpenStreetMap Nominatim politely: one request per second, only for addresses not done yet,
   and keeps a position only if it falls inside the city's bounds.
   Run: node scripts/food-coordinates.mjs [preview folder] */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import crypto from 'node:crypto';

const preview = path.resolve(process.argv[2] || 'preview');
const out = path.join(preview, 'assets/data/food-places.js');
const PREFIX = 'window.ArchiSpotterFoodPlaces=';
const ctx = {window: {}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(preview, 'assets/data/food-catalog.js'), 'utf8'), ctx);
const catalog = ctx.window.ArchiSpotterFoodCatalog || {};
const old = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, 'utf8').split(PREFIX)[1].trim().replace(/;$/, '')) : {};
const inside = (pos, b) => pos[0] > b[0] && pos[0] < b[1] && pos[1] > b[2] && pos[1] < b[3];
const wait = ms => new Promise(r => setTimeout(r, ms));

const places = {}, missing = [];
for (const [key, entry] of Object.entries(catalog)) {
  const country = key.split('|')[0];
  for (const [n, venue] of (entry.venues || []).entries()) {
    const address = venue[1];
    if ((entry.fixed || [])[n]) continue;  // position written in the catalog by hand
    const known = old[key]?.[address];
    if (known && inside(known, entry.bounds)) { (places[key] ||= {})[address] = known; continue; }
    await wait(1100);
    const url = 'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&countrycodes=' + encodeURIComponent(country) +
      '&q=' + encodeURIComponent(address + ', ' + entry.address);
    let pos = null;
    try {
      const response = await fetch(url, {headers: {'User-Agent': 'ArchiSpotter-guide-build/1.0', 'Accept-Language': 'en'}});
      const rows = response.ok ? await response.json() : [];
      if (rows.length) pos = [Number(Number(rows[0].lat).toFixed(5)), Number(Number(rows[0].lon).toFixed(5))];
    } catch (e) { console.warn(`${key} ${address}: ${e.message}`); }
    if (pos && inside(pos, entry.bounds)) { (places[key] ||= {})[address] = pos; console.log(`${key} ${venue[0]}: ${pos}`); }
    else { missing.push(`${key} ${venue[0]} (${address})`); }
  }
}
fs.writeFileSync(out, '/* Map positions of the food-guide places, by city and address. Written by\n' +
  '   scripts/food-coordinates.mjs from food-catalog.js; do not edit by hand. */\n' + PREFIX + JSON.stringify(places, null, 1) + ';\n');
// New cache key in index.html, so phones load the new positions at once.
const text = fs.readFileSync(out);
const index = path.join(preview, 'index.html');
const key = crypto.createHash('sha1').update(text).digest('hex').slice(0, 8);
fs.writeFileSync(index, fs.readFileSync(index, 'utf8').replace(/food-places\.js\?v=[\w-]+/, `food-places.js?v=${key}`));
for (const m of missing) console.warn('No position found:', m);
console.log(`${Object.values(places).reduce((n, p) => n + Object.keys(p).length, 0)} places with a position, ${missing.length} without`);
