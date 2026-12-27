/* Procedural model of the Giza pyramid field, in metres, y up, x = east, z = south. Khufu's pyramid is at the
   origin; Khafre's lies about 500 m to the south-west and Menkaure's beyond it; the Sphinx sits east of Khafre's,
   by his valley temple. Positions and sizes are approximate.
   build('splendor') is the plateau around 2500 BC, when Menkaure's pyramid was being finished: three pyramids
   cased in smooth white Tura limestone (Khufu about 146.6 m tall, Khafre 143.5 m, Menkaure 65 m, with a lower
   casing of red granite), the queens' pyramids, mortuary temples, causeways and valley temples, enclosure walls,
   the fields of mastabas, the painted Sphinx and, to the east, the green valley in flood.
   build('today') is the plateau now: the casing gone except near the top of Khafre's pyramid and a few granite
   courses on Menkaure's, Khufu's top missing (about 138.5 m), the temples reduced to their floors, the eroded
   Sphinx, and Cairo reaching the foot of the plateau. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {marble: 0xf2ebdc, stone: 0xd9c49a, stone2: 0xcdb68a, granite: 0xa8675a, sand: 0xdcc6a0, plateau: 0xd8bf94, ground: 0xc9b088,
    paving: 0xe0d4bc, leaf: 0x5d6b38, water: 0x4c7d86, red: 0xa8402f, blue: 0x2f5d8c, ochre: 0xd0a24a, gold: 0xd9ae4c, dark: 0x2a2622,
    house: 0xc9ae86, house2: 0xbfa27a, bark: 0x6b5238, p1: 0xf2ede2, p2: 0xe8e1d0, p3: 0xb8955e, p4: 0x5a7f9c, skin: 0x9a6a48, base: 0xcdb892},
  today: {marble: 0xe6dcc8, stone: 0xcfb588, stone2: 0xc4aa7e, granite: 0x96605a, sand: 0xd6bd92, plateau: 0xd3b88c, ground: 0xc9b088,
    paving: 0xcfc2a6, leaf: 0x5d6b38, water: 0x4c7d86, red: 0xa8402f, blue: 0x2f5d8c, ochre: 0xd0a24a, gold: 0xb8954a, dark: 0x2a2622,
    house: 0xd8c4a0, house2: 0xc9b08c, house3: 0xe4dcc9, brick: 0xb57a5a, road: 0x5a5856, bark: 0x6b5238, rubble: 0xb39d7a,
    car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xb59a2a, bus: 0xe9e4da, p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68, base: 0xc4b089}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(53), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
  const buckets = {};
  const put = (key, geo, matrix, flat) => {
    if (matrix) geo.applyMatrix4(matrix);
    geo = geo.index ? geo.toNonIndexed() : geo;
    geo.deleteAttribute('uv');
    if (flat || !geo.attributes.normal) geo.computeVertexNormals();
    (buckets[key] = buckets[key] || []).push(geo);
  };
  const M4 = () => new THREE.Matrix4();
  const T = (x, y, z, ry = 0) => M4().makeRotationY(ry).setPosition(x, y, z);
  const box = (key, w, h, d, x, y, z, ry = 0) => put(key, new THREE.BoxGeometry(w, h, d), T(x, y, z, ry));

  /* a smooth pyramid (square base `b`, height `h`), optionally only the part between heights y0 and y1 */
  function smooth(key, x, z, b, h, y0 = 0, y1 = h) {
    const w0 = b * (1 - y0 / h), w1 = b * (1 - y1 / h), g = new THREE.CylinderGeometry(w1 / Math.SQRT2, w0 / Math.SQRT2, y1 - y0, 4, 1);
    g.rotateY(Math.PI / 4); put(key, g, T(x, y0 + (y1 - y0) / 2, z), true);
  }
  /* the stepped core left when the casing was stripped: courses drawn as steps of `step` metres */
  function stepped(key, x, z, b, h, y0, y1, step) {
    const n = Math.ceil((y1 - y0) / step);
    for (let k = 0; k < n; k++) { const ya = y0 + k * step, yb = Math.min(y1, ya + step), w = b * (1 - yb / h) + step * 0.9;
      box(key, w, yb - ya, w, x, (ya + yb) / 2, z); }
  }
  const PY = {
    khufu: {x: 0, z: 0, b: 230.3, h: 146.6, now: 138.5},
    khafre: {x: -330, z: 390, b: 215.3, h: 143.5, now: 136.4},
    menkaure: {x: -560, z: 760, b: 104.6, h: 65, now: 61}
  };
  if (opts.only !== 'sphinx') for (const [name, P] of Object.entries(PY)) {
    if (!ruin) {
      if (name === 'menkaure') { smooth('granite', P.x, P.z, P.b, P.h, 0, 16); smooth('marble', P.x, P.z, P.b, P.h, 16, P.h); }
      else smooth('marble', P.x, P.z, P.b, P.h);
    } else if (name === 'khafre') {
      stepped('stone', P.x, P.z, P.b, P.h, 0, 100, lite ? 10 : 4.5);
      smooth('marble', P.x, P.z, P.b, P.h, 100, P.now);   // the casing still in place near the top
      box('marble', P.b * (1 - P.now / P.h), 0.6, P.b * (1 - P.now / P.h), P.x, P.now, P.z);
    } else {
      if (name === 'menkaure' && !lite) smooth('granite', P.x, P.z, P.b + 0.6, P.h, 0, 5);   // a few courses of granite casing remain
      stepped('stone', P.x, P.z, P.b, P.h, 0, P.now, lite ? 10 : name === 'khufu' ? 4.5 : 3.2);
    }
  }
  // the queens' pyramids: three east of Khufu's, three south of Menkaure's
  for (let k = 0; k < 3; k++) {
    const qx = 140, qz = -70 + k * 55, mx = -560 + (k - 1) * 48, mz = 860;
    if (!ruin) { smooth('marble', qx, qz, 48, 30); smooth(k ? 'stone' : 'marble', mx, mz, k ? 30 : 44, k ? 19 : 28); }
    else { stepped('stone', qx, qz, 48, 30, 0, 18 + k * 2, 3); stepped('stone', mx, mz, k ? 30 : 44, k ? 19 : 28, 0, k ? 12 : 21, 2.5); }
  }

  /* temples, causeways, enclosure walls */
  const causeway = (x0, z0, x1, z1, w, roofed) => {
    const len = Math.hypot(x1 - x0, z1 - z0), ry = -Math.atan2(z1 - z0, x1 - x0);
    box(ruin ? 'rubble' : 'stone2', len, ruin ? 0.8 : 1.6, w, (x0 + x1) / 2, ruin ? 0.4 : 0.8, (z0 + z1) / 2, ry);
    if (roofed && !ruin) box('stone', len, 4.2, w - 1, (x0 + x1) / 2, 3.7, (z0 + z1) / 2, ry);
  };
  const temple = (x, z, w, d, h) => { if (!ruin) { box('stone', w, h, d, x, h / 2, z); box('stone2', w + 1, 0.8, d + 1, x, h + 0.4, z); } else { box('paving', w, 0.5, d, x, 0.25, z); if (!lite) for (let k = 0; k < 8; k++) box('granite', 1.4, 1 + R() * 3, 1.4, x - w / 2 + 3 + R() * (w - 6), 1.5, z - d / 2 + 3 + R() * (d - 6)); } };
  temple(PY.khufu.x + PY.khufu.b / 2 + 26, PY.khufu.z, 40, 52, 8);
  temple(PY.khafre.x + PY.khafre.b / 2 + 30, PY.khafre.z, 48, 56, 9);
  temple(PY.menkaure.x + PY.menkaure.b / 2 + 22, PY.menkaure.z, 36, 44, 7);
  const VK = [170, 540];   // Khafre's valley temple, next to the Sphinx
  if (!ruin) temple(VK[0], VK[1], 45, 45, 10); else { box('granite', 45, 6, 45, VK[0], 3, VK[1]); box('dark', 30, 6.2, 8, VK[0], 3, VK[1]); }
  causeway(PY.khafre.x + PY.khafre.b / 2 + 54, PY.khafre.z, VK[0] - 22, VK[1] - 10, 5, true);
  if (!lite) {   // these two run off the plateau towards their valley temples, beyond the edge of the 3D model
    causeway(PY.khufu.x + PY.khufu.b / 2 + 46, PY.khufu.z, 620, 300, 6, true);
    causeway(PY.menkaure.x + PY.menkaure.b / 2 + 40, PY.menkaure.z, 60, 900, 5, true);
  }
  if (!ruin) for (const P of Object.values(PY)) {   // enclosure walls
    const s = P.b / 2 + 12; for (const [w, d, dx, dz] of [[s * 2, 2, 0, -s], [s * 2, 2, 0, s], [2, s * 2, -s, 0], [2, s * 2, s, 0]]) box('stone2', w, 7, d, P.x + dx, 3.5, P.z + dz);
  }

  /* the Sphinx: a lion about 73 m long and 20 m high, carved from the bedrock in a hollow, facing east. The face is
     about 4 m wide; traces of red paint survive on it. The beard, now in pieces, was added later and is left out. */
  {
    if (opts.only === 'sphinx') for (const k of Object.keys(buckets)) delete buckets[k];   // the 3D model of the Sphinx alone
    const sx = 140, sz = 470, F = T(sx, 0, sz);
    const sb = (key, w, h, d, x, y, z) => put(key, new THREE.BoxGeometry(w, h, d), F.clone().multiply(T(x, y, z)));
    const ell = (key, rx, ry, rz, x, y, z, segs = 20) => { const g = new THREE.SphereGeometry(1, segs, Math.round(segs * 0.6)); g.scale(rx, ry, rz); put(key, g, F.clone().multiply(T(x, y, z))); };
    const body = 'stone', paint = ruin ? 'stone' : 'red';
    sb(body, 50, 9, 15, -9, 4.5, 0); ell(body, 26, 3.6, 7.5, -9, 9, 0, 24);            // flanks and the long, flat back
    for (const s of [-1, 1]) ell(body, 8, 4.2, 4.0, -30, 5.5, s * 4.6, 16);            // haunches
    for (const s of [-1, 1]) { sb(body, 22, 3.2, 4.2, 19, 1.6, s * 5.3); ell(body, 2.4, 1.7, 2.2, 30, 1.6, s * 5.3, 12); }   // forepaws
    ell(paint === 'red' ? body : body, 6.5, 8.5, 7, 11, 8.5, 0);                        // chest
    sb(body, 6, 5, 6.4, 13.5, 13, 0);                                                   // neck
    // the head: the nemes headdress with its lappets, the face, the uraeus on the brow
    const nem = ruin ? 'stone' : 'blue';
    { const g = new THREE.BoxGeometry(7, 6.5, 9.2), p = g.attributes.position;
      for (let v = 0; v < p.count; v++) if (p.getY(v) > 0) { p.setZ(v, p.getZ(v) * 0.62); p.setX(v, p.getX(v) * 0.85); }
      put(nem, g, F.clone().multiply(T(14, 18.2, 0)), true); }
    for (const sd of [-1, 1]) sb(nem, 2.4, 6.5, 1.3, 16.6, 13.8, sd * 3.3);
    if (!ruin && !lite) for (let k = 0; k < 6; k++) for (const sd of [-1, 1]) sb('ochre', 2.5, 0.35, 1.36, 16.62, 11.4 + k * 0.95, sd * 3.3);   // stripes on the lappets
    sb(paint, 2.2, 5.4, 4.2, 17.2, 17.2, 0);                                            // the face
    if (!lite) {
      sb('dark', 0.3, 0.45, 1.0, 18.35, 18.3, -1.05); sb('dark', 0.3, 0.45, 1.0, 18.35, 18.3, 1.05);   // eyes (painted or carved)
      sb(ruin ? 'stone' : 'dark', 0.4, 0.3, 2.0, 18.3, 15.6, 0);                                   // mouth
      if (!ruin) { const n = new THREE.ConeGeometry(0.55, 1.3, 4); n.rotateZ(-Math.PI / 2); put(paint, n, F.clone().multiply(T(18.7, 16.9, 0))); }   // the nose, lost long ago
      if (!ruin) { sb('gold', 0.6, 1.4, 0.6, 17.6, 20.6, 0); }                                     // the uraeus cobra
    }
    sb(body, 18, 1.0, 1.0, -26, 0.5, 8.4);                                              // the tail, curled along the right flank
    if (ruin) {
      sb('stone2', 52, 2.2, 15.6, -9, 1.1, 0);                                         // the lower body refaced with modern blocks
      if (!lite) { sb('granite', 0.7, 3.6, 2.4, 14.5, 1.8, 0); }                        // the Dream Stele of Thutmose IV, between the paws
    }
    // the hollow cut around it, open to the east
    for (const [w, d, x, z] of [[84, 6, -6, -22], [84, 6, -6, 22], [6, 50, -46, 0]]) sb('plateau', w, 7, d, x, 3.5, z);
    if (!lite && far) sb('plateau', 110, 0.3, 50, -2, -0.1, 0);
    // the Sphinx temple in front of it
    if (!ruin) { sb('stone', 40, 9, 44, 54, 4.5, 0); sb('dark', 4, 6, 6, 33.8, 3, 0); }
    else { sb('paving', 40, 0.6, 44, 54, 0.3, 0); if (!lite) for (let k = 0; k < 16; k++) sb('granite', 1.2, 1 + R() * 4, 1.2, 38 + (k % 8) * 4.4, 1.5, -12 + Math.floor(k / 8) * 24); }
  }
  if (opts.only === 'sphinx') { box('base', 130, 1.2, 54, 140 + 4, -0.6, 470); return finish(); }

  /* mastaba fields west and east of Khufu's pyramid */
  for (const [x0, z0, nx, nz] of [[-310, -140, 9, 7], [150, -150, 4, 6]]) for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) {
    const x = x0 + i * 26, z = z0 + j * 36, h = ruin ? 2 + R() * 3 : 6.5;
    if (Math.abs(x - 140) < 30 && Math.abs(z + 15) < 120) continue;
    box(ruin ? 'rubble' : 'stone2', 20, h, 10, x, h / 2, z);
  }

  /* the plateau and what lies around it */
  const people = (n, region, keys) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); const c = R(), key = keys ? keys[Math.floor(c * keys.length)] : (c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4'), h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.27, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };
  if (far) {
    const ground = new THREE.PlaneGeometry(12000, 12000); ground.rotateX(-Math.PI / 2); put('sand', ground, T(0, -0.05, 0));
    for (let k = 0; k < 40; k++) { const g = new THREE.SphereGeometry(120 + R() * 200, 10, 6); g.scale(1.8, 0.12 + R() * 0.1, 1); put('plateau', g, T(-1900 - R() * 3000, -8, -3000 + R() * 4400)); }
    if (!ruin) {
      // the valley in flood: water and fields from the foot of the plateau to the river, a harbour by the temples
      put('water', new THREE.PlaneGeometry(2500, 9000).rotateX(-Math.PI / 2), T(1700, 0.02, 0));
      put('leaf', new THREE.PlaneGeometry(260, 9000).rotateX(-Math.PI / 2), T(480, 0.03, 0));
      put('water', new THREE.PlaneGeometry(200, 120).rotateX(-Math.PI / 2), T(330, 0.04, 560));
      for (let k = 0; k < 120; k++) { const x = 380 + R() * 200, z = -1500 + R() * 3000; put('bark', new THREE.CylinderGeometry(0.2, 0.3, 10, 5), T(x, 5, z)); put('leaf', new THREE.SphereGeometry(3, 7, 5), T(x, 10.5, z)); }
      // the workers' town south of the wall of the crow
      box('stone2', 400, 9, 9, -100, 4.5, 1050);
      for (let k = 0; k < 160; k++) box(R() < 0.5 ? 'house' : 'house2', 6 + R() * 8, 3 + R() * 2, 6 + R() * 8, -300 + R() * 500, 2, 1080 + R() * 260, R() * 0.2);
      people(200, () => [-320 + R() * 640, 900 + R() * 140], ['p1', 'p2', 'p3', 'p1']);
      people(140, () => [VK[0] + 30 + R() * 120, VK[1] - 140 + R() * 160], ['p1', 'p2', 'p1']);
      // a ramp of mud brick still against Menkaure's pyramid, with gangs hauling a block
      box('house2', 30, 12, 120, PY.menkaure.x + 70, 6, PY.menkaure.z + 40, 0.4);
    } else {
      // Cairo: Nazlet el-Samman right at the foot of the plateau, then blocks of flats as far as the eye can see
      for (let q = 0; q < 2600; q++) {
        const x = 420 + Math.pow(R(), 0.8) * 4200, z = -3500 + R() * 7000;
        if (x < 560 && z > 200 && z < 700) continue;
        const near = x < 900, w = near ? 10 + R() * 12 : 16 + R() * 24, d = near ? 10 + R() * 12 : 14 + R() * 22, h = near ? 6 + R() * 14 : 15 + R() * 40;
        box(R() < 0.45 ? 'brick' : R() < 0.5 ? 'house' : 'house3', w, h, d, x, h / 2, z);
        if (!lite && h > 12 && x < 1600) for (let f = 1; f * 3.2 < h - 1; f++) box('dark', w + 0.1, 0.22, d + 0.1, x, f * 3.2, z);
      }
      // roads, the coaches by the Sphinx, the camels and the visitors
      put('road', new THREE.PlaneGeometry(14, 1800).rotateX(-Math.PI / 2), T(380, 0.05, 0, 0.15));
      put('road', new THREE.PlaneGeometry(1400, 14).rotateX(-Math.PI / 2), T(-200, 0.05, 230, 0.1));
      put('road', new THREE.PlaneGeometry(14, 900).rotateX(-Math.PI / 2), T(-760, 0.05, 500));
      put('road', new THREE.PlaneGeometry(500, 14).rotateX(-Math.PI / 2), T(-500, 0.05, 1120));
      put('road', new THREE.PlaneGeometry(200, 110).rotateX(-Math.PI / 2), T(-1150, 0.05, 1250));   // the panorama point car park
      for (let k = 0; k < 40; k++) box(k % 3 ? ['car1', 'car2', 'car3'][k % 3] : 'bus', k % 3 ? 1.8 : 2.6, k % 3 ? 1.4 : 3.3, k % 3 ? 4.3 : 12, (k < 20 ? 300 : -1210) + (k % 10) * 14, k % 3 ? 0.7 : 1.65, (k < 20 ? 380 : 1220) + Math.floor((k % 20) / 10) * 20);
      for (let k = 0; k < 40; k++) { const x = -800 + R() * 900, z = 300 + R() * 900; box('stone2', 2.2, 1.4, 0.8, x, 1.4, z, R() * 3); box('stone2', 0.5, 1.2, 0.5, x + 1.1, 2.4, z, R() * 3); }
      people(260, () => { const p = Object.values(PY)[Math.floor(R() * 3)]; const a = R() * Math.PI * 2, r = p.b / 2 + 6 + R() * 40; return [p.x + Math.cos(a) * r, p.z + Math.sin(a) * r]; }, null);
      people(160, () => [200 + R() * 90, 400 + R() * 160], null);
      people(60, () => [-1200 + R() * 100, 1210 + R() * 70], null);
    }
  }
  if (lite) box('base', 930, 2.5, 1090, -195, -1.25, 365);

  return finish();
  function finish() {
  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: key === 'gold' ? 0.35 : key === 'water' ? 0.12 : key === 'marble' ? 0.6 : key.startsWith('car') || key === 'bus' ? 0.4 : 0.88,
      metalness: key === 'gold' ? 0.8 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['sand', 'paving', 'road', 'water', 'leaf', 'plateau'].includes(key) || key === 'leaf' && false; mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
  }
}
