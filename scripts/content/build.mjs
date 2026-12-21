/* Builds what the app will download from content/ (step 2 of the data restructuring):
     index.json            countries, cities and a light line per monument (id, names, subtitle, coordinates,
                           list photo): enough for search, the map and the lists, without the long texts;
     cities/<country>-<city>.json   everything about one city, downloaded when the city is opened.
   The app does not read these yet. Prints the sizes, plain and compressed.
   Run: node scripts/content/build.mjs [content folder] [output folder] */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {read} from './extract.mjs';

export function build(content) {
  const index = {
    countries: content.countries.countries, listOrder: content.countries.listOrder,
    cities: content.cities.map(c => ({id: c.id, country: c.country, names: c.names, listPhoto: c.listPhoto,
      cover: c.cover && c.cover.url, foodOnly: c.monuments.length ? undefined : true,
      monuments: c.monuments.map(m => ({id: m.id, names: m.names, meta: m.meta, coordinates: m.coordinates,
        photo: m.listPhoto || (m.photos && m.photos[0] && m.photos[0].url)}))})),
  };
  const cities = Object.fromEntries(content.cities.map(c => [c.id.replace('/', '-'), c]));
  return {index, cities, routes: content.routes};
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [dir = 'content', out = 'dist/content'] = process.argv.slice(2);
  const built = build(read(path.resolve(dir)));
  fs.rmSync(out, {recursive: true, force: true});
  fs.mkdirSync(path.join(out, 'cities'), {recursive: true});
  const sizes = [];
  const save = (file, data) => {
    const text = JSON.stringify(data);
    fs.writeFileSync(path.join(out, file), text);
    sizes.push([file, text.length, zlib.gzipSync(text).length]);
  };
  save('index.json', built.index);
  save('routes.json', built.routes);
  for (const [name, city] of Object.entries(built.cities)) save(`cities/${name}.json`, city);
  const kb = n => (n / 1024).toFixed(0) + ' KB';
  const [file, plain, gz] = sizes[0];
  const cityFiles = sizes.filter(s => s[0].startsWith('cities/')).sort((a, b) => b[1] - a[1]);
  const monuments = built.index.cities.reduce((n, c) => n + c.monuments.length, 0);
  console.log(`${file}: ${kb(plain)} (${kb(gz)} compressed) for ${monuments} monuments, ${(plain / monuments).toFixed(0)} bytes each`);
  console.log(`cities: ${cityFiles.length} files; largest ${cityFiles[0][0]} ${kb(cityFiles[0][1])} (${kb(cityFiles[0][2])} compressed)`);
}
