/* Builds the public version of the app (the one for the stores and the production site) from preview/:
   the same app without the developer mode (GitHub token, city bot) and without internal pages.
   Blocks of index.html between <!-- dev-only --> and <!-- /dev-only --> are removed, and the lines kept in
   <!-- public-only: ... --> comments are put back. The app is called plain "Dimmi", with the plain icons,
   and its service worker keeps its files in caches of its own ("dimmi-..."), so it can be installed on the
   same phone as the development version without the two clearing each other's saved copies.
   Run: node scripts/build-public.mjs [preview folder] [output folder]   (default: preview dist/public) */
import fs from 'node:fs';
import path from 'node:path';

const source = path.resolve(process.argv[2] || 'preview');
const target = path.resolve(process.argv[3] || 'dist/public');
const LEFT_OUT = ['dev-icon-192.png', 'dev-icon-512.png', 'dev-apple-touch-icon.png', 'backups', 'photo-audit.html', 'pexels-group-1.html', 'assets/js/dev-city.js', 'assets/css/dev-city.css'];

fs.rmSync(target, {recursive: true, force: true});
fs.cpSync(source, target, {recursive: true, filter: file => {
  const rel = path.relative(source, file).split(path.sep).join('/');
  return !LEFT_OUT.some(out => rel === out || rel.startsWith(out + '/'));
}});

const index = path.join(target, 'index.html');
let html = fs.readFileSync(index, 'utf8');
const opened = (html.match(/<!-- dev-only -->/g) || []).length, closed = (html.match(/<!-- \/dev-only -->/g) || []).length;
if (!opened || opened !== closed) throw new Error(`index.html: ${opened} dev-only blocks opened, ${closed} closed`);
html = html.replace(/<!-- dev-only -->[\s\S]*?<!-- \/dev-only -->/g, '');
html = html.replace(/<!-- public-only: ([\s\S]*?) -->/g, '$1');
for (const left of ['dev-city', 'github_pat', 'Modo desarrollador', 'Dimmi Dev', 'dev-apple-touch-icon', 'Desarrollo'])
  if (html.includes(left)) throw new Error(`index.html still mentions ${left}`);
fs.writeFileSync(index, html);
// the manifest: plain name and icons
const manifestFile = path.join(target, 'manifest.webmanifest'), manifest = JSON.parse(fs.readFileSync(manifestFile, 'utf8'));
manifest.name = 'Dimmi'; manifest.short_name = 'Dimmi';
manifest.icons = manifest.icons.map(icon => ({...icon, src: icon.src.replace(/^dev-/, '')}));
fs.writeFileSync(manifestFile, JSON.stringify(manifest, null, 2) + '\n');
// the service worker: caches of its own
const swFile = path.join(target, 'sw.js'), sw = fs.readFileSync(swFile, 'utf8');
if (!sw.includes("'archispotter-")) throw new Error('sw.js: cache names not found');
fs.writeFileSync(swFile, sw.replace(/'archispotter-/g, "'dimmi-"));
// No file of the public app may talk to GitHub or keep developer data.
for (const file of fs.readdirSync(target, {recursive: true}).map(f => path.join(target, f)))
  if (/\.(js|html|css|json)$/.test(file) && /api\.github\.com|github_pat|archispotter_dev_/.test(fs.readFileSync(file, 'utf8')))
    throw new Error(`Developer code left in ${path.relative(target, file)}`);
console.log(`Public app written to ${path.relative(process.cwd(), target)} (${opened} developer blocks removed)`);
