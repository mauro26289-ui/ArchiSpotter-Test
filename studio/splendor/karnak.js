/* Procedural model of the precinct of Amun at Karnak, in metres, y up, x = east, z = south. The temple axis runs
   from the Nile (west) eastwards; x = 0 is the west face of today's first pylon. Simplified and approximate.
   build('splendor') is the temple around 1250 BC, under Ramesses II: the entrance is the second pylon, painted,
   with flagpoles, reached from the quay by an avenue of ram-headed sphinxes; behind it the great hypostyle hall,
   roofed (12 open-papyrus columns about 21 m tall along the nave, the rest about 15 m), painted, lit from the
   clerestory; the third and fourth pylons, the two obelisks of Thutmose I and the two of Hatshepsut, the inner
   temple, the sacred lake and the mud-brick enclosure wall.
   build('today') adds the first pylon, about 113 m wide, left unfinished in the 4th century BC with remains of its
   building ramp, the great court with the one standing column of Taharqa's kiosk, the shrine of Seti II and the
   temple of Ramesses III; the hypostyle hall without its roof (some architraves still in place), the pylons
   eroded, one obelisk of Thutmose I and one of Hatshepsut standing, the top of the other lying by the sacred lake,
   the visitors' centre, palms and the modern town. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {stone: 0xe2cfa6, stone2: 0xd9c49a, granite: 0xa8675a, granite2: 0x6c6862, gold: 0xd9ae4c, wood: 0x8a6a48,
    red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xf1ece0, dark: 0x2a2622, brick: 0xa88a64,
    sand: 0xd8c39a, ground: 0x9fa06e, paving: 0xd2c4a4, water: 0x4c7d86, leaf: 0x5d6b38, bark: 0x6b5238,
    house: 0xc9ae86, house2: 0xbfa27a, sail: 0xefe6d2, hull: 0x8a6a48,
    p1: 0xf2ede2, p2: 0xe8e1d0, p3: 0xb8955e, p4: 0x5a7f9c, skin: 0x9a6a48, base: 0xcdb892},
  today: {stone: 0xd3bd94, stone2: 0xc9b289, granite: 0x96605a, granite2: 0x625e58, gold: 0xb8954a, wood: 0x6b5238,
    red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xeeeae2, dark: 0x2a2622, brick: 0x9c8462,
    sand: 0xcdb68e, ground: 0xa59c72, paving: 0xcfc2a6, water: 0x4c7d86, leaf: 0x5d6b38, bark: 0x6b5238,
    house: 0xdcc9a6, house2: 0xcdb894, house3: 0xe6ddc8, rubble: 0xb39d7a, road: 0x5a5856,
    car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xb59a2a, bus: 0xe9e4da,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68, base: 0xc4b089}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(61), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const seg = lite ? 10 : 16;
  const frustum = (key, w, h, d, tw, td, x, y, z, ry = 0) => {
    const g = new THREE.BoxGeometry(w, h, d), p = g.attributes.position;
    for (let v = 0; v < p.count; v++) if (p.getY(v) > 0) { p.setX(v, p.getX(v) * tw / w); p.setZ(v, p.getZ(v) * td / d); }
    put(key, g, T(x, y + h / 2, z, ry), true);
  };
  const people = (n, region, keys) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); const c = R(), key = keys ? keys[Math.floor(c * keys.length)] : (c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4'), h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.27, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };

  /* a pylon: two battered towers along z with a gate between; `top` lowers the towers (ruin or unfinished) */
  function pylon(x, depth, width, height, gap, top = 1, painted = false, poles = false) {
    const tw = (width - gap) / 2, bat = height * 0.1, h = height * top;
    for (const s of [-1, 1]) {
      const zc = s * (gap / 2 + tw / 2), k = 1 - (h / height) * 0.2;
      frustum('stone', depth, h, tw, depth - bat * 2 * (h / height), tw - bat * 2 * (h / height), x, 0, zc);
      if (top >= 0.98) frustum('stone2', depth - bat * 2 + 0.2, 1.4, tw - bat * 2 + 0.2, depth - bat * 2 + 2.2, tw - bat * 2 + 2.2, x, h, zc);
      if (painted && !lite) for (let b = 0; b < 4; b++) box(['blue', 'red', 'green', 'ochre'][b], 0.08, 0.4, tw - bat * 2 - 1, x - depth / 2 + bat - 0.02, h - 1 - b * 0.5, zc);
      if (poles) for (const k2 of [-1, 1]) {
        const z = zc + k2 * tw * 0.22, px = x - depth / 2 - 0.8;
        put('wood', new THREE.CylinderGeometry(0.4, 0.55, height * 1.5, 8), T(px, height * 0.75, z));
        if (!lite) box(k2 > 0 ? 'red' : 'white', 0.06, 1.1, 6, px, height * 1.4, z - 3.2);
      }
      void k;
    }
    const gh = Math.min(h, height * 0.7);
    box('stone2', depth - 2, gh, gap + 1, x, gh / 2, 0);
    box('dark', depth - 1.6, gh * 0.72, gap * 0.45, x, gh * 0.36, 0);
  }
  function obelisk(x, z, H, key = 'granite') {
    box(key, H * 0.17, H * 0.06, H * 0.17, x, H * 0.03, z);
    frustum(key, H * 0.095, H * 0.92, H * 0.095, H * 0.065, H * 0.065, x, H * 0.06, z);
    const p = new THREE.ConeGeometry(H * 0.046, H * 0.06, 4); p.rotateY(Math.PI / 4); put(ruin ? key : 'gold', p, T(x, H * 0.98 + H * 0.03, z));
  }
  function column(x, z, h, r, open) {
    put('stone', new THREE.CylinderGeometry(r * (open ? 0.94 : 0.92), r, h * 0.78, seg), T(x, h * 0.39, z));
    if (!ruin && !lite) {   // painted bands and the cartouche panel
      for (let b = 0; b < 3; b++) put(['blue', 'red', 'green'][b], new THREE.CylinderGeometry(r * 0.95, r * 0.95, 0.4, seg, 1, true), T(x, h * 0.74 - b * 0.45, z));
      put('ochre', new THREE.CylinderGeometry(r * 0.99, r * 0.99, 1.4, seg, 1, true, 0, Math.PI / 2), T(x, h * 0.45, z));
    }
    const cap = open ? new THREE.CylinderGeometry(r * 1.6, r * 0.95, h * 0.16, seg) : new THREE.CylinderGeometry(r * 0.72, r * 1.1, h * 0.16, seg);
    put(ruin ? 'stone' : (open ? 'green' : 'stone'), cap, T(x, h * 0.78 + h * 0.08, z));
    box('stone', r * 1.7, h * 0.06, r * 1.7, x, h * 0.97, z);
  }

  /* ---- second pylon and the hypostyle hall ---- */
  const H0 = 110, H1 = 163, HW = 51;   // the hall: x from H0 to H1, z from -HW to HW
  pylon(H0 - 6, 13, 98, 30, 12, ruin ? 0.72 : 1, !ruin, !ruin);
  if (!ruin && !lite) for (const s of [-1, 1]) { box('granite', 3, 1.2, 4, H0 - 15, 0.6, s * 9); frustum('granite', 2.2, 9, 1.6, 1.8, 1.3, H0 - 15, 1.2, s * 9); put('granite', new THREE.SphereGeometry(0.8, 10, 8), T(H0 - 15, 11, s * 9)); }
  else if (!lite) { box('granite', 3, 1.2, 4, H0 - 15, 0.6, -9); frustum('granite', 2.2, 9, 1.6, 1.8, 1.3, H0 - 15, 1.2, -9); put('granite', new THREE.SphereGeometry(0.8, 10, 8), T(H0 - 15, 11, -9)); }
  const NAVE = [-5.2, 5.2], CH = 21, SH = 15;
  const ncol = 6, nx = k => H0 + 4 + k * (H1 - H0 - 8) / (ncol - 1);
  for (let k = 0; k < ncol; k++) for (const z of NAVE) column(nx(k), z, CH, 1.75, true);
  const side = [];
  for (let i = 0; i < 9; i++) for (let j = 0; j < 7; j++) for (const s of [-1, 1]) {
    if (i === 0 && j === 6) continue;
    side.push([H0 + 3.2 + i * (H1 - H0 - 6.4) / 8, s * (11 + j * (HW - 14) / 6)]);
  }
  for (const [x, z] of side) column(x, z, SH, 1.35, false);
  // architraves on the nave columns and (today, partly) on the side rows
  for (const z of NAVE) box('stone2', H1 - H0 - 4, 2.2, 3.2, (H0 + H1) / 2, CH + 1.1, z);
  if (!ruin) {
    // roof: high over the nave, lower over the side aisles, with the clerestory (stone grilles, drawn as posts) between
    box('stone2', H1 - H0, 1.2, 13.6, (H0 + H1) / 2, CH + 2.8, 0);
    for (const s of [-1, 1]) {
      box('stone2', H1 - H0, 1.2, HW - 7, (H0 + H1) / 2, SH + 0.9, s * (7 + (HW - 7) / 2));
      for (let k = 0; k < 18; k++) box('stone2', 0.9, CH - SH + 0.6, 0.9, H0 + 2 + k * (H1 - H0 - 4) / 17, SH + (CH - SH) / 2 + 1.2, s * 7.8);
    }
    for (const s of [-1, 1]) box('stone', H1 - H0, SH + 2, 2.2, (H0 + H1) / 2, (SH + 2) / 2, s * HW);   // the outer walls with the battle reliefs
    if (!lite) for (const s of [-1, 1]) for (let k = 0; k < 6; k++) box(k % 2 ? 'blue' : 'red', 7, 4, 0.08, H0 + 6 + k * 8.5, 7, s * (HW - 1.15));
  } else {
    for (let j = 0; j < 7; j += 2) for (const s of [-1, 1]) box('stone2', H1 - H0 - 6, 1.6, 2.6, (H0 + H1) / 2, SH + 0.8, s * (11 + j * (HW - 14) / 6));
    box('stone2', 2.6, 1.6, 12, H0 + 8, CH + 2.4, 0);   // a fragment of the window grille
    for (const s of [-1, 1]) { box('stone', H1 - H0 - 20, 9, 2.2, (H0 + H1) / 2 + 6, 4.5, s * HW); }
  }
  box(ruin ? 'paving' : 'paving', H1 - H0, 0.3, HW * 2, (H0 + H1) / 2, 0.15, 0);

  /* ---- third and fourth pylons, the obelisks, the inner temple ---- */
  pylon(H1 + 6, 12, 80, 26, 10, ruin ? 0.38 : 1, !ruin, false);
  obelisk(H1 + 20, -8, 21.2); if (!ruin) obelisk(H1 + 20, 8, 21.2);   // Thutmose I
  pylon(H1 + 33, 10, 62, 22, 9, ruin ? 0.45 : 1, !ruin, false);
  obelisk(H1 + 44, -7, 29.5); if (!ruin) obelisk(H1 + 44, 7, 29.5);   // Hatshepsut
  else if (!lite) { const g = new THREE.BoxGeometry(2.2, 9, 2.2); g.rotateZ(Math.PI / 2 - 0.15); put('granite', g, T(250, 1.4, 92)); }   // the top of her other obelisk, by the sacred lake
  pylon(H1 + 52, 8, 50, 16, 8, ruin ? 0.5 : 1, false, false);
  pylon(H1 + 62, 8, 46, 14, 7, ruin ? 0.4 : 1, false, false);
  if (!ruin) { box('stone', 70, 10, 46, H1 + 105, 5, 0); box('stone', 44, 9, 82, H1 + 160, 4.5, 0); }   // the sanctuary and the festival hall of Thutmose III
  else { for (const [w, d, x] of [[70, 46, H1 + 105], [44, 82, H1 + 160]]) { box('paving', w, 0.6, d, x, 0.3, 0);
    for (let k = 0; k < (lite ? 8 : 40); k++) box(R() < 0.5 ? 'stone' : 'stone2', 1.4 + R() * 3, 1 + R() * 6, 1.4 + R() * 3, x - w / 2 + 2 + R() * (w - 4), 1.5, -d / 2 + 2 + R() * (d - 4)); }
    if (!lite) for (let k = 0; k < 20; k++) column(H1 + 145 + (k % 10) * 3.4, -15 + Math.floor(k / 10) * 30, 7, 0.9, false); }

  /* ---- the sacred lake, south of the temple ---- */
  box('stone2', 124, 1.2, 81, 262, 0.1, 140); put('water', new THREE.PlaneGeometry(118, 75).rotateX(-Math.PI / 2), T(262, 0.75, 140));

  /* ---- in front ---- */
  if (!ruin) {
    // the avenue of ram-headed sphinxes from the quay to the second pylon, the quay on a canal from the Nile
    for (let x = -60; x < H0 - 22; x += 4.4) for (const s of [-1, 1]) {
      box('stone', 1.5, 1.0, 4.2, x, 0.5, s * 10); box('stone2', 1.4, 1.3, 2.8, x, 1.65, s * 10);
      put('stone2', new THREE.SphereGeometry(0.62, 8, 6), T(x + 0.8 * 0, 2.6, s * 10 - 1.0)); box('granite2', 0.6, 1.1, 0.5, x, 1.6, s * 10 - 1.6);
    }
    box('stone2', 24, 2.4, 40, -76, 1.2, 0);
    put('water', new THREE.PlaneGeometry(60, 30).rotateX(-Math.PI / 2), T(-118, 0.05, 0));
  } else {
    // first pylon: about 113 m wide and up to about 43 m high, never finished; the court behind it
    pylon(7, 15, 113, 43, 16, 1, false, false);
    for (let k = 0; k < 6; k++) box('brick', 18, 26 - k * 4.5, 8, 22 + k * 0, (26 - k * 4.5) / 2, 30 + k * 8);   // remains of the mud-brick ramp
    for (const s of [-1, 1]) box('stone', 95, 11, 2.4, 62, 5.5, s * 51);
    for (let k = 0; k < 18; k++) for (const s of [-1, 1]) if (s < 0 || k > 6) column(20 + k * 4.8, s * 46, 11, 0.85, false);   // the colonnades of the court
    column(55, 0, 21, 1.75, true);   // the one standing column of Taharqa's kiosk
    if (!lite) for (const x of [30, 41, 69, 80]) box('stone2', 2.8, 1.2, 2.8, x, 0.6, (x % 2 ? -1 : 1) * 5.5);
    box('stone', 16, 7, 12, 30, 3.5, -38);   // shrine of Seti II
    pylon(62, 6, 26, 14, 5, 1, false, false); box('stone', 36, 8, 22, 80, 4, 32, 0);   // temple of Ramesses III, entering the court from the south
    // ram sphinxes in front of the pylon and along the court wall (moved there in later times)
    for (let x = -50; x < -4; x += 4.4) for (const s of [-1, 1]) { box('stone', 1.5, 1.0, 4.2, x, 0.5, s * 10); box('stone2', 1.4, 1.3, 2.8, x, 1.65, s * 10); put('stone2', new THREE.SphereGeometry(0.62, 8, 6), T(x, 2.6, s * 10 - 1.0)); }
    box('stone2', 20, 1.6, 34, -66, 0.8, 0);
  }

  /* ---- surroundings ---- */
  function palm(x, z, y = 0) {
    const h = 9 + R() * 7, lean = (R() - 0.5) * 0.15;
    put('bark', new THREE.CylinderGeometry(0.22, 0.32, h, 6), T(x, y + h / 2, z).multiply(M4().makeRotationZ(lean)));
    const tx = x - Math.sin(lean) * h;
    for (let f = 0; f < 9; f++) { const a = f / 9 * Math.PI * 2 + R(); const g = new THREE.BoxGeometry(0.5, 0.08, 4.6); g.translate(0, 0, 2.3);
      put('leaf', g, M4().makeRotationY(a).multiply(M4().makeRotationX(0.55)).setPosition(tx, y + h, z)); }
  }
  if (far) {
    const ground = new THREE.PlaneGeometry(4000, 4000); ground.rotateX(-Math.PI / 2); put('ground', ground, T(0, -0.02, 0));
    put('sand', new THREE.PlaneGeometry(560, 520).rotateX(-Math.PI / 2), T(150, 0.02, 20));
    put('water', new THREE.PlaneGeometry(500, 4000).rotateX(-Math.PI / 2), T(-620, 0.04, 0));
    for (let k = 0; k < 26; k++) { const zc = -1800 + k * 150, h = 60 + 50 * Math.abs(Math.sin(k * 1.3));
      frustum('stone2', 300, h, 170, 110, 70, -1500 - R() * 60, 0, zc, 0); }   // the Theban hills across the river
    if (!ruin) {
      // the enclosure wall of mud brick, the priests' houses and storerooms inside it, palms and fields outside
      for (const [w, d, x, z] of [[8, 480, -110, 0], [8, 480, 420, 0], [530, 8, 155, -240], [530, 8, 155, 240]]) box('brick', w, 12, d, x, 6, z);
      for (let k = 0; k < 80; k++) { const x = 220 + R() * 180, z = (R() < 0.5 ? -1 : 1) * (70 + R() * 150); if (Math.abs(x - 262) < 70 && z > 90 && z < 190) continue;
        box(R() < 0.5 ? 'house' : 'house2', 6 + R() * 8, 3 + R() * 3, 6 + R() * 8, x, 2, z); }
      for (let k = 0; k < 220; k++) { let x, z; do { x = -500 + R() * 1200; z = -600 + R() * 1200; } while (x > -120 && x < 430 && Math.abs(z) < 250); palm(x, z); }
      people(160, () => [-50 + R() * 140, (R() - 0.5) * 14], ['p1', 'p2', 'p1', 'p3']);
      people(40, () => [H0 + 2 + R() * 50, (R() - 0.5) * 8], ['p1', 'p2', 'p1']);
      for (let k = 0; k < 6; k++) { const x = -300 - R() * 250, z = -400 + R() * 800; box('hull', 3.2, 1.2, 14, x, 0.4, z); put('wood', new THREE.CylinderGeometry(0.1, 0.12, 8, 5), T(x, 4.6, z)); box('sail', 0.05, 5.5, 6, x, 5.5, z); }
    } else {
      put('paving', new THREE.PlaneGeometry(220, 120).rotateX(-Math.PI / 2), T(-200, 0.03, 0));   // the visitors' plaza
      box('house3', 60, 7, 30, -260, 3.5, -40);
      put('road', new THREE.PlaneGeometry(140, 70).rotateX(-Math.PI / 2), T(-240, 0.04, 80));
      for (let k = 0; k < 24; k++) box(k % 3 ? ['car1', 'car2', 'car3'][k % 3] : 'bus', k % 3 ? 1.8 : 2.6, k % 3 ? 1.4 : 3.3, k % 3 ? 4.3 : 12, -295 + (k % 8) * 15, k % 3 ? 0.7 : 1.65, 60 + Math.floor(k / 8) * 18);
      put('road', new THREE.PlaneGeometry(26, 4000).rotateX(-Math.PI / 2), T(-400, 0.04, 0));
      for (let k = 0; k < 50; k++) box(['car1', 'car2', 'car3'][k % 3], 1.8, 1.4, 4.3, -400 + (R() < 0.5 ? -1 : 1) * (3 + R() * 7), 0.7, -1500 + R() * 3000);
      for (let k = 0; k < 150; k++) { let x, z; do { x = -380 + R() * 900; z = -500 + R() * 1000; } while (x > -140 && x < 430 && Math.abs(z) < 260); palm(x, z); }
      for (let q = 0; q < 900; q++) {
        const x = -380 + R() * 2200, z = -1500 + R() * 3000;
        if (x < 520 && x > -380 && Math.abs(z) < 320) continue;
        const w = 12 + R() * 16, d = 10 + R() * 14, h = 6 + R() * 16;
        box(R() < 0.4 ? 'house' : R() < 0.5 ? 'house2' : 'house3', w, h, d, x, h / 2, z);
      }
      for (let k = 0; k < 14; k++) { const x = -360 - R() * 20, z = -700 + k * 90; box('white', 9, 9, 62, -440 - (k % 2) * 11, 4.5, z); }   // cruise boats
      people(180, () => [-60 + R() * 170, (R() - 0.5) * 30], null);
      people(110, () => { let x, z; do { x = H0 + 2 + R() * 50; z = (R() - 0.5) * 90; } while (Math.hypot(x - 111.5, z + 14.1) < 9); return [x, z]; }, null);
      people(60, () => [H1 + 10 + R() * 50, (R() - 0.5) * 20], null);
    }
  }
  if (lite) box('base', 440, 1.0, 250, 135, -0.5, 62);

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const metal = key === 'gold';
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: metal ? 0.35 : key === 'water' ? 0.12 : key.startsWith('granite') ? 0.55 : key.startsWith('car') || key === 'bus' ? 0.4 : 0.85,
      metalness: metal ? 0.8 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'road', 'water', 'sand'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
