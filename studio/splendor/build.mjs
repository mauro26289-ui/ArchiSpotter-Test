/* Builds the "Esplendor" pictures and 3D model of the Colosseum from colosseum.js and writes them into the app:
     preview/assets/images/splendor/coliseo-{hoy,80}-{exterior,interior}.webp   (compare slider, 1200 x 800)
     preview/assets/models/coliseo.glb and coliseo.usdz                          (3D viewer and AR, scale 1:400)
   Run from the repository root:
     npm install --no-save --prefix studio/splendor three@0.183.2 playwright
     node studio/splendor/build.mjs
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
for (const [variant, name] of [['splendor', '80'], ['today', 'hoy']]) {
  for (const [view, label] of [['aerial', 'exterior'], ['inside', 'interior']]) {
    const r = await page.evaluate(([v, w]) => window.render(v, w, 1200, 800), [variant, view]);
    fs.writeFileSync(path.join(app, `images/splendor/coliseo-${name}-${label}.webp`), Buffer.from(r.url.split(',')[1], 'base64'));
    console.log(`coliseo-${name}-${label}.webp`, r.tris, 'triangles');
  }
}
const model = await page.evaluate(() => window.exportModel('splendor', 0.0025));
fs.writeFileSync(path.join(app, 'models/coliseo.glb'), Buffer.from(model.glb, 'base64'));
fs.writeFileSync(path.join(app, 'models/coliseo.usdz'), Buffer.from(model.usdz, 'base64'));
console.log('coliseo.glb and coliseo.usdz written');
await browser.close();
server.close();
