/* Looks up once the map position of every food-guide place ("foodCatalog" of the cities in content/) and
   writes it to the city's "foodPlaces", so the phone never asks a geocoding service. Then rebuilds the bundle.
   Uses OpenStreetMap Nominatim politely: one request per second, only for addresses not done yet,
   and keeps a position only if it falls inside the city's bounds.
   Run: node scripts/food-coordinates.mjs [preview folder] (content/ is next to it) */
import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {read, save} from './content/store.mjs';

const preview = path.resolve(process.argv[2] || 'preview');
const dir = path.join(path.dirname(preview), 'content');
const content = read(dir);
const catalog = {}, old = {}, cityOf = {};
for (const c of content.cities) if (c.foodCatalog) {
  const key = c.country + '|' + c.names.es;
  catalog[key] = c.foodCatalog; old[key] = c.foodPlaces || {}; cityOf[key] = c;
}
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
for (const [key, city] of Object.entries(cityOf)) {
  const before = JSON.stringify(city.foodPlaces);
  if (places[key]) city.foodPlaces = places[key]; else delete city.foodPlaces;
  if (JSON.stringify(city.foodPlaces) !== before) save(path.join(dir, city.id + '.json'), city);
}
execFileSync('node', [path.join(path.dirname(fileURLToPath(import.meta.url)), 'content/build.mjs'), dir, preview], {stdio: 'inherit'});
for (const m of missing) console.warn('No position found:', m);
console.log(`${Object.values(places).reduce((n, p) => n + Object.keys(p).length, 0)} places with a position, ${missing.length} without`);
