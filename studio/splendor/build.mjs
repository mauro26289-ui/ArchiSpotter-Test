/* Builds the "Esplendor" pictures and 3D model of a monument and writes them into the app:
     preview/assets/images/splendor/<name>-{hoy,<then>}-{exterior,interior}.webp   (compare slider, 1200 x 800)
     preview/assets/models/<name>.glb and <name>.usdz                              (3D viewer and AR)
   coliseo comes from colosseum.js (AD 80, scale 1:400), partenon from parthenon.js (around 400 BC, scale 1:150).
   Run from the repository root:
     npm install --no-save --prefix studio/splendor three@0.183.2 playwright
     node studio/splendor/build.mjs coliseo      (or partenon; without a name, both)
   It renders in headless Chromium with software WebGL, which takes a minute or two. */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';

const here = path.dirname(fileURLToPath(import.meta.url));
const app = path.resolve(here, '../../preview/assets');
const require = createRequire(path.join(here, 'package.json'));
const {chromium} = require('playwright');
const types = {'.html': 'text/html', '.js': 'text/javascript'};
const server = http.createServer((req, res) => {
  const file = path.join(here, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!file.startsWith(here) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, {'Content-Type': types[path.extname(file)] || 'application/octet-stream'});
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const page = await browser.newPage();
page.on('pageerror', e => { console.error(e.message); process.exitCode = 1; });
await page.goto(`http://127.0.0.1:${server.address().port}/page.html`);
await page.waitForFunction(() => window.ready, null, {timeout: 60000});

fs.mkdirSync(path.join(app, 'images/splendor'), {recursive: true});
fs.mkdirSync(path.join(app, 'models'), {recursive: true});
const MONUMENTS = {coliseo: {then: '80', scale: 1 / 400}, partenon: {then: '400', scale: 1 / 150}, panteon: {then: '125', scale: 1 / 150}, foro: {then: '320', scale: 1 / 500}, zeus: {then: '132', scale: 1 / 200}, luxor: {then: '1250', scale: 1 / 600}, hatshepsut: {then: '1460', scale: 1 / 500}, giza: {then: '2500', scale: 1 / 2500}, karnak: {then: '1250', scale: 1 / 1000}, filae: {then: '150', scale: 1 / 1000}, esfinge: {then: '2500', scale: 1 / 300}, artemisa: {then: '300', scale: 1 / 500}, olimpia: {then: '400', scale: 1 / 300}, mausoleo: {then: '350', scale: 1 / 150}, coloso: {then: '280', scale: 1 / 100}, faro: {then: '250', scale: 1 / 400}, jardines: {then: '600', scale: 1 / 400}};
const names = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(MONUMENTS);
for (const monument of names) {
  const M = MONUMENTS[monument];
  if (!M) throw new Error(`unknown monument ${monument}`);
  for (const [variant, name] of [['splendor', M.then], ['today', 'hoy']]) {
    for (const view of ['exterior', 'interior']) {
      const r = await page.evaluate(([m, v, w]) => window.render(m, v, w, 1200, 800), [monument, variant, view]);
      fs.writeFileSync(path.join(app, `images/splendor/${monument}-${name}-${view}.webp`), Buffer.from(r.url.split(',')[1], 'base64'));
      console.log(`${monument}-${name}-${view}.webp`, r.tris, 'triangles');
    }
  }
  const model = await page.evaluate(([m, s]) => window.exportModel(m, 'splendor', s), [monument, M.scale]);
  fs.writeFileSync(path.join(app, `models/${monument}.glb`), Buffer.from(model.glb, 'base64'));
  fs.writeFileSync(path.join(app, `models/${monument}.usdz`), Buffer.from(model.usdz, 'base64'));
  console.log(`${monument}.glb and ${monument}.usdz written`);
}
await browser.close();
server.close();
