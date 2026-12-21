/* Procedural model of the Parthenon on the Acropolis, in metres, y up, x = east, z = south.
   build('splendor') is the temple around 400 BC, painted and roofed, with the Athena Parthenos inside;
   build('today') is the present ruin (roof and centre lost in the explosion of 1687, restoration crane).
   Sizes follow the usual survey figures: stylobate 69.5 x 30.9 m, 8 x 17 Doric columns 10.4 m tall. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {pmarble: 0xf1e9da, marble: 0xf4efe4, blue: 0x2c4a86, red: 0xa3322a, gold: 0xd2a640, ivory: 0xf0e4c8,
    roof: 0xe9e1d2, dark: 0x3c342c, stone: 0xcbbfa6, rock: 0xb9ad98, plateau: 0xc9bea6, ground: 0xb4a888, paving: 0xd8d0c0, water: 0x5f8fa6, bronze: 0xb98a3c,
    house: 0xe6dcc8, house2: 0xd9c7a6, tile: 0xb4643f, leaf: 0x56663a, bark: 0x5b4534, wood: 0x8a6440,
    p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68, crane: 0xd9a12b},
  today: {pmarble: 0xd9cdb8, marble: 0xdcd3c3, blue: 0xd9cdb8, red: 0xd9cdb8, gold: 0xd9cdb8, ivory: 0xd9cdb8,
    roof: 0xd9cdb8, dark: 0x5a5046, stone: 0xbdb19a, rock: 0xb3a690, plateau: 0xc4b9a2, ground: 0xb0a487, paving: 0xc9c0b0, water: 0x5f8fa6, bronze: 0x7d6a4a,
    house: 0xe8e4dc, house2: 0xd8d2c6, tile: 0xb06a4a, leaf: 0x56663a, bark: 0x5b4534, wood: 0x8a7458,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68, crane: 0xd9a12b}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(11), lite = !!opts.lite;
  const buckets = {};
  const put = (key, geo, matrix, flat) => {
    if (matrix) geo.applyMatrix4(matrix);
    geo = geo.index ? geo.toNonIndexed() : geo;
    geo.deleteAttribute('uv');
    if (flat || !geo.attributes.normal) geo.computeVertexNormals();
    (buckets[key] = buckets[key] || []).push(geo);
  };
  const at = (x, y, z, ry = 0) => new THREE.Matrix4().makeRotationY(ry).setPosition(x, y, z);
  const box = (key, w, h, d, x, y, z, ry = 0) => put(key, new THREE.BoxGeometry(w, h, d), at(x, y, z, ry));

  const L = 69.5, W = 30.88, STEP = 0.52, BASE = STEP * 3;
  const COL_H = 10.43, ARCH = 1.35, FRIEZE = 1.35, GEISON = 0.62, PED = 3.45;
  const yCol = BASE, yArch = BASE + COL_H, yFrieze = yArch + ARCH, yGeison = yFrieze + FRIEZE, yTop = yGeison + GEISON;
  const sideX = i => -L / 2 + 1.05 + i * (L - 2.1) / 16, endZ = i => -W / 2 + 1.05 + i * (W - 2.1) / 7;
  const seg = lite ? 12 : 20;

  /* ---- what is standing today (index = position along a side, 0 = west) ---- */
  const southGone = i => ruin && i >= 6 && i <= 10;
  const northGone = i => ruin && (i === 7 || i === 8);
  const sideEntablature = i => !ruin || i <= 4 || i >= 12;

  /* ---- crepidoma: three steps and the floor ---- */
  for (let k = 0; k < 3; k++) {
    const grow = (3 - k) * 0.72;
    box('pmarble', L + grow * 2 - 1.44, STEP, W + grow * 2 - 1.44, 0, k * STEP + STEP / 2, 0);
  }

  /* ---- a Doric column: fluted shaft with entasis, echinus and abacus ---- */
  function column(x, z, y0, h, r, key = 'pmarble', height = 1) {
    const shaftH = h - 0.86;
    const g = new THREE.CylinderGeometry(r * 0.8, r, shaftH * height, seg, lite ? 1 : 4, true);
    if (!lite) {   // entasis: a slight swelling of the shaft
      const p = g.attributes.position;
      for (let v = 0; v < p.count; v++) { const t = p.getY(v) / (shaftH * height) + 0.5, s = 1 + 0.025 * Math.sin(Math.PI * t * 0.9);
        p.setX(v, p.getX(v) * s); p.setZ(v, p.getZ(v) * s); }
    }
    put(key, g, at(x, y0 + shaftH * height / 2, z), true);
    if (height < 1) return;
    put(key, new THREE.CylinderGeometry(r * 1.16, r * 0.82, 0.5, seg), at(x, y0 + shaftH + 0.25, z));
    box(key, r * 2.3, 0.36, r * 2.3, x, y0 + shaftH + 0.68, z);
  }

  /* ---- peristyle: 8 x 17 columns ---- */
  for (let i = 0; i < 17; i++) {
    if (!northGone(i)) column(sideX(i), endZ(0), yCol, COL_H, 0.95);
    else if (!lite) column(sideX(i), endZ(0), yCol, COL_H, 0.95, 'pmarble', 0.25);
    if (!southGone(i)) column(sideX(i), endZ(7), yCol, COL_H, 0.95);
    else if (!lite && i % 2) column(sideX(i), endZ(7), yCol, COL_H, 0.95, 'pmarble', 0.12 + R() * 0.2);
  }
  for (let i = 1; i < 7; i++) { column(sideX(0), endZ(i), yCol, COL_H, 0.95); column(sideX(16), endZ(i), yCol, COL_H, 0.95); }

  /* ---- entablature: architrave, frieze of triglyphs and metopes, geison ---- */
  const run = (x0, x1, z, fn) => fn((x0 + x1) / 2, x1 - x0, z);
  function entablatureX(x0, x1, z, out) {   // along a long side, z = column line, out = +1 south / -1 north
    run(x0, x1, z, (cx, len) => {
      box('pmarble', len, ARCH, 1.9, cx, yArch + ARCH / 2, z);
      box('pmarble', len, FRIEZE, 1.6, cx, yFrieze + FRIEZE / 2, z - out * 0.15);
      box('pmarble', len + 0.4, GEISON, 2.6, cx, yGeison + GEISON / 2, z + out * 0.25);
      if (!ruin) box('red', len, 0.22, 0.05, cx, yArch + ARCH - 0.15, z + out * 0.97);   // painted taenia
    });
    const n = Math.round((x1 - x0) / 2.17);
    for (let k = 0; k <= n * 1; k++) {
      const x = x0 + (k / n) * (x1 - x0);
      box(ruin ? 'pmarble' : 'blue', 0.82, FRIEZE - 0.05, 0.12, x, yFrieze + FRIEZE / 2, z + out * 0.68);   // triglyph
      if (k < n && !lite) {   // metope with a relief
        const mx = x + (x1 - x0) / n / 2;
        if (!ruin) box('red', 1.2, FRIEZE - 0.2, 0.04, mx, yFrieze + FRIEZE / 2, z + out * 0.63);
        if (!ruin || R() < 0.5) box('marble', 0.5 + R() * 0.4, 0.8, 0.14, mx, yFrieze + FRIEZE / 2 - 0.05, z + out * 0.68);
      }
    }
  }
  function entablatureZ(x, out) {   // across an end, x = column line, out = +1 east / -1 west
    box('pmarble', 1.9, ARCH, W - 1.2, x, yArch + ARCH / 2, 0);
    box('pmarble', 1.6, FRIEZE, W - 1.2, x - out * 0.15, yFrieze + FRIEZE / 2, 0);
    box('pmarble', 2.6, GEISON, W + 0.4, x + out * 0.25, yGeison + GEISON / 2, 0);
    if (!ruin) box('red', 0.05, 0.22, W - 1.2, x + out * 0.97, yArch + ARCH - 0.15, 0);
    for (let k = 0; k <= 14; k++) {
      const z = -W / 2 + 0.6 + k * (W - 1.2) / 14;
      box(ruin ? 'pmarble' : 'blue', 0.12, FRIEZE - 0.05, 0.82, x + out * 0.68, yFrieze + FRIEZE / 2, z);
      if (k < 14 && !ruin) box('red', 0.04, FRIEZE - 0.2, 1.2, x + out * 0.63, yFrieze + FRIEZE / 2, z + (W - 1.2) / 28);
    }
  }
  // long sides, split where the colonnade is missing today
  for (const [z, out, gone] of [[endZ(0), -1, northGone], [endZ(7), 1, southGone]]) {
    let start = null;
    for (let i = 0; i <= 16; i++) {
      const ok = sideEntablature(i) && !gone(i) && (i === 16 || (sideEntablature(i + 1) && !gone(i + 1)));
      if (ok && start === null) start = i;
      if ((!ok || i === 16) && start !== null) { const end = ok ? i : i; if (end > start) entablatureX(sideX(start) - (start === 0 ? 1 : 0), sideX(end) + (end === 16 ? 1 : 0), z, out); start = null; }
    }
  }
  entablatureZ(sideX(16), 1); entablatureZ(sideX(0), -1);

  /* ---- pediments: tympanum, raking cornice, sculptures, akroteria ---- */
  function pediment(x, out, keep) {
    const tri = new THREE.Shape(); tri.moveTo(-W / 2, 0); tri.lineTo(W / 2, 0); tri.lineTo(0, PED); tri.closePath();
    const g = new THREE.ExtrudeGeometry(tri, {depth: 1.2, bevelEnabled: false}); g.translate(0, 0, -0.6);
    if (keep >= 1) put(ruin ? 'pmarble' : 'blue', g, new THREE.Matrix4().makeRotationY(Math.PI / 2).setPosition(x - out * 0.6, yTop, 0));
    else {   // today: only the corners remain
      for (const side of [-1, 1]) { const t = new THREE.Shape(); t.moveTo(side * W / 2, 0); t.lineTo(side * W * 0.18, 0); t.lineTo(side * W * 0.18, PED * 0.64); t.closePath();
        const gg = new THREE.ExtrudeGeometry(t, {depth: 1.2, bevelEnabled: false}); gg.translate(0, 0, -0.6);
        put('pmarble', gg, new THREE.Matrix4().makeRotationY(Math.PI / 2).setPosition(x - out * 0.6, yTop, 0)); }
    }
    const slope = Math.atan2(PED, W / 2), len = Math.hypot(W / 2, PED) + 0.6;
    for (const side of [-1, 1]) {
      if (keep < 1 && side) {
        const m = new THREE.Matrix4().makeRotationX(side * slope).setPosition(x + out * 0.2, yTop + PED / 2, side * W / 4);
        if (keep >= 0.5) put('pmarble', new THREE.BoxGeometry(2.4, 0.55, len * 0.55), m.clone().multiply(new THREE.Matrix4().makeTranslation(0, 0, side * len * 0.2)));
        continue;
      }
      put('pmarble', new THREE.BoxGeometry(2.4, 0.55, len), new THREE.Matrix4().makeRotationX(side * slope).setPosition(x + out * 0.2, yTop + PED / 2 + 0.25, side * W / 4));
    }
    // sculptures standing in the pediment: tallest in the middle
    const figures = ruin ? (keep >= 1 ? 4 : 0) : 21;
    for (let k = 0; k < figures; k++) {
      const z = -W / 2 + 2.5 + (k + 0.5) * (W - 5) / figures, h = Math.max(0.6, PED * (1 - Math.abs(z) / (W / 2)) * 0.82);
      put(k % 3 === 1 && !ruin ? 'red' : 'marble', new THREE.CylinderGeometry(0.32, 0.45, h, 6), at(x + out * 0.1, yTop + h / 2, z));
      put('marble', new THREE.SphereGeometry(0.24, 6, 4), at(x + out * 0.1, yTop + h + 0.2, z));
    }
    if (!ruin) {
      put('gold', new THREE.ConeGeometry(0.9, 2.4, 6), at(x + out * 0.2, yTop + PED + 1.4, 0));
      for (const side of [-1, 1]) put('gold', new THREE.ConeGeometry(0.6, 1.6, 6), at(x + out * 0.2, yTop + 0.9, side * (W / 2 + 0.2)));
    }
  }
  pediment(sideX(16) + 0.2, 1, ruin ? 0.4 : 1);   // east
  pediment(sideX(0) - 0.2, -1, ruin ? 1 : 1);     // west

  /* ---- roof (marble tiles) ---- */
  if (!ruin) {
    const slope = Math.atan2(PED, W / 2), wid = Math.hypot(W / 2, PED) + 0.8;
    for (const side of [-1, 1]) {
      put('roof', new THREE.BoxGeometry(L + 0.6, 0.35, wid), new THREE.Matrix4().makeRotationX(-side * slope).setPosition(0, yTop + PED / 2 + 0.35, -side * W / 4));
      if (!lite) for (let k = 0; k < 60; k++) {   // cover tiles along the slope, seen as ridges
        const x = -L / 2 + 0.6 + k * (L - 1.2) / 59;
        put('roof', new THREE.BoxGeometry(0.22, 0.16, wid), new THREE.Matrix4().makeRotationX(-side * slope).setPosition(x, yTop + PED / 2 + 0.56, -side * W / 4));
      }
    }
  }

  /* ---- cella: walls, porches with 6 columns, the naos with its two-storey colonnade ---- */
  const cx0 = -24, cx1 = 24, cz = 10.4, wallH = yArch - BASE + ARCH + FRIEZE - 0.2, t = 1.1;
  const wall = (x0, x1, z0, z1, h, key = 'pmarble') => box(key, x1 - x0, h, z1 - z0, (x0 + x1) / 2, BASE + h / 2, (z0 + z1) / 2);
  const wallX = (x, z0, z1, h, door) => {   // cross wall with a door in the middle
    const dw = door ? 4.9 : 0, dh = Math.min(10, h);
    wall(x - t / 2, x + t / 2, z0, -dw / 2, h); wall(x - t / 2, x + t / 2, dw / 2, z1, h);
    if (door && h > dh) wall(x - t / 2, x + t / 2, -dw / 2, dw / 2, h - dh, 'pmarble'), buckets.pmarble[buckets.pmarble.length - 1].translate(0, dh, 0);
  };
  if (!ruin) {
    wall(cx0, cx1, -cz - t / 2, -cz + t / 2, wallH); wall(cx0, cx1, cz - t / 2, cz + t / 2, wallH);
    wallX(cx1, -cz, cz, wallH, true); wallX(cx0, -cz, cz, wallH, true); wallX(-6, -cz, cz, wallH, false);
    // coffered ceiling of the cella: painted blue with gilded stars
    box('blue', 48, 1.0, 22, 0, BASE + wallH + 0.5, 0);
    if (!lite) {
      for (let x = -23; x <= 23; x += 2.3) box('pmarble', 0.3, 0.45, 21.6, x, BASE + wallH - 0.2, 0);
      for (let z = -10; z <= 10; z += 2.5) box('pmarble', 47.6, 0.45, 0.3, 0, BASE + wallH - 0.2, z);
      for (let x = -21.85; x < 23; x += 2.3) for (let z = -8.75; z < 10; z += 2.5) box('gold', 0.35, 0.05, 0.35, x, BASE + wallH - 0.03, z);
    }
    // frieze of the Panathenaic procession on top of the cella wall (blue background, marble figures)
    if (!lite) for (const z of [-cz - t / 2 - 0.02, cz + t / 2 + 0.02]) box('blue', 48, 1.0, 0.04, 0, BASE + wallH - 0.7, z);
  } else {
    // west end still standing, the rest only to a few courses
    wall(cx0, cx0 + 7, -cz - t / 2, -cz + t / 2, wallH * 0.85); wall(cx0, cx0 + 5, cz - t / 2, cz + t / 2, wallH * 0.7);
    wallX(cx0, -cz, cz, wallH * 0.95, true);
    wall(cx0 + 7, cx1, -cz - t / 2, -cz + t / 2, 0.8); wall(cx0 + 5, cx1, cz - t / 2, cz + t / 2, 0.6);
    wall(cx1 - t / 2, cx1 + t / 2, -cz, cz, 0.7);
  }
  // pronaos (east) and opisthonaos (west): six columns each
  for (const [x, keep] of [[cx1 + 4.2, ruin ? [1, 0.6, 0.3, 0.3, 0.5, 1] : null], [cx0 - 4.2, null]]) {
    for (let k = 0; k < 6; k++) {
      const z = -cz + 0.6 + k * (2 * cz - 1.2) / 5, hh = keep ? keep[k] : 1;
      column(x, z, BASE, COL_H - 0.6, 0.8, 'pmarble', hh);
    }
    if (!ruin || x < 0) box('pmarble', 1.6, ARCH + FRIEZE, 2 * cz, x, BASE + COL_H - 0.6 + (ARCH + FRIEZE) / 2, 0);
  }
  // naos colonnade: two storeys of small Doric columns in a U around the statue
  if (!ruin && !lite) {
    const xs = []; for (let k = 0; k < 10; k++) xs.push(-4.2 + k * 2.6);
    for (const z of [-6.4, 6.4]) for (const x of xs) { column(x, z, BASE, 6.6, 0.5); column(x, z, BASE + 7.2, 4.6, 0.38); }
    for (let k = 1; k < 4; k++) { const z = -6.4 + k * 3.2; column(-4.2, z, BASE, 6.6, 0.5); column(-4.2, z, BASE + 7.2, 4.6, 0.38); }
    for (const z of [-6.4, 6.4]) box('pmarble', 25, 0.6, 1.0, 7.5, BASE + 6.9, z);
    box('pmarble', 1.0, 0.6, 12.8, -4.2, BASE + 6.9, 0);
  }

  /* ---- Athena Parthenos, by Phidias: about 12 m of gold and ivory, facing the door ---- */
  if (!ruin && !lite) {
    const sx = -1.2, y0 = BASE + 1.2, lathe = (key, prof, x, y, z, folds = 0, segs = 40) => {
      // a figure of revolution from a profile of [radius, height]; folds give the drapery its pleats
      const g = new THREE.LatheGeometry(prof.map(([r, h]) => new THREE.Vector2(r, h)), segs);
      if (folds) { const p = g.attributes.position; for (let v = 0; v < p.count; v++) { const ang = Math.atan2(p.getZ(v), p.getX(v)),
        k = 1 + folds * Math.sin(ang * 22) * Math.min(1, (6 - p.getY(v)) / 3); p.setX(v, p.getX(v) * k); p.setZ(v, p.getZ(v) * k); } }
      put(key, g, at(x, y, z), true);
    };
    // pedestal with the relief of the birth of Pandora, and the shallow pool of water in front
    box('marble', 4.6, 1.2, 8.4, sx, BASE + 0.6, 0);
    box('blue', 0.05, 0.7, 7.8, sx + 2.32, BASE + 0.6, 0);
    for (let k = 0; k < 9; k++) box('gold', 0.08, 0.5, 0.25, sx + 2.36, BASE + 0.6, -3.4 + k * 0.85);
    const water = new THREE.PlaneGeometry(7.6, 6.8); water.rotateX(-Math.PI / 2); put('water', water, at(sx + 7.2, BASE + 0.04, 0));
    for (const [w, d, x, z] of [[8.2, 0.3, sx + 7.2, -3.55], [8.2, 0.3, sx + 7.2, 3.55], [0.3, 7.4, sx + 3.25, 0], [0.3, 7.4, sx + 11.15, 0]])
      box('dark', w, 0.14, d, x, BASE + 0.07, z);
    // the long peplos, belted, with its folds; the aegis over the chest; arms in ivory
    lathe('gold', [[0, 0], [1.75, 0], [1.6, 2], [1.35, 4.2], [1.2, 5.6], [1.26, 5.75], [1.1, 5.9], [1.15, 7.2], [1.05, 8.0], [0.6, 8.4], [0, 8.45]], sx, y0, 0, 0.06);
    lathe('gold', [[0, 3.6], [1.62, 3.6], [1.5, 4.0], [1.3, 5.5], [0, 5.55]], sx + 0.02, y0, 0, 0.05);   // overfold of the peplos
    lathe('gold', [[0, 6.0], [1.28, 6.2], [1.36, 7.4], [1.2, 8.1], [0.7, 8.5], [0, 8.55]], sx + 0.06, y0, 0, 0, 24);   // aegis
    put('ivory', new THREE.CylinderGeometry(0.32, 0.38, 0.6, 12), at(sx, y0 + 8.7, 0));
    put('ivory', new THREE.SphereGeometry(0.58, 20, 14).scale(0.9, 1.15, 0.9), at(sx + 0.05, y0 + 9.4, 0));
    lathe('gold', [[0, 9.2], [0.66, 9.3], [0.68, 9.7], [0.5, 10.1], [0, 10.25]], sx - 0.04, y0, 0, 0, 20);                 // helmet
    for (const z of [-0.35, 0, 0.35]) put('gold', new THREE.BoxGeometry(1.3, z ? 0.5 : 0.75, 0.12), at(sx - 0.1, y0 + 10.35 + (z ? 0 : 0.12), z));
    for (const z of [-1, 1]) put('ivory', new THREE.SphereGeometry(0.45, 12, 8), at(sx, y0 + 7.95, z * 1.1));                  // shoulders
    // right arm forward with Nike in the open hand, resting on a column
    put('ivory', new THREE.CylinderGeometry(0.3, 0.36, 1.9, 10), at(sx + 0.1, y0 + 7.0, 1.25));
    put('ivory', new THREE.CylinderGeometry(0.26, 0.3, 2.2, 10).rotateZ(Math.PI / 2), at(sx + 1.15, y0 + 6.1, 1.25));
    put('ivory', new THREE.SphereGeometry(0.3, 10, 8), at(sx + 2.25, y0 + 6.1, 1.25));
    lathe('marble', [[0, 0], [0.42, 0], [0.32, 0.3], [0.28, 5.7], [0.38, 5.85], [0.38, 6.0], [0, 6.0]], sx + 2.3, y0, 1.25, 0, 16);
    lathe('gold', [[0, 6.2], [0.32, 6.2], [0.22, 7.2], [0.14, 7.6], [0, 7.62]], sx + 2.3, y0, 1.25, 0, 14);                  // Nike
    put('gold', new THREE.SphereGeometry(0.15, 8, 6), at(sx + 2.3, y0 + 7.72, 1.25));
    for (const z of [-1, 1]) put('gold', new THREE.BoxGeometry(0.08, 0.85, 0.6).rotateX(z * 0.5), at(sx + 2.15, y0 + 7.45, 1.25 + z * 0.35));
    // left hand on the rim of the great shield, the serpent Erichthonios coiled inside it, the spear on the shoulder
    put('ivory', new THREE.CylinderGeometry(0.28, 0.34, 3.4, 10).rotateX(0.22), at(sx + 0.15, y0 + 6.3, -1.45));
    // the shield stands on its rim against her left leg, its face turned out and slightly forward
    const tilt = new THREE.Matrix4().makeRotationY(0.45).multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2));
    put('gold', new THREE.CylinderGeometry(2.2, 2.2, 0.14, 40), at(sx + 0.35, y0 + 2.25, -2.35).multiply(tilt));
    put('gold', new THREE.TorusGeometry(2.2, 0.11, 8, 48), at(sx + 0.35, y0 + 2.25, -2.35).multiply(new THREE.Matrix4().makeRotationY(0.45)));
    put('gold', new THREE.SphereGeometry(0.42, 14, 10).scale(1, 1, 0.5), at(sx + 0.35 + 0.1 * Math.sin(0.45), y0 + 2.25, -2.35 - 0.12 * Math.cos(0.45)).multiply(new THREE.Matrix4().makeRotationY(0.45)));   // Medusa
    put('gold', new THREE.TorusKnotGeometry(0.42, 0.13, 64, 8, 2, 3), at(sx + 0.9, y0 + 0.75, -1.55));
    put('gold', new THREE.CylinderGeometry(0.07, 0.07, 11.5, 6), at(sx - 0.45, y0 + 5.6, -1.85).multiply(new THREE.Matrix4().makeRotationX(-0.05)));
    put('gold', new THREE.ConeGeometry(0.16, 0.7, 6), at(sx - 0.45, y0 + 11.7, -2.15));
  }

  /* ---- today: the restoration crane inside the cella ---- */
  if (ruin && !lite) {
    const kx = -12, kz = -6.5, mh = 34;
    for (const [dx, dz] of [[-0.7, -0.7], [0.7, -0.7], [-0.7, 0.7], [0.7, 0.7]]) box('crane', 0.18, mh, 0.18, kx + dx, BASE + mh / 2, kz + dz);
    for (let y = 2; y < mh; y += 2.2) { box('crane', 1.6, 0.1, 0.1, kx, BASE + y, kz - 0.7); box('crane', 1.6, 0.1, 0.1, kx, BASE + y, kz + 0.7);
      box('crane', 0.1, 0.1, 1.6, kx - 0.7, BASE + y, kz); box('crane', 0.1, 0.1, 1.6, kx + 0.7, BASE + y, kz); }
    box('crane', 42, 1.0, 1.0, kx + 8, BASE + mh + 0.5, kz, 0.35);
    box('crane', 2.2, 2.4, 2.2, kx, BASE + mh - 1.2, kz);
    box('dark', 4, 2.5, 2.4, kx - 9.5 * Math.cos(0.35), BASE + mh - 0.6, kz + 9.5 * Math.sin(0.35));
    put('dark', new THREE.CylinderGeometry(0.03, 0.03, 22, 4), at(kx + 18 * Math.cos(0.35), BASE + mh - 11, kz - 18 * Math.sin(0.35)));
    // marble blocks and drums waiting on the ground, numbered for the restorers
    for (let k = 0; k < 40; k++) {
      const x = -30 + R() * 60, z = (R() < 0.5 ? -1 : 1) * (W / 2 + 4 + R() * 14);
      if (R() < 0.5) put('pmarble', new THREE.CylinderGeometry(0.9, 0.9, 0.9, 16), at(x, 0.45, z), true);
      else box('pmarble', 1.4 + R(), 0.7, 0.9 + R() * 0.6, x, 0.35, z, R() * 3);
    }
  }

  if (opts.crowd || opts.surroundings) surroundings();

  /* ---- the Acropolis rock and its other buildings, and Athens below ---- */
  function surroundings() {
    // the plateau: an irregular outline, cliffs down to the city 70 m below
    const outline = [[-200, -45], [-150, -70], [-60, -82], [40, -78], [120, -60], [150, -30], [150, 22], [110, 40], [20, 44], [-70, 46], [-150, 44], [-205, 20]];
    const s = new THREE.Shape(); outline.forEach(([x, z], k) => k ? s.lineTo(x, -z) : s.moveTo(x, -z)); s.closePath();
    const top = new THREE.ShapeGeometry(s); top.rotateX(-Math.PI / 2); put('plateau', top);
    // the cliffs: rings of the outline pushed outwards as they go down to the city, with some irregularity
    const cx = -25, cz = -10, rings = [[0, 0], [-6, 3], [-22, 8], [-40, 20], [-58, 38], [-70.2, 70]];
    const pts = [];
    rings.forEach(([y, grow], k) => pts.push(outline.map(([x, z], i) => {
      const dx = x - cx, dz = z - cz, len = Math.hypot(dx, dz), g = grow * (k ? 0.8 + 0.4 * R() : 1);
      return [x + dx / len * g, y + (k && k < rings.length - 1 ? (R() - 0.5) * 3 : 0), z + dz / len * g];
    })));
    const pos = [];
    for (let k = 0; k < rings.length - 1; k++) for (let i = 0; i < outline.length; i++) {
      const j = (i + 1) % outline.length, a = pts[k][i], b = pts[k][j], c = pts[k + 1][i], d = pts[k + 1][j];
      pos.push(...a, ...c, ...b, ...b, ...c, ...d);
    }
    const cliff = new THREE.BufferGeometry(); cliff.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); put('rock', cliff, null, true);
    // the fortification wall along the edge of the rock
    for (let i = 0; i < outline.length; i++) {
      const [x0, z0] = outline[i], [x1, z1] = outline[(i + 1) % outline.length], len = Math.hypot(x1 - x0, z1 - z0);
      if (x0 < -190 && x1 < -190) continue;   // the west end is open towards the gateway
      box('stone', len + 3, ruin ? 4.5 : 5.5, 3, (x0 + x1) / 2, (ruin ? 4.5 : 5.5) / 2 - 1.5, (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0));
    }
    // the Chalkotheke and the sanctuary of Artemis Brauronia: long porticoes against the south wall
    for (const [x, len] of [[-70, 38], [-118, 36]]) {
      box('pmarble', len, 0.8, 12, x, 0.4, 36);
      box('pmarble', len, ruin ? 0.8 : 6.5, ruin ? 1 : 2, x, (ruin ? 0.8 : 6.5) / 2, 41);
      if (!ruin) { for (let k = 0; k <= 10; k++) column(x - len / 2 + 1 + k * (len - 2) / 10, 31, 0.8, 5.6, 0.36);
        box('pmarble', len, 1.0, 11, x, 7.0, 36);
        put('tile', new THREE.BoxGeometry(len + 0.6, 0.3, 12.5), new THREE.Matrix4().makeRotationX(-0.25).setPosition(x, 8.6, 36)); }
    }
    // the city below
    for (let q = 0; q < 2600; q++) {
      const a = R() * Math.PI * 2, r = 200 + Math.pow(R(), 0.7) * 1000, x = Math.cos(a) * r * 1.2, z = Math.sin(a) * r;
      if (((x + 25) / 250) ** 2 + ((z + 10) / 150) ** 2 < 1) continue;   // the slopes of the hill
      const w = 10 + R() * 16, d = 9 + R() * 14, h = ruin ? 12 + R() * 16 : 5 + R() * 6, ry = R() * 0.5;
      box(R() < 0.6 ? 'house' : 'house2', w, h, d, x, -70 + h / 2, z, ry);
      if (!ruin || R() < 0.15) box('tile', w + 0.4, 0.8, d + 0.4, x, -70 + h + 0.4, z, ry);
    }
    const plain = new THREE.PlaneGeometry(4000, 4000); plain.rotateX(-Math.PI / 2); put('ground', plain, at(0, -70.2, 0));
    // Erechtheion: Ionic temple north of the Parthenon, porch of the Caryatids to the south, deep north porch
    const ex = -18, ez = -52, ionic = (x, z, y0, h, r) => {
      put('pmarble', new THREE.CylinderGeometry(r * 0.88, r, h - 0.7, seg, 1, true), at(x, y0 + 0.25 + (h - 0.7) / 2, z), true);
      put('pmarble', new THREE.CylinderGeometry(r * 1.25, r * 1.25, 0.25, seg), at(x, y0 + 0.12, z));
      box('pmarble', r * 2.8, 0.32, r * 1.6, x, y0 + h - 0.3, z);   // volutes, seen from afar
      box('pmarble', r * 2.3, 0.14, r * 2.3, x, y0 + h - 0.07, z);
    };
    box('pmarble', 24.5, 1.0, 12.6, ex, 0.5, ez);
    box('pmarble', 19.5, 9.2, 10.4, ex - 1.5, 1 + 4.6, ez);
    for (let k = 0; k < 6; k++) ionic(ex + 10.2, ez - 4.6 + k * 1.84, 1, 6.6, 0.38);
    box('pmarble', 2.2, 2.0, 11.6, ex + 10.2, 8.6, ez); box('pmarble', 21.6, 2.0, 11.6, ex - 0.6, 10.2, ez);
    // north porch, on lower ground
    box('pmarble', 11, 1.0, 8, ex - 8, 0.5, ez - 9);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) ionic(ex - 12 + i * 2.7, ez - 12 + j * 3.0, 1, 7.6, 0.4);
    box('pmarble', 10.6, 1.6, 6.8, ex - 8, 9.4, ez - 10.5);
    // the six Caryatids holding the roof of the south porch
    box('pmarble', 5.0, 2.4, 3.6, ex - 6.5, 1.2 + 1, ez + 6.6);
    for (let k = 0; k < 6; k++) { const x = ex - 8.2 + (k % 4) * 1.15, z = ez + 5.6 + (k < 4 ? 2 : 0);
      put('marble', new THREE.CylinderGeometry(0.26, 0.34, 2.0, 8), at(x, 4.4, z)); put('marble', new THREE.SphereGeometry(0.17, 8, 6), at(x, 5.55, z));
      box('marble', 0.5, 0.2, 0.5, x, 5.8, z); }
    box('pmarble', 5.6, 0.7, 3.9, ex - 6.5, 6.25, ez + 6.4);
    if (!ruin) for (const [len, wid, x, z, y] of [[21.6, 11.6, ex - 0.6, ez, 11.2], [10.6, 6.8, ex - 8, ez - 10.5, 10.2]]) {
      const slope = 0.24;
      for (const side of [-1, 1]) put('roof', new THREE.BoxGeometry(len, 0.3, wid / 2 / Math.cos(slope) + 0.3),
        new THREE.Matrix4().makeRotationX(-side * slope).setPosition(x, y + Math.tan(slope) * wid / 4, z - side * wid / 4));
    }
    // Propylaea, the gateway at the west end, and the little temple of Athena Nike on its bastion
    const px = -165, pz = -6;
    box('pmarble', 24, 1.5, 22, px, 0.75, pz);
    for (let k = 0; k < 6; k++) column(px + 10, pz - 8.5 + k * 3.4, 1.5, 8.8, 0.78);
    for (let k = 0; k < 6; k++) column(px - 10, pz - 8.5 + k * 3.4, 1.5, 8.8, 0.78);
    box('pmarble', 2, 10, 22, px, 6.5, pz);
    box('pmarble', 22, 2.4, 22, px, 11.5, pz);
    box('pmarble', 16, 9, 14, px - 4, 4.5, pz - 22);
    box('pmarble', 12, 1.6, 9, px - 20, 0.8, pz + 24);
    for (let k = 0; k < 4; k++) { column(px - 15, pz + 21 + k * 2, 1.6, 4.1, 0.27, 'marble'); column(px - 25, pz + 21 + k * 2, 1.6, 4.1, 0.27, 'marble'); }
    box('pmarble', 9, 3.4, 5.4, px - 20, 3.3, pz + 24);
    if (!ruin) {   // Athena Promachos, the great bronze between the gateway and the Parthenon
      box('marble', 5, 2.4, 5, -110, 1.2, -24);
      put('bronze', new THREE.CylinderGeometry(0.9, 1.3, 7.5, 10), at(-110, 2.4 + 3.75, -24));
      put('bronze', new THREE.SphereGeometry(0.75, 10, 8), at(-110, 10.6, -24));
      put('bronze', new THREE.CylinderGeometry(0.07, 0.07, 11, 6), at(-109, 7, -23.2));
    }
    // votive statues on their bases, the great altar of Athena east of the Erechtheion; today only scattered stones
    for (let q = 0; q < 70; q++) {
      const x = -150 + R() * 230, z = -70 + R() * 100;
      if (Math.abs(x) < L / 2 + 6 && Math.abs(z) < W / 2 + 6 || (Math.abs(x - ex) < 18 && Math.abs(z - ez) < 16) || Math.abs(z + 8) < 5) continue;
      if (ruin) { box('pmarble', 1 + R(), 0.5 + R() * 0.4, 0.8 + R(), x, 0.3, z, R() * 3); continue; }
      box('marble', 1.2, 1.4, 1.2, x, 0.7, z);
      put(R() < 0.4 ? 'bronze' : 'marble', new THREE.CylinderGeometry(0.22, 0.3, 1.8, 7), at(x, 1.4 + 0.9, z));
      put(R() < 0.4 ? 'bronze' : 'marble', new THREE.SphereGeometry(0.17, 7, 5), at(x, 1.4 + 1.95, z));
    }
    box('pmarble', ruin ? 9 : 9, ruin ? 0.4 : 1.6, 12, ex + 26, ruin ? 0.2 : 0.8, ez + 4);
    // modern paths and people
    if (ruin) for (const [x0, z0, x1, z1] of [[-150, -6, -60, -25], [-60, -25, 40, -25], [-60, -25, -30, 22]]) {
      const len = Math.hypot(x1 - x0, z1 - z0), g = new THREE.PlaneGeometry(len, 5); g.rotateX(-Math.PI / 2);
      put('paving', g, at((x0 + x1) / 2, 0.04, (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0)));
    }
    const people = ruin ? 260 : 120;
    for (let q = 0; q < people; q++) {
      let x, z;
      do { x = -150 + R() * 280; z = -70 + R() * 120; } while (Math.abs(x) < L / 2 + 3 && Math.abs(z) < W / 2 + 3 || (Math.abs(x - ex) < 14 && Math.abs(z - ez) < 8));
      const c = R(), key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4', h = 1.25;
      put(key, new THREE.CylinderGeometry(0.16, 0.25, h, 6), at(x, h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), at(x, h + 0.13, z));
    }
    // olive trees on the slopes and below
    for (let q = 0; q < 50; q++) {
      const a = R() * Math.PI * 2, r = 200 + R() * 140, x = Math.cos(a) * r * 1.1, z = Math.sin(a) * r * 0.8;
      put('bark', new THREE.CylinderGeometry(0.3, 0.4, 4, 5), at(x, -70 + 2, z));
      const crown = new THREE.SphereGeometry(3.4, 8, 6); crown.scale(1, 0.75, 1); put('leaf', crown, at(x, -70 + 5, z));
    }
  }

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const metal = key === 'gold' || key === 'bronze';
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: metal ? 0.35 : key === 'water' ? 0.15 : key === 'ivory' ? 0.5 : 0.85,
      metalness: metal ? 0.75 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'plateau', 'paving', 'water'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
