/* Dimmi preview static regression checks. Run: node scripts/audit-preview.mjs [folder, default preview] */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
const root=process.cwd();
const preview=path.resolve(root,process.argv[2]||'preview');
const html=fs.readFileSync(path.join(preview,'index.html'),'utf8');
const errors=[],warnings=[];
const assert=(condition,message)=>(condition?undefined:errors.push(message));
const refs=[...html.matchAll(/(?:src|href)="(\.\/[^"#?]+)(?:\?[^"]*)?"/g)].map(x=>x[1]);
for(const ref of refs)assert(fs.existsSync(path.join(preview,ref)),`Missing preview reference: ${ref}`);
assert(refs.length===new Set(refs).size,'Duplicate local src/href references');
const scripts=[...html.matchAll(/<script[^>]*src="(\.\/[^"]+)"[^>]*>/g)].map(x=>x[1].split('?')[0]);
for(const file of scripts){
 const full=path.join(preview,file);
 if(!fs.existsSync(full))continue;
 try{new vm.Script(fs.readFileSync(full,'utf8'),{filename:file});}catch(e){errors.push(`JavaScript syntax: ${file}: ${e.message}`);}
}
// Storage regression: legacy keys, malformed data, order, and failed writes.
{
 const data=new Map();
 const localStorage={getItem:key=>data.has(key)?data.get(key):null,setItem:(key,value)=>data.set(key,value)};
 const ctx={window:{},localStorage};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/js/storage.js'),'utf8'),ctx);
 const storage=ctx.window.ArchiSpotterStorage;
 assert(storage.keys.favorites==='archispotter_preview_favorites','Favorites storage key changed');
 assert(storage.keys.trip==='archispotter_preview_trip','Trip storage key changed');
 assert(storage.write(storage.keys.trip,['A|B','C|D']),'Trip write failed');
 assert(JSON.stringify(Array.from(storage.read(storage.keys.trip)))===JSON.stringify(['A|B','C|D']),'Trip order or data changed');
 data.set(storage.keys.favorites,'{invalid');
 assert(storage.read(storage.keys.favorites).length===0,'Malformed favorites must be safe');
 data.set(storage.keys.favorites,JSON.stringify(['valid',5,null,'second']));
 assert(JSON.stringify(Array.from(storage.read(storage.keys.favorites)))===JSON.stringify(['valid','second']),'Invalid favorites were not filtered');
}
const sandbox={window:{ArchiSpotterData:{},ArchiSpotterEditorial:{},ArchiSpotterCityGuides:{},ArchiSpotterCityFood:{}}};
vm.createContext(sandbox);
const load=(file)=>vm.runInContext(fs.readFileSync(path.join(preview,file),'utf8'),sandbox,{filename:file,timeout:3000});
for(const file of ['assets/data/countries.js','assets/data/cities.js','assets/data/editorial.js','assets/data/restored-monuments.js','assets/data/city-guides.js','assets/data/city-food.js','assets/data/veytaux-guide.js'])load(file);
const data=sandbox.window.ArchiSpotterData.countryCitySamples;
const editorial=sandbox.window.ArchiSpotterEditorial;
const names=Object.values(data).flatMap(cities=>cities.flatMap(city=>city[4].map(monument=>monument[0])));
assert(names.length===new Set(names).size,'Duplicate monument keys');
for(const name of names){
 const item=editorial[name];
 assert(Boolean(item),`Missing editorial entry: ${name}`);
 if(!item)continue;
 for(const lang of ['es','en','it']){
  assert(typeof item.history?.[lang]==='string'&&item.history[lang].trim().length>0,`Missing history ${name} ${lang}`);
  assert(typeof item.curiosity?.[lang]==='string'&&item.curiosity[lang].trim().length>0,`Missing curiosity ${name} ${lang}`);
  assert(Array.isArray(item.architecture?.[lang])&&item.architecture[lang].length===3,`Architecture must have 3 details: ${name} ${lang}`);
 }
}
for(const name of Object.keys(editorial))assert(names.includes(name),`Orphan editorial entry: ${name}`);
// Gallery coverage and local-file integrity; visual review remains a separate acceptance check.
const pairsContext={window:{}};vm.createContext(pairsContext);
vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/photo-pairs.js'),'utf8'),pairsContext);
const pairs=pairsContext.window.ArchiSpotterPhotoPairs;
for(const [name,photos] of Object.entries(pairs)){
 assert(names.includes(name),`Photo pair not in catalog: ${name}`);
 assert(Array.isArray(photos)&&photos.length>=1,`Gallery must contain at least one photo: ${name}`);
 if(!Array.isArray(photos)||photos.length<1)continue;
 assert(new Set(photos.map(photo=>photo.url)).size===photos.length,`Duplicate photos within gallery: ${name}`);
 for(const photo of photos){
  const localPexels=photo.url?.startsWith('./assets/photos/pexels/');
  assert(localPexels||photo.url?.startsWith('https://'),`Invalid photo URL: ${name}`);
  if(localPexels){
   const file=path.basename(photo.url);
   assert(Boolean(photo.pexelsId)&&(/^(?:\d+|pexels-[a-z0-9-]+)\.jpe?g$/i).test(file),`Invalid Pexels filename or ID: ${name}`);
   assert(fs.existsSync(path.join(preview,photo.url)),`Missing local Pexels photo: ${name} (${file})`);
   if(photo.bytes!==undefined)assert(photo.bytes>=25000,`Pexels file too small: ${name}`);
   if(photo.sha256!==undefined)assert(/^[a-f0-9]{64}$/i.test(photo.sha256),`Invalid Pexels SHA256: ${name}`);
  }else assert(photo.width>=1400&&photo.height>=800,`Insufficient photo resolution: ${name}`);
  assert(Boolean(photo.source&&photo.license),`Missing image source or license: ${name}`);
  if(!localPexels)assert(Boolean(photo.artist),`Missing image attribution: ${name}`);
 }
}
assert(Object.keys(pairs).length===names.length,`Expected gallery records for all ${names.length} monuments`);
for(const name of names)assert(Boolean(pairs[name]),`Missing gallery record: ${name}`);
const seenPhotoHashes=new Map();
for(const [name,photos] of Object.entries(pairs)){
 for(const photo of photos){
  const photoKey=photo.sha1||photo.pexelsId||photo.unsplashId||photo.url;
  if(seenPhotoHashes.has(photoKey))errors.push(`Image reused by ${name} and ${seenPhotoHashes.get(photoKey)}: ${photo.file}`);
  seenPhotoHashes.set(photoKey,name);
 }
}
const audio=fs.readFileSync(path.join(preview,'assets/js/monuments.js'),'utf8');
const ids=Object.fromEntries([...audio.matchAll(/^\s*['"]([^'"]+)['"]\s*:\s*'([a-z0-9-]+)'\s*,?$/gm)].map(m=>[m[1],m[2]]));
const localIds=['trevi-fountain','castel-sant-angelo','ponte-vecchio','palazzo-vecchio','casa-batllo'];
for(const id of localIds)for(const lang of ['es','en','it']){
 const f=path.join(preview,'audio',`${id}-${lang}.mp3`);
 if(!fs.existsSync(f))warnings.push(`Missing local MP3: ${id}-${lang}.mp3`);
}
// Catalog monuments (city bot and hand-added) and Dimmi's own photos.
const catalogCtx={window:{}};vm.createContext(catalogCtx);
for(const file of ['assets/data/monument-catalog.js','assets/data/manual-monuments.js','assets/data/own-photos.js'])
 vm.runInContext(fs.readFileSync(path.join(preview,file),'utf8'),catalogCtx,{filename:file});
const catalog=catalogCtx.window.ArchiSpotterMonumentCatalog||{};
const catalogNames=[];
for(const [key,entry] of Object.entries(catalog)){
 for(const m of entry.monuments||[]){
  const name=m.names?.[0];catalogNames.push(name);
  if(!key.endsWith('|manual'))continue;
  assert(Array.isArray(m.names)&&m.names.length===3&&m.names.every(Boolean),`Hand-added monument needs 3 names: ${key}`);
  assert(!names.includes(name),`Hand-added monument already exists: ${name}`);
  for(const lang of ['es','en','it']){
   assert(typeof m.editorial?.history?.[lang]==='string'&&m.editorial.history[lang].trim(),`Missing history ${name} ${lang}`);
   assert(typeof m.editorial?.curiosity?.[lang]==='string'&&m.editorial.curiosity[lang].trim(),`Missing curiosity ${name} ${lang}`);
   assert(Array.isArray(m.editorial?.architecture?.[lang])&&m.editorial.architecture[lang].length===3,`Architecture must have 3 details: ${name} ${lang}`);
  }
  assert(Array.isArray(m.meta)&&m.meta.length===3,`Missing meta: ${name}`);
  assert(Array.isArray(m.coordinates)&&m.coordinates.length===2,`Missing coordinates: ${name}`);
 }
 for(const m of entry.monuments||[])for(const photo of m.photos||[]){
  if(photo.url?.startsWith('./'))assert(fs.existsSync(path.join(preview,photo.url)),`Missing catalog photo: ${m.names?.[0]} (${photo.url})`);
  assert(Boolean(photo.source&&photo.license&&photo.artist),`Catalog photo without credit: ${m.names?.[0]}`);
 }
}
assert(catalogNames.length===new Set(catalogNames).size,'Duplicate catalog monument names');
const own=catalogCtx.window.ArchiSpotterOwnPhotos||{};
for(const [name,photos] of Object.entries(own)){
 assert(names.includes(name)||catalogNames.includes(name),`Own photo for an unknown monument: ${name}`);
 for(const photo of photos){
  assert(/^\.\/assets\/images\/monuments\/own\/[a-z0-9-]+\.webp$/.test(photo.url||''),`Invalid own photo path: ${name}`);
  assert(Number.isInteger(photo.at)&&photo.at>=0,`Own photo needs a position: ${name}`);
  const file=path.join(preview,photo.url||'');
  if(!fs.existsSync(file)){errors.push(`Missing own photo: ${photo.url}`);continue;}
  const bytes=fs.readFileSync(file);
  assert(bytes.subarray(0,4).toString()==='RIFF'&&bytes.subarray(8,12).toString()==='WEBP',`Own photo is not WebP: ${photo.url}`);
  assert(!bytes.includes(Buffer.from('EXIF')),`Own photo keeps EXIF data (location, camera): ${photo.url}`);
 }
}
// City covers saved in the app: a known city, the file and a credit.
const coverFile=path.join(preview,'assets/data/city-covers.js');
if(fs.existsSync(coverFile)){
 const cityCtx={window:{ArchiSpotterData:{}}};vm.createContext(cityCtx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/cities.js'),'utf8'),cityCtx);
 vm.runInContext(fs.readFileSync(coverFile,'utf8'),cityCtx);
 const knownCities=new Set([...Object.values(cityCtx.window.ArchiSpotterData.countryCitySamples||{}).flat().map(c=>c[0]),
  ...Object.values(catalog).map(e=>e.city?.[0]).filter(Boolean)]);
 for(const [city,cover] of Object.entries(cityCtx.window.ArchiSpotterCityCovers||{})){
  assert(knownCities.has(city),`Cover for an unknown city: ${city}`);
  assert(/^\.\/assets\/images\/cities\/[a-z0-9-]+\.webp$/.test(cover.url||''),`Invalid city cover path: ${city}`);
  assert(fs.existsSync(path.join(preview,cover.url||'')),`Missing city cover: ${cover.url}`);
  assert(Boolean(cover.source&&cover.artist&&cover.license),`City cover without credit: ${city}`);
 }
 for(const [code,cover] of Object.entries(cityCtx.window.ArchiSpotterCountryCovers||{})){
  assert(html.includes(`data-country="${code}"`),`Cover for a country without a card: ${code}`);
  assert(cover.url===`./assets/images/countries/${code}.webp`,`Invalid country cover path: ${code}`);
  assert(fs.existsSync(path.join(preview,cover.url||'')),`Missing country cover: ${cover.url}`);
  assert(Boolean(cover.source&&cover.artist&&cover.license),`Country cover without credit: ${code}`);
 }
}
// The app must open offline and not tell other sites who opens it: no scripts, styles or fonts from
// other sites in index.html.
for(const m of html.matchAll(/<(?:script[^>]*\ssrc|link[^>]*rel="stylesheet"[^>]*\shref)="(https?:[^"]+)"/g))
 errors.push(`Loaded from another site (breaks offline use): ${m[1]}`);
// Food-guide places: a map position looked up once (scripts/food-coordinates.mjs).
{
 const foodCtx={window:{}};vm.createContext(foodCtx);
 for(const file of ['assets/data/food-catalog.js','assets/data/food-places.js'])
  vm.runInContext(fs.readFileSync(path.join(preview,file),'utf8'),foodCtx,{filename:file});
 const places=foodCtx.window.ArchiSpotterFoodPlaces||{};
 for(const [key,entry] of Object.entries(foodCtx.window.ArchiSpotterFoodCatalog||{}))
  for(const [n,venue] of (entry.venues||[]).entries())
   if(!(entry.fixed||[])[n]&&!places[key]?.[venue[1]])warnings.push(`Food place without map position: ${key} ${venue[0]}`);
}
// "Esplendor": every reconstruction is a monument of the app, with its pictures, 3D model and texts in three languages.
{
 const ctx={window:{}};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/splendor.js'),'utf8'),ctx);
 const local=u=>path.join(preview,String(u||'').replace(/^\.\//,'').replace(/\?.*$/,''));
 const monuments=fs.readFileSync(path.join(preview,'assets/js/monuments.js'),'utf8');
 assert(fs.existsSync(path.join(preview,'assets/vendor/model-viewer/model-viewer.min.js')),'Missing the 3D viewer (vendor/model-viewer)');
 for(const [name,entry] of Object.entries(ctx.window.ArchiSpotterSplendorData||{})){
  assert(monuments.includes(`'${name}'`)||monuments.includes(`"${name}"`),`Splendor for an unknown monument: ${name}`);
  for(const lang of ['es','en','it'])assert(entry.year?.[lang]&&entry.model?.scale?.[lang],`Splendor ${name}: missing year or scale in ${lang}`);
  for(const f of [entry.model?.glb,entry.model?.usdz])assert(f&&fs.existsSync(local(f)),`Splendor ${name}: missing model ${f}`);
  assert(entry.views?.length,`Splendor ${name}: no views`);
  for(const v of entry.views||[]){
   for(const f of [v.today,v.then])assert(f&&fs.existsSync(local(f)),`Splendor ${name}: missing picture ${f}`);
   for(const lang of ['es','en','it'])assert(v.label?.[lang]&&v.text?.[lang]?.length>80,`Splendor ${name}: missing text in ${lang}`);
  }
 }
}
// Privacy policy (Ajustes > Privacidad and privacy.html, the address for the app stores).
{
 const ctx={window:{}};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/privacy.js'),'utf8'),ctx);
 const policy=ctx.window.ArchiSpotterPrivacy||{};
 for(const lang of ['es','en','it'])assert(policy[lang]?.sections?.length>=5&&policy[lang].sections.every(s=>s.length>=2&&s.every(Boolean)),`Privacy policy incomplete in ${lang}`);
 assert(/^\d{4}-\d{2}-\d{2}$/.test(policy.updated||''),'Privacy policy needs its update date');
 assert(fs.existsSync(path.join(preview,'privacy.html')),'Missing privacy.html');
 if(!policy.contact)warnings.push('Privacy policy without a contact address (the stores ask for one)');
}
// Historia y patrimonio routes: every stop is a monument the app has in that city, near where it is,
// and within walking distance of the previous one.
{
// Climate (Planear mi viaje): 12 months of min/max temperature and rain, a source page and a label for every city.
{
 const ctx={window:{}};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/travel-climate.js'),'utf8'),ctx);
 for(const [key,c] of Object.entries(ctx.window.ArchiSpotterClimate||{})){
  const twelve=v=>Array.isArray(v)&&v.length===12&&v.every(n=>typeof n==='number'&&Number.isFinite(n));
  assert(twelve(c.min)&&twelve(c.max)&&twelve(c.rain),`Climate ${key}: min, max and rain need 12 numbers`);
  if(twelve(c.min)&&twelve(c.max))c.min.forEach((n,m)=>assert(n<=c.max[m]&&n>-40&&c.max[m]<50,`Climate ${key}: month ${m+1} min ${n} / max ${c.max[m]}`));
  if(twelve(c.rain))assert(c.rain.every(n=>n>=0&&n<1000),`Climate ${key}: rain out of range`);
  assert(/^https:\/\//.test(c.source||'')&&typeof c.label==='string'&&c.label.trim(),`Climate ${key}: source page and label needed`);
 }
}

 const ctx={window:{ArchiSpotterData:{}}};vm.createContext(ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/cities.js'),'utf8'),ctx);
 vm.runInContext(fs.readFileSync(path.join(preview,'assets/data/routes.js'),'utf8'),ctx);
 const mapCoords=Object.fromEntries([...fs.readFileSync(path.join(preview,'assets/js/map.js'),'utf8').matchAll(/"([^"]+)":\[(-?[\d.]+),(-?[\d.]+)\]/g)].map(m=>[m[1],[+m[2],+m[3]]]));
 const loose=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const metres=(a,b)=>{const r=Math.PI/180,x=(b[1]-a[1])*r*Math.cos((a[0]+b[0])/2*r),y=(b[0]-a[0])*r;return Math.sqrt(x*x+y*y)*6371000;};
 const tri=v=>Array.isArray(v)&&v.length===3&&v.every(t=>typeof t==='string'&&t.trim());
 const themes=['unesco','romans','greeks','celts','vikings','medieval'];
 const ids=new Set();
 for(const route of ctx.window.ArchiSpotterRouteData||[]){
  const id=route.id||'?';
  assert(/^[a-z0-9-]+$/.test(id)&&!ids.has(id),`Route id missing or repeated: ${id}`);ids.add(id);
  for(const field of ['title','summary','intro','time'])assert(tri(route[field]),`Route ${id} needs ${field} in 3 languages`);
  if(route.tip)assert(tri(route.tip),`Route ${id} tip needs 3 languages`);
  assert(Array.isArray(route.themes)&&route.themes.length&&route.themes.every(t=>themes.includes(t)),`Route ${id} has an unknown theme`);
  const city=(ctx.window.ArchiSpotterData.countryCitySamples?.[route.country]||[]).find(c=>c[0]===route.city);
  assert(city,`Route ${id}: unknown city ${route.country}|${route.city}`);
  const known=[...(city?.[4]||[]).map(p=>({names:p.slice(0,3)})),
   ...Object.entries(catalog).filter(([k])=>k===`${route.country}|${route.city}`||k===`${route.country}|${route.city}|manual`).flatMap(([,e])=>e.monuments||[])];
  assert(Array.isArray(route.stops)&&route.stops.length>=3,`Route ${id} needs at least 3 stops`);
  (route.stops||[]).forEach((stop,n)=>{
   const m=known.find(k=>(k.names||[]).some(x=>loose(x)===loose(stop.monument)));
   assert(m,`Route ${id}: stop ${stop.monument} is not a monument of ${route.city}`);
   assert(tri(stop.walk),`Route ${id}: stop ${stop.monument} needs walking directions in 3 languages`);
   assert(Array.isArray(stop.at)&&stop.at.length===2&&stop.at.every(Number.isFinite),`Route ${id}: stop ${stop.monument} needs coordinates`);
   const ref=m?.coordinates||mapCoords[m?.names?.[0]];
   if(ref&&stop.at)assert(metres(ref,stop.at)<500,`Route ${id}: stop ${stop.monument} is ${Math.round(metres(ref,stop.at))} m from the monument`);
   if(n&&stop.at)assert(metres(route.stops[n-1].at,stop.at)<2500,`Route ${id}: too far to walk from ${route.stops[n-1].monument} to ${stop.monument}`);
  });
 }
}
assert(names.length>=51,`Unexpected monument count: ${names.length}`);
console.log(`Preview QA: ${names.length} monuments, ${Object.keys(editorial).length} editorial entries, ${scripts.length} local scripts`);
for(const message of warnings)console.warn('WARNING:',message);
for(const message of errors)console.error('ERROR:',message);
if(errors.length)process.exitCode=1;
else console.log(`PASS: ${warnings.length} nonblocking media warning(s)`);

// Pexels local-image regression check is part of the preview audit.
