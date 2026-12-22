/* Builds the public version of the app (the one for the stores and the production site) from preview/:
   the same app without the developer mode (GitHub token, city bot) and without internal pages.
   Blocks of index.html between <!-- dev-only --> and <!-- /dev-only --> are removed, and the lines kept in
   <!-- public-only: ... --> comments are put back. The app is called plain "Dimmi", with the plain icons,
   and its service worker keeps its files in caches of its own ("dimmi-..."), so it can be installed on the
   same phone as the development version without the two clearing each other's saved copies.
   The beta and the production site share one origin (mauro26289-ui.github.io), so each gets its own cache prefix
   with --cache (beta: dimmibeta, production: dimmi): a prefix may not start another one, as each service worker
   clears the old caches that start with its own prefix. --local-audio makes the audio guides load from ./audio/
   (the production site keeps all the MP3 files next to the app) instead of the ArchiSpotter repository.
   Run: node scripts/build-public.mjs [preview folder] [output folder] [--cache=dimmi] [--local-audio]
   (default: preview dist/public) */
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2), flags = args.filter(a => a.startsWith('--')), places = args.filter(a => !a.startsWith('--'));
const source = path.resolve(places[0] || 'preview');
const target = path.resolve(places[1] || 'dist/public');
const prefix = (flags.find(f => f.startsWith('--cache=')) || '--cache=dimmi').slice(8);
if (!/^[a-z]+$/.test(prefix) || prefix === 'archispotter') throw new Error(`--cache: bad prefix ${prefix}`);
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
fs.writeFileSync(swFile, sw.replace(/'archispotter-/g, `'${prefix}-`));
// downloaded cities: the page writes the same cache as the service worker reads, and keeps its own list
const offlineFile = path.join(target, 'assets/js/offline.js'), offline = fs.readFileSync(offlineFile, 'utf8');
if (!offline.includes("'archispotter-")) throw new Error('offline.js: cache prefix not found');
fs.writeFileSync(offlineFile, offline.replace(/'archispotter-/g, `'${prefix}-`));
if (flags.includes('--local-audio')) {
  const file = path.join(target, 'assets/js/monuments.js'), code = fs.readFileSync(file, 'utf8');
  const remote = "'https://raw.githubusercontent.com/mauro26289-ui/ArchiSpotter/main/audio/'";
  if (!code.includes(remote)) throw new Error('monuments.js: audio address not found');
  fs.writeFileSync(file, code.replace(remote, "'./audio/'"));
}
// No file of the public app may talk to GitHub or keep developer data.
for (const file of fs.readdirSync(target, {recursive: true}).map(f => path.join(target, f)))
  if (/\.(js|html|css|json)$/.test(file) && /api\.github\.com|github_pat|archispotter_dev_/.test(fs.readFileSync(file, 'utf8')))
    throw new Error(`Developer code left in ${path.relative(target, file)}`);
console.log(`Public app written to ${path.relative(process.cwd(), target)} (${opened} developer blocks removed, caches ${prefix}-*${flags.includes('--local-audio') ? ', local audio' : ''})`);
