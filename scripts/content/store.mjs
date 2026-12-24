/* Reading and writing content/: countries.json, routes.json and one <country>/<city>.json per city.
   Files are written as JSON with one space of indentation (studio/content_store.py writes them the same way). */
import fs from 'node:fs';
import path from 'node:path';

/** The id of a city or monument made from its Spanish name: lower case, no accents, words joined by "-". */
export function slug(text) {
  return String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

export function save(file, data) {
  fs.mkdirSync(path.dirname(file), {recursive: true});
  fs.writeFileSync(file, JSON.stringify(data, null, 1) + '\n');
}

/** Reads content/: {countries, cities (sorted by id), routes, themes}. */
export function read(dir) {
  const cities = [];
  for (const cc of fs.readdirSync(dir).filter(f => fs.statSync(path.join(dir, f)).isDirectory()).sort())
    for (const f of fs.readdirSync(path.join(dir, cc)).filter(f => f.endsWith('.json')).sort())
      cities.push(JSON.parse(fs.readFileSync(path.join(dir, cc, f), 'utf8')));
  return {countries: JSON.parse(fs.readFileSync(path.join(dir, 'countries.json'), 'utf8')), cities,
    routes: JSON.parse(fs.readFileSync(path.join(dir, 'routes.json'), 'utf8')),
    themes: fs.existsSync(path.join(dir, 'themes.json')) ? JSON.parse(fs.readFileSync(path.join(dir, 'themes.json'), 'utf8')) : []};
}

/** Writes every file of content/ (files of cities no longer in `content` are left alone). */
export function write(dir, content) {
  save(path.join(dir, 'countries.json'), content.countries);
  save(path.join(dir, 'routes.json'), content.routes);
  if (content.themes) save(path.join(dir, 'themes.json'), content.themes);
  for (const c of content.cities) save(path.join(dir, c.id + '.json'), c);
}
