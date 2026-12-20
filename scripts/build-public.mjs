/* Builds the public version of the app (the one for the stores and the production site) from preview/:
   the same app without the developer mode (GitHub token, city bot) and without internal pages.
   Blocks of index.html between <!-- dev-only --> and <!-- /dev-only --> are removed.
   Run: node scripts/build-public.mjs [preview folder] [output folder]   (default: preview dist/public) */
import fs from 'node:fs';
import path from 'node:path';

const source = path.resolve(process.argv[2] || 'preview');
const target = path.resolve(process.argv[3] || 'dist/public');
const LEFT_OUT = ['backups', 'photo-audit.html', 'pexels-group-1.html', 'assets/js/dev-city.js', 'assets/css/dev-city.css'];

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
for (const left of ['dev-city', 'github_pat', 'Modo desarrollador'])
  if (html.includes(left)) throw new Error(`index.html still mentions ${left}`);
fs.writeFileSync(index, html);
// No file of the public app may talk to GitHub or keep developer data.
for (const file of fs.readdirSync(target, {recursive: true}).map(f => path.join(target, f)))
  if (/\.(js|html|css|json)$/.test(file) && /api\.github\.com|github_pat|archispotter_dev_/.test(fs.readFileSync(file, 'utf8')))
    throw new Error(`Developer code left in ${path.relative(target, file)}`);
console.log(`Public app written to ${path.relative(process.cwd(), target)} (${opened} developer blocks removed)`);
