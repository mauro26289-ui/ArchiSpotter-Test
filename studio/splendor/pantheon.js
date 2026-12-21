/* Procedural model of the Pantheon in Rome, in metres, y up, x = east, z = south, portico to the north (-z).
   build('splendor') is Hadrian's temple around AD 125: gilded bronze tiles on the dome, bronze ceiling in the
   portico, statues in the niches and a colonnaded forecourt; build('today') is the church in the Piazza della
   Rotonda, with the lead roof, the fountain and obelisk and the houses around.
   Sizes follow the usual figures: rotunda 43.3 m across inside and as high, oculus about 9 m,
   portico of 16 granite columns 14.15 m tall. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {marble: 0xf2ece0, giallo: 0xe0bd72, porphyry: 0x7c2f2c, granite: 0x8e9094, granite2: 0xbb867c, pfloor: 0xffffff,
    coffer: 0xece5d6, stucco: 0xeee7d9, brick: 0xb08868, domeskin: 0xdcb25c, bronze: 0xb98a3c, gold: 0xd6aa48, dark: 0x2a2622,
    roof: 0xb48d52, wood: 0x8a6440, paving: 0xd8d0c0, ground: 0xb4a888, house: 0xe6dcc8, house2: 0xd9c7a6, house3: 0xe2cfa4,
    tile: 0xb4643f, leaf: 0x56663a, bark: 0x5b4534, water: 0x5f8fa6, paint: 0x5a3a2a, umbrella: 0xeee8dc,
    rosette: 0xd9b35a, p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68},
  today: {marble: 0xe4dccc, giallo: 0xd8b878, porphyry: 0x6e3230, granite: 0x80838a, granite2: 0xa27c72, pfloor: 0xf6f2ea,
    coffer: 0xd2cabb, stucco: 0xdcd3c3, brick: 0xb48a6a, domeskin: 0x8e9398, bronze: 0x6f5a3e, gold: 0xb8954a, dark: 0x2a2622,
    roof: 0x8e9398, wood: 0x7a5a3e, paving: 0xb9afa2, ground: 0xb0a487, house: 0xe3b36e, house2: 0xd68c5c, house3: 0xead8a8,
    tile: 0xae6644, leaf: 0x56663a, bark: 0x5b4534, water: 0x6f9fb2, paint: 0x5a3a2a, umbrella: 0xeee8dc,
    rosette: 0xd9b35a, p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(7), lite = !!opts.lite;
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
  const obox = (key, w, h, d, pos, ax, ay, az) => put(key, new THREE.BoxGeometry(w, h, d), new THREE.Matrix4().makeBasis(ax, ay, az).setPosition(pos));
  // a parametric surface: f(u, v) -> [x, y, z], u and v from 0 to 1
  const surf = (key, nu, nv, f) => {
    const pos = [], idx = [];
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) pos.push(...f(i / nu, j / nv));
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const a = j * (nu + 1) + i, c = a + nu + 1; idx.push(a, c, a + 1, a + 1, c, c + 1); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    put(key, g);
  };
  const P = (r, ph, y) => [r * Math.sin(ph), y, r * Math.cos(ph)];
  // a piece of cylindrical wall between two angles, bottom and top may vary with the angle
  const band = (key, r, ph0, ph1, yb, yt, n = 24) => surf(key, n, 1, (u, v) => {
    const ph = ph0 + (ph1 - ph0) * u, b = typeof yb === 'function' ? yb(ph) : yb, t = typeof yt === 'function' ? yt(ph) : yt;
    return P(r, ph, b + (t - b) * v);
  });
  const annulus = (key, r0, r1, ph0, ph1, y, n = 24) => surf(key, n, 1, (u, v) => P(r0 + (r1 - r0) * v, ph0 + (ph1 - ph0) * u, y));
  const seg = lite ? 10 : 18;

  /* ---- the rotunda ---- */
  const RI = 21.65, RO = 27.85, YD = 21.65;          // inner radius, outer radius, springing of the dome
  const YE = 10.5, YC = 12.3, YA = 17.3;              // top of the columns, top of the entablature, top of the great arches
  const bay = k => Math.PI + k * Math.PI / 4;         // k = 0 entrance (north), 4 apse (south)
  const A = 0.208, RN = RI * Math.sin(A), RC = RI * Math.cos(A);   // niches: half angle, half width, depth of the chord
  const AD = Math.asin(3.7 / RI), RCD = RI * Math.cos(AD);          // the entrance is narrower: 7.4 m
  const wallMat = 'marble';

  // floor of coloured marbles
  const floor = new THREE.CircleGeometry(RI + 4.5, lite ? 48 : 120); floor.rotateX(-Math.PI / 2); put('pfloor', floor);

  // the piers between the eight bays, faced with marble, with giallo pilasters at their edges
  for (let k = 0; k < 8; k++) {
    const a0 = k === 0 ? AD : A, a1 = k === 7 ? AD : A;
    band(wallMat, RI, bay(k) + a0, bay(k + 1) - a1, 0, YE, 16);
    if (!lite) for (const ph of [bay(k) + a0 + 0.035, bay(k + 1) - a1 - 0.035])
      box('giallo', 1.15, YE, 0.3, ...P(RI - 0.15, ph, YE / 2), ph);
  }
  // the attic, with the great arches of the entrance and of the apse cut into it
  const archBottom = ph => {
    for (const [k, half] of [[0, 3.7], [4, RN]]) {
      const d = RI * Math.sin(Math.atan2(Math.sin(ph - bay(k)), Math.cos(ph - bay(k))));
      if (Math.abs(d) < half && Math.cos(ph - bay(k)) > 0) return YC + (YA - YC) * Math.sqrt(1 - (d / half) ** 2);
    }
    return YC;
  };
  band(ruin ? 'stucco' : wallMat, RI, 0, Math.PI * 2, archBottom, YD, lite ? 96 : 480);
  // entablature over the niches and piers, broken by the two great arches
  for (const [p0, p1] of [[bay(0) + AD, bay(4) - A], [bay(4) + A, bay(8) - AD]]) {
    band('marble', RI - 0.55, p0, p1, YE, YC - 0.45, 120);
    band('marble', RI - 0.95, p0, p1, YC - 0.45, YC, 120);
    annulus('marble', RI - 0.55, RI, p0, p1, YE, 120);
    annulus('marble', RI - 0.95, RI - 0.55, p0, p1, YC - 0.45, 120);
    annulus('marble', RI - 0.95, RI, p0, p1, YC, 120);
    annulus('marble', RI - 0.45, RI, p0, p1, YD, 120);      // the cornice at the foot of the dome
  }
  annulus('marble', RI - 0.5, RI, 0, Math.PI * 2, YD - 0.25, lite ? 48 : 160);
  band('marble', RI - 0.5, 0, Math.PI * 2, YD - 0.25, YD, lite ? 48 : 160);

  // a Corinthian column: base, shaft, capital
  function column(x, z, y0, h, r, shaft = 'giallo', cap = 'marble') {
    const base = h * 0.05, capH = h * 0.12, sh = h - base - capH;
    put(cap, new THREE.CylinderGeometry(r * 1.3, r * 1.38, base, seg), at(x, y0 + base / 2, z));
    put(shaft, new THREE.CylinderGeometry(r * 0.86, r, sh, seg, 1, true), at(x, y0 + base + sh / 2, z), true);
    put(cap, new THREE.CylinderGeometry(r * 1.32, r * 0.9, capH * 0.8, seg), at(x, y0 + base + sh + capH * 0.4, z));
    box(cap, r * 2.9, capH * 0.2, r * 2.9, x, y0 + h - capH * 0.1, z);
  }

  // the niches: semicircular on the cross axis, rectangular on the diagonals, each screened by two columns
  for (const k of [1, 2, 3, 5, 6, 7]) {
    const ph = bay(k), out = [Math.sin(ph), Math.cos(ph)], tan = [Math.cos(ph), -Math.sin(ph)];
    if (k === 2 || k === 6) {
      surf(wallMat, 24, 1, (u, v) => { const t = ph - Math.PI / 2 + Math.PI * u; return [out[0] * RC + RN * Math.sin(t), YE * v, out[1] * RC + RN * Math.cos(t)]; });
      surf(wallMat, 24, 1, (u, v) => { const t = ph - Math.PI / 2 + Math.PI * u; return [out[0] * RC + RN * v * Math.sin(t), YE, out[1] * RC + RN * v * Math.cos(t)]; });
    } else {
      const D = 3.6;
      box(wallMat, RN * 2, YE, 0.3, ...P(RC + D, ph, YE / 2), ph);
      for (const s of [-1, 1]) box(wallMat, 0.3, YE, D, out[0] * (RC + D / 2) + tan[0] * s * RN, YE / 2, out[1] * (RC + D / 2) + tan[1] * s * RN, ph);
      box(wallMat, RN * 2, 0.3, D, ...P(RC + D / 2, ph, YE), ph);
    }
    if (!lite) for (const s of [-0.5, 0.5]) column(out[0] * RC + tan[0] * s * RN, out[1] * RC + tan[1] * s * RN, 0, YE, 0.52, k % 2 ? 'granite2' : 'giallo');
    if (lite) continue;
    // what stands in the niche: the gods then (it is believed), altars and paintings today
    const sx = out[0] * (RC + 2.4), sz = out[1] * (RC + 2.4);
    if (!ruin) {
      box('marble', 2.2, 1.6, 2.2, sx, 0.8, sz, ph);
      const key = k === 2 || k === 6 ? 'bronze' : 'marble';
      put(key, new THREE.CylinderGeometry(0.5, 0.75, 3.6, 10), at(sx, 1.6 + 1.8, sz));
      put(key, new THREE.SphereGeometry(0.42, 10, 8), at(sx, 1.6 + 3.95, sz));
      put(key, new THREE.CylinderGeometry(0.06, 0.06, 5.2, 6), at(sx + tan[0] * 0.9, 1.6 + 2.6, sz + tan[1] * 0.9));
    } else {
      box('marble', 3.2, 1.2, 1.4, sx, 0.6, sz, ph);
      box('gold', 2.8, 3.8, 0.2, ...P(RC + 3.3, ph, 4.6), ph);
      box('paint', 2.3, 3.2, 0.2, ...P(RC + 3.2, ph, 4.6), ph);
    }
  }

  // the apse opposite the door: a short barrel vault ending in a half dome
  {
    const ph = bay(4), out = [Math.sin(ph), Math.cos(ph)], tan = [Math.cos(ph), -Math.sin(ph)], L = 2.0, c = RC + L;
    const pt = (rad, side, y) => [out[0] * rad + tan[0] * side, y, out[1] * rad + tan[1] * side];
    for (const s of [-1, 1]) surf(wallMat, 1, 1, (u, v) => pt(RC + L * u, s * RN, YC * v));
    surf('coffer', 1, 16, (u, v) => { const t = Math.PI * v; return pt(RC + L * u, RN * Math.cos(t), YC + (YA - YC) * Math.sin(t)); });
    surf(wallMat, 24, 1, (u, v) => { const t = -Math.PI / 2 + Math.PI * u; return pt(c + RN * Math.cos(t), RN * Math.sin(t), YC * v); });
    surf('coffer', 24, 8, (u, v) => { const t = -Math.PI / 2 + Math.PI * u, e = Math.PI / 2 * v;
      return pt(c + RN * Math.cos(t) * Math.cos(e), RN * Math.sin(t) * Math.cos(e), YC + (YA - YC) * Math.sin(e)); });
    if (!lite) {
      for (const s of [-0.62, 0.62]) column(...[pt(RC + 0.2, s * RN, 0)].map(p => [p[0], p[2]])[0], 0, YE, 0.52, 'porphyry');
      if (!ruin) {   // the statue in the apse
        box('marble', 2.6, 2, 2.6, ...pt(c + 1.5, 0, 1), ph);
        put('gold', new THREE.CylinderGeometry(0.6, 0.9, 4.4, 10), at(...pt(c + 1.5, 0, 2 + 2.2)));
        put('gold', new THREE.SphereGeometry(0.5, 10, 8), at(...pt(c + 1.5, 0, 2 + 4.85)));
      } else {      // the high altar
        box('marble', 4.5, 1.2, 1.6, ...pt(c - 1, 0, 0.6), ph);
        box('gold', 2.4, 3.4, 0.3, ...pt(c + 3.4, 0, 5.2), ph);
      }
    }
  }

  // the entrance: a passage through the wall and the intermediate block, with the bronze doors open
  const ZB0 = -35.35, ZB1 = -22;   // the intermediate block between the rotunda and the portico
  {
    const pt = (rad, x, y) => [x, y, -rad];
    for (const s of [-1, 1]) surf(wallMat, 1, 1, (u, v) => pt(RCD + (-ZB0 - RCD) * u, s * 3.7, YC * v));
    surf(ruin ? 'coffer' : 'stucco', 1, 16, (u, v) => { const t = Math.PI * v; return pt(RCD + (-ZB0 - RCD) * u, 3.7 * Math.cos(t), YC + (YA - YC) * Math.sin(t)); });
    put('pfloor', new THREE.PlaneGeometry(7.4, -ZB0 - RCD).rotateX(-Math.PI / 2), at(0, 0.01, -(RCD - ZB0) / 2));
    box('bronze', 7.4, YA - YC, 0.15, 0, (YC + YA) / 2, ZB0 + 0.4);    // the grille over the door
    for (const s of [-1, 1]) box('bronze', 0.25, YC - 0.3, 3.6, s * 3.45, (YC - 0.3) / 2, ZB0 + 2.3);   // the leaves, open
    for (const s of [-1, 1]) box('marble', 0.6, YC, 0.8, s * 3.5, YC / 2, ZB0 - 0.1);   // the door frame
    box('marble', 7.6, 0.7, 0.8, 0, YC - 0.35, ZB0 - 0.1);
  }

  // the aediculae on the eight piers
  if (!lite) for (let k = 0; k < 8; k++) {
    const ph = bay(k) + Math.PI / 8, out = [Math.sin(ph), Math.cos(ph)], tan = [Math.cos(ph), -Math.sin(ph)];
    const pt = (rad, side, y) => [out[0] * rad + tan[0] * side, y, out[1] * rad + tan[1] * side];
    box('marble', 4.0, 1.7, 1.5, ...pt(RI - 0.75, 0, 0.85), ph);
    for (const s of [-1.35, 1.35]) column(pt(RI - 1.1, s, 0)[0], pt(RI - 1.1, s, 0)[2], 1.7, 3.6, 0.2, k % 2 ? 'porphyry' : 'granite2');
    box('marble', 4.0, 0.55, 1.6, ...pt(RI - 0.8, 0, 5.57), ph);
    const tri = new THREE.Shape(); tri.moveTo(-2.05, 0); tri.lineTo(2.05, 0); tri.lineTo(0, 0.9); tri.closePath();
    const g = new THREE.ExtrudeGeometry(tri, {depth: 1.4, bevelEnabled: false}); g.translate(0, 0, -0.7);
    put('marble', g, at(...pt(RI - 0.8, 0, 5.85), ph));
    if (!ruin) { put('marble', new THREE.CylinderGeometry(0.28, 0.4, 2.0, 8), at(...pt(RI - 0.6, 0, 1.7 + 1.0)));
      put('marble', new THREE.SphereGeometry(0.24, 8, 6), at(...pt(RI - 0.6, 0, 1.7 + 2.25))); }
    else box('paint', 2.2, 2.9, 0.15, ...pt(RI - 0.12, 0, 3.3), ph);
  }

  // the attic: windows, and in antiquity porphyry pilasters and marble panels between them
  const nearArch = ph => [0, 4].some(k => Math.cos(ph - bay(k)) > Math.cos(A + 0.12));
  if (!lite) for (let m = 0; m < 16; m++) {
    const ph = bay(0) + (m + 0.5) * Math.PI / 8;
    if (nearArch(ph)) continue;
    box('dark', 2.3, 3.2, 0.2, ...P(RI + 0.02, ph, 16.6), ph);
    box(ruin ? 'stucco' : 'marble', 3.0, 0.35, 0.5, ...P(RI - 0.15, ph, 18.4), ph);
    box(ruin ? 'stucco' : 'marble', 2.9, 0.3, 0.5, ...P(RI - 0.15, ph, 14.9), ph);
    for (const d of [-0.2, 0.2]) { if (nearArch(ph + d)) continue;
      if (!ruin) { box('porphyry', 0.5, 6.4, 0.2, ...P(RI - 0.1, ph + d, 16.9), ph + d);
        for (const e of [-0.07, 0.07]) box('giallo', 1.1, 2.6, 0.12, ...P(RI - 0.06, ph + d + e, 16.9), ph + d + e); }
      else box('marble', 0.8, 7.5, 0.2, ...P(RI - 0.08, ph + d, 16.9), ph + d); }
  }

  // the dome: a hemisphere of concrete with 5 rows of 28 coffers, open at the top
  const EOC = Math.acos(4.45 / RI);   // elevation of the oculus rim
  surf('coffer', lite ? 64 : 168, lite ? 18 : 48, (u, v) => { const e = EOC * v, ps = Math.PI * 2 * u;
    return [RI * Math.cos(e) * Math.sin(ps), YD + RI * Math.sin(e), RI * Math.cos(e) * Math.cos(ps)]; });
  const E = [3, 14, 25, 35.5, 45, 54].map(d => d * Math.PI / 180);
  const sph = (r, e, ps) => new THREE.Vector3(r * Math.cos(e) * Math.sin(ps), YD + r * Math.sin(e), r * Math.cos(e) * Math.cos(ps));
  const frame = (e, ps) => {
    const n = new THREE.Vector3(Math.cos(e) * Math.sin(ps), Math.sin(e), Math.cos(e) * Math.cos(ps));
    const tm = new THREE.Vector3(-Math.sin(e) * Math.sin(ps), Math.cos(e), -Math.sin(e) * Math.cos(ps));
    const te = new THREE.Vector3(Math.cos(ps), 0, -Math.sin(ps));
    return [te, tm, n];
  };
  if (!lite) {
    const NM = 28, DPS = Math.PI * 2 / NM, RIB = 0.8, DEEP = 0.8;
    for (let i = 0; i < NM; i++) {
      const ps = i * DPS;
      for (let j = 0; j < 5; j++) {   // meridian ribs
        const e = (E[j] + E[j + 1]) / 2, len = RI * (E[j + 1] - E[j]) + RIB;
        obox('coffer', RIB, len, DEEP, sph(RI - DEEP / 2, e, ps), ...frame(e, ps));
      }
      for (let j = 0; j < 6; j++) {   // rings
        const e = E[j], w = 2 * (RI - DEEP / 2) * Math.cos(e) * Math.sin(DPS / 2);
        obox('coffer', w, RIB, DEEP, sph(RI - DEEP / 2, e, ps + DPS / 2), ...frame(e, ps + DPS / 2));
      }
      for (let j = 0; j < 5; j++) {   // a second, smaller step inside each coffer, and a rosette at its back
        const e0 = E[j] + RIB / 2 / RI, e1 = E[j + 1] - RIB / 2 / RI, em = (e0 + e1) / 2, h = RI * (e1 - e0);
        const half = RI * Math.cos(em) * DPS / 2 - RIB / 2, fw = 0.42;
        for (const s of [-1, 1]) {
          const psx = ps + DPS / 2 + s * (half - fw / 2) / (RI * Math.cos(em));
          obox('coffer', fw, h, 0.4, sph(RI - 0.2, em, psx), ...frame(em, psx));
          const ey = s < 0 ? e0 + fw / 2 / RI : e1 - fw / 2 / RI;
          obox('coffer', 2 * (half - fw) * Math.cos(ey) / Math.cos(em), fw, 0.4, sph(RI - 0.2, ey, ps + DPS / 2), ...frame(ey, ps + DPS / 2));
        }
        if (!ruin) { const g = new THREE.SphereGeometry(0.34, 8, 6); g.scale(1, 1, 0.35);
          put('rosette', g, new THREE.Matrix4().makeBasis(...frame(em, ps + DPS / 2)).setPosition(sph(RI - 0.06, em, ps + DPS / 2))); }
      }
    }
  }
  // the bronze ring of the oculus
  put('bronze', new THREE.CylinderGeometry(4.45, 4.45, 0.9, 64, 1, true), at(0, YD + RI * Math.sin(EOC) + 0.4, 0));
  { const t = new THREE.TorusGeometry(4.45, 0.18, 6, 64); t.rotateX(Math.PI / 2); put('bronze', t, at(0, YD + RI * Math.sin(EOC), 0)); }

  /* ---- outside: the drum, the stepped rings and the dome ---- */
  const YG = ruin ? -0.3 : -1.5;      // the ground: the square has risen since antiquity
  const NORTH = Math.asin(17 / RO);    // the drum is hidden by the intermediate block there
  const lathe = (key, pts, ph0 = 0, len = Math.PI * 2) =>
    put(key, new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), lite ? 64 : 160, ph0, len));
  const drumKey = ruin ? 'brick' : 'stucco';
  lathe(drumKey, [[RO, YG], [RO, 12.0], [RO, 12.0]], Math.PI + NORTH, Math.PI * 2 - 2 * NORTH);
  lathe(drumKey, [[RO, 12.9], [RO, 21.3]], Math.PI + NORTH, Math.PI * 2 - 2 * NORTH);
  lathe(drumKey, [[RO, 22.2], [RO, 23.6]], Math.PI + NORTH, Math.PI * 2 - 2 * NORTH);
  for (const [y0, y1] of [[12.0, 12.9], [21.3, 22.2], [23.6, 24.2]])   // the three cornices
    lathe(ruin ? 'stucco' : 'marble', [[RO, y0], [RO + 0.35, y0 + 0.1], [RO + 0.55, y1 - 0.15], [RO + 0.55, y1], [RO - 0.6, y1]], Math.PI + NORTH, Math.PI * 2 - 2 * NORTH);
  const steps = [[RO - 0.6, 24.2]];
  for (let s = 0; s < 6; s++) { const r = 26.6 - s * 1.15; steps.push([r, 24.2 + s], [r, 25.2 + s]); }
  steps.push([20.85 - 0.6, 30.2]);
  lathe('stucco', steps);
  const dome = [[20.85 - 0.6, 30.2]];
  for (let q = 0; q <= 24; q++) { const r = 20.25 - (20.25 - 5.9) * q / 24, y = YD + Math.sqrt(22.8 ** 2 - r ** 2); dome.push([r, y]); }
  dome.push([4.45, YD + RI * Math.sin(EOC)]);
  lathe('domeskin', dome);

  /* ---- the intermediate block and the portico ---- */
  const BW = 17, YB = 24.2;
  for (const s of [-1, 1]) box(drumKey, BW - 3.7, YB - YG, ZB1 - ZB0, s * (BW + 3.7) / 2, (YB + YG) / 2, (ZB0 + ZB1) / 2);
  box(drumKey, 7.4, YB - YA, ZB1 - ZB0, 0, (YB + YA) / 2, (ZB0 + ZB1) / 2);
  for (const y of [12.45, 21.75]) box(ruin ? 'stucco' : 'marble', BW * 2 + 1.0, 0.9, ZB1 - ZB0 + 0.6, 0, y, (ZB0 + ZB1) / 2 - 0.3);
  // second pediment, on the block above the portico roof
  const pediment = (key, w, h, d, x, y, z) => {
    const tri = new THREE.Shape(); tri.moveTo(-w / 2, 0); tri.lineTo(w / 2, 0); tri.lineTo(0, h); tri.closePath();
    put(key, new THREE.ExtrudeGeometry(tri, {depth: d, bevelEnabled: false, curveSegments: 1}), at(x, y, z));
  };
  const slope = Math.atan2(6.9, BW + 0.4);
  const rakes = (key, w, y, z, d) => { for (const s of [-1, 1]) put(key, new THREE.BoxGeometry(w / 2 / Math.cos(slope) + 0.8, 0.7, d),
    new THREE.Matrix4().makeRotationZ(-s * slope).setPosition(s * w / 4, y + Math.tan(slope) * w / 4 + 0.25, z)); };
  pediment(drumKey, BW * 2, 6.9, ZB1 - ZB0 - 1, 0, YB, ZB0 + 0.2);
  rakes(ruin ? 'stucco' : 'marble', BW * 2 + 0.8, YB, ZB0 + 0.6, 1.6);
  box(ruin ? 'stucco' : 'marble', BW * 2 + 0.8, 0.7, 1.6, 0, YB + 0.1, ZB0 + 0.6);

  // the portico: 8 grey granite columns in front, 2 rows of 4 pink ones behind
  const ZF = -49.5, ZP0 = -51.6, YCOL = 14.15, YENT = 17.0, PH = 6.9;
  box(ruin ? 'marble' : 'marble', BW * 2 + 0.8, -YG, ZB0 - ZP0, 0, YG / 2, (ZP0 + ZB0) / 2);
  if (!ruin) for (let s = 0; s < 5; s++) box('marble', BW * 2 + 0.8, 0.3, 0.8, 0, -1.5 + 0.15 + s * 0.3, ZP0 - 4 + s * 0.8 + 0.4);
  put('pfloor', new THREE.PlaneGeometry(BW * 2 + 0.6, ZB0 - ZP0 - 0.4).rotateX(-Math.PI / 2), at(0, 0.015, (ZP0 + ZB0) / 2));
  const front = i => -15.5 + i * 31 / 7;
  for (let i = 0; i < 8; i++) column(front(i), ZF, 0, YCOL, 0.75, 'granite');
  for (const z of [-44.5, -39.5]) for (const i of [0, 2, 5, 7]) column(front(i), z, 0, YCOL, 0.75, 'granite2');
  // pilasters and the niches of Augustus and Agrippa on the block face
  for (const s of [-1, 1]) {
    box(drumKey, 3.0, 9.5, 0.4, s * 11.1, 4.75, ZB0 - 0.2);
    box('dark', 4.4, 9.2, 0.1, s * 11.1, 4.6, ZB0 - 0.02);
    if (!ruin && !lite) { put('bronze', new THREE.CylinderGeometry(0.55, 0.8, 4.4, 10), at(s * 11.1, 2.2 + 1.2, ZB0 - 1.2));
      put('bronze', new THREE.SphereGeometry(0.45, 10, 8), at(s * 11.1, 6.3, ZB0 - 1.2)); box('marble', 2, 1.2, 2, s * 11.1, 0.6, ZB0 - 1.2); }
  }
  // entablature: architrave and frieze on the columns, the ceiling, the roof
  box(ruin ? 'stucco' : 'marble', BW * 2 + 0.8, YENT - YCOL, 2.0, 0, (YCOL + YENT) / 2, ZF);
  for (const s of [-1, 1]) box(ruin ? 'stucco' : 'marble', 2.0, YENT - YCOL, ZB0 - ZF, s * 15.5, (YCOL + YENT) / 2, (ZF + ZB0) / 2);
  for (const z of [-44.5, -39.5]) for (const x of [-11.07, 11.07]) box('marble', 8.9, 1.6, 1.4, x, YCOL + 0.8, z);
  put(ruin ? 'wood' : 'bronze', new THREE.PlaneGeometry(BW * 2, ZB0 - ZF).rotateX(Math.PI / 2), at(0, YENT - 0.3, (ZF + ZB0) / 2));
  box(ruin ? 'stucco' : 'marble', BW * 2 + 1.6, 0.6, 2.6, 0, YENT + 0.1, ZF - 0.1);
  pediment(ruin ? 'stucco' : 'marble', BW * 2, PH, 1.2, 0, YENT + 0.4, ZF - 0.4);
  rakes(ruin ? 'stucco' : 'marble', BW * 2 + 0.8, YENT + 0.4, ZF - 0.1, 2.2);
  for (const s of [-1, 1]) put('roof', new THREE.BoxGeometry((BW + 0.6) / Math.cos(slope), 0.35, ZB0 - ZF + 1.5),
    new THREE.Matrix4().makeRotationZ(-s * slope).setPosition(s * (BW + 0.6) / 2, YENT + 0.6 + Math.tan(slope) * (BW + 0.6) / 2, (ZF + ZB0) / 2 - 0.4));
  if (!ruin && !lite) {   // a bronze wreath with an eagle in the pediment (as the holes for its fixings suggest)
    const t = new THREE.TorusGeometry(1.6, 0.32, 8, 24); put('bronze', t, at(0, YENT + 3.0, ZF - 1.3));
    put('bronze', new THREE.SphereGeometry(0.6, 8, 6), at(0, YENT + 3.0, ZF - 1.3));
    for (const s of [-1, 1]) put('bronze', new THREE.BoxGeometry(2.4, 0.5, 0.3), new THREE.Matrix4().makeRotationZ(s * 0.35).setPosition(s * 1.6, YENT + 3.4, ZF - 1.3));
  }
  const inscription = !lite && typeof document !== 'undefined';

  /* ---- surroundings ---- */
  if (opts.crowd || opts.surroundings) surroundings();
  function surroundings() {
    const ground = new THREE.PlaneGeometry(3000, 3000); ground.rotateX(-Math.PI / 2); put('paving', ground, at(0, YG, 0));
    const people = (n, inside, region) => {
      for (let q = 0; q < n; q++) {
        let x, z, y = YG;
        if (inside) {
          do { const a = R() * Math.PI * 2, r = Math.sqrt(R()) * (RI - 2.5); x = Math.sin(a) * r; z = Math.cos(a) * r; } while (Math.hypot(x + 2, z + 18.5) < 11);
          y = 0;
        } else { [x, z] = region(); if (z > ZP0 - 0.5) y = 0; }
        const c = R(), key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4', h = 1.5 + R() * 0.2;
        put(key, new THREE.CylinderGeometry(0.17, 0.26, h, 6), at(x, y + h / 2, z));
        put('skin', new THREE.SphereGeometry(0.12, 6, 4), at(x, y + h + 0.13, z));
      }
    };
    const house = (x, z, w, d, h, ry = 0, keys = ['house', 'house2', 'house3'], windows = false) => {
      const key = keys[Math.floor(R() * keys.length)];
      box(key, w, h, d, x, YG + h / 2, z, ry);
      if (lite) return;
      box('tile', w + 0.8, 0.7, d + 0.8, x, YG + h + 0.35, z, ry);
      if (!windows) return;
      for (let f = 0; f * 3.4 + 3 < h - 1.5; f++) {   // windows, one by one, on the four faces
        const y = YG + 3 + f * 3.4 + (f ? 0.8 : 0.4), wh = f ? 1.7 : 2.4;
        for (let t = -w / 2 + 2; t <= w / 2 - 2; t += 3.2) for (const s of [-1, 1]) box('dark', 1.15, wh, 0.2, x + t, y, z + s * d / 2, ry);
        for (let t = -d / 2 + 2; t <= d / 2 - 2; t += 3.2) for (const s of [-1, 1]) box('dark', 0.2, wh, 1.15, x + s * w / 2, y, z + t, ry);
      }
    };
    if (!ruin) {
      // the forecourt: paved, closed by porticoes on both long sides
      put('paving', new THREE.PlaneGeometry(56, 125).rotateX(-Math.PI / 2), at(0, YG + 0.02, -117));
      for (const s of [-1, 1]) {
        box('stucco', 1.2, 10, 125, s * 34, YG + 5, -117);
        for (let z = -58; z > -178; z -= 4.2) column(s * 27.5, z, YG + 0.6, 8.4, 0.38, 'marble', 'marble');
        box('marble', 7.6, 0.6, 125, s * 30.8, YG + 0.3, -117);
        box('marble', 1.6, 1.0, 125, s * 27.5, YG + 9.5, -117);
        put('tile', new THREE.BoxGeometry(8.4, 0.4, 126), new THREE.Matrix4().makeRotationZ(s * 0.2).setPosition(s * 30.9, YG + 10.4, -117));
      }
      box('stucco', 70, 12, 3, 0, YG + 6, -181);
      box('dark', 8, 8, 0.2, 0, YG + 4, -179.4);
      // the Basilica of Neptune behind, the Saepta to the east, houses beyond
      box('stucco', 50, 26, 40, 0, YG + 13, 52); box('tile', 52, 1, 42, 0, YG + 26.5, 52);
      box('stucco', 60, 14, 300, 100, YG + 7, -60); box('tile', 62, 1, 302, 100, YG + 14.5, -60);
      for (let q = 0; q < 420; q++) {
        const x = -420 + R() * 840, z = -480 + R() * 760, w = 14 + R() * 18, d = 12 + R() * 16;
        if (Math.abs(x) < 52 && z > -200 && z < 90 || x > 60 && x < 140 && z > -220 && z < 100) continue;
        house(x, z, w, d, 8 + R() * 10, 0, ['house', 'house2', 'stucco']);
      }
      people(60, false, () => [-24 + R() * 48, -170 + R() * 115]);
      people(10, false, () => [-14 + R() * 28, -50 + R() * 13]);
      people(18, true);
    } else {
      // Piazza della Rotonda: the fountain by della Porta with the obelisk, houses all round, café umbrellas
      const FZ = -92;
      const basin = new THREE.CylinderGeometry(6.2, 6.2, 0.9, 8); put('marble', basin, at(0, YG + 0.45, FZ));
      put('water', new THREE.CylinderGeometry(5.7, 5.7, 0.1, 8), at(0, YG + 0.8, FZ));
      put('marble', new THREE.CylinderGeometry(1.6, 2.4, 3.0, 10), at(0, YG + 1.5, FZ));
      box('marble', 1.9, 2.2, 1.9, 0, YG + 4.1, FZ);
      put('granite2', new THREE.CylinderGeometry(0.42, 0.62, 6.3, 4, 1), at(0, YG + 5.2 + 3.15, FZ, Math.PI / 4));
      put('granite2', new THREE.ConeGeometry(0.42, 0.7, 4), at(0, YG + 11.7, FZ, Math.PI / 4));
      put('bronze', new THREE.SphereGeometry(0.3, 8, 6), at(0, YG + 12.3, FZ));
      // houses: the facades face the square
      const row = (x0, x1, z0, z1, along) => {
        let t = along === 'x' ? x0 : z0; const end = along === 'x' ? x1 : z1;
        while (t < end) { const w = 9 + R() * 9, h = 17 + R() * 9, d = 16;
          if (along === 'x') house(t + w / 2, z0, w, d, h, 0, undefined, true); else house(x0, t + w / 2, d, w, h, 0, undefined, true);
          t += w + 0.2; }
      };
      row(-41, -41, -150, -40, 'z'); row(41, 41, -150, -40, 'z');
      row(-60, 60, -158, -158, 'x');
      row(-46, -46, -36, 90, 'z'); row(46, 46, -36, 90, 'z');
      row(-60, 60, 60, 60, 'x');
      for (let q = 0; q < 520; q++) {
        const x = -440 + R() * 880, z = -520 + R() * 840, w = 16 + R() * 16, d = 14 + R() * 16;
        if (Math.abs(x) < 72 && z > -185 && z < 90) continue;
        house(x, z, w, d, 15 + R() * 12, (R() - 0.5) * 0.3);
      }
      for (let q = 0; q < 34; q++) {
        const s = q % 2 ? 1 : -1, x = s * (26 + R() * 4), z = -60 - R() * 85;
        put('wood', new THREE.CylinderGeometry(0.05, 0.05, 2.5, 5), at(x, YG + 1.25, z));
        put('umbrella', new THREE.ConeGeometry(1.7, 0.6, 8), at(x, YG + 2.6, z));
      }
      people(330, false, () => { let x, z; do { x = -30 + R() * 60; z = -150 + R() * 100; } while (Math.hypot(x, z - FZ) < 7.5); return [x, z]; });
      people(40, false, () => [-16 + R() * 32, -50 + R() * 13]);
      people(50, true);
      // the rope around the middle of the floor
      for (let q = 0; q < 16; q++) { const a = q * Math.PI / 8; put('bronze', new THREE.CylinderGeometry(0.05, 0.05, 0.9, 5), at(Math.sin(a) * 5, 0.45, Math.cos(a) * 5)); }
    }
  }

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const gilt = key === 'gold' || key === 'bronze' || (!ruin && (key === 'domeskin' || key === 'roof'));
    const mat = new THREE.MeshStandardMaterial({color: C[key],
      roughness: gilt ? 0.38 : key === 'domeskin' ? 0.55 : key === 'water' ? 0.15 : ['granite', 'granite2', 'porphyry', 'giallo', 'pfloor'].includes(key) ? 0.45 : 0.85,
      metalness: gilt ? 0.75 : key === 'domeskin' ? 0.35 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'water', 'pfloor'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  if (inscription) {   // M·AGRIPPA·L·F·COS·TERTIVM·FECIT on the frieze, in bronze letters
    const cv = document.createElement('canvas'); cv.width = 2048; cv.height = 96; const cx = cv.getContext('2d');
    cx.fillStyle = ruin ? '#3a2e22' : '#c99a40'; cx.font = 'bold 74px serif'; cx.textAlign = 'center'; cx.textBaseline = 'middle';
    cx.fillText('M · AGRIPPA · L · F · COS · TERTIVM · FECIT', 1024, 50);
    const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(28, 1.3), new THREE.MeshStandardMaterial({map: tex, transparent: true, alphaTest: 0.3,
      metalness: ruin ? 0.3 : 0.7, roughness: 0.4, side: THREE.DoubleSide}));
    m.rotation.y = Math.PI; m.position.set(0, (YCOL + YENT) / 2 + 0.35, ZF - 1.02); m.name = 'inscription';
    group.add(m);
  }
  return group;
}
