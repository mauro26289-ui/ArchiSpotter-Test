/* Procedural model of the temple of Isis at Philae, in metres, y up, x = east, z = south; the temple runs along the
   island from the kiosk of Nectanebo I at the south tip northwards. Simplified and approximate.
   build('splendor') is the temple around AD 150, on its own island of Philae: painted pylons and reliefs, the outer
   court with its two colonnades, the first pylon (about 45 m wide and 18 m high), the birth house, the second
   pylon, the hall and sanctuary, the kiosk of Trajan by the east shore, priests' houses, palms and sailing boats.
   build('today') is the same temple, taken down stone by stone in the 1970s and rebuilt on the higher island of
   Agilkia, without paint, with the landing stage, the motor boats that bring the visitors and the dam's lake around. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {stone: 0xe0c9a0, stone2: 0xd6bf94, granite: 0x8a6458, rock: 0x7a5a4c, red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72,
    ochre: 0xd0a24a, white: 0xf1ece0, dark: 0x2a2622, gold: 0xd9ae4c, wood: 0x8a6a48, sand: 0xd6bf96, ground: 0xb9a57c,
    water: 0x3f6f7d, leaf: 0x5d6b38, bark: 0x6b5238, brick: 0xa88a64, house: 0xc9ae86, sail: 0xefe6d2, hull: 0x8a6a48,
    p1: 0xf2ede2, p2: 0xe8e1d0, p3: 0xb8955e, p4: 0x5a7f9c, skin: 0x9a6a48, base: 0xcdb892},
  today: {stone: 0xd6bd92, stone2: 0xccb388, granite: 0x8a6458, rock: 0x7a5a4c, red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72,
    ochre: 0xd0a24a, white: 0xeeeae2, dark: 0x2a2622, gold: 0xb8954a, wood: 0x6b5238, sand: 0xd2ba90, ground: 0xb9a57c,
    water: 0x3f6f7d, leaf: 0x5d6b38, bark: 0x6b5238, brick: 0xa88a64, house: 0xe6ddc8, paving: 0xcfc2a6, sail: 0xf2efe8, hull: 0xeeeae2,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68, base: 0xc4b089}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(71), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const seg = lite ? 10 : 16, G = 4;   // G: the ground level of the island above the water
  const frustum = (key, w, h, d, tw, td, x, y, z, ry = 0) => {
    const g = new THREE.BoxGeometry(w, h, d), p = g.attributes.position;
    for (let v = 0; v < p.count; v++) if (p.getY(v) > 0) { p.setX(v, p.getX(v) * tw / w); p.setZ(v, p.getZ(v) * td / d); }
    put(key, g, T(x, y + h / 2, z, ry), true);
  };
  const people = (n, region, keys) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = G] = region(); if (Math.hypot(x, z - 128) < 12) continue; const c = R(), key = keys ? keys[Math.floor(c * keys.length)] : (c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4'), h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.27, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };
  /* a pylon whose towers stand side by side along x, facing south, gate in the middle */
  function pylon(z, width, height, depth, gap, ry = 0, x0 = 0) {
    const tw = (width - gap) / 2, bat = height * 0.09, F = T(x0, 0, z, ry);
    const fr = (key, w, h, d, tw2, td, x, y, zz) => { const g = new THREE.BoxGeometry(w, h, d), p = g.attributes.position;
      for (let v = 0; v < p.count; v++) if (p.getY(v) > 0) { p.setX(v, p.getX(v) * tw2 / w); p.setZ(v, p.getZ(v) * td / d); }
      put(key, g, F.clone().multiply(T(x, y + h / 2, zz)), true); };
    for (const s of [-1, 1]) {
      const xc = s * (gap / 2 + tw / 2);
      fr('stone', tw, height, depth, tw - bat * 2, depth - bat * 2, xc, G, 0);
      fr('stone2', tw - bat * 2 + 0.2, 1.1, depth - bat * 2 + 0.2, tw - bat * 2 + 1.8, depth - bat * 2 + 1.8, xc, G + height, 0);
      if (!ruin && !lite) {   // the painted reliefs: the king smiting enemies before Isis, and the frieze under the cornice
        for (let b = 0; b < 4; b++) put(['blue', 'red', 'green', 'ochre'][b], new THREE.BoxGeometry(tw - bat * 2 - 1, 0.35, 0.08), F.clone().multiply(T(xc, G + height - 0.8 - b * 0.45, depth / 2 - bat + 0.06)));
        put('red', new THREE.BoxGeometry(2.2, 6, 0.08), F.clone().multiply(T(xc - s * 3, G + 6, depth / 2 - bat * 0.4 + 0.05)));
        put('blue', new THREE.BoxGeometry(3.2, 7, 0.08), F.clone().multiply(T(xc + s * 2.5, G + 6.5, depth / 2 - bat * 0.4 + 0.05)));
        put('gold', new THREE.BoxGeometry(1.4, 1.4, 0.1), F.clone().multiply(T(xc + s * 2.5, G + 10.6, depth / 2 - bat * 0.4 + 0.05)));
      }
    }
    put('stone2', new THREE.BoxGeometry(gap + 0.8, height * 0.62, depth - 1), F.clone().multiply(T(0, G + height * 0.31, 0)));
    put('dark', new THREE.BoxGeometry(gap * 0.5, height * 0.42, depth - 0.6), F.clone().multiply(T(0, G + height * 0.21, 0)));
  }
  function column(x, z, h, r, painted = true) {
    put('stone', new THREE.CylinderGeometry(r * 0.93, r, h * 0.78, seg), T(x, G + h * 0.39, z));
    const cap = new THREE.CylinderGeometry(r * 1.45, r * 0.95, h * 0.15, seg);
    put(ruin || !painted ? 'stone' : 'green', cap, T(x, G + h * 0.78 + h * 0.075, z));
    if (!ruin && painted && !lite) for (let b = 0; b < 3; b++) put(['blue', 'red', 'ochre'][b], new THREE.CylinderGeometry(r * 0.95, r * 0.95, 0.3, seg, 1, true), T(x, G + h * 0.72 - b * 0.35, z));
    box('stone', r * 1.6, h * 0.07, r * 1.6, x, G + h * 0.965, z);
  }

  /* ---- the island: a low granite outcrop, ground level G ---- */
  {
    const pts = []; for (let k = 0; k < 48; k++) { const a = k / 48 * Math.PI * 2; pts.push(new THREE.Vector2(Math.cos(a) * 78 * (1 + 0.07 * Math.sin(a * 5)), Math.sin(a) * 235 * (1 + 0.05 * Math.cos(a * 3)))); }
    const sh = new THREE.Shape(pts); const g = new THREE.ExtrudeGeometry(sh, {depth: G + 3, bevelEnabled: true, bevelThickness: 2, bevelSize: 6, bevelSegments: 2});
    g.rotateX(Math.PI / 2); put('ground', g, T(5, G - 2.05, 25));
    if (!lite) for (let k = 0; k < 60; k++) { const a = R() * Math.PI * 2, rx = 80 + R() * 10, rz = 238 + R() * 12, s = 2 + R() * 6;
      const b = new THREE.DodecahedronGeometry(s, 0); b.scale(1.3, 0.7, 1); put('rock', b, T(5 + Math.cos(a) * rx, s * 0.3, 25 + Math.sin(a) * rz, R() * 3)); }
  }

  /* ---- the temple, south to north ---- */
  // kiosk of Nectanebo I at the south tip
  for (let k = 0; k < 6; k++) for (const s of [-1, 1]) column(s * 6, 190 + k * 3.2 - 8, 7, 0.55);
  box('stone', 13.6, 1, 18, 0, G + 7.4, 190);
  // the outer court: a long colonnade on the west (31 columns), a shorter one on the east, converging on the pylon
  for (let k = 0; k < 31; k++) { const z = 176 - k * 4.1; const x = -24 + k * 0.12; column(x, z, 8, 0.6); }
  box('stone', 4, 9.2, 128, -26.2, G + 4.6, 113); box('stone2', 6.4, 0.9, 128, -24.6, G + 8.6, 113);
  for (let k = 0; k < 17; k++) { const z = 150 - k * 4.4, x = 22 - k * 0.35; column(x, z, 8, 0.6, k < 6); }
  box('stone', 4, 9.2, 76, 24.6, G + 4.6, 113); box('stone2', 6.4, 0.9, 76, 23.2, G + 8.6, 113);
  if (!lite) for (const s of [-1, 1]) { box('granite', 1.6, 1.2, 4, s * 7, G + 0.6, 66); box('granite', 1.4, 1.6, 2.6, s * 7, G + 2, 66.4); put('granite', new THREE.SphereGeometry(0.6, 8, 6), T(s * 7, G + 3.2, 65.4)); }   // the granite lions before the pylon
  if (!ruin && !lite) for (const s of [-1, 1]) { box('granite', 1, 1, 1, s * 9.5, G + 0.5, 62); frustum('granite', 0.8, 6.2, 0.8, 0.5, 0.5, s * 9.5, G + 1, 62); }   // small obelisks (now at Kingston Lacy, England)
  // first pylon, slightly turned from the later axis
  pylon(56, 45.5, 18, 8, 7, -0.06);
  // forecourt: the birth house (mammisi) on the west, a colonnade on the east
  box('stone', 14, 7.5, 32, -14, G + 3.75, 30); for (let k = 0; k < 8; k++) for (const s of [-1, 1]) column(-14 + s * 8.4, 16 + k * 4, 6.8, 0.5);
  box('stone2', 18, 0.8, 34, -14, G + 7.4, 30);
  for (let k = 0; k < 8; k++) column(15, 16 + k * 4.2, 7, 0.55); box('stone', 4, 7.6, 34, 19, G + 3.8, 30);
  // second pylon, the hall and the sanctuary
  pylon(6, 32, 12, 6, 5, 0.12, 2);
  box('stone', 22, 10, 16, 3, G + 5, -6); for (let k = 0; k < 5; k++) column(-6 + k * 4.5, -1.5, 8.5, 0.6);
  box('stone', 18, 8.5, 34, 4, G + 4.25, -31); box('stone2', 19, 0.7, 35, 4, G + 8.8, -31);
  // the kiosk of Trajan on the east shore: 14 columns with composite capitals, about 15.8 m tall, never roofed
  { const kx = 52, kz = 4;
    for (let i = 0; i < 5; i++) for (const s of [-1, 1]) column(kx + s * 7.5, kz - 9.6 + i * 4.8, 15.8, 0.85);
    for (const s of [-1, 1]) column(kx - 2.6 + (s + 1) * 2.6, kz + s * 9.6, 15.8, 0.85);
    for (const s of [-1, 1]) { box('stone2', 1.8, 1.8, 21, kx + s * 7.5, G + 16.3, kz); box('stone2', 17, 1.8, 1.8, kx, G + 16.3, kz + s * 9.6); }
    for (const s of [-1, 1]) for (let i = 0; i < 4; i++) box('stone', 0.6, 4, 4.2, kx + s * 7.5, G + 2, kz - 7.2 + i * 4.8);   // the screen walls between the columns
    box('stone', 8, 1.2, 4, kx + 12, G - 0.6, kz); }
  // temple of Hathor east of the forecourt, gate of Hadrian west of the sanctuary
  box('stone', 12, 6.5, 18, 32, G + 3.25, -24); box('stone', 6, 7, 4, -22, G + 3.5, -34);
  box(ruin ? 'paving' : 'sand', 60, 0.2, 260, 0, G + 0.1, 70);

  /* ---- surroundings ---- */
  function palm(x, z, y = G) {
    const h = 8 + R() * 6, lean = (R() - 0.5) * 0.15;
    put('bark', new THREE.CylinderGeometry(0.22, 0.32, h, 6), T(x, y + h / 2, z).multiply(M4().makeRotationZ(lean)));
    const tx = x - Math.sin(lean) * h;
    for (let f = 0; f < 9; f++) { const a = f / 9 * Math.PI * 2 + R(); const g = new THREE.BoxGeometry(0.5, 0.08, 4.2); g.translate(0, 0, 2.1);
      put('leaf', g, M4().makeRotationY(a).multiply(M4().makeRotationX(0.55)).setPosition(tx, y + h, z)); }
  }
  if (far) {
    put('water', new THREE.PlaneGeometry(6000, 6000).rotateX(-Math.PI / 2), T(0, 0.02, 0));
    // the granite hills and islands of the cataract all round (Bigeh to the west)
    for (let k = 0; k < 70; k++) { const a = R() * Math.PI * 2, r = 260 + R() * 900, s = 30 + R() * 90;
      const b = new THREE.DodecahedronGeometry(s, 1); b.scale(1.5, 0.45 + R() * 0.3, 1.2); put('rock', b, T(Math.cos(a) * r * 1.2, -s * 0.15, Math.sin(a) * r + 30, R() * 3)); }
    { const b = new THREE.DodecahedronGeometry(110, 1); b.scale(1.2, 0.42, 1.6); put('rock', b, T(-260, -8, 40)); }
    for (let k = 0; k < 40; k++) { let x, z; do { x = -60 + R() * 120; z = -200 + R() * 450; } while (Math.abs(x) < 34 && z > -60 && z < 200 || Math.hypot(x - 52, z - 4) < 18); palm(x, z); }
    if (!ruin) {
      for (let k = 0; k < 40; k++) { const x = (R() < 0.5 ? -1 : 1) * (40 + R() * 25), z = -150 + R() * 140; box(R() < 0.5 ? 'house' : 'brick', 6 + R() * 6, 3 + R() * 2.5, 6 + R() * 6, x, G + 2, z); }
      for (let k = 0; k < 8; k++) { const x = 110 + R() * 200, z = -200 + R() * 450; box('hull', 3.2, 1.2, 14, x, 0.4, z); put('wood', new THREE.CylinderGeometry(0.1, 0.12, 8, 5), T(x, 4.6, z)); box('sail', 0.05, 5.5, 6, x, 5.5, z); }
      people(70, () => [(R() - 0.5) * 30, 70 + R() * 100], ['p1', 'p2', 'p1', 'p3']);
      people(30, () => [-8 + R() * 30, 15 + R() * 30], ['p1', 'p2', 'p1']);
    } else {
      box('paving', 24, 1.6, 10, 70, 1.2, 60); box('stone2', 10, 4, 8, 62, G + 2, 80);   // landing stage, café
      for (let k = 0; k < 12; k++) { const x = 84 + (k % 4) * 6, z = 40 + Math.floor(k / 4) * 15; box('hull', 3.4, 1.4, 11, x, 0.5, z); box('blue', 3, 0.15, 6, x, 2.6, z - 1); for (const s of [-1, 1]) box('dark', 0.1, 1.2, 0.1, x + s * 1.4, 2, z + 2); }
      people(150, () => [(R() - 0.5) * 36, 20 + R() * 160], null);
      people(40, () => [44 + R() * 30, -10 + R() * 70], null);
    }
  }
  if (lite) box('base', 180, 1.0, 500, 5, -0.5, 25);

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: key === 'gold' ? 0.35 : key === 'water' ? 0.1 : key === 'granite' ? 0.55 : 0.85,
      metalness: key === 'gold' ? 0.8 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['water', 'paving', 'sand'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
