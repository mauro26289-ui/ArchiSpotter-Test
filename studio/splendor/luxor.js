/* Procedural model of the Temple of Luxor, in metres, y up, x = east, z = south (the temple axis runs from the
   pylon, at z = 0, southwards). Simplified: the axis of the real temple bends slightly at the court of Ramesses II.
   build('splendor') is the temple around 1250 BC, under Ramesses II: the painted pylon (about 65 m wide and 24 m
   high) with four cedar flagpoles, two red granite obelisks, two seated and four standing colossi of the king,
   his columned court, the great colonnade of Amenhotep III, the sun court and the roofed inner temple, with
   the Nile, palm groves and the road to Karnak. build('today') is the temple as it is: one obelisk (the other has
   stood in Paris since 1836), the seated colossi and one standing, no flagpoles or paint, the mosque of Abu
   Haggag on the old rubble inside the court, the avenue of sphinxes (Nectanebo I, about 370 BC, uncovered and
   restored), the temple sunk below the modern town, the Corniche and the cruise boats. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {stone: 0xe2cfa6, stone2: 0xd9c49a, granite: 0xa8675a, granite2: 0x6c6862, gold: 0xd9ae4c, wood: 0x8a6a48,
    red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xf1ece0, dark: 0x2a2622,
    sand: 0xd8c39a, ground: 0x9fa06e, paving: 0xd2c4a4, water: 0x4c7d86, leaf: 0x5d6b38, bark: 0x6b5238, brick: 0xb59a78,
    house: 0xc9ae86, house2: 0xbfa27a, sail: 0xefe6d2, hull: 0x8a6a48, rock: 0xc4a47c,
    p1: 0xf2ede2, p2: 0xe8e1d0, p3: 0xb8955e, p4: 0x5a7f9c, skin: 0x9a6a48, base: 0xcdb892},
  today: {stone: 0xd3bd94, stone2: 0xc9b289, granite: 0x96605a, granite2: 0x625e58, gold: 0xb8954a, wood: 0x6b5238,
    red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xeeeae2, dark: 0x2a2622,
    sand: 0xcdb68e, ground: 0xa59c72, paving: 0xcfc2a6, water: 0x4c7d86, leaf: 0x5d6b38, bark: 0x6b5238, brick: 0xb59a78,
    house: 0xdcc9a6, house2: 0xcdb894, house3: 0xe6ddc8, rubble: 0xb39d7a, stucco: 0xe9e1cf, road: 0x5a5856, sail: 0xf2efe8,
    hull: 0xeeeae2, rock: 0xc4a47c, car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xb59a2a,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68, base: 0xc4b089}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(29), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const seg = lite ? 10 : 18;
  /* a block whose top is smaller (or larger) than its base: the battered walls of a pylon, an obelisk shaft */
  const frustum = (key, w, h, d, tw, td, x, y, z, ry = 0) => {
    const g = new THREE.BoxGeometry(w, h, d), p = g.attributes.position;
    for (let v = 0; v < p.count; v++) if (p.getY(v) > 0) { p.setX(v, p.getX(v) * tw / w); p.setZ(v, p.getZ(v) * td / d); }
    put(key, g, T(x, y + h / 2, z, ry), true);
  };

  /* ---- the pylon: two battered towers with a cavetto cornice, the gate between them ---- */
  const PH = 24, PD = 15, TW = 27, GAP = 11, tx = GAP / 2 + TW / 2, bat = 2.4;
  for (const s of [-1, 1]) {
    frustum('stone', TW, PH, PD, TW - bat * 2, PD - bat * 2, s * tx, 0, PD / 2);
    frustum('stone2', TW - bat * 2 + 0.2, 1.6, PD - bat * 2 + 0.2, TW - bat * 2 + 2.4, PD - bat * 2 + 2.4, s * tx, PH, PD / 2);   // the cornice
    if (!ruin && !lite) {   // painted reliefs: the battle of Kadesh on the towers, a coloured frieze under the cornice
      for (let k = 0; k < 5; k++) box(['blue', 'red', 'green', 'ochre', 'blue'][k], TW - bat * 2 - 1, 0.35, 0.08, s * tx, PH - 0.9 - k * 0.45, bat - 0.05 + 0.02);
      for (let k = 0; k < 3; k++) {
        const fx = s * tx + (k - 1) * 6.5, fy = 8 + (k % 2) * 6;
        box('red', 1.6, 5, 0.06, fx, fy, 1.15 + (fy / PH) * (bat - 1.15)); box('white', 2.4, 1.4, 0.07, fx, fy + 3, 1.15 + ((fy + 3) / PH) * (bat - 1.15));
        box('blue', 4.5, 0.5, 0.06, fx + s * 2.5, fy - 2.2, 1.0 + ((fy - 2) / PH) * (bat - 1.0));
      }
    }
  }
  box('stone2', GAP + 1, 17, PD - 4, 0, 8.5, PD / 2);   // the gate
  box('stone', GAP + 2.4, 1.6, PD - 2.6, 0, 17.6, PD / 2);
  box('dark', 5.6, 13.5, PD - 3.8, 0, 6.75, PD / 2);    // the passage, open
  // flagpoles in their recesses on the front of the towers: cedar poles taller than the pylon, with pennants
  if (!ruin) for (const s of [-1, 1]) for (const k of [-1, 1]) {
    const x = s * tx + k * 6.2, z = -0.6;
    put('wood', new THREE.CylinderGeometry(0.42, 0.6, 38, 8), T(x, 19, z));
    put('gold', new THREE.ConeGeometry(0.5, 1.6, 8), T(x, 38.8, z));
    if (!lite) for (let q = 0; q < 2; q++) box(q ? 'red' : 'white', 0.06, 1.2, 7, x, 35.5 - q * 1.5, z - 3.6, 0.12 * s);
  }

  /* ---- obelisks and colossi in front of the pylon ---- */
  function obelisk(x, z, H) {
    box('granite', 4.4, 2.2, 4.4, x, 1.1, z);
    frustum('granite', 2.5, H - 2.2, 2.5, 1.62, 1.62, x, 2.2, z);
    const p = new THREE.ConeGeometry(1.15, 2.2, 4); p.rotateY(Math.PI / 4); put(ruin ? 'granite' : 'gold', p, T(x, H + 1.1, z));
  }
  function seated(x, z, key) {
    box(key, 4.2, 1.2, 6.4, x, 0.6, z);                         // plinth
    box(key, 4.0, 6.2, 5.6, x, 1.2 + 3.1, z + 0.4);              // throne with the legs
    box(key, 3.4, 1.6, 3.0, x, 4.6, z - 1.6);                    // knees
    frustum(key, 3.2, 5.6, 2.4, 2.8, 2.0, x, 7.4, z + 0.7);      // torso
    put(key, new THREE.SphereGeometry(1.05, 12, 10), T(x, 14.0, z + 0.4));
    frustum(key, 3.4, 2.8, 2.4, 2.0, 2.2, x, 12.4, z + 0.8);     // nemes headdress
    if (!lite) put(ruin ? key : 'red', new THREE.CylinderGeometry(0.75, 1.0, 1.8, 10), T(x, 15.7, z + 0.6));   // double crown
  }
  function standing(x, z, key) {
    box(key, 2.6, 1.0, 3.4, x, 0.5, z);
    box(key, 1.9, 5.2, 1.2, x, 3.6, z - 0.2);                   // legs, the left one forward
    box(key, 0.8, 5.2, 0.8, x - 0.5, 3.6, z - 1.1);
    frustum(key, 2.2, 3.8, 1.3, 1.9, 1.1, x, 6.2, z);
    put(key, new THREE.SphereGeometry(0.72, 10, 8), T(x, 10.7, z));
    if (!lite) put(ruin ? key : 'white', new THREE.CylinderGeometry(0.42, 0.62, 1.8, 10), T(x, 12.1, z));   // white crown
  }
  obelisk(15.5, -15, 25);                     // east: still in place
  if (!ruin) obelisk(-15.5, -15, 22.5);       // west: Place de la Concorde, Paris, since 1836
  else box('granite', 4.4, 1.6, 4.4, -15.5, 0.8, -15);   // its empty pedestal
  seated(-8.6, -4, 'granite2'); seated(8.6, -4, 'granite2');
  for (const x of [-27, -21, 21, 27]) { if (!ruin || x === 21) standing(x, -3, 'granite'); else if (!lite) box('granite', 2.6, 1.2, 3.4, x, 0.6, -3); }

  /* ---- columns ---- */
  function budColumn(x, z, h, r, key = 'stone') {   // papyrus-bundle column with a closed bud capital
    put(key, new THREE.CylinderGeometry(r, r * 1.08, h * 0.78, seg), T(x, h * 0.39, z));
    put(ruin ? key : 'green', new THREE.CylinderGeometry(r * 0.7, r * 1.12, h * 0.17, seg), T(x, h * 0.78 + h * 0.085, z));
    box(key, r * 1.7, h * 0.05, r * 1.7, x, h * 0.975, z);
  }
  function openColumn(x, z, h, r, key = 'stone') {  // the open papyrus flower of the great colonnade
    put(key, new THREE.CylinderGeometry(r * 0.94, r, h * 0.76, seg), T(x, h * 0.38, z));
    if (!ruin && !lite) for (let b = 0; b < 3; b++) put(['blue', 'red', 'green'][b], new THREE.CylinderGeometry(r * 0.95, r * 0.95, 0.35, seg, 1, true), T(x, h * 0.72 - b * 0.4, z));
    put(ruin ? key : 'green', new THREE.CylinderGeometry(r * 1.62, r * 0.95, h * 0.17, seg), T(x, h * 0.76 + h * 0.085, z));
    box(key, r * 1.5, h * 0.07, r * 1.5, x, h * 0.965, z);
  }
  const wall = (x0, z0, x1, z1, h, t = 1.6, key = 'stone') => {
    const len = Math.hypot(x1 - x0, z1 - z0); put(key, new THREE.BoxGeometry(len, h, t), T((x0 + x1) / 2, h / 2, (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0)));
  };
  const ragged = (x0, z0, x1, z1, hMin, hMax) => {   // a ruined wall: stretches of different height
    const n = Math.max(2, Math.round(Math.hypot(x1 - x0, z1 - z0) / 6));
    for (let k = 0; k < n; k++) { const a = k / n, b = (k + 1) / n; wall(x0 + (x1 - x0) * a, z0 + (z1 - z0) * a, x0 + (x1 - x0) * b, z0 + (z1 - z0) * b, hMin + R() * (hMax - hMin)); }
  };

  /* ---- court of Ramesses II: double rows of bud columns round three sides, statues between the southern ones ---- */
  const C1 = [15, 72], CW = 25.5;
  if (!ruin) { wall(-CW, C1[0], -CW, C1[1], 12); wall(CW, C1[0], CW, C1[1], 12); }
  else { ragged(-CW, C1[0], -CW, C1[1], 5, 10); ragged(CW, C1[0], CW, C1[1], 4, 9); }
  for (let z = C1[0] + 4; z < C1[1] - 2; z += 3.7) for (const x of [-CW + 3, -CW + 6.4, CW - 3, CW - 6.4]) {
    if (ruin && x > 0 && z < 42) continue;   // the mosque stands on this corner
    budColumn(x, z, 11, 0.8);
  }
  for (let x = -CW + 9.8; x < CW - 9; x += 3.7) if (Math.abs(x) > 4) { budColumn(x, C1[1] - 3, 11, 0.8); budColumn(x, C1[1] - 6.4, 11, 0.8); }
  if (!lite) for (let k = 0; k < 6; k++) standing(-CW + 11 + k * 7.6 + (k > 2 ? 4 : 0), C1[1] - 9.5, ruin ? 'granite2' : 'granite2');
  // the gate into the colonnade
  for (const s of [-1, 1]) box('stone', 12, ruin ? 15 : 21, 7, s * 11, (ruin ? 15 : 21) / 2, C1[1] + 1.5);

  /* ---- colonnade of Amenhotep III: 14 open-papyrus columns 19 m tall, architraves on top ---- */
  const C2 = [75, 124], CH = 19;
  for (let k = 0; k < 7; k++) for (const x of [-4.4, 4.4]) openColumn(x, C2[0] + 3.5 + k * 7.2, CH, 1.65);
  for (const x of [-4.4, 4.4]) box('stone2', 3.0, 2.0, C2[1] - C2[0] - 1, x, CH + 1.0, (C2[0] + C2[1]) / 2);
  if (!ruin) {
    for (const s of [-1, 1]) wall(s * 11, C2[0], s * 11, C2[1], CH + 2.4, 1.8);
    box('stone2', 23.8, 1.2, C2[1] - C2[0], 0, CH + 2.6, (C2[0] + C2[1]) / 2);   // roof slabs
    box('stone2', 6.6, 1.0, C2[1] - C2[0] - 1, 0, CH + 1.5, (C2[0] + C2[1]) / 2);
  } else for (const s of [-1, 1]) ragged(s * 11, C2[0], s * 11, C2[1], 4, 8);

  /* ---- sun court of Amenhotep III and the inner temple ---- */
  const C3 = [124, 176], SW = 27;
  for (let z = C3[0] + 4; z < C3[1] - 1; z += 3.5) for (const x of [-SW + 3, -SW + 6.2, SW - 3, SW - 6.2]) budColumn(x, z, 10.5, 0.85);
  for (let x = -SW + 9.4; x < SW - 9; x += 3.5) if (Math.abs(x) > 5) { budColumn(x, C3[0] + 3, 10.5, 0.85); budColumn(x, C3[0] + 6.2, 10.5, 0.85); }
  for (const x of [-SW + 4.6, SW - 4.6]) box('stone2', 5, 1.0, C3[1] - C3[0] - 4, x, 11, (C3[0] + C3[1]) / 2 + 1);
  if (!ruin) { wall(-SW, C3[0], -SW, C3[1], 11.5); wall(SW, C3[0], SW, C3[1], 11.5); }
  else { ragged(-SW, C3[0], -SW, C3[1], 1.5, 4); ragged(SW, C3[0], SW, C3[1], 1.5, 4); }
  for (let r = 0; r < 4; r++) for (let k = 0; k < 8; k++) budColumn(-15.5 + k * 4.4, 179 + r * 4.4, ruin ? 7 + R() * 3 : 11, 0.9);   // hypostyle
  if (!ruin) { box('stone2', 36, 1.2, 20, 0, 11.6, 185.5); frustum('stone', 40, 12.5, 62, 39, 61, 0, 0, 226); }
  else { box('stone2', 36, 1.0, 4, 0, 7.5, 179); for (const [x0, z0, x1, z1] of [[-20, 196, -20, 256], [20, 196, 20, 256], [-20, 256, 20, 256], [-20, 196, -6, 196], [6, 196, 20, 196], [-9, 205, 9, 205], [-9, 205, -9, 240], [9, 205, 9, 240]]) ragged(x0, z0, x1, z1, 3, 7.5); }
  box(ruin ? 'stone2' : 'stone2', 62, 0.4, 260, 0, 0.2, 128);   // the temple floor

  /* ---- today: the mosque of Abu Haggag, built in the 13th century on the debris that filled the court ---- */
  if (ruin) {
    box('rubble', 15, 7, 24, CW - 8, 3.5, 29);
    box('stucco', 13, 8, 15, CW - 8, 11, 27);
    for (const [dx, dz] of [[-3, -3], [3, -3], [-3, 3], [3, 3]]) put('stucco', new THREE.SphereGeometry(2.2, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), T(CW - 8 + dx, 15, 27 + dz));
    put('stucco', new THREE.CylinderGeometry(1.5, 1.7, 21, 10), T(CW - 3, 7 + 10.5, 37));
    put('stucco', new THREE.CylinderGeometry(2.3, 2.3, 0.6, 10), T(CW - 3, 7 + 15, 37));
    put('stucco', new THREE.CylinderGeometry(1.0, 1.3, 4, 10), T(CW - 3, 7 + 23, 37));
    put('stucco', new THREE.ConeGeometry(1.1, 2.6, 10), T(CW - 3, 7 + 26.3, 37));
  }

  /* ---- surroundings ---- */
  const people = (n, region, keys) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); if (Math.hypot(x - 0, z - 70) < 6) continue;
      const c = R(), key = keys ? keys[Math.floor(c * keys.length)] : (c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4'), h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.27, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };
  function palm(x, z, y = 0) {
    const h = 9 + R() * 7, lean = (R() - 0.5) * 0.15;
    put('bark', new THREE.CylinderGeometry(0.22, 0.32, h, 6), T(x, y + h / 2, z).multiply(M4().makeRotationZ(lean)));
    const tx = x - Math.sin(lean) * h, ty = y + h;
    for (let f = 0; f < 9; f++) { const a = f / 9 * Math.PI * 2 + R(); const g = new THREE.BoxGeometry(0.5, 0.08, 4.6); g.translate(0, 0, 2.3);
      put('leaf', g, M4().makeRotationY(a).multiply(M4().makeRotationX(0.55)).setPosition(tx, ty, z)); }
  }
  function boat(x, z, ry, modern) {
    if (modern) {   // a Nile cruise boat moored along the Corniche
      box('hull', 9, 3, 68, x, 1.5, z, ry); box('hull', 8.4, 7.5, 62, x, 6.75, z, ry);
      if (!lite) for (let f = 0; f < 3; f++) box('dark', 8.5, 0.5, 62.2, x, 3.6 + f * 2.5, z, ry);
      box('blue', 7, 0.3, 30, x, 10.7, z - 10, ry); return;
    }
    box('hull', 3.2, 1.2, 14, x, 0.4, z, ry);
    if (variant === 'splendor') { put('wood', new THREE.CylinderGeometry(0.1, 0.12, 8, 5), T(x, 4.6, z)); box('sail', 0.05, 5.5, 6, x, 5.5, z, ry); }
    else { put('wood', new THREE.CylinderGeometry(0.1, 0.12, 9, 5), T(x, 5, z)); const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(9, 0); s.lineTo(1, 10); s.closePath();
      const g = new THREE.ExtrudeGeometry(s, {depth: 0.05, bevelEnabled: false}); put('sail', g, T(x, 1.2, z - 3, ry + Math.PI / 2)); }
  }
  if (!lite) people(ruin ? 30 : 16, () => [(R() - 0.5) * 5, C2[0] + 5 + R() * 44], ruin ? null : ['p1', 'p2', 'p1']);   // walking down the colonnade
  if (far) {
    const ground = new THREE.PlaneGeometry(3400, 3400); ground.rotateX(-Math.PI / 2); put('ground', ground, T(0, -0.02, 0));
    const water = new THREE.PlaneGeometry(520, 3400); water.rotateX(-Math.PI / 2); put('water', water, T(-430, 0.05, 0));
    // the cliffs of the west bank beyond the river (el-Qurn and the Theban hills)
    for (let k = 0; k < 26; k++) { const zc = -1500 + k * 125, h = 70 + 60 * Math.abs(Math.sin(k * 1.3)) + (Math.abs(zc + 300) < 200 ? 60 : 0);
      frustum('rock', 300, h, 170, 110, 70, -900 - R() * 60, 0, zc, 0); }
    put('sand', new THREE.PlaneGeometry(260, 3400).rotateX(-Math.PI / 2), T(-830, 0.03, 0));
    if (!ruin) {
      put('sand', new THREE.PlaneGeometry(110, 330).rotateX(-Math.PI / 2), T(0, 0.03, 110));
      put('paving', new THREE.PlaneGeometry(14, 900).rotateX(-Math.PI / 2), T(0, 0.05, -470));   // the processional road to Karnak
      for (let k = 0; k < 220; k++) { let x, z; do { x = -160 + R() * 420; z = -500 + R() * 900; } while (Math.abs(x) < 62 && z > -40 && z < 270 || Math.abs(x) < 14); palm(x, z); }
      for (let k = 0; k < 140; k++) { const x = 70 + R() * 600, z = -400 + R() * 900, w = 6 + R() * 8, d = 6 + R() * 8, h = 3 + R() * 3;
        box(R() < 0.5 ? 'house' : 'house2', w, h, d, x, h / 2, z, R() * 0.3); }
      for (let k = 0; k < 9; k++) boat(-260 - R() * 280, -500 + R() * 900, (R() - 0.5) * 0.3, false);
      people(220, () => [(R() - 0.5) * 12, -20 - R() * 300], ['p1', 'p2', 'p1', 'p3']);
      people(90, () => { let x, z; do { x = (R() - 0.5) * 110; z = -40 + R() * 70; } while (Math.abs(x) < 6 && z > -6); return [x, z]; }, ['p1', 'p2', 'p4', 'p3']);
    } else {
      // the temple and the avenue lie some metres below the town: the town stands on a raised platform all round
      const TOP = 5;
      for (const [x0, x1, z0, z1] of [[-200, -80, -60, 1400], [80, 1700, -1700, 1400], [-200, 80, 280, 1400], [-200, -30, -1700, -60], [30, 80, -1700, -60]])
        box('house3', x1 - x0, TOP, z1 - z0, (x0 + x1) / 2, TOP / 2, (z0 + z1) / 2);
      put('sand', new THREE.PlaneGeometry(164, 1980).rotateX(-Math.PI / 2), T(0, 0.03, -708));
      put('paving', new THREE.PlaneGeometry(26, 1600).rotateX(-Math.PI / 2), T(0, 0.05, -860));
      put('paving', new THREE.PlaneGeometry(140, 60).rotateX(-Math.PI / 2), T(0, 0.04, -30));
      // the avenue of sphinxes, both sides
      for (let z = -32; z > -560; z -= 4.6) for (const s of [-1, 1]) {
        box('stone', 1.6, 1.0, 4.2, s * 12, 0.5, z); box('stone2', 1.3, 1.3, 2.6, s * 12, 1.65, z + 0.6); put('stone2', new THREE.SphereGeometry(0.55, 8, 6), T(s * 12, 2.55, z - 1.2));
      }
      // the Corniche along the river, with traffic and the cruise boats
      put('road', new THREE.PlaneGeometry(26, 3200).rotateX(-Math.PI / 2), T(-187, TOP + 0.05, 0));
      for (let k = 0; k < 70; k++) box(['car1', 'car2', 'car3'][k % 3], 1.8, 1.4, 4.3, -187 + (R() < 0.5 ? -1 : 1) * (3 + R() * 7), TOP + 0.7, -900 + R() * 1800);
      for (let k = 0; k < 7; k++) boat(-212 - (k % 2) * 10, -420 + k * 80, 0, true);
      for (let k = 0; k < 5; k++) boat(-330 - R() * 200, -500 + R() * 900, (R() - 0.5) * 0.4, false);
      // the town: blocks of flats and hotels, palms along the streets
      for (let q = 0; q < 900; q++) {
        const x = -170 + R() * 1500, z = -1300 + R() * 2400;
        if (x < 82 && x > -82 && z > -62 && z < 282) continue;
        if (Math.abs(x) < 32 && z < -60) continue;
        if (x < -150) continue;
        const w = 12 + R() * 16, d = 10 + R() * 14, h = 8 + R() * 18;
        box(R() < 0.4 ? 'house' : R() < 0.5 ? 'house2' : 'house3', w, h, d, x, TOP + h / 2, z, R() < 0.8 ? 0 : 0.2);
        if (!lite && h > 12) for (let f = 1; f * 3.2 < h - 1; f++) box('dark', w + 0.1, 0.22, d + 0.1, x, TOP + f * 3.2, z);
      }
      for (let k = 0; k < 40; k++) { const s = R() < 0.5 ? -1 : 1; palm(s * (40 + R() * 38), -55 + R() * 320); }
      for (let k = 0; k < 40; k++) palm(-160 + R() * 20, -700 + R() * 1400, TOP);
      people(160, () => [(R() - 0.5) * 40, -10 - R() * 200], null);
      people(120, () => [(R() - 0.5) * 46, 18 + R() * 150], null);
    }
  }
  if (lite) box('base', 76, 1.0, 290, 0, -0.5, 120);

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const metal = key === 'gold';
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: metal ? 0.35 : key === 'water' ? 0.12 : key === 'granite' || key === 'granite2' ? 0.55 : key.startsWith('car') ? 0.4 : 0.85,
      metalness: metal ? 0.8 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'road', 'water', 'sand'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
