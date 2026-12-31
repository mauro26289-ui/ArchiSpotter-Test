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
// The app's own photos stay light: over the limit, run python3 scripts/optimize-photos.py
{
 const limit=f=>/\.webp$/i.test(f)?700*1024:450*1024;
 const walk=d=>fs.existsSync(d)?fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(d,e.name)):[path.join(d,e.name)]):[];
 for(const file of ['assets/photos','assets/images'].flatMap(d=>walk(path.join(preview,d))).filter(f=>/\.(jpe?g|png|webp)$/i.test(f))){
  const size=fs.statSync(file).size;
  assert(size<=limit(file),`Photo too heavy (${Math.round(size/1024)} KB): ${path.relative(preview,file)}. Run: python3 scripts/optimize-photos.py`);
 }
}

// Storage: favorites, trip and itinerary are kept with the ids of content/; what older versions saved with
// Spanish names is converted once; malformed data and failed writes are safe.
{
 const data=new Map();
 const localStorage={getItem:key=>data.has(key)?data.get(key):null,setItem:(key,value)=>data.set(key,value)};
 const fresh=()=>{const ctx={window:{},localStorage};vm.createContext(ctx);
  for(const f of ['assets/data/content.js','assets/js/storage.js'])vm.runInContext(fs.readFileSync(path.join(preview,f),'utf8'),ctx);
  return ctx.window.ArchiSpotterStorage;};
 data.set('archispotter_preview_favorites',JSON.stringify(['Roma|Coliseo','Gone|Old',5,'it/roma/panteon-de-agripa']));
 data.set('archispotter_preview_trip',JSON.stringify(['Atenas|Partenón','Roma|Coliseo']));
 data.set('archispotter_preview_itinerary',JSON.stringify({pace:1,cities:[{country:'it',city:'Roma',days:[['Coliseo','Fontana di Trevi']]}],visited:[JSON.stringify(['it','Roma','Coliseo'])]}));
 let storage=fresh();
 assert(storage.keys.favorites==='archispotter_preview_favorites'&&storage.keys.trip==='archispotter_preview_trip','Storage keys changed');
 assert(data.get('archispotter_preview_trip')===JSON.stringify(['gr/atenas/partenon','it/roma/coliseo']),'Old trip was not converted to ids in order: '+data.get('archispotter_preview_trip'));
 assert(data.get('archispotter_preview_favorites')===JSON.stringify(['it/roma/coliseo','Gone|Old','it/roma/panteon-de-agripa']),'Old favorites were not converted: '+data.get('archispotter_preview_favorites'));
 assert(JSON.stringify(storage.read(storage.keys.favorites))===JSON.stringify(['Roma|Coliseo','Gone|Old','Roma|Panteón de Agripa']),'Favorites do not read back as names');
 const stored=JSON.parse(data.get('archispotter_preview_itinerary'));
 assert(stored.cities[0].id==='it/roma'&&!stored.cities[0].city&&stored.cities[0].days[0].join()==='coliseo,fontana-di-trevi'&&stored.visited[0]==='it/roma/coliseo'&&stored.pace===1,'Old itinerary was not converted: '+JSON.stringify(stored));
 const plan=JSON.parse(storage.planText());
 assert(plan.cities[0].city==='Roma'&&plan.cities[0].days[0][1]==='Fontana di Trevi'&&plan.visited[0]===JSON.stringify(['it','Roma','Coliseo']),'Itinerary does not read back as names');
 storage=fresh();  // a second start changes nothing
 assert(JSON.stringify(JSON.parse(data.get('archispotter_preview_itinerary')))===JSON.stringify(stored),'Itinerary changed on a second start');
 assert(storage.write(storage.keys.trip,['Roma|Coliseo','Atenas|Partenón']),'Trip write failed');
 assert(data.get('archispotter_preview_trip')===JSON.stringify(['it/roma/coliseo','gr/atenas/partenon']),'Trip order not kept');
 data.set('archispotter_preview_trip',JSON.stringify(['it/roma/coliseo','xx/nowhere/thing']));
 assert(storage.write(storage.keys.trip,[]),'Trip write failed');
 assert(data.get('archispotter_preview_trip')===JSON.stringify(['xx/nowhere/thing']),'An unknown saved id was lost');
 data.set(storage.keys.favorites,'{invalid');
 assert(storage.read(storage.keys.favorites).length===0,'Malformed favorites must be safe');
 data.set('archispotter_preview_itinerary','{invalid');
 assert(storage.planText()===null,'Malformed itinerary must be safe');
 localStorage.setItem=()=>{throw new Error('full');};
 assert(storage.write(storage.keys.trip,['Roma|Coliseo'])===false,'A failed write must report false');
}
// The travel content: the bundle built from content/ (assets/data/content.js) and the adapter that gives the
// screens their structures (assets/js/content.js), run as the app runs them.
const sandbox={window:{},document:{querySelector:()=>null}};
vm.createContext(sandbox);
const load=(file)=>vm.runInContext(fs.readFileSync(path.join(preview,file),'utf8'),sandbox,{filename:file,timeout:3000});
for(const file of ['assets/data/content.js','assets/js/content.js'])load(file);
const W=sandbox.window, content=W.DimmiContent;
// The long texts of each city are in its own file (assets/data/cities/), loaded when the city is opened: the main
// bundle has none, each city has its file at the version the bundle names, and once loaded the screens see them.
{
 const crypto=await import('node:crypto');
 const A=W.DimmiContentAdapter, dir=path.join(preview,'assets/data/cities');
 assert(content.cities.every(c=>!c.guide&&(c.monuments||[]).every(m=>!m.editorial&&!m.practical)),'The main bundle must not carry the long texts');
 assert(Object.keys(W.ArchiSpotterEditorial).length===0,'Texts present before any city was loaded');
 const files=fs.existsSync(dir)?fs.readdirSync(dir):[];
 assert(files.length===content.cities.length,`Expected one details file per city: ${files.length} files, ${content.cities.length} cities`);
 for(const c of content.cities){
  const file=c.id.replace('/','-')+'.js', full=path.join(dir,file);
  if(!fs.existsSync(full)){errors.push(`Missing details file: ${file}`);continue;}
  const text=fs.readFileSync(full,'utf8');
  assert(crypto.createHash('sha256').update(text).digest('hex').slice(0,10)===c.details,`Details file out of date: ${file}`);
  assert(A.detailsUrl(c.id)===`./assets/data/cities/${file}?v=${c.details}`,`Wrong details URL for ${c.id}`);
 }
 assert(A.cityId('Roma')==='it/roma'&&A.cityId('Coliseo')==='it/roma'&&A.cityId('it/roma')==='it/roma'&&A.cityId('Atlantis')===null,'cityId does not resolve names');
 assert(!A.isLoaded('Roma'),'Roma loaded before its file');
 load('assets/data/cities/it-roma.js');
 assert(A.isLoaded('Roma')&&W.ArchiSpotterEditorial['Coliseo']&&W.ArchiSpotterCityGuides['Roma']&&W.ArchiSpotterPractical['Coliseo'],'Loading Roma did not give its texts to the screens');
 for(const f of files)if(f!=='it-roma.js')load('assets/data/cities/'+f);
}
const allMonuments=content.cities.flatMap(c=>c.monuments.map(m=>({...m,city:c})));
const byName=Object.fromEntries(allMonuments.map(m=>[m.names.es,m]));
const data=W.ArchiSpotterData.countryCitySamples;
const editorial=sandbox.window.ArchiSpotterEditorial;
const refCities=new Set(content.cities.filter(c=>c.refs).map(c=>c.names.es));   // the modern wonders repeat places of their cities
const names=Object.values(data).flatMap(cities=>cities.filter(city=>!refCities.has(city[0])).flatMap(city=>city[4].map(monument=>monument[0])));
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
// (monuments written by hand; the photos of city-bot and hand-added ones are checked further down)
const handNames=names.filter(n=>!byName[n]?.by);
const pairs=Object.fromEntries(handNames.filter(n=>byName[n].photos).map(n=>[n,byName[n].photos]));
for(const [name,photos] of Object.entries(pairs)){
 assert(names.includes(name),`Photo pair not in catalog: ${name}`);
 assert(Array.isArray(photos)&&photos.length>=1,`Gallery must contain at least one photo: ${name}`);
 if(!Array.isArray(photos)||photos.length<1)continue;
 assert(new Set(photos.map(photo=>photo.url)).size===photos.length,`Duplicate photos within gallery: ${name}`);
 for(const photo of photos){
  const localPexels=photo.url?.startsWith('./assets/photos/pexels/');
  // a Wikimedia Commons photo saved in the app (its credits stay on the photo)
  const localCommons=photo.url?.startsWith('./assets/images/monuments/commons/');
  if(localCommons)assert(fs.existsSync(path.join(preview,photo.url))&&/^https:\/\/commons\.wikimedia\.org\//.test(photo.source||''),`Missing local Commons photo or its source: ${name}`);
  assert(localPexels||localCommons||photo.url?.startsWith('https://'),`Invalid photo URL: ${name}`);
  if(localPexels){
   const file=path.basename(photo.url);
   assert(Boolean(photo.pexelsId)&&(/^(?:\d+|pexels-[a-z0-9-]+)\.(?:jpe?g|webp)$/i).test(file),`Invalid Pexels filename or ID: ${name}`);
   assert(fs.existsSync(path.join(preview,photo.url)),`Missing local Pexels photo: ${name} (${file})`);
   if(photo.bytes!==undefined)assert(photo.bytes>=25000,`Pexels file too small: ${name}`);
   if(photo.sha256!==undefined)assert(/^[a-f0-9]{64}$/i.test(photo.sha256),`Invalid Pexels SHA256: ${name}`);
  }else assert(photo.width>=1400&&photo.height>=800,`Insufficient photo resolution: ${name}`);
  assert(Boolean(photo.source&&photo.license),`Missing image source or license: ${name}`);
  if(!localPexels)assert(Boolean(photo.artist),`Missing image attribution: ${name}`);
 }
}
for(const name of handNames)assert(Boolean(pairs[name]),`Missing gallery record: ${name}`);
const seenPhotoHashes=new Map();
for(const [name,photos] of Object.entries(pairs)){
 for(const photo of photos){
  const photoKey=photo.sha1||photo.pexelsId||photo.unsplashId||photo.url;
  if(seenPhotoHashes.has(photoKey))errors.push(`Image reused by ${name} and ${seenPhotoHashes.get(photoKey)}: ${photo.file}`);
  seenPhotoHashes.set(photoKey,name);
 }
}
const localIds=Object.keys(W.ArchiSpotterContentTables.newAudioIds);
for(const id of localIds)for(const lang of ['es','en','it']){
 const f=path.join(preview,'audio',`${id}-${lang}.mp3`);
 if(!fs.existsSync(f))warnings.push(`Missing local MP3: ${id}-${lang}.mp3`);
}
// Monuments of the city bot and hand-added ones (by), and Dimmi's own photos.
const catalogNames=allMonuments.filter(m=>m.by).map(m=>m.names.es);
for(const m of allMonuments){
 const name=m.names.es;
 if(m.by!==undefined)assert(['city-bot','manual'].includes(m.by),`Unknown author mark "${m.by}": ${name}`);
 if(m.by==='manual'){
  for(const lang of ['es','en','it'])assert(typeof m.meta?.[lang]==='string'&&m.meta[lang].trim(),`Missing meta: ${name} ${lang}`);
  assert(Array.isArray(m.coordinates)&&m.coordinates.length===2,`Missing coordinates: ${name}`);
 }
 if(m.by)for(const photo of m.photos||[]){
  if(photo.url?.startsWith('./'))assert(fs.existsSync(path.join(preview,photo.url)),`Missing catalog photo: ${name} (${photo.url})`);
  assert(Boolean(photo.source&&photo.license&&photo.artist),`Catalog photo without credit: ${name}`);
 }
}
for(const c of content.cities)for(const k of ['guideBy','foodBy'])
 if(c[k]!==undefined)assert(['city-bot','manual'].includes(c[k]),`Unknown author mark ${k}="${c[k]}": ${c.id}`);
const own=W.ArchiSpotterOwnPhotos||{};
for(const [name,photos] of Object.entries(own)){
 assert(names.includes(name),`Own photo for an unknown monument: ${name}`);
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
{
 const knownCities=new Set(Object.values(data).flat().map(c=>c[0]));
 for(const [city,cover] of Object.entries(W.ArchiSpotterCityCovers||{})){
  assert(knownCities.has(city),`Cover for an unknown city: ${city}`);
  assert(/^\.\/assets\/images\/cities\/[a-z0-9-]+\.webp$/.test(cover.url||''),`Invalid city cover path: ${city}`);
  assert(fs.existsSync(path.join(preview,cover.url||'')),`Missing city cover: ${cover.url}`);
  assert(Boolean(cover.source&&cover.artist&&cover.license),`City cover without credit: ${city}`);
 }
 for(const [code,cover] of Object.entries(W.ArchiSpotterCountryCovers||{})){
  assert(html.includes(`data-country="${code}"`),`Cover for a country without a card: ${code}`);
  assert(cover.url===`./assets/images/countries/${code}.webp`,`Invalid country cover path: ${code}`);
  assert(fs.existsSync(path.join(preview,cover.url||'')),`Missing country cover: ${cover.url}`);
  assert(Boolean(cover.source&&cover.artist&&cover.license),`Country cover without credit: ${code}`);
 }
 for(const [code,cover] of Object.entries(W.ArchiSpotterCountryCardPhotos||{})){
  assert(!html.includes(`data-country="${code}"`),`Card photo for a country whose card is in index.html: ${code}`);
  assert(fs.existsSync(path.join(preview,cover.url||'')),`Missing country card photo: ${cover.url}`);
  assert(Boolean(cover.source&&cover.artist&&cover.license),`Country card photo without credit: ${code}`);
 }
}
// The app must open offline and not tell other sites who opens it: no scripts, styles or fonts from
// other sites in index.html.
for(const m of html.matchAll(/<(?:script[^>]*\ssrc|link[^>]*rel="stylesheet"[^>]*\shref)="(https?:[^"]+)"/g))
 errors.push(`Loaded from another site (breaks offline use): ${m[1]}`);
// Food-guide places: a map position looked up once (scripts/food-coordinates.mjs).
{
 const places=W.ArchiSpotterFoodPlaces||{};
 for(const [key,entry] of Object.entries(W.ArchiSpotterFoodCatalog||{}))
  for(const [n,venue] of (entry.venues||[]).entries())
   if(!(entry.fixed||[])[n]&&!places[key]?.[venue[1]])warnings.push(`Food place without map position: ${key} ${venue[0]}`);
}
// "Esplendor": every reconstruction is a monument of the app, with its pictures, 3D model and texts in three languages.
{
 const ctx={window:W};
 const local=u=>path.join(preview,String(u||'').replace(/^\.\//,'').replace(/\?.*$/,''));
 assert(fs.existsSync(path.join(preview,'assets/vendor/model-viewer/model-viewer.min.js')),'Missing the 3D viewer (vendor/model-viewer)');
 for(const [name,entry] of Object.entries(ctx.window.ArchiSpotterSplendorData||{})){
  assert(names.includes(name),`Splendor for an unknown monument: ${name}`);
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
 for(const [key,c] of Object.entries(W.ArchiSpotterClimate||{})){
  const twelve=v=>Array.isArray(v)&&v.length===12&&v.every(n=>typeof n==='number'&&Number.isFinite(n));
  assert(twelve(c.min)&&twelve(c.max)&&twelve(c.rain),`Climate ${key}: min, max and rain need 12 numbers`);
  if(twelve(c.min)&&twelve(c.max))c.min.forEach((n,m)=>assert(n<=c.max[m]&&n>-40&&c.max[m]<50,`Climate ${key}: month ${m+1} min ${n} / max ${c.max[m]}`));
  if(twelve(c.rain))assert(c.rain.every(n=>n>=0&&n<1000),`Climate ${key}: rain out of range`);
  assert(/^https:\/\//.test(c.source||'')&&typeof c.label==='string'&&c.label.trim(),`Climate ${key}: source page and label needed`);
 }
}

 const ctx={window:W};
 const mapCoords=W.ArchiSpotterMonumentCoordinates||{};
 const loose=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const metres=(a,b)=>{const r=Math.PI/180,x=(b[1]-a[1])*r*Math.cos((a[0]+b[0])/2*r),y=(b[0]-a[0])*r;return Math.sqrt(x*x+y*y)*6371000;};
 const tri=v=>Array.isArray(v)&&v.length===3&&v.every(t=>typeof t==='string'&&t.trim());
 const themes=(W.DimmiThemes?.list||[]).map(t=>t.id);
 assert(themes.length>=10,'Themes (content/themes.json) did not load');
 const ids=new Set();
 for(const route of ctx.window.ArchiSpotterRouteData||[]){
  const id=route.id||'?';
  assert(/^[a-z0-9-]+$/.test(id)&&!ids.has(id),`Route id missing or repeated: ${id}`);ids.add(id);
  for(const field of ['title','summary','intro','time'])assert(tri(route[field]),`Route ${id} needs ${field} in 3 languages`);
  if(route.tip)assert(tri(route.tip),`Route ${id} tip needs 3 languages`);
  assert(Array.isArray(route.themes)&&route.themes.length&&route.themes.every(t=>themes.includes(t)),`Route ${id} has an unknown theme`);
  const city=(ctx.window.ArchiSpotterData.countryCitySamples?.[route.country]||[]).find(c=>c[0]===route.city);
  assert(city,`Route ${id}: unknown city ${route.country}|${route.city}`);
  const known=(city?.[4]||[]).map(p=>({names:p.slice(0,3)}));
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
