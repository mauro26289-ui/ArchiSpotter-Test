// Prueba las reglas de acceso del proyecto de Supabase con tres usuarios anónimos de prueba (que borra al final).
// Uso: node supabase/rls-test.mjs <url> <clave pública>   (el proyecto necesita "Allow anonymous sign-ins")
const [url, key] = process.argv.slice(2);
if (!url || !key) { console.error('usage: rls-test.mjs <url> <publishable key>'); process.exit(2); }
let failures = 0;
function check(name, ok) { console.log((ok ? 'ok   ' : 'FAIL ') + name); if (!ok) failures++; }
async function user() {
  const r = await fetch(url + '/auth/v1/signup', {method: 'POST', headers: {apikey: key, 'Content-Type': 'application/json'}, body: '{}'});
  const d = await r.json(); if (!d.access_token) throw new Error(JSON.stringify(d));
  return {id: d.user.id, token: d.access_token};
}
async function rest(u, method, path, body, extra = {}) {
  const r = await fetch(url + '/rest/v1/' + path, {method, headers: Object.assign({apikey: key, Authorization: 'Bearer ' + (u ? u.token : key),
    'Content-Type': 'application/json', Prefer: 'return=representation'}, extra), body: body == null ? undefined : JSON.stringify(body)});
  const text = await r.text(); let data = null; try { data = JSON.parse(text); } catch (_) {}
  return {status: r.status, data};
}
const rpc = (u, fn, args) => rest(u, 'POST', 'rpc/' + fn, args);
const a = await user(), b = await user(), c = await user();
try {
  // The app makes the id itself and does not ask for the row back (works with either version of the read rule).
  const trip = crypto.randomUUID();
  let r = await rest(a, 'POST', 'trips', {id: trip, title: 'Roma', monuments: ['it/roma/coliseo']}, {Prefer: 'return=minimal'});
  check('A crea un viaje', r.status === 201);
  r = await rest(a, 'GET', 'trip_members?select=user_id&trip_id=eq.' + trip);
  check('A queda como miembro', r.data.length === 1 && r.data[0].user_id === a.id);
  check('A guarda su perfil', (await rest(a, 'POST', 'profiles', {id: a.id, display_name: 'Ana'})).status === 201);
  check('A guarda sus datos', (await rest(a, 'POST', 'user_data', {data: {favorites: ['it/roma/coliseo']}})).status === 201);
  r = await rest(b, 'GET', 'trips?select=id&id=eq.' + trip);
  check('B no ve el viaje antes de sumarse', r.data.length === 0);
  r = await rest(b, 'PATCH', 'trips?id=eq.' + trip, {title: 'x'});
  check('B no lo puede editar antes de sumarse', r.data.length === 0);
  check('B no puede invitar antes de sumarse', (await rpc(b, 'create_invite', {trip})).status >= 400);
  r = await rpc(a, 'create_invite', {trip}); const code = r.data;
  check('A crea una invitación', r.status === 200 && typeof code === 'string' && code.length >= 32);
  check('B no lee las invitaciones', (await rest(b, 'GET', 'trip_invites?select=*')).status >= 400);
  r = await rpc(b, 'accept_invite', {invite: code});
  check('B se suma con el código', r.data === trip);
  r = await rest(b, 'PATCH', 'trips?id=eq.' + trip + '&version=eq.1', {monuments: ['it/roma/coliseo', 'it/roma/panteon']});
  check('B edita el viaje (versión 1 → 2)', r.data.length === 1 && r.data[0].version === 2 && r.data[0].updated_by === b.id);
  r = await rest(a, 'PATCH', 'trips?id=eq.' + trip + '&version=eq.1', {title: 'viejo'});
  check('Un cambio sobre una versión vieja no pisa nada', r.data.length === 0);
  r = await rest(b, 'GET', 'profiles?select=display_name');
  check('B ve el nombre de A', r.data.some(p => p.display_name === 'Ana'));
  r = await rest(b, 'GET', 'user_data?select=*');
  check('B no ve los datos personales de A', r.data.length === 0);
  check('B no puede agregar miembros a mano', (await rest(b, 'POST', 'trip_members', {trip_id: trip, user_id: c.id})).status >= 400);
  check('B no puede quedarse con el viaje', (await rest(b, 'PATCH', 'trips?id=eq.' + trip, {owner: b.id})).status >= 400);
  r = await rest(b, 'DELETE', 'trips?id=eq.' + trip);
  check('B no puede borrar el viaje de A', r.data.length === 0);
  check('C no ve el viaje', (await rest(c, 'GET', 'trips?select=id')).data.length === 0);
  check('C no ve los miembros', (await rest(c, 'GET', 'trip_members?select=*')).data.length === 0);
  check('C no ve perfiles ajenos', (await rest(c, 'GET', 'profiles?select=*')).data.length === 0);
  check('Un código inventado no sirve', (await rpc(c, 'accept_invite', {invite: 'nope'})).status >= 400);
  check('Sin cuenta no se lee nada', (await rest(null, 'GET', 'trips?select=id')).status >= 400);
  check('A borra su cuenta', (await rpc(a, 'delete_my_account', {})).status < 300);
  r = await rest(b, 'GET', 'trips?select=owner&id=eq.' + trip);
  check('El viaje queda para B', r.data.length === 1 && r.data[0].owner === b.id);
  check('Ya no figura el perfil de A', !(await rest(b, 'GET', 'profiles?select=display_name')).data.some(p => p.display_name === 'Ana'));
} finally {
  for (const u of [a, b, c]) await rpc(u, 'delete_my_account', {}).catch(() => {});
}
console.log(failures ? `FAIL: ${failures}` : 'PASS: las reglas de acceso se comportan como se espera');
process.exit(failures ? 1 : 0);
