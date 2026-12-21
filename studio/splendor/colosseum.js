/* Procedural model of the Colosseum (Flavian Amphitheatre), in metres, y up, north = -z.
   build('splendor') is the building as finished around 80 AD; build('today') is the present ruin,
   made from the same parts so both renders line up. Sizes follow the published survey figures:
   outer ellipse 189 x 156 m, arena 87 x 55 m, facade 48 m in three arcades of 80 bays and an attic. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

const A = 94.5, B = 78, BAYS = 80;
const LEVELS = [0, 10.5, 22.2, 33.6];   // bottom of each arcade tier and of the attic
const ATTIC_TOP = 46.4, CORNICE_TOP = 48.4;
const ARENA_OFF = -51;                    // arena edge: 43.5 x 27 m semi-axes

export const COLORS = {
  splendor: {p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68, stone: 0xead8b4, stone2: 0xdccdae, marble: 0xf4f1ea, dark: 0x4a4038, brick: 0xb07a5c, sand: 0xdcc28e,
    bronze: 0xb98a3c, sailA: 0xf1e6cc, sailB: 0xa83a2c, wood: 0x8a6440, ground: 0x9ba47a, paving: 0xd8cfbb, pit: 0x3d342c,
    road: 0x8f8570, water: 0x6f9fb0, leaf: 0x4f6234, bark: 0x5b4534, house: 0xdcc39a, house2: 0xcf9a66, roof: 0xa65a3c},
  today: {stone: 0xc4b9a4, stone2: 0xb3a892, marble: 0xd2ccc0, dark: 0x6e6152, brick: 0xa38c78, sand: 0xc8b58f,
    bronze: 0x7d6a4a, sailA: 0, sailB: 0, wood: 0x8a7458, ground: 0x9a9b82, paving: 0xbdb7aa, pit: 0x7f6c58,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68,
    road: 0x58554f, leaf: 0x46592e, bark: 0x5b4534, house: 0xd8b88a, house2: 0xc98f5e, roof: 0xa8553a}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }
const T = i => (i / BAYS) * Math.PI * 2;
function E(off, t, y = 0) { return new THREE.Vector3((A + off) * Math.cos(t), y, (B + off) * Math.sin(t)); }
function outward(t) { return new THREE.Vector3(Math.cos(t) / A, 0, Math.sin(t) / B).normalize(); }

/* Frame on the chord between bays i and i+1 at offset off: local x along the chord, y up, z outward. */
function chordFrame(off, i, y0 = 0) {
  const t0 = T(i), t1 = T(i + 1);
  let p0 = E(off, t0), p1 = E(off, t1);
  let x = p1.clone().sub(p0); const L = x.length(); x.normalize();
  let z = new THREE.Vector3().crossVectors(x, new THREE.Vector3(0, 1, 0));
  if (z.dot(outward((t0 + t1) / 2)) < 0) { x.negate(); z.negate(); [p0, p1] = [p1, p0]; }
  const m = new THREE.Matrix4().makeBasis(x, new THREE.Vector3(0, 1, 0), z);
  m.setPosition(p0.x, y0, p0.z);
  return {m, L, x, z, p0, p1, mid: p0.clone().add(p1).multiplyScalar(0.5)};
}

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(7), lite = !!opts.lite;
  const RING = lite ? BAYS : BAYS * 2;
  const buckets = {};
  const put = (key, geo, matrix) => {
    if (matrix) geo.applyMatrix4(matrix);
    geo = geo.index ? geo.toNonIndexed() : geo;
    geo.deleteAttribute('uv');
    if (!geo.attributes.normal) geo.computeVertexNormals();
    (buckets[key] = buckets[key] || []).push(geo);
  };
  const box = (key, w, h, d, matrix) => put(key, new THREE.BoxGeometry(w, h, d), matrix);
  const local = (frame, x, y, z) => new THREE.Matrix4().makeTranslation(x, y, z).premultiply(frame.m);
  // Is bay i standing? Today only the north side keeps its outer ring (about 31 bays).
  const northAt = t => Math.abs(((t + Math.PI / 2 + Math.PI * 3) % (Math.PI * 2)) - Math.PI) < 1.2;
  const outerStands = i => !ruin || northAt(T(i + 0.5));
  const standsAt = t => !ruin || northAt(t);

  /* An arcade panel: a wall of width L and height h with a round-headed opening reaching the floor. */
  function arch(L, h, ow, spring, seg = lite ? 6 : 10) {
    const s = new THREE.Shape(), l = (L - ow) / 2, r = ow / 2;
    s.moveTo(0, 0); s.lineTo(l, 0); s.lineTo(l, spring);
    for (let k = 1; k < seg; k++) { const a = Math.PI - (k / seg) * Math.PI; s.lineTo(l + r + r * Math.cos(a), spring + r * Math.sin(a)); }
    s.lineTo(l + ow, spring); s.lineTo(l + ow, 0); s.lineTo(L, 0); s.lineTo(L, h); s.lineTo(0, h); s.closePath();
    return s;
  }
  function panel(key, shape, depth, matrix) {
    const g = new THREE.ExtrudeGeometry(shape, {depth, bevelEnabled: false, curveSegments: 4});
    g.translate(0, 0, -depth);
    put(key, g, matrix);
  }

  /* ---- outer facade: three orders (Tuscan, Ionic, Corinthian) and the attic ---- */
  const orders = [{h: 10.5, ow: 4.2, spring: 6.3, col: 0.62}, {h: 11.7, ow: 4.2, spring: 6.4, col: 0.56}, {h: 11.4, ow: 4.2, spring: 6.2, col: 0.52}];
  for (let i = 0; i < BAYS; i++) {
    if (!outerStands(i)) continue;
    orders.forEach((o, k) => {
      const y0 = LEVELS[k], f = chordFrame(0, i, y0), ent = 1.5;
      panel('stone', arch(f.L, o.h - ent, o.ow, o.spring), 2.4, f.m);
      box('stone2', f.L + 0.35, ent, 1.1, local(f, f.L / 2, o.h - ent / 2, 0.15));            // entablature
      box('stone', f.L + 0.35, 0.35, 1.5, local(f, f.L / 2, o.h - 0.2, 0.3));                  // cornice lip
      // the pier between this bay and the previous one carries a half column
      const colH = o.h - ent - 0.9;
      put('stone2', new THREE.CylinderGeometry(o.col, o.col * 1.05, colH, lite ? 6 : 10, 1, true), local(f, 0, 0.6 + colH / 2, 0.1));
      box('stone2', o.col * 2.6, 0.6, 1.2, local(f, 0, 0.3, 0.1));                             // base
      box('stone2', o.col * (k === 0 ? 2.4 : 2.9), 0.55, 1.3, local(f, 0, 0.6 + colH + 0.25, 0.12));  // capital
      if (k > 0) box('stone2', f.L - 0.2, 1.1, 0.5, local(f, f.L / 2, 0.55, 0.0));               // parapet of upper arcades
      if (!ruin && k > 0) {                                                                         // statues in the upper arches
        const sx = f.L / 2;
        box('marble', 1.3, 1.0, 1.0, local(f, sx, 1.6, -0.9));
        put('marble', new THREE.CylinderGeometry(0.42, 0.5, 2.5, lite ? 5 : 8, 1, true), local(f, sx, 3.35, -0.9));
        put('marble', new THREE.SphereGeometry(0.3, lite ? 5 : 8, lite ? 3 : 6), local(f, sx, 4.85, -0.9));
      }
    });
    // attic: solid wall with pilasters; windows in alternate bays, bronze shields in the others
    const f = chordFrame(0, i, LEVELS[3]), h = ATTIC_TOP - LEVELS[3];
    const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(f.L, 0); s.lineTo(f.L, h); s.lineTo(0, h); s.closePath();
    if (i % 2 === 0) { const w = new THREE.Path(); const x0 = f.L / 2 - 0.8; w.moveTo(x0, 4.2); w.lineTo(x0 + 1.6, 4.2); w.lineTo(x0 + 1.6, 6.6); w.lineTo(x0, 6.6); w.closePath(); s.holes.push(w); }
    panel('stone', s, 2.4, f.m);
    box('stone2', 0.95, h, 0.35, local(f, 0, h / 2, 0.15));
    box('stone2', f.L + 0.4, 2.0, 1.4, local(f, f.L / 2, h + 1.0, 0.25));                       // crowning cornice
    if (i % 2 === 1 && !ruin) put('bronze', new THREE.CylinderGeometry(1.05, 1.05, 0.25, lite ? 8 : 14).rotateX(Math.PI / 2), local(f, f.L / 2, 5.4, 0.15));
    for (const cx of [0.25, 0.5, 0.75]) {                                                         // corbels for the awning masts
      box('stone2', 0.55, 0.5, 0.8, local(f, f.L * cx, 8.8, 0.4));
      if (!ruin) put('wood', new THREE.CylinderGeometry(0.2, 0.24, 13, lite ? 3 : 6, 1, true), local(f, f.L * cx, 14.5, 0.55));
    }
  }

  /* ---- today: buttresses at both ends of the standing outer wall ---- */
  if (ruin) {
    for (let i = 0; i < BAYS; i++) {
      if (outerStands(i) && !outerStands(i + 1) || outerStands(i) && !outerStands(i - 1)) {
        const end = outerStands(i + 1) ? i : i + 1, f = chordFrame(0, end, 0);
        const tri = new THREE.Shape(); tri.moveTo(0, 0); tri.lineTo(14, 0); tri.lineTo(0, CORNICE_TOP - 2); tri.closePath();
        const g = new THREE.ExtrudeGeometry(tri, {depth: 6, bevelEnabled: false}); g.translate(0, 0, -6);
        const flip = outerStands(i + 1) ? new THREE.Matrix4().makeScale(-1, 1, 1) : new THREE.Matrix4().makeTranslation(f.L, 0, 0);
        put('brick', g, flip.premultiply(f.m));
      }
    }
  }

  /* ---- second ring of arcades and the dark corridors behind the arches ---- */
  for (let i = 0; i < BAYS; i++) {
    const stands = outerStands(i);
    const tiers = ruin && !stands ? (R() < 0.55 ? 2 : 3) : 3;
    for (let k = 0; k < tiers; k++) {
      const y0 = LEVELS[k], f = chordFrame(-5.6, i, y0);
      let h = LEVELS[k + 1] - y0;
      if (ruin && !stands && k === tiers - 1) h = h * (0.45 + R() * 0.55);
      if (h < 7.5) { box(ruin && !stands ? 'brick' : 'stone', f.L, h, 2.0, local(f, f.L / 2, h / 2, -1)); continue; }
      panel(ruin && !stands ? 'brick' : 'stone', arch(f.L, h, 3.8, Math.min(6, h - 2.6)), 2.0, f.m);
    }
    if (ruin && !stands) {   // stumps of the radial walls between the two rings
      const t = T(i), p = E(-3, t), n = outward(t), hh = 3 + R() * 9;
      const m = new THREE.Matrix4().makeBasis(n, new THREE.Vector3(0, 1, 0), new THREE.Vector3().crossVectors(n, new THREE.Vector3(0, 1, 0)));
      m.setPosition(p.x, hh / 2, p.z);
      box('brick', 5.4, hh, 0.9, m);
    }
  }
  /* face: which side is seen. 'auto' turns flat strips up and walls toward the arena; 'both' adds back faces
     (Quick Look in iOS draws one side of each face only). */
  const ringStrip = (key, off0, off1, y0, y1, seg = RING, from = 0, to = 1, only = null, face = 'auto') => {
    const pos = [];
    const tri = (p, q, r) => {
      const n = new THREE.Vector3().crossVectors(q.clone().sub(p), r.clone().sub(p));
      let want;
      if (face === 'out') want = new THREE.Vector3(p.x, 0, p.z);
      else if (face === 'in') want = new THREE.Vector3(-p.x, 0, -p.z);
      else if (Math.abs(n.y) > 0.3 * n.length() || face === 'both') want = new THREE.Vector3(0, 1, 0);
      else want = new THREE.Vector3(-p.x, 0, -p.z);
      if (n.dot(want) < 0) [q, r] = [r, q];
      pos.push(p.x, p.y, p.z, q.x, q.y, q.z, r.x, r.y, r.z);
      if (face === 'both') pos.push(p.x, p.y, p.z, r.x, r.y, r.z, q.x, q.y, q.z);
    };
    for (let k = 0; k < seg; k++) {
      const t0 = (from + (to - from) * k / seg) * Math.PI * 2, t1 = (from + (to - from) * (k + 1) / seg) * Math.PI * 2;
      if (only && !only((t0 + t1) / 2)) continue;
      const a = E(off0, t0, y0), b = E(off0, t1, y0), c = E(off1, t1, y1), d = E(off1, t0, y1);
      tri(a, c, b); tri(a, d, c);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
    put(key, g);
  };
  // corridor floors and ceilings seen through the arches
  for (const y of LEVELS.slice(1)) ringStrip('dark', -0.5, -6.5, y, y, RING, 0, 1, standsAt, 'both');
  ringStrip('dark', -7.4, -7.4, 0, LEVELS[3], RING, 0, 1, standsAt, 'out');               // back wall of the corridors

  /* A person: body and head; seated in the stands, standing outside. */
  function person(x, y, z, c, standing) {
    const h = standing ? 1.25 : 0.78, key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4';
    put(key, new THREE.CylinderGeometry(0.16, 0.25, h, 6), new THREE.Matrix4().makeTranslation(x, y + h / 2, z));
    put('skin', new THREE.SphereGeometry(0.12, 6, 4), new THREE.Matrix4().makeTranslation(x, y + h + 0.13, z));
  }

  /* ---- seating (cavea) ---- */
  const rows = lite ? 16 : 30, inner = ARENA_OFF, outer = -6.5, yStart = 4.2, yEnd = 37.5;
  const dh = (outer - inner) / rows, dv = (yEnd - yStart) / rows;
  for (let k = 0; k < rows; k++) {
    const o = inner + k * dh, y = yStart + k * dv;
    const zone = k < rows / 15 ? 'marble' : k < rows * 0.73 ? 'stone' : 'wood';
    if (ruin) continue;
    const balteus = lite ? (k === 1 || k === 6 || k === 12) : (k === 2 || k === 12 || k === 22);
    ringStrip(balteus ? 'marble' : zone, o, o, y, y + dv + (balteus ? 0.9 : 0));
    ringStrip(zone, o, o + dh, y + dv + (balteus ? 0.9 : 0), y + dv + (balteus ? 0.9 : 0));
  }
  if (!ruin && opts.crowd) {   // spectators, for the pictures only (not in the AR model)
    for (let k = 1; k < rows; k++) {
      const o = inner + (k + 0.45) * dh, y = yStart + (k + 1) * dv + 0.55;
      const n = Math.round(420 * (A + o) / A);
      for (let q = 0; q < n; q++) {
        if (R() < 0.18) continue;
        const t = (q + R() * 0.6) / n * Math.PI * 2, p = E(o, t, y);
        person(p.x, y - 0.55, p.z, R(), false);
      }
    }
  }
  if (ruin) {
    // today the seats are gone: what is left is the brick and tufa skeleton that carried them,
    // radial walls and broken concentric corridors over a rubble slope
    ringStrip('pit', inner, outer, yStart - 2, yEnd * 0.55);
    for (let i = 0; i < BAYS; i++) {
      const t = T(i), n = outward(t), north = northAt(t);
      const o0 = inner + 2, o1 = north ? outer : -8;
      const p0 = E(o0, t), p1 = E(o1, t);
      const len = p1.clone().sub(p0).length(), mid = p0.clone().add(p1).multiplyScalar(0.5);
      const top0 = yStart + 1, top1 = (north ? yEnd - 4 : 18 + R() * 10) - R() * 6;
      const wall = new THREE.Shape(); wall.moveTo(-len / 2, 0); wall.lineTo(len / 2, 0); wall.lineTo(len / 2, top1);
      for (let q = 1; q < 5; q++) { const x = len / 2 - (q / 5) * len; wall.lineTo(x, top1 + (top0 - top1) * (q / 5) - R() * 3); }
      wall.lineTo(-len / 2, top0); wall.closePath();
      const g = new THREE.ExtrudeGeometry(wall, {depth: 1.1, bevelEnabled: false}); g.translate(0, 0, -0.55);
      const m = new THREE.Matrix4().makeBasis(n, new THREE.Vector3(0, 1, 0), new THREE.Vector3().crossVectors(n, new THREE.Vector3(0, 1, 0)));
      m.setPosition(mid.x, 0, mid.z);
      put(i % 4 ? 'brick' : 'stone2', g, m);
    }
    for (const [o, y0, h] of [[-44, 0, 9], [-36, 0, 15], [-26, 0, 22], [-16, 0, 27]]) {
      for (let k = 0; k < 16; k++) {
        if (R() < 0.35) continue;
        const from = k / 16 + R() * 0.02, to = (k + 1) / 16 - R() * 0.02;
        ringStrip('brick', o, o, y0, h * (0.6 + R() * 0.4), 6, from, to);
      }
    }
    // a few rows of seats rebuilt in the 20th century, on the east side
    for (let k = 2; k < 9; k++) { const o = inner + k * dh, y = yStart + k * dv;
      ringStrip('marble', o, o, y, y + dv, 12, -0.08, 0.06); ringStrip('marble', o, o + dh, y + dv, y + dv, 12, -0.08, 0.06); }
  }
  // inner face of the outer wall above the seats, and the portico on top
  ringStrip('stone2', outer, outer, yEnd, ATTIC_TOP, RING, 0, 1, standsAt);
  if (!ruin) {
    for (let i = 0; i < BAYS; i++) {
      const p = E(-9, T(i));
      put('marble', new THREE.CylinderGeometry(0.4, 0.45, 8.4, lite ? 5 : 8, 1, true), new THREE.Matrix4().makeTranslation(p.x, yEnd + 4.2, p.z));
    }
    ringStrip('wood', -10, -6.5, yEnd + 8.4, yEnd + 8.9, RING, 0, 1, null, 'both');
  } else {
    // today the north side keeps the top of the wall, the south side ends at the second ring
  }

  /* ---- podium, arena and the underground (hypogeum) ---- */
  ringStrip('marble', inner, inner, 0, yStart + 0.2);
  ringStrip('marble', inner, inner - 0.2, yStart + 0.2, yStart + 1.2);
  const disc = (key, off, y) => {
    const s = new THREE.Shape(); s.absellipse(0, 0, A + off, B + off, 0, Math.PI * 2, false, 0);
    const g = new THREE.ShapeGeometry(s, lite ? 40 : 64); g.rotateX(-Math.PI / 2); g.translate(0, y, 0); put(key, g);
  };
  if (!ruin) disc('sand', inner, 0.05);
  else {
    disc('pit', inner, -6);
    ringStrip('brick', inner, inner, -6, 0);
    const a = A + inner, b = B + inner;
    for (let z = -b + 3; z < b - 2; z += 3.2) {               // long walls of the hypogeum
      const half = a * Math.sqrt(Math.max(0, 1 - (z * z) / (b * b))) - 1;
      if (half < 4 || Math.abs(z) < 2) continue;
      const hw = 2.5 + R() * 2.5; box('brick', half * 2, hw, 0.8, new THREE.Matrix4().makeTranslation(0, -6 + hw / 2, z));
    }
    box('brick', a * 2 - 2, 5, 0.8, new THREE.Matrix4().makeTranslation(0, -3.5, -1.6));
    box('brick', a * 2 - 2, 5, 0.8, new THREE.Matrix4().makeTranslation(0, -3.5, 1.6));
    for (let x = -a + 8; x < a - 8; x += 9) box('brick', 0.8, 3 + R() * 1.5, b * 1.6, new THREE.Matrix4().makeTranslation(x, -4.2, 0));
    // the rebuilt stage over the east end
    const s = new THREE.Shape(); s.absellipse(0, 0, a, b, -0.55, 0.55, false, 0); s.lineTo(a * 0.62, 0);
    const g = new THREE.ShapeGeometry(s, 24); g.rotateX(-Math.PI / 2); g.translate(0, 0.1, 0); put('wood', g);
  }

  /* ---- ground ---- */
  ringStrip('paving', 0.3, 18, 0, 0, 80);
  const gs = new THREE.Shape(); gs.moveTo(-700, -700); gs.lineTo(700, -700); gs.lineTo(700, 700); gs.lineTo(-700, 700); gs.closePath();
  const hole = new THREE.Path(); hole.absellipse(0, 0, A + ARENA_OFF, B + ARENA_OFF, 0, Math.PI * 2, true, 0); gs.holes.push(hole);
  const ground = new THREE.ShapeGeometry(gs, 64); ground.rotateX(-Math.PI / 2); ground.translate(0, -0.05, 0);
  put('ground', ground);   // open over the arena, so the underground can be seen today

  if (opts.surroundings) surroundings();

  /* ---- the awning (velarium), in alternating stripes ---- */
  if (!ruin) {
    const segs = BAYS;
    for (let k = 0; k < segs; k++) {
      const from = k / segs, to = (k + 1) / segs;
      ringStrip(k % 2 ? 'sailA' : 'sailB', 1.0, -20, CORNICE_TOP + 4.5, CORNICE_TOP - 4, 1, from, to, null, 'both');
    }
  }

  /* ---- the neighbourhood, for the pictures: today the Arch of Constantine (AD 315), roads and pines;
     in AD 80 the Colossus of Nero and the Meta Sudans fountain. ---- */
  function surroundings() {
    const at = (x, y, z, ry = 0) => new THREE.Matrix4().makeRotationY(ry).setPosition(x, y, z);
    const flat = (key, x0, z0, x1, z1, w, y = 0.03) => {
      const dx = x1 - x0, dz = z1 - z0, len = Math.hypot(dx, dz);
      const g = new THREE.PlaneGeometry(len, w); g.rotateX(-Math.PI / 2);
      put(key, g, at((x0 + x1) / 2, y, (z0 + z1) / 2, -Math.atan2(dz, dx)));
    };
    ringStrip('paving', 18, ruin ? 34 : 48, 0.01, 0.01, 80);
    if (ruin) {
      flat('road', -110, -70, -700, -330, 24);   // Via dei Fori Imperiali
      flat('road', -112, 125, -150, 700, 18);    // Via di San Gregorio
      flat('road', 105, -35, 700, -120, 18);     // Via Labicana
      flat('road', 70, 70, 520, 520, 14);        // Via di San Giovanni in Laterano
      // Arch of Constantine
      const ax = -112, az = 118, wA = 25.9, hA = 21, dA = 7.4;
      const s = new THREE.Shape(); s.moveTo(-wA / 2, 0);
      const opening = (cx, w, h) => { s.lineTo(cx - w / 2, 0); s.lineTo(cx - w / 2, h - w / 2);
        for (let k = 1; k < 8; k++) { const a = Math.PI - k / 8 * Math.PI; s.lineTo(cx + w / 2 * Math.cos(a), h - w / 2 + w / 2 * Math.sin(a)); }
        s.lineTo(cx + w / 2, h - w / 2); s.lineTo(cx + w / 2, 0); };
      opening(-8.2, 3.4, 7.4); opening(0, 6.5, 11.5); opening(8.2, 3.4, 7.4);
      s.lineTo(wA / 2, 0); s.lineTo(wA / 2, 15); s.lineTo(-wA / 2, 15); s.closePath();
      const g = new THREE.ExtrudeGeometry(s, {depth: dA, bevelEnabled: false}); g.translate(0, 0, -dA / 2);
      put('marble', g, at(ax, 0, az));
      box('marble', wA + 0.6, 1.0, dA + 0.8, at(ax, 15.3, az));
      box('stone', wA, hA - 15.8, dA, at(ax, 15.8 + (hA - 15.8) / 2, az));
      for (const side of [-1, 1]) for (const cx of [-11.2, -5.0, 5.0, 11.2]) {
        box('marble', 1.6, 3.6, 1.6, at(ax + cx, 1.8, az + side * (dA / 2 + 0.9)));
        put('marble', new THREE.CylinderGeometry(0.42, 0.46, 9.6, 10), at(ax + cx, 3.6 + 4.8, az + side * (dA / 2 + 0.9)));
        box('marble', 1.4, 1.2, 1.4, at(ax + cx, 15.1 + 0.6, az + side * (dA / 2 + 0.9)));
        put('marble', new THREE.CylinderGeometry(0.3, 0.4, 2.4, 8), at(ax + cx, 17.5, az + side * (dA / 2 + 0.9)));
        put('marble', new THREE.SphereGeometry(0.28, 8, 6), at(ax + cx, 18.95, az + side * (dA / 2 + 0.9)));
      }
      // what is left of the Meta Sudans is only its outline on the ground
      put('brick', new THREE.CylinderGeometry(8.5, 8.5, 0.5, 32), at(-86, 0.25, 92));
    } else {
      flat('paving', -110, -70, -700, -330, 30);  // the street towards the Forum
      flat('paving', -112, 125, -150, 700, 22);
      // Colossus of Nero, remade as the Sun god: a 30 m bronze on a high base
      const cx = -118, cz = -52;
      box('stone', 15, 7, 15, at(cx, 3.5, cz)); box('marble', 16.5, 1.2, 16.5, at(cx, 7.6, cz));
      put('bronze', new THREE.CylinderGeometry(1.2, 1.5, 13, 10), at(cx - 1.3, 8.2 + 6.5, cz));
      put('bronze', new THREE.CylinderGeometry(1.2, 1.5, 13, 10), at(cx + 1.3, 8.2 + 6.5, cz));
      put('bronze', new THREE.CylinderGeometry(2.5, 2.1, 10, 12), at(cx, 21.2 + 5, cz));
      put('bronze', new THREE.SphereGeometry(1.9, 12, 10), at(cx, 33.2, cz));
      put('bronze', new THREE.CylinderGeometry(0.55, 0.6, 9, 8).rotateZ(-0.5), at(cx + 4.4, 33.5, cz));
      put('bronze', new THREE.CylinderGeometry(0.55, 0.6, 9, 8).rotateZ(0.15), at(cx - 3.1, 26.5, cz));
      for (let k = 0; k < 7; k++) { const a = (k / 6 - 0.5) * 2.4;
        put('bronze', new THREE.CylinderGeometry(0.1, 0.25, 3.4, 5), new THREE.Matrix4().makeRotationZ(a).setPosition(cx + Math.sin(-a) * 2.6, 33.2 + Math.cos(a) * 2.6, cz)); }
      // Meta Sudans: a cone of brick faced in marble, water running down into a round basin
      const mx = -86, mz = 92;
      put('marble', new THREE.CylinderGeometry(8.5, 8.5, 1.1, 32, 1, true), at(mx, 0.55, mz));
      const water = new THREE.CircleGeometry(8.4, 32); water.rotateX(-Math.PI / 2); put('water', water, at(mx, 0.8, mz));
      put('stone', new THREE.CylinderGeometry(1.6, 4.6, 17, 24), at(mx, 8.5, mz));
      put('bronze', new THREE.SphereGeometry(1.2, 10, 8), at(mx, 17.6, mz));
      // Ludus Magnus, the gladiators' school with its own small arena
      const lx = 165, lz = -40;
      for (const [w, d, ox, oz] of [[110, 8, 0, -37], [110, 8, 0, 37], [8, 66, -51, 0], [8, 66, 51, 0]])
        box('house', w, 12, d, at(lx + ox, 6, lz + oz));
      const sa = new THREE.Shape(); sa.absellipse(0, 0, 31, 21, 0, Math.PI * 2, false, 0);
      const sg = new THREE.ShapeGeometry(sa, 32); sg.rotateX(-Math.PI / 2); put('sand', sg, at(lx, 0.06, lz));
    }
    // trees on the Palatine, the Caelian and the Oppian hills
    for (const [x0, z0, x1, z1, n] of [[-330, 150, -150, 420, 38], [110, -330, 330, -130, 30], [130, 140, 330, 360, 26], [-300, -330, -150, -150, 14], [150, 60, 260, 140, 10]]) {
      for (let q = 0; q < n * (ruin ? 1 : 0.7); q++) {
        const x = x0 + R() * (x1 - x0), z = z0 + R() * (z1 - z0), h = 9 + R() * 7, pine = R() < 0.6;
        put('bark', new THREE.CylinderGeometry(0.3, 0.45, h, 5), at(x, h / 2, z));
        const crown = new THREE.SphereGeometry(pine ? 6.5 : 4.8, 10, 6); crown.scale(1, pine ? 0.42 : 0.9, 1);
        put('leaf', crown, at(x, h + (pine ? 1.2 : 2.8), z));
      }
    }
    // the city around: blocks of houses with tiled roofs
    const near = (x, z, cx, cz, r) => Math.hypot(x - cx, z - cz) < r;
    for (let q = 0; q < 1100; q++) {
      const a = R() * Math.PI * 2, r = 150 + R() * 750, x = Math.cos(a) * r, z = Math.sin(a) * r;
      if ((x / A) ** 2 + (z / B) ** 2 < 2.9) continue;                                                     // the square around
      if (z > 120 && x > -230 && x < 140) continue;                                                        // open view from the south
      if ((x < -140 && z > 120 && x > -360) || (x > 100 && z < -130 && x < 360 && z > -360)) continue;     // hills kept green
      if (Math.abs((z + 70) - (x + 110) * 0.46) < 26 && x < -90) continue;                                 // the avenue to the Forum
      if (x > 100 && Math.abs(z - (-35 - (x - 105) * 0.143)) < 20) continue;                               // Via Labicana
      if (near(x, z, -118, -52, 40) || near(x, z, 165, -40, 80)) continue;
      const w = 18 + R() * 22, d = 14 + R() * 20, h = (ruin ? 14 : 9) + R() * (ruin ? 14 : 10), ry = R() * 0.6;
      box(R() < 0.5 ? 'house' : 'house2', w, h, d, at(x, h / 2, z, ry));
      box('roof', w + 0.6, 1.2, d + 0.6, at(x, h + 0.6, z, ry));
    }
    // people walking around
    for (let q = 0; q < 420; q++) {
      const t = R() * Math.PI * 2, o = 2 + R() * (ruin ? 30 : 44), p = E(o, t);
      person(p.x, 0, p.z, R(), true);
    }
  }

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: key === 'bronze' ? 0.45 : 0.92,
      metalness: key === 'bronze' ? 0.6 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'road', 'water', 'sailA', 'sailB'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
