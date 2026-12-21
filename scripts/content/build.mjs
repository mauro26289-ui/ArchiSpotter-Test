/* Bundles content/ (one file per city) into what the app loads: preview/assets/data/content.js, which sets
   window.DimmiContent = {countries, cities, routes}; assets/js/content.js turns it into what the screens read.
   Also raises the ?v= of content.js in index.html (a hash of the file) so installed phones fetch the new one.
   Run after any change in content/:  node scripts/content/build.mjs [content folder] [preview folder]
   With --check it changes nothing and fails when the bundle is not up to date. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {read} from './store.mjs';

export function bundle(content) {
  return 'window.DimmiContent=' + JSON.stringify({countries: content.countries, cities: content.cities, routes: content.routes}) + ';\n';
}

export function version(text) {
  return crypto.createHash('sha256').update(text).digest('hex').slice(0, 10);
}

const SCRIPT = /(assets\/data\/content\.js\?v=)([^"']*)/;

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check');
  const [dir = 'content', root = 'preview'] = args.filter(a => !a.startsWith('--'));
  const text = bundle(read(path.resolve(dir)));
  const file = path.join(root, 'assets/data/content.js'), index = path.join(root, 'index.html');
  const html = fs.readFileSync(index, 'utf8');
  if (!SCRIPT.test(html)) throw new Error('index.html does not load assets/data/content.js');
  const newHtml = html.replace(SCRIPT, `$1${version(text)}`);
  const current = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : '';
  if (check) {
    if (current !== text || newHtml !== html) {
      console.error('FAIL: preview/assets/data/content.js is not up to date with content/. Run: node scripts/content/build.mjs');
      process.exit(1);
    }
    console.log('PASS: the app bundle matches content/');
  } else {
    fs.writeFileSync(file, text);
    fs.writeFileSync(index, newHtml);
    const kb = n => (n / 1024).toFixed(0) + ' KB';
    console.log(`${file}: ${kb(text.length)} (${kb(zlib.gzipSync(text).length)} compressed), version ${version(text)}`);
  }
}
