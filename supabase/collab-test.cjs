// Dos teléfonos con cuentas de prueba distintas comparten un viaje: unirse con la invitación, cambios en vivo y
// cambios al mismo tiempo. Necesita el servidor local en :8766 (preview) y el acceso anónimo activado en el proyecto.
const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch();
const mk=async()=>{const c=await b.newContext({...devices['iPhone 13'],deviceScaleFactor:1});const p=await c.newPage();p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>{if(m.type()==='error')console.log('CONSOLE',m.text().slice(0,200))});await p.goto('http://localhost:8766/?cloudtest=1');await p.waitForTimeout(4500);return p;};
const A=await mk(), B=await mk();
const S=(p,f,a)=>p.evaluate(f,a);
await S(A,()=>{const s=window.ArchiSpotterStorage;s.write(s.keys.trip,['Roma|Coliseo']);s.savePlan({cities:[{country:'it',city:'Roma',days:[['Coliseo']]}]});});
console.log('A user',await S(A,()=>DimmiCloud.testSignIn()));
const id=await S(A,()=>DimmiCloud.testCreate()); console.log('trip',id);
const code=await S(A,()=>DimmiCloud.testInvite()); console.log('code',code.length);
console.log('B user',await S(B,()=>DimmiCloud.testSignIn()));
await B.goto('http://localhost:8766/?cloudtest=1&join='+code);await B.waitForTimeout(7000);
console.log('B trip after join',await S(B,()=>ArchiSpotterStorage.read(ArchiSpotterStorage.keys.trip)), await S(B,()=>DimmiCloud.testState&&DimmiCloud.testState().shared&&DimmiCloud.testState().shared.id));
// B adds Pantheon
await S(B,()=>{const s=window.ArchiSpotterStorage;s.write(s.keys.trip,s.read(s.keys.trip).concat('Roma|Panteón de Agripa'));});
await A.waitForTimeout(5000);
console.log('A sees',await S(A,()=>ArchiSpotterStorage.read(ArchiSpotterStorage.keys.trip)));
// concurrent edits: A removes Coliseo, B adds Foro at the same time
await Promise.all([S(A,()=>{const s=window.ArchiSpotterStorage;s.write(s.keys.trip,s.read(s.keys.trip).filter(x=>x!=='Roma|Coliseo'));}),S(B,()=>{const s=window.ArchiSpotterStorage;s.write(s.keys.trip,s.read(s.keys.trip).concat('Roma|Foro Romano'));})]);
await A.waitForTimeout(7000);
console.log('A final',await S(A,()=>ArchiSpotterStorage.read(ArchiSpotterStorage.keys.trip)));
console.log('B final',await S(B,()=>ArchiSpotterStorage.read(ArchiSpotterStorage.keys.trip)));
await S(A,()=>document.dispatchEvent(new Event('visibilitychange')));await A.waitForTimeout(3000);
console.log('A state',JSON.stringify(await S(A,()=>DimmiCloud.testState())));


await S(A,()=>DimmiCloud.testDelete());await S(B,()=>DimmiCloud.testDelete());
await b.close()})()
