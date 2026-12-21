/* Procedural model of the Temple of Olympian Zeus in Athens, in metres, y up, x = east (the long axis), z = south.
   build('splendor') is the temple Hadrian finished around AD 132: 104 Corinthian columns 17 m tall on a
   stylobate of about 108 x 41 m, two rows along the sides and three across the ends, inside its walled
   precinct, with the Arch of Hadrian and the Acropolis behind. build('today') is the ruin: 15 columns
   standing, the one blown down in 1852 lying in pieces, the avenue and the city around. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {marble: 0xf3ede2, pmarble: 0xf1e9da, stone: 0xd9cfbb, ground: 0xb4a888, paving: 0xd8d0c0, tile: 0xb4643f, bronze: 0xb98a3c,
    gold: 0xd6aa48, ivory: 0xf0e4c8, dark: 0x2a2622, rock: 0xb9ad98, leaf: 0x56663a, bark: 0x5b4534, road: 0x5a5856, base: 0xcfc3a8,
    house: 0xe6dcc8, house2: 0xd9c7a6, house3: 0xe2cfa4, car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xa83a32,
    p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68},
  today: {marble: 0xe0d4be, pmarble: 0xd9cdb8, stone: 0xc8bca4, ground: 0xa99f7c, paving: 0xcfc5b4, tile: 0xae6644, bronze: 0x6f5a3e,
    gold: 0xb8954a, ivory: 0xd9cdb8, dark: 0x2a2622, rock: 0xb3a690, leaf: 0x56663a, bark: 0x5b4534, road: 0x5a5856, base: 0xc4b79a,
    house: 0xefece4, house2: 0xe4ddd0, house3: 0xd9d2c2, car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xa83a32,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(13), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const seg = lite ? 12 : 22;

  /* a Corinthian column: base, fluted shaft (drawn as a many-sided shaft), bell capital with two rows of leaves */
  function column(x, z, y0, h, r, key = 'pmarble', part = 1, ry = 0, tilt = 0) {
    const base = h * 0.045, capH = h * 0.11, sh = h - base - capH;
    const F = T(x, y0, z, ry).multiply(M4().makeRotationZ(tilt));
    const add = (g, y) => put(key, g, F.clone().multiply(T(0, y, 0)));
    add(new THREE.CylinderGeometry(r * 1.28, r * 1.36, base, seg), base / 2);
    const s = new THREE.CylinderGeometry(r * 0.87, r, sh * part, seg, lite ? 1 : 3, true);
    if (!lite) { const p = s.attributes.position;   // flutes: 24 shallow grooves
      for (let v = 0; v < p.count; v++) { const a = Math.atan2(p.getZ(v), p.getX(v)), k = 1 - 0.035 * Math.max(0, Math.cos(a * 24));
        p.setX(v, p.getX(v) * k); p.setZ(v, p.getZ(v) * k); } }
    put(key, s, F.clone().multiply(T(0, base + sh * part / 2, 0)), true);
    if (part < 1) return;
    add(new THREE.CylinderGeometry(r * 1.05, r * 0.88, capH * 0.45, seg), base + sh + capH * 0.22);
    add(new THREE.CylinderGeometry(r * 1.32, r * 1.05, capH * 0.4, seg), base + sh + capH * 0.62);
    put(key, new THREE.BoxGeometry(r * 2.9, capH * 0.18, r * 2.9), F.clone().multiply(T(0, h - capH * 0.09, 0)));
  }
  const pediment = (key, w, h, d, x, y, z, ry) => {
    const tri = new THREE.Shape(); tri.moveTo(-w / 2, 0); tri.lineTo(w / 2, 0); tri.lineTo(0, h); tri.closePath();
    const g = new THREE.ExtrudeGeometry(tri, {depth: d, bevelEnabled: false}); g.translate(0, 0, -d / 2);
    put(key, g, T(x, y, z, ry));
  };
  function archHead(key, x, y, z, w, d, ry = 0) {
    const s = new THREE.Shape(); s.moveTo(-w / 2, 0); s.lineTo(-w / 2, w / 2 + 0.01); s.lineTo(w / 2, w / 2 + 0.01); s.lineTo(w / 2, 0);
    s.absarc(0, 0, w / 2, 0, Math.PI, false);
    const g = new THREE.ExtrudeGeometry(s, {depth: d, bevelEnabled: false, curveSegments: 10}); g.translate(0, 0, -d / 2);
    put(key, g, T(x, y, z, ry));
  }
  const people = (n, region) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); if (Math.hypot(x - 49, z - 16) < 14 || Math.hypot(x - 95, z - 55) < 10) continue;
      const c = R(), key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4', h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.26, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };

  /* ---- the temple ---- */
  const L = 107.75, W = 41.1, NI = 20, NJ = 8, COL = 17.25, RC = 0.86, EH = 3.9, STEP = 0.5;
  const BASE = ruin ? 1.5 : STEP * 3 + 0.8;
  const cx = i => -L / 2 + 1.7 + i * (L - 3.4) / (NI - 1), cz = j => -W / 2 + 1.7 + j * (W - 3.4) / (NJ - 1);
  const isCol = (i, j) => j <= 1 || j >= NJ - 2 || i <= 2 || i >= NI - 3;
  // what stands today: 13 in the south-east corner, 2 on the south side further west
  const standing = new Set(['16,7', '17,7', '18,7', '19,7', '16,6', '17,6', '18,6', '19,6', '17,5', '18,5', '19,5', '18,4', '19,4', '5,7', '6,7']);
  const stands = (i, j) => !ruin || standing.has(i + ',' + j);

  // the platform: a foundation of limestone and three marble steps
  box(ruin ? 'stone' : 'stone', L + 8, 0.8, W + 8, 0, 0.4, 0);
  if (!ruin) for (let k = 0; k < 3; k++) box('marble', L + 4.5 - k * 1.5, STEP, W + 4.5 - k * 1.5, 0, 0.8 + k * STEP + STEP / 2, 0);
  else { box('stone', L + 2, 0.7, W + 2, 0, 1.15, 0); box('marble', 26, 0.3, W + 2, L / 2 - 12, 1.6, 0); }

  for (let i = 0; i < NI; i++) for (let j = 0; j < NJ; j++) {
    if (!isCol(i, j)) continue;
    if (stands(i, j)) column(cx(i), cz(j), BASE, COL, RC);
    else if (ruin && !lite && R() < 0.55) column(cx(i), cz(j), BASE, COL, RC, 'stone', 0.03 + R() * 0.06);   // the bases left in place
  }
  if (ruin) {
    // the architrave blocks still on top of the corner group
    const beam = (i0, j0, i1, j1) => { const x0 = cx(i0), z0 = cz(j0), x1 = cx(i1), z1 = cz(j1), len = Math.hypot(x1 - x0, z1 - z0) + RC * 2.6;
      box('pmarble', len, 1.7, RC * 2.4, (x0 + x1) / 2, BASE + COL + 0.85, (z0 + z1) / 2, Math.atan2(-(z1 - z0), x1 - x0)); };
    for (const [a, b] of [[[16, 7], [19, 7]], [[16, 6], [19, 6]], [[17, 5], [19, 5]], [[19, 4], [19, 7]], [[18, 4], [18, 7]]]) beam(a[0], a[1], b[0], b[1]);
    // the column blown down in 1852, its drums lying in a row
    if (!lite) for (let k = 0; k < 9; k++) {
      const g = new THREE.CylinderGeometry(RC * 0.95, RC * 0.95, 1.6, seg); g.rotateX(Math.PI / 2);
      put('pmarble', g, T(cx(4) + 0.4 * Math.sin(k), BASE + RC * 0.95, cz(7) - 2.4 - k * 1.75, 0.05 * k));
    }
    if (!lite) { const cap = new THREE.CylinderGeometry(RC * 1.3, RC * 0.9, 1.9, seg); cap.rotateX(Math.PI / 2); put('pmarble', cap, T(cx(4), BASE + 1.2, cz(7) - 19, 0.3)); }
  } else {
    // entablature over the outer row, ceiling, cella, pediments and roof
    const yE = BASE + COL, x0 = cx(0), x1 = cx(NI - 1), z0 = cz(0), z1 = cz(NJ - 1);
    for (const [w, d, x, z] of [[x1 - x0 + 2.6, 2.4, 0, z0], [x1 - x0 + 2.6, 2.4, 0, z1], [2.4, z1 - z0, x0, 0], [2.4, z1 - z0, x1, 0]]) {
      box('pmarble', w, EH * 0.45, d, x, yE + EH * 0.22, z);
      box('pmarble', w, EH * 0.35, d - 0.2, x, yE + EH * 0.62, z);
      box('pmarble', w + 0.8, EH * 0.2, d + 0.8, x, yE + EH * 0.9, z);
    }
    box('pmarble', x1 - x0, 0.5, z1 - z0, 0, yE + EH - 0.25, 0);   // the coffered ceiling, seen from below as a flat soffit
    box('pmarble', cx(NI - 4) - cx(3) + 2, COL + EH, cz(NJ - 3) - cz(2) + 1.5, (cx(NI - 4) + cx(3)) / 2, BASE + (COL + EH) / 2, 0);   // cella
    for (const s of [-1, 1]) box('bronze', 0.3, 9, 6, s * ((cx(NI - 4) - cx(3)) / 2 + 1.05), BASE + 4.5, 0);   // the doors
    const PH = 5.6, pw = z1 - z0 + 3.4;
    for (const s of [-1, 1]) {
      pediment('pmarble', pw, PH, 1.4, s * (L / 2 - 1.4), yE + EH, 0, Math.PI / 2);
      for (const sideZ of [-1, 1]) {   // raking cornices
        const sl = Math.atan2(PH, pw / 2);
        put('pmarble', new THREE.BoxGeometry(2.4, 0.7, pw / 2 / Math.cos(sl) + 0.6), T(s * (L / 2 - 1.4), yE + EH + PH / 2 + 0.2, sideZ * pw / 4).multiply(M4().makeRotationX(sideZ * sl)));
      }
      if (!lite) put('gold', new THREE.SphereGeometry(0.9, 10, 8), T(s * (L / 2 - 1.4), yE + EH + PH + 1.0, 0));
    }
    const sl = Math.atan2(PH, pw / 2);
    for (const sideZ of [-1, 1]) put('tile', new THREE.BoxGeometry(L - 2.2, 0.4, pw / 2 / Math.cos(sl) + 0.4),
      T(0, yE + EH + PH / 2 + 0.15, sideZ * pw / 4).multiply(M4().makeRotationX(sideZ * sl)));
    // inside, by the east door: the gold and ivory Zeus that Hadrian set up (only a glimpse, through the colonnade)
    if (!lite) { box('marble', 6, 3, 5, cx(NI - 6), BASE + 1.5, 0); put('ivory', new THREE.CylinderGeometry(1.6, 2.4, 9, 12), T(cx(NI - 6), BASE + 7.5, 0));
      put('gold', new THREE.SphereGeometry(1.3, 12, 8), T(cx(NI - 6), BASE + 13, 0)); }
  }

  /* ---- the precinct and the city ---- */
  if (far) {
    const ground = new THREE.PlaneGeometry(3000, 3000); ground.rotateX(-Math.PI / 2); put('ground', ground, T(0, -0.02, 0));
    const PX = 103, PZ = 64.5;   // the enclosure, about 206 x 129 m
    if (!ruin) {
      put('paving', new THREE.PlaneGeometry(PX * 2, PZ * 2).rotateX(-Math.PI / 2), T(0, 0.03, 0));
      for (const [w, d, x, z] of [[PX * 2, 3, 0, -PZ], [PX * 2, 3, 0, PZ], [3, PZ * 2, -PX, 0], [3, PZ * 2, PX, 0]]) {
        box('stone', w, 7, d, x, 3.5, z); box('tile', w + 1, 0.4, d + 4, x, 7.2, z); }
      // the gateway on the north side
      box('marble', 16, 11, 8, 0, 5.5, -PZ); box('dark', 5, 7, 8.2, 0, 3.5, -PZ);
      pediment('marble', 17, 2.6, 8.6, 0, 11, -PZ, 0);
      // statues of Hadrian given by the cities of the Empire (Pausanias saw a crowd of them)
      for (let k = 0; k < 40; k++) {
        const t = k / 40, onX = k % 2, x = onX ? -PX + 8 + t * (PX * 2 - 16) : (k % 4 < 2 ? -1 : 1) * (PX - 8), z = onX ? (k % 4 < 2 ? -1 : 1) * (PZ - 8) : -PZ + 10 + t * (PZ * 2 - 20);
        box('marble', 1.6, 2, 1.6, x, 1, z);
        put(k % 3 ? 'bronze' : 'marble', new THREE.CylinderGeometry(0.4, 0.55, 2.6, 8), T(x, 3.3, z));
        put(k % 3 ? 'bronze' : 'marble', new THREE.SphereGeometry(0.3, 8, 6), T(x, 4.85, z));
      }
      people(160, () => { let x, z; do { x = -PX + 5 + R() * (PX * 2 - 10); z = -PZ + 5 + R() * (PZ * 2 - 10); } while (Math.abs(x) < L / 2 + 6 && Math.abs(z) < W / 2 + 6); return [x, z]; });
      people(18, () => [cx(Math.floor(R() * 20)) + R() * 2, cz(R() < 0.5 ? 0.5 : 6.5), BASE]);
    } else {
      // low remains of the precinct wall, grass, paths, a fence, trees
      for (const [w, x, z] of [[PX * 2, 0, PZ], [70, -PX + 35, -PZ]]) box('stone', w, 2.2, 3, x, 1.1, z);
      box('stone', 3, 2.2, PZ * 2, PX, 1.1, 0);
      for (const [x0, z0, x1, z1] of [[-PX, -PZ + 12, PX - 10, -PZ + 12], [-PX + 20, -PZ + 12, -PX + 20, PZ - 10], [-PX + 20, PZ - 12, PX - 10, PZ - 12]]) {
        const len = Math.hypot(x1 - x0, z1 - z0); put('paving', new THREE.PlaneGeometry(len, 4).rotateX(-Math.PI / 2), T((x0 + x1) / 2, 0.04, (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0))); }
      if (!lite) for (let k = 0; k < 70; k++) { const a = k / 70 * Math.PI * 2, x = Math.cos(a) * (L / 2 + 9) * 1.05, z = Math.sin(a) * (W / 2 + 9) * 1.2;
        box('dark', 0.08, 1.1, 0.08, x, 0.55, z); }
      for (let k = 0; k < 40; k++) { const x = -PX + R() * PX * 2, z = R() < 0.5 ? -PZ + R() * 10 : PZ - R() * 10; tree(x, z, R() < 0.5 ? 'pine' : 'cypress'); }
      for (let k = 0; k < 90; k++) put(R() < 0.5 ? 'pmarble' : 'stone', new THREE.BoxGeometry(0.6 + R() * 1.4, 0.3 + R() * 0.6, 0.5 + R()), T(-PX + R() * PX * 2, 0.3, -PZ + 14 + R() * (PZ * 2 - 28), R() * 3));
      people(80, () => { let x, z; do { x = -PX + 22 + R() * (PX * 2 - 40); z = R() < 0.6 ? PZ - 12 + (R() - 0.5) * 3 : -PZ + 12 + (R() - 0.5) * 3; } while (false); return [x, z]; });
      people(30, () => [L / 2 - 20 + R() * 40, W / 2 + 10 + R() * 8]);
      // Vasilissis Amalias avenue to the west, with traffic; the National Garden to the north
      put('road', new THREE.PlaneGeometry(26, 1600).rotateX(-Math.PI / 2), T(-150, 0.04, 0));
      put('road', new THREE.PlaneGeometry(1200, 20).rotateX(-Math.PI / 2), T(-760, 0.04, 70, 0.25));
      for (let k = 0; k < 60; k++) { const z = -700 + R() * 1400, x = -150 + (R() < 0.5 ? -1 : 1) * (3 + R() * 8);
        box(['car1', 'car2', 'car3'][k % 3], 1.8, 1.4, 4.3, x, 0.7, z); }
      for (let k = 0; k < 260; k++) tree(-130 + R() * 330, -90 - R() * 260, R() < 0.25 ? 'cypress' : R() < 0.6 ? 'pine' : 'broad');
    }
    // the Arch of Hadrian, at the edge of the old city
    {
      const ax = -128, az = -58, F = T(ax, 0, az, Math.PI / 2);
      const fb = (key, w, h, d, x, y, z) => put(key, new THREE.BoxGeometry(w, h, d), F.clone().multiply(T(x, y, z)));
      fb('pmarble', 3.6, 6.8, 2.3, -4.95, 3.4, 0); fb('pmarble', 3.6, 6.8, 2.3, 4.95, 3.4, 0);
      put('pmarble', (() => { const s = new THREE.Shape(); s.moveTo(-3.15, 0); s.lineTo(-3.15, 3.2); s.lineTo(3.15, 3.2); s.lineTo(3.15, 0); s.absarc(0, 0, 3.15, 0, Math.PI, false);
        const g = new THREE.ExtrudeGeometry(s, {depth: 2.3, bevelEnabled: false}); g.translate(0, 0, -1.15); return g; })(), F.clone().multiply(T(0, 6.8 - 3.15 + 3.15, 0)));
      fb('pmarble', 13.5, 1.6, 2.6, 0, 10.8, 0);
      for (const x of [-4.5, 0, 4.5]) { fb('pmarble', 1, 5.4, 1, x - 1.5, 14.3, 0); fb('pmarble', 1, 5.4, 1, x + 1.5, 14.3, 0); }
      fb('pmarble', 9, 0.9, 2.2, 0, 17.4, 0);
      put('pmarble', (() => { const s = new THREE.Shape(); s.moveTo(-2.4, 0); s.lineTo(2.4, 0); s.lineTo(0, 1.6); s.closePath(); const g = new THREE.ExtrudeGeometry(s, {depth: 2, bevelEnabled: false}); g.translate(0, 0, -1); return g; })(),
        F.clone().multiply(T(0, 17.85, 0)));
      for (const s of [-1, 1]) for (const x of [-6.4, 6.4]) column(ax + s * 1.5, az + x, 0, 9.6, 0.34, 'pmarble', 1, 0);
    }
    // the Acropolis, to the north-west
    {
      const hx = -560, hz = -180, H = 70;
      const outline = []; for (let k = 0; k < 40; k++) { const a = k / 40 * Math.PI * 2; outline.push([Math.cos(a) * 150 * (1 + 0.08 * Math.sin(a * 3)), Math.sin(a) * 70 * (1 + 0.1 * Math.cos(a * 2))]); }
      // rings from the top edge down: a sheer cliff, then the slopes spreading out to the plain
      const rings = [[0.0, H], [0.04, H - 3], [0.1, H - 26], [0.2, H - 42], [0.55, 14], [1.1, 0]];
      const pos = [], idx = [], n = outline.length;
      rings.forEach(([grow, y], r) => outline.forEach(([x, z], q) => { const d = Math.hypot(x, z), k = 1 + grow * 90 / d * (1 + 0.35 * Math.sin(q * 2.3)); pos.push(hx + x * k, y, hz + z * k); }));
      for (let r = 0; r < rings.length - 1; r++) for (let k = 0; k < n; k++) { const a = r * n + k, b = r * n + (k + 1) % n; idx.push(a, a + n, b, b, a + n, b + n); }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); put('rock', g);
      const top = new THREE.Shape(); outline.forEach(([x, z], k) => k ? top.lineTo(x, -z) : top.moveTo(x, -z));
      const tg = new THREE.ShapeGeometry(top); tg.rotateX(-Math.PI / 2); put('rock', tg, T(hx, H, hz));
      for (let q = 0; q < 160; q++) {   // trees on the lower slopes
        const qi = q % outline.length, [ox, oz] = outline[qi], d = Math.hypot(ox, oz), t = R();
        const grow = 0.24 + t * 0.8, y = grow < 0.55 ? 28 - (grow - 0.2) / 0.35 * 14 : 14 * (1 - (grow - 0.55) / 0.55);
        const k = 1 + grow * 90 / d * (1 + 0.35 * Math.sin(qi * 2.3)) + 0.01, x = hx + ox * k, z = hz + oz * k;
        put('bark', new THREE.CylinderGeometry(0.3, 0.4, 6, 5), T(x, y + 2, z)); const c = new THREE.SphereGeometry(4 + R() * 2, 8, 6); c.scale(1, ruin ? 0.5 : 0.8, 1); put('leaf', c, T(x, y + 6, z));
      }
      const pw = 30.9, pl = 69.5, py = H + 1.5;
      box('pmarble', pl + 3, 1.6, pw + 3, hx + 30, py - 0.8, hz);
      for (let i = 0; i < 17; i++) for (const j of [0, 7]) if (!ruin || i < 6 || i > 10 || j === 0) put('pmarble', new THREE.CylinderGeometry(0.85, 0.95, 10.4, 10), T(hx + 30 - pl / 2 + 1 + i * (pl - 2) / 16, py + 5.2, hz - pw / 2 + 1 + j * (pw - 2) / 7));
      for (let j = 1; j < 7; j++) for (const i of [0, 16]) put('pmarble', new THREE.CylinderGeometry(0.85, 0.95, 10.4, 10), T(hx + 30 - pl / 2 + 1 + i * (pl - 2) / 16, py + 5.2, hz - pw / 2 + 1 + j * (pw - 2) / 7));
      if (!ruin) { box('pmarble', pl, 3.2, pw, hx + 30, py + 12, hz); for (const s of [-1, 1]) put('tile', new THREE.BoxGeometry(pl, 0.4, pw / 2 + 1), T(hx + 30, py + 14.6, hz + s * pw / 4).multiply(M4().makeRotationX(s * 0.24))); }
      else { box('pmarble', 18, 3.2, pw, hx + 30 - 26, py + 12, hz); box('pmarble', 18, 3.2, pw, hx + 30 + 26, py + 12, hz); }
      box('pmarble', 22, 10, 12, hx - 45, py + 5, hz - 30);   // Erechtheion and Propylaea, as blocks
      box('pmarble', 30, 12, 24, hx - 120, py + 2, hz - 5);
    }
    // the city all round
    for (let q = 0; q < 1500; q++) {
      const x = -1200 + R() * 2100, z = -1000 + R() * 1800;
      if (Math.abs(x) < 112 && Math.abs(z) < 74) continue;
      if (Math.hypot((x + 560) / 200, (z + 180) / 110) < 1) continue;
      if (ruin && (Math.abs(x + 150) < 22 || (x > -135 && x < 205 && z < -80 && z > -360))) continue;
      if (!ruin && Math.abs(x + 128) < 14 && Math.abs(z + 58) < 14) continue;
      const w = 10 + R() * 14, d = 9 + R() * 12, h = ruin ? 12 + R() * 14 : 4 + R() * 6, ry = ruin ? 0 : R() * 0.5;
      box(ruin ? (R() < 0.5 ? 'house' : R() < 0.5 ? 'house2' : 'house3') : (R() < 0.6 ? 'house' : 'house2'), w, h, d, x, h / 2, z, ry);
      if (!ruin) box('tile', w + 0.4, 0.7, d + 0.4, x, h + 0.35, z, ry);
      else if (!lite && h > 14) for (let f = 1; f * 3.1 < h - 1; f++) box('dark', w + 0.1, 0.25, d + 0.1, x, f * 3.1, z);   // the balcony lines of Athenian flats
    }
  }
  function tree(x, z, kind) {
    if (kind === 'pine') { const h = 10 + R() * 5; put('bark', new THREE.CylinderGeometry(0.3, 0.45, h, 5), T(x, h / 2, z));
      const c = new THREE.SphereGeometry(4.5 + R() * 2, 9, 6); c.scale(1, 0.4, 1); put('leaf', c, T(x, h, z)); }
    else if (kind === 'cypress') { const h = 10 + R() * 5; put('leaf', new THREE.CylinderGeometry(0.2, 1.3, h, 7), T(x, h / 2, z)); }
    else { put('bark', new THREE.CylinderGeometry(0.3, 0.4, 4, 5), T(x, 2, z)); put('leaf', new THREE.SphereGeometry(3.5 + R() * 2, 8, 6), T(x, 6.5, z)); }
  }
  if (lite) box('base', L + 14, 1.0, W + 14, 0, -0.5, 0);

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const metal = key === 'gold' || key === 'bronze';
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: metal ? 0.38 : key === 'ivory' ? 0.5 : key.startsWith('car') ? 0.4 : 0.85,
      metalness: metal ? 0.75 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'road'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
