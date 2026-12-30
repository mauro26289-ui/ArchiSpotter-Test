/* Bundles content/ (one file per city) into what the app loads:
   - preview/assets/data/content.js: window.DimmiContent = {countries, cities, routes, themes}, everything the lists, map,
     search, planner and food guide need. Each city carries `details`, the version of its details file.
   - preview/assets/data/cities/<cc>-<city>.js: the long texts of one city (city guide; history and practical
     information of each monument), loaded when the city or one of its monuments is opened, kept by the phone
     after that, or downloaded to use without internet. They add themselves to window.DimmiDetails.
   assets/js/content.js turns all this into what the screens read. Also raises the ?v= of content.js in
   index.html (a hash of the file) so installed phones fetch the new one.
   Run after any change in content/:  node scripts/content/build.mjs [content folder] [preview folder]
   With --check it changes nothing and fails when the bundle is not up to date. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {read} from './store.mjs';

export const CITY_FIELDS = ['guide', 'secrets'];                    // moved to the details file
export const MONUMENT_FIELDS = ['editorial', 'practical', 'highlights'];

export function version(text) {
  return crypto.createHash('sha256').update(text).digest('hex').slice(0, 10);
}

export const detailsName = id => id.replace('/', '-') + '.js';

/* {'content.js': text, 'cities/it-roma.js': text, ...} */
export function files(content) {
  const out = {}, cities = [];
  for (const c of content.cities) {
    const details = {id: c.id, monuments: {}}, light = {};
    for (const [k, v] of Object.entries(c)) if (CITY_FIELDS.includes(k)) details[k] = v; else if (k !== 'monuments') light[k] = v;
    light.monuments = (c.monuments || []).map(m => {
      const lm = {}, dm = {};
      for (const [k, v] of Object.entries(m)) (MONUMENT_FIELDS.includes(k) ? dm : lm)[k] = v;
      // the museum works' names, artists, photos and credits stay in content.js: the search finds them and the credits
      // page lists them without the details file
      if (m.highlights) lm.highlightPhotos = m.highlights.map(w => ({id: w.id, name: w.names, by: w.by, url: w.photo.url, source: w.photo.source, artist: w.photo.artist, license: w.photo.license, licenseUrl: w.photo.licenseUrl}));
      if (Object.keys(dm).length) details.monuments[m.id] = dm;
      return lm;
    });
    if (!c.monuments) delete light.monuments;
    const text = '(window.DimmiDetails=window.DimmiDetails||[]).push(' + JSON.stringify(details) + ');\n';
    out['cities/' + detailsName(c.id)] = text;
    light.details = version(text);
    cities.push(light);
  }
  out['content.js'] = 'window.DimmiContent=' + JSON.stringify({countries: content.countries, cities, routes: content.routes, themes: content.themes || []}) + ';\n';
  return out;
}

export function bundle(content) { return files(content)['content.js']; }

const SCRIPT = /(assets\/data\/content\.js\?v=)([^"']*)/;

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check');
  const [dir = 'content', root = 'preview'] = args.filter(a => !a.startsWith('--'));
  const wanted = files(read(path.resolve(dir)));
  const data = path.join(root, 'assets/data'), index = path.join(root, 'index.html');
  const html = fs.readFileSync(index, 'utf8');
  if (!SCRIPT.test(html)) throw new Error('index.html does not load assets/data/content.js');
  const newHtml = html.replace(SCRIPT, `$1${version(wanted['content.js'])}`);
  const citiesDir = path.join(data, 'cities');
  const extra = fs.existsSync(citiesDir) ? fs.readdirSync(citiesDir).filter(f => !wanted['cities/' + f]) : [];
  const changed = Object.keys(wanted).filter(f => { const p = path.join(data, f); return !fs.existsSync(p) || fs.readFileSync(p, 'utf8') !== wanted[f]; });
  if (check) {
    if (changed.length || extra.length || newHtml !== html) {
      console.error('FAIL: preview/assets/data (content.js, cities/) is not up to date with content/. Run: node scripts/content/build.mjs');
      process.exit(1);
    }
    console.log('PASS: the app bundle matches content/');
  } else {
    fs.mkdirSync(citiesDir, {recursive: true});
    for (const f of changed) fs.writeFileSync(path.join(data, f), wanted[f]);
    for (const f of extra) fs.unlinkSync(path.join(citiesDir, f));
    fs.writeFileSync(index, newHtml);
    const kb = n => (n / 1024).toFixed(0) + ' KB', main = wanted['content.js'];
    const rest = Object.keys(wanted).filter(f => f !== 'content.js').map(f => wanted[f]);
    console.log(`${path.join(data, 'content.js')}: ${kb(main.length)} (${kb(zlib.gzipSync(main).length)} compressed), version ${version(main)}`);
    console.log(`${citiesDir}: ${rest.length} cities, ${kb(rest.reduce((n, t) => n + t.length, 0))} in all (largest ${kb(Math.max(...rest.map(t => t.length)))})`);
  }
}
