/* Procedural model of the Roman Forum, in metres, y up. Simplified plan with the long axis of the square
   along x: the Capitol to the west (-x), the Velia and the Arch of Titus to the east, the Curia and the
   Basilica Aemilia to the north (-z), the Basilica Julia, the Temple of Castor and the Palatine to the south.
   build('splendor') is the Forum around AD 320, when the Basilica of Maxentius had just been finished;
   build('today') is the excavated ruin, with the Palazzo Senatorio on the Capitol and the churches. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {marble: 0xf2ece0, stone: 0xe3d9c4, tuff: 0xbcab8a, brick: 0xb48466, stucco: 0xeee7d9, rubble: 0x9c8f7c,
    ground: 0xa89f80, paving: 0xdcd3c2, basalt: 0x77736d, tile: 0xb4643f, bronze: 0xb98a3c, gold: 0xd6aa48, dark: 0x2a2622,
    giallo: 0xe0bd72, porphyry: 0x7c2f2c, granite: 0x8e9094, granite2: 0xbb867c, leaf: 0x56663a, bark: 0x5b4534, road: 0x5a5856, base: 0xcfc3a8,
    house: 0xe6dcc8, house2: 0xd9c7a6, house3: 0xe2cfa4, p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68},
  today: {marble: 0xded5c4, stone: 0xd2c6ae, tuff: 0xa8987a, brick: 0xae8263, stucco: 0xe6cfa0, rubble: 0x9a8c78,
    ground: 0xa69c7c, paving: 0xcfc5b4, basalt: 0x6a6662, tile: 0xae6644, bronze: 0x6f5a3e, gold: 0xb8954a, dark: 0x2a2622,
    giallo: 0xd8b878, porphyry: 0x6e3230, granite: 0x80838a, granite2: 0xa27c72, leaf: 0x4f6234, bark: 0x5b4534, road: 0x5a5856, base: 0xc4b79a,
    house: 0xe3b36e, house2: 0xd68c5c, house3: 0xead8a8, p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, skin: 0xb88a68}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }
const sstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

/* height of the ground: the Capitol to the west, the Palatine to the south, the Velia to the east,
   and today the modern street level to the north */
export function ground(x, z, ruin) {
  const cap = 26 * sstep(-98, -128, x) * (1 - sstep(70, 120, z)) * (1 - sstep(-110, -160, z));
  const pal = 32 * sstep(64, 92, z) * sstep(-120, -70, x) * (1 - sstep(260, 320, x));
  const vel = 7 * sstep(180, 260, x) * (1 - sstep(40, 90, z));
  const north = ruin ? 9 * sstep(-72, -88, z) * sstep(-140, -100, x) : 0;
  return Math.max(cap, pal, vel, north);
}

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(5), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const I = M4();
  const fgeo = (F, key, geo, x, y, z, ry = 0) => put(key, geo, F.clone().multiply(T(x, y, z, ry)));
  const fbox = (F, key, w, h, d, x, y, z, ry = 0) => fgeo(F, key, new THREE.BoxGeometry(w, h, d), x, y, z, ry);
  const seg = lite ? 8 : 14;

  /* ---- building blocks ---- */
  function column(F, x, z, y0, h, r, shaft = 'marble', cap = 'marble', broken = 1) {
    const base = h * 0.05, capH = h * 0.11, sh = (h - base - capH) * broken;
    fgeo(F, cap, new THREE.CylinderGeometry(r * 1.3, r * 1.38, base, seg), x, y0 + base / 2, z);
    fgeo(F, shaft, new THREE.CylinderGeometry(r * 0.86, r, sh, seg, 1, true), x, y0 + base + sh / 2, z);
    if (broken < 1) return;
    fgeo(F, cap, new THREE.CylinderGeometry(r * 1.3, r * 0.88, capH * 0.8, seg), x, y0 + base + sh + capH * 0.4, z);
    fbox(F, cap, r * 2.8, capH * 0.2, r * 2.8, x, y0 + h - capH * 0.1, z);
  }
  // an arched opening: the soffit of the arch and the two spandrels above it, w wide, springing at y, d deep (local z)
  function archHead(F, key, x, y, z, w, d) {
    const s = new THREE.Shape(); s.moveTo(-w / 2, 0); s.lineTo(-w / 2, w / 2 + 0.01); s.lineTo(w / 2, w / 2 + 0.01); s.lineTo(w / 2, 0);
    s.absarc(0, 0, w / 2, 0, Math.PI, false);
    const g = new THREE.ExtrudeGeometry(s, {depth: d, bevelEnabled: false, curveSegments: lite ? 6 : 10}); g.translate(0, 0, -d / 2);
    fgeo(F, key, g, x, y, z);
  }
  // a wall of n arches along local x, from x0 to x1, d thick, from y0 up to y0 + top
  function arcade(F, key, x0, x1, z, d, y0, n, openW, openH, top, halfCols) {
    const bay = (x1 - x0) / n, spring = openH - openW / 2;
    for (let i = 0; i <= n; i++) {
      const w = (i === 0 || i === n) ? (bay - openW) / 2 : bay - openW, cx = x0 + i * bay + (i === 0 ? w / 2 : i === n ? -w / 2 : 0);
      fbox(F, key, w, spring, d, cx, y0 + spring / 2, z);
      if (halfCols && i > 0 && i < n && !lite) fgeo(F, halfCols, new THREE.CylinderGeometry(w * 0.22, w * 0.25, top * 0.92, seg), cx, y0 + top * 0.46, z - d / 2);
    }
    for (let i = 0; i < n; i++) archHead(F, key, x0 + (i + 0.5) * bay, y0 + spring, z, openW, d);
    fbox(F, key, x1 - x0, top - openH, d, (x0 + x1) / 2, y0 + openH + (top - openH) / 2, z);
  }
  const gable = (F, key, w, len, h, x, y, z) => {   // a pitched roof, ridge along local z
    const sl = Math.atan2(h, w / 2);
    for (const s of [-1, 1]) put(key, new THREE.BoxGeometry(w / 2 / Math.cos(sl) + 0.5, 0.35, len),
      F.clone().multiply(T(x + s * w / 4, y + h / 2, z)).multiply(M4().makeRotationZ(-s * sl)));
  };
  const pediment = (F, key, w, h, d, x, y, z) => {
    const tri = new THREE.Shape(); tri.moveTo(-w / 2, 0); tri.lineTo(w / 2, 0); tri.lineTo(0, h); tri.closePath();
    fgeo(F, key, new THREE.ExtrudeGeometry(tri, {depth: d, bevelEnabled: false}), x, y, z);
  };

  /* a temple, front to local -z. mode 'pro': columns across the front and `ret` on each side;
     'peri': columns all round (back: false for "sine postico"). For ruins, keep(id) says which columns stand. */
  function temple(o) {
    const F = T(o.x, o.y || 0, o.z, o.ry || 0), {W, L, podH, colH, r, nF} = o;
    const key = o.key || 'marble', shaft = o.shaft || key, keep = o.keep || (() => true), whole = !o.keep;
    const S = o.steps ?? Math.min(podH * 1.4, L * 0.22), sp = r * 1.8;
    const pH = o.podH2 ?? podH;
    if (pH > 0) fbox(F, o.podKey || key, W, pH, L - S, 0, pH / 2, S / 2);
    if (S > 0 && (o.stepsToo ?? whole)) { const n = Math.max(3, Math.round(podH / 0.32));
      for (let k = 0; k < n; k++) { const d = S * (n - k) / n; fbox(F, key, o.stepW || W * 0.7, podH * (k + 1) / n, d, 0, podH * (k + 1) / n / 2, -L / 2 + S - d / 2); } }
    const zf = -L / 2 + S + sp, dx = (W - 2 * sp) / (nF - 1), xs = i => -W / 2 + sp + i * dx;
    const cols = [];
    if (o.mode === 'peri') {
      const zb = L / 2 - sp, nS = Math.max(2, Math.round((zb - zf) / dx) + 1), dz = (zb - zf) / (nS - 1);
      for (let j = nS - 1; j > 0; j--) cols.push({id: 'l' + j, x: xs(0), z: zf + j * dz});
      for (let i = 0; i < nF; i++) cols.push({id: 'f' + i, x: xs(i), z: zf});
      for (let j = 1; j < nS; j++) cols.push({id: 'r' + j, x: xs(nF - 1), z: zf + j * dz});
      if (o.back !== false) for (let i = nF - 2; i > 0; i--) cols.push({id: 'b' + i, x: xs(i), z: zb});
    } else {
      const ret = o.ret || 0;
      for (let j = ret; j > 0; j--) cols.push({id: 'l' + j, x: xs(0), z: zf + j * dx});
      for (let i = 0; i < nF; i++) cols.push({id: 'f' + i, x: xs(i), z: zf});
      for (let j = 1; j <= ret; j++) cols.push({id: 'r' + j, x: xs(nF - 1), z: zf + j * dx});
    }
    const EH = colH * 0.24, y0 = podH, closed = o.mode === 'peri' && o.back !== false;
    for (const c of cols) if (keep(c.id)) column(F, c.x, c.z, y0, colH, r, shaft, key);
    for (let k = 0; k < cols.length - (closed ? 0 : 1); k++) {
      const a = cols[k], b = cols[(k + 1) % cols.length];
      if (!keep(a.id) || !keep(b.id)) continue;
      const ddx = b.x - a.x, ddz = b.z - a.z, len = Math.hypot(ddx, ddz) + r * 2.6;
      fbox(F, key, len, EH, r * 2.5, (a.x + b.x) / 2, y0 + colH + EH / 2, (a.z + b.z) / 2, Math.atan2(-ddz, ddx));
    }
    if (!whole) return F;
    const cw = o.mode === 'peri' ? W - 2 * sp - 2 * dx * 0.75 : W - 2 * sp + r * 1.6;
    const cz0 = o.mode === 'peri' ? zf + dx * 1.6 : zf + (o.ret || 0) * dx + dx * 0.9, cz1 = L / 2 - (o.mode === 'peri' ? dx * 0.9 : 0.2);
    fbox(F, o.cella || key, cw, colH + EH, cz1 - cz0, 0, y0 + (colH + EH) / 2, (cz0 + cz1) / 2);
    fbox(F, 'dark', Math.min(cw * 0.35, 6), colH * 0.6, 0.2, 0, y0 + colH * 0.3, cz0 - 0.08);
    const ph = W * 0.13, yt = y0 + colH + EH;
    fbox(F, key, W - 2 * sp + r * 3.2, 0.6, L - S - sp + r * 1.6 - (o.mode === 'peri' ? 0 : 0), 0, yt + 0.3, (zf - r * 1.3 + L / 2) / 2);
    pediment(F, key, W - 2 * sp + r * 3.2, ph, 1.2, 0, yt + 0.6, zf - r * 1.3);
    gable(F, 'tile', W - 2 * sp + r * 3.6, L / 2 - zf + r * 1.3, ph, 0, yt + 0.7, (zf - r * 1.3 + L / 2) / 2);
    if (o.statues && !lite) for (const s of [-1, 0, 1]) fgeo(F, 'bronze', new THREE.SphereGeometry(0.7, 8, 6), s * (W / 2 - sp), yt + 0.6 + (s ? 0.8 : ph + 0.8), zf - r * 1.3);
    return F;
  }
  // a round temple: podium, ring of columns, cella, conical roof
  function tholos(x, z, rp, n, colH, r, keepArc) {
    const F = T(x, 0, z);
    fgeo(F, 'marble', new THREE.CylinderGeometry(rp, rp, 3, 40), 0, 1.5, 0);
    const rc = rp - 0.9, EH = colH * 0.2;
    for (let k = 0; k < n; k++) { const a = k * Math.PI * 2 / n; if (keepArc && !keepArc(a)) continue; column(F, Math.sin(a) * rc, Math.cos(a) * rc, 3, colH, r); }
    if (keepArc) {   // today: the stretch rebuilt in 1930 with its entablature
      const a0 = -0.9, a1 = 0.45;
      put('marble', new THREE.CylinderGeometry(rc + r, rc + r, EH, 24, 1, true, a0, a1 - a0), F.clone().multiply(T(0, 3 + colH + EH / 2, 0)));
      put('marble', new THREE.CylinderGeometry(rc - 2.2, rc - 2.2, colH * 0.7, 24, 1, true, a0 + 0.1, a1 - a0 - 0.2), F.clone().multiply(T(0, 3 + colH * 0.35, 0)));
      return;
    }
    fgeo(F, 'marble', new THREE.CylinderGeometry(rc - 2.2, rc - 2.2, colH, 32), 0, 3 + colH / 2, 0);
    fgeo(F, 'marble', new THREE.CylinderGeometry(rc + r * 1.4, rc + r * 1.4, EH, 40), 0, 3 + colH + EH / 2, 0);
    fgeo(F, 'bronze', new THREE.ConeGeometry(rc + r * 2, rc * 0.55, 40), 0, 3 + colH + EH + rc * 0.27, 0);
  }
  // a triumphal arch, passages along local z; openings: [centre, width, height]
  function triumph(x, z, ry, W, D, H, attic, openings, key) {
    const F = T(x, 0, z, ry), body = H - attic, sorted = openings.slice().sort((a, b) => a[0] - b[0]);
    let left = -W / 2;
    for (const [c, w, h] of sorted) {
      fbox(F, key, c - w / 2 - left, body, D, (left + c - w / 2) / 2, body / 2, 0);
      fbox(F, key, w, body - h, D, c, h + (body - h) / 2, 0);
      archHead(F, key, c, h - w / 2, 0, w, D);
      left = c + w / 2;
    }
    fbox(F, key, W / 2 - left, body, D, (left + W / 2) / 2, body / 2, 0);
    fbox(F, key, W + 0.6, 0.8, D + 0.6, 0, body - 0.4, 0);
    fbox(F, key, W, attic, D, 0, body + attic / 2, 0);
    return F;
  }
  const people = (n, region, y = (x, z) => 0) => {
    for (let q = 0; q < n; q++) {
      const [x, z] = region(); if (Math.hypot(x - 25, z - 8) < 16) continue;   // keep clear of the camera on the Sacra Via
      const c = R(), key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4', h = 1.55 + R() * 0.2, y0 = y(x, z);
      put(key, new THREE.CylinderGeometry(0.17, 0.26, h, 6), T(x, y0 + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y0 + h + 0.13, z));
    }
  };
  const fragments = (n, x0, x1, z0, z1) => { if (lite) return; for (let q = 0; q < n; q++)
    put(R() < 0.7 ? 'marble' : 'stone', new THREE.BoxGeometry(0.6 + R() * 1.4, 0.3 + R() * 0.6, 0.5 + R() * 1.0), T(x0 + R() * (x1 - x0), 0.25, z0 + R() * (z1 - z0), R() * 3)); };

  /* ---- the ground and the pavements ---- */
  {
    const size = lite ? 300 : 1800, n = lite ? 30 : 200, cx = lite ? 40 : 150;
    const g = new THREE.PlaneGeometry(size, size, n, n); g.rotateX(-Math.PI / 2);
    const p = g.attributes.position;
    for (let v = 0; v < p.count; v++) { const x = p.getX(v) + cx, z = p.getZ(v); p.setX(v, x); p.setY(v, ground(x, z, ruin)); }
    g.computeVertexNormals(); put('ground', g);
    if (lite) put('base', new THREE.BoxGeometry(250, 1.2, 150), T(5, -0.6, 2));
    if (!ruin) put('paving', new THREE.PlaneGeometry(lite ? 185 : 250, 52).rotateX(-Math.PI / 2), T(lite ? 32.5 : 65, 0.03, -12));
    // the Sacra Via, paved with basalt
    const via = lite ? [[-98, 4], [-60, 10], [35, 13], [70, 6], [128, -4]] : [[-98, 4], [-60, 10], [35, 13], [70, 6], [130, -4], [205, 4], [262, 6]];
    for (let k = 0; k < via.length - 1; k++) {
      const [x0, z0] = via[k], [x1, z1] = via[k + 1], len = Math.hypot(x1 - x0, z1 - z0);
      put('basalt', new THREE.PlaneGeometry(len + 3, 6.5).rotateX(-Math.PI / 2), T((x0 + x1) / 2, 0.06 + ground((x0 + x1) / 2, (z0 + z1) / 2, ruin), (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0)));
    }
    if (ruin && !lite) for (const [x0, z0, x1, z1] of [[-50, -10, 40, -10], [-50, -10, -50, 18], [40, -10, 40, 18], [-20, 18, 60, 18]]) {   // gravel paths
      const len = Math.hypot(x1 - x0, z1 - z0);
      put('paving', new THREE.PlaneGeometry(len + 3, 3.5).rotateX(-Math.PI / 2), T((x0 + x1) / 2, 0.05, (z0 + z1) / 2, -Math.atan2(z1 - z0, x1 - x0)));
    }
  }

  /* ---- the west end: Tabularium, temples of Concord, Vespasian and Saturn ---- */
  {
    const F = T(-102, 0, -2, -Math.PI / 2);   // local x along the Capitol face (south to north), front to the east
    fbox(F, 'tuff', 95, 13, 8, 0, 6.5, 2);
    arcade(F, 'tuff', -40, 40, -1.5, 3, 13, 11, 4.6, 8.0, 10.5, lite ? null : 'stone');
    fbox(F, 'tuff', 95, 13, 14, 0, 13 + 5.25 + 6.5, 9);   // the mass behind, up to the top of the hill
    if (ruin) {   // Palazzo Senatorio on top, with its tower
      fbox(F, 'stucco', 74, 22, 24, 0, 23.5 + 11, 18);
      fbox(F, 'stucco', 76, 1.2, 26, 0, 23.5 + 22.6, 18);
      fbox(F, 'stucco', 9, 22, 9, 0, 45.5 + 11, 18);
      fbox(F, 'stucco', 7, 6, 7, 0, 67.5 + 3, 18);
      if (!lite) for (let i = -8; i <= 8; i++) for (const y of [29, 36, 42]) fbox(F, 'dark', 1.6, 2.6, 0.2, i * 4.2, y, 5.95);
    }
  }
  temple({x: -86, z: -26, ry: -Math.PI / 2, W: 36, L: 40, podH: 6, colH: 14.5, r: 0.75, nF: 6, mode: 'pro', ret: 1,
    ...(ruin ? {keep: () => false, podH2: 1.2} : {statues: true})});   // Concord
  temple({x: -84, z: 2, ry: -Math.PI / 2, W: 22, L: 33, podH: 6, colH: 14.2, r: 0.7, nF: 6, mode: 'pro', ret: 1,
    ...(ruin ? {keep: id => ['f0', 'l1', 'f1'].includes(id), podH2: 6} : {})});   // Vespasian
  temple({x: -70, z: 24, ry: -Math.PI / 2, W: 22.5, L: 40, podH: 9, colH: 11, r: 0.72, nF: 6, mode: 'pro', ret: 2,
    ...(ruin ? {keep: () => true, podH2: 9} : {statues: true})});   // Saturn: today the front and its return still stand

  /* ---- the square: Arch of Septimius Severus, Rostra, Curia ---- */
  {
    const F = triumph(-56, -20, Math.PI / 2, 25, 11.85, 21, 5.6, [[0, 7, 12], [-8.5, 3, 7.8], [8.5, 3, 7.8]], 'marble');
    if (!lite) for (const side of [-1, 1]) for (const c of [-11, -5.2, 5.2, 11]) {
      fbox(F, 'marble', 1.9, 3.4, 1.9, c, 1.7, side * 7.0);
      column(F, c, side * 7.0, 3.4, 11.2, 0.48);
      fbox(F, 'marble', 1.8, 0.9, 2.6, c, 15.0, side * 6.6);
    }
    if (!ruin && !lite) {   // a bronze chariot with six horses on the attic
      fbox(F, 'bronze', 3, 2.4, 2, 0, 22.2, 0);
      for (let k = -2.5; k <= 2.5; k++) fbox(F, 'bronze', 0.9, 2.2, 3.2, k * 1.2, 22.1, -2.4);
    }
  }
  fbox(I, 'marble', 12, 3.2, 24, -47, 1.6, 2);                 // the Rostra
  if (!ruin && !lite) for (let k = 0; k < 5; k++) column(I, -42.5, -8 + k * 5, 3.2, 6, 0.3, 'bronze', 'bronze');
  {
    const F = T(-36, 0, -44, Math.PI);   // Curia, front to the south
    fbox(F, ruin ? 'brick' : 'stucco', 18, 21, 27, 0, 10.5, 0);
    fbox(F, ruin ? 'brick' : 'stucco', 18.8, 1.0, 27.8, 0, 21.4, 0);
    pediment(F, ruin ? 'brick' : 'stucco', 18.8, 4.2, 1, 0, 21.9, -13.9);
    gable(F, 'tile', 19.2, 28, 4.2, 0, 21.9, 0);
    fbox(F, 'bronze', 3.4, 6, 0.3, 0, 3 + 1.2, -13.6);
    fbox(F, 'marble', 5.4, 0.8, 1.2, 0, 7.6, -13.8);
    if (!lite) for (const x of [-5, 0, 5]) fbox(F, 'dark', 3, 5.5, 0.3, x, 14, -13.55);
    fbox(F, ruin ? 'brick' : 'marble', 20, 1.2, 6, 0, 0.6, -16.5);
  }
  // honorary columns along the Sacra Via; today the Column of Phocas (608) stands in the square
  for (let k = 0; k < 7; k++) {
    const x = -38 + k * 10, z = 17.5;
    if (ruin && k !== 2 && k !== 3) { fbox(I, 'brick', 3, 1.8, 3, x, 0.9, z); continue; }
    fbox(I, ruin ? 'brick' : 'marble', 3, 3, 3, x, 1.5, z); column(I, x, z, 3, 11, 0.6, k % 2 ? 'granite2' : 'granite');
    if (!ruin && !lite) put('gold', new THREE.CylinderGeometry(0.35, 0.5, 2.6, 8), T(x, 15.3, z));
  }
  if (ruin) { for (let k = 0; k < 4; k++) fbox(I, 'marble', 7 - k * 1.3, 0.6, 7 - k * 1.3, -24, 0.3 + k * 0.6, 2); fbox(I, 'brick', 3, 4, 3, -24, 4.4, 2);
    column(I, -24, 2, 6.4, 13.6, 0.68); }

  /* ---- the basilicas ---- */
  function basilica(x0, x1, z0, z1, frontZ, key) {   // two storeys of arcades all round, a lit nave in the middle
    const w = x1 - x0, d = z1 - z0, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, n = Math.round(w / 6.3), m = Math.round(d / 6.3);
    for (const [y0, h] of [[0, 11], [11, 9]]) {
      arcade(T(cx, 0, z0 + 1), key, -w / 2, w / 2, 0, 2, y0, n, 3.8, h * 0.72, h, lite ? null : 'marble');
      arcade(T(cx, 0, z1 - 1, Math.PI), key, -w / 2, w / 2, 0, 2, y0, n, 3.8, h * 0.72, h);
      arcade(T(x0 + 1, 0, cz, Math.PI / 2), key, -d / 2, d / 2, 0, 2, y0, m, 3.8, h * 0.72, h);
      arcade(T(x1 - 1, 0, cz, -Math.PI / 2), key, -d / 2, d / 2, 0, 2, y0, m, 3.8, h * 0.72, h);
    }
    fbox(I, key, w + 0.8, 0.8, d + 0.8, cx, 20.2, cz);
    fbox(I, key, w - 26, 8, d - 26, cx, 24.5, cz);
    if (!lite) for (let k = 0; k < (w - 30) / 6; k++) for (const s of [-1, 1]) archHead(T(x0 + 16 + k * 6, 0, cz + s * ((d - 26) / 2 + 0.05)), 'dark', 0, 23.5, 0, 3, 0.3);
    put('tile', new THREE.BoxGeometry(w + 1, 0.4, d + 1), T(cx, 20.8, cz));
    gable(T(cx, 0, cz, Math.PI / 2), 'tile', d - 24, w - 24, 5, 0, 28.5, 0);
    const sz = frontZ < cz ? z0 - 1.5 : z1 + 1.5;
    for (let k = 0; k < 4; k++) fbox(I, 'marble', w, 0.3, 3 - k * 0.7, cx, 0.15 + k * 0.3 - 0.9, sz + (frontZ < cz ? 0.35 * k : -0.35 * k));
  }
  if (!ruin) {
    basilica(-58, 38, 22, 70, 22, 'marble');      // Basilica Julia
    basilica(-20, 70, -66, -32, -32, 'marble');   // Basilica Aemilia
  } else {
    // Basilica Julia: the floor, the steps and the stumps of the piers
    fbox(I, 'marble', 96, 1.0, 48, -10, 0.5, 46);
    for (let k = 0; k < 4; k++) fbox(I, 'marble', 96, 0.25, 1.2, -10, 0.12 + k * 0.25, 21.4 + k * 0.4);
    for (let i = 0; i < 15; i++) for (let j = 0; j < 7; j++) {
      if ((i > 1 && i < 13 && j > 1 && j < 5) || R() < 0.25) continue;
      fbox(I, R() < 0.6 ? 'brick' : 'stone', 1.8, 0.6 + R() * (j === 6 ? 5 : 2), 1.8, -55 + i * 6.4, 1.6, 25 + j * 6.8);
    }
    // Basilica Aemilia: floor, low walls of the shops, a few columns set up again
    fbox(I, 'marble', 90, 0.8, 34, 25, 0.4, -49);
    for (let k = 0; k < 13; k++) fbox(I, 'brick', 0.9, 1.5 + R() * 2, 6, -18 + k * 7, 1.4, -35);
    fbox(I, 'tuff', 90, 3 + 0, 1.2, 25, 1.5, -66);
    for (const [x, b] of [[-14, 1], [-8, 0.45], [64, 1], [58, 0.3]]) column(I, x, -33, 0.8, 8, 0.45, 'giallo', 'marble', b);
    fragments(60, -18, 68, -64, -36);
  }

  /* ---- the east end: Castor and Pollux, Divus Julius, Regia, Vesta, Antoninus and Faustina ---- */
  temple({x: 58, z: 40, ry: 0, W: 32, L: 50, podH: 7, colH: 14.8, r: 0.74, nF: 8, mode: 'peri', back: false,
    ...(ruin ? {keep: id => ['l1', 'l2', 'l3'].includes(id), podH2: 7, podKey: 'rubble', stepsToo: false} : {statues: true})});
  temple({x: 41, z: 2, ry: Math.PI / 2, W: 26, L: 30, podH: 5.5, colH: 11, r: 0.6, nF: 6, mode: 'pro', ret: 1, steps: 0,
    ...(ruin ? {keep: () => false, podH2: 2.8, podKey: 'rubble'} : {})});   // Divus Julius, facing the square
  if (ruin && !lite) { for (const x of [36, 46]) for (const z of [-8, 12]) fbox(I, 'bronze', 0.25, 5, 0.25, x, 2.5, z); put('tile', new THREE.BoxGeometry(16, 0.3, 24), T(41, 5.1, 2)); }
  fbox(I, ruin ? 'rubble' : 'tuff', 22, ruin ? 1.5 : 7, 16, 88, ruin ? 0.75 : 3.5, 2);   // Regia
  if (!ruin) gable(I, 'tile', 23, 17, 3, 88, 7, 2);
  tholos(90, 28, 7.6, 20, 9.4, 0.36, ruin ? (a => a > -0.9 && a < 0.45) : null);   // Vesta
  // House of the Vestals, between Vesta and the Palatine
  if (!ruin) { fbox(I, 'brick', 64, 14, 4, 132, 7, 22); fbox(I, 'brick', 64, 14, 4, 132, 7, 64); fbox(I, 'brick', 4, 14, 44, 100, 7, 43); fbox(I, 'brick', 4, 14, 44, 164, 7, 43);
    put('tile', new THREE.BoxGeometry(70, 0.4, 50), T(132, 14.2, 43)); }
  else { fbox(I, 'brick', 64, 3, 2, 132, 1.5, 22); fbox(I, 'brick', 2, 4, 44, 164, 2, 43); fbox(I, 'brick', 40, 6, 2, 145, 3, 64);
    put('leaf', new THREE.PlaneGeometry(50, 30).rotateX(-Math.PI / 2), T(132, 0.04, 43));
    if (!lite) for (let k = 0; k < 12; k++) { const x = 112 + (k % 6) * 8, z = k < 6 ? 30 : 56; fbox(I, 'marble', 1, 1.4, 1, x, 0.7, z); put('marble', new THREE.CylinderGeometry(0.28, 0.32, 1.7, 8), T(x, 2.25, z)); } }
  const af = temple({x: 66, z: -42, ry: Math.PI, W: 22, L: 37, podH: 5.5, colH: 17, r: 0.75, nF: 6, mode: 'pro', ret: 2,
    ...(ruin ? {keep: () => true, podH2: 5.5, stepsToo: true} : {statues: true})});   // Antoninus and Faustina
  if (ruin) {   // San Lorenzo in Miranda, built inside the temple
    fbox(af, 'stucco', 22, 28, 16, 0, 14, 8);
    pediment(af, 'stucco', 23, 4.5, 1, 0, 28, -0.5);
    fbox(af, 'stucco', 16, 6, 1.2, 0, 31, -0.2);
    fbox(af, 'dark', 3, 6, 0.2, 0, 8.5, -0.12);
  }
  // Temple of Romulus, a domed rotunda on the Sacra Via
  put(ruin ? 'brick' : 'stucco', new THREE.CylinderGeometry(8.5, 8.5, 13, 32), T(112, 6.5, -26));
  put(ruin ? 'tile' : 'bronze', new THREE.SphereGeometry(8.6, 32, 10, 0, Math.PI * 2, 0, Math.PI / 2), T(112, 13, -26));
  fbox(I, 'bronze', 3, 6, 0.4, 112, 3, -17.4);
  for (const s of [-1, 1]) column(I, 112 + s * 3, -17.0, 0, 7, 0.4, 'porphyry');
  if (ruin) { fbox(I, 'stucco', 26, 20, 30, 128, 10, -44); fbox(I, 'stucco', 5, 32, 5, 140, 16, -32); }

  /* ---- Basilica of Maxentius and Arch of Titus, up on the Velia (not in the small model) ---- */
  if (!lite) {
    const yb = 1, F = T(196, yb, -72);   // 100 x 65 m
    if (!ruin) {
      for (const s of [-1, 1]) arcade(T(196, yb, -72 + s * 32.5, s > 0 ? Math.PI : 0), 'brick', -50, 50, 0, 3, 0, 3, 20, 24, 25);
      for (const s of [-1, 1]) fbox(F, 'brick', 3, 25, 65, s * 50, 12.5, 0);
      fbox(F, 'brick', 80, 12, 25, 0, 31, 0);
      put('tile', new THREE.BoxGeometry(100, 0.4, 66), F.clone().multiply(T(0, 25.2, 0)));
      gable(F, 'tile', 26, 82, 4, 0, 37, 0);
      if (!lite) for (let k = 0; k < 3; k++) for (const s of [-1, 1]) archHead(F, 'dark', -26 + k * 26, 27, s * 12.55, 10, 0.2);
    } else {   // only the north aisle stands: three great coffered vaults
      arcade(T(196, yb, -72 - 32.5 + 21), 'brick', -50, 50, 0, 3, 0, 3, 20, 24, 25);
      for (let k = 0; k < 4; k++) fbox(F, 'brick', 3.5, 25, 21, -50 + k * 33.3, 12.5, -22);
      fbox(F, 'brick', 100, 25, 3, 0, 12.5, -32);
      fbox(F, 'brick', 100, 2, 65, 0, 1, 0);
      fbox(F, 'brick', 4, 9, 4, 0, 4.5, 4); fbox(F, 'brick', 4, 6, 4, -33, 3, 4);
    }
  }
  if (!lite) {
    const F = triumph(208, 4, Math.PI / 2, 13.5, 4.75, 15.4, 4.4, [[0, 5.36, 8.3]], 'marble');
    if (!lite) for (const side of [-1, 1]) for (const c of [-4.3, -2.9, 2.9, 4.3]) column(F, c, side * 2.6, 1.5, 7.6, 0.33);
    if (!lite) for (const side of [-1, 1]) for (const c of [-4.3, -2.9, 2.9, 4.3]) fbox(F, 'marble', 0.95, 1.5, 0.95, c, 0.75, side * 2.6);
    if (ruin) { fbox(F, 'stone', 3.2, 11, 4.75, -8.35, 5.5 + 0, 0); fbox(F, 'stone', 3.2, 11, 4.75, 8.35, 5.5, 0); }
  }
  if (ruin && !lite) {   // Santa Francesca Romana's bell tower, Santi Luca e Martina by the Curia
    fbox(I, 'brick', 7, 44, 7, 236, 7 + 22, -18); put('tile', new THREE.ConeGeometry(5.2, 6, 4), T(236, 7 + 47, -18, Math.PI / 4));
    fbox(I, 'stucco', 30, 22, 30, 240, 7 + 11, -40);
    fbox(I, 'stucco', 24, 22, 30, -64, 9 + 2, -66); put('stucco', new THREE.CylinderGeometry(7, 7, 7, 24), T(-64, 9 + 13 + 3.5, -66));
    put('tile', new THREE.SphereGeometry(7.3, 24, 8, 0, Math.PI * 2, 0, Math.PI / 2), T(-64, 9 + 20, -66));
  }

  if (far) surroundings();
  function surroundings() {
    const H = (x, z) => ground(x, z, ruin);
    if (!ruin) {
      // the Capitol: Temple of Jupiter Optimus Maximus, Temple of Juno Moneta on the Arx
      temple({x: -178, y: 26, z: 38, ry: Math.PI * 0.85, W: 53, L: 62, podH: 5, colH: 16, r: 0.95, nF: 6, mode: 'peri', back: false, statues: true});
      temple({x: -165, y: 26, z: -72, ry: Math.PI * 0.6, W: 20, L: 32, podH: 3.5, colH: 11, r: 0.6, nF: 6, mode: 'pro', ret: 2});
      // the Palatine: the palace front above the Forum, the halls behind
      arcade(T(10, 0, 72, Math.PI), 'house2', -70, 70, 0, 4, 0, 14, 5, 12, 16);
      arcade(T(10, 0, 76, Math.PI), 'house2', -70, 70, 0, 4, 16, 14, 5, 10, 16);
      fbox(I, 'house2', 140, 32, 18, 10, 16, 87);
      for (const [x, z, w, d, h] of [[10, 112, 120, 40, 20], [140, 120, 80, 60, 26], [60, 160, 90, 50, 18], [-40, 150, 50, 50, 14]]) {
        fbox(I, 'house', w, h, d, x, 32 + h / 2 - 2, z); put('tile', new THREE.BoxGeometry(w + 1, 0.5, d + 1), T(x, 32 + h - 1.5, z));
        if (!lite) for (let k = 0; k < w / 6 - 1; k++) for (const yy of [36, 41]) if (yy < 30 + h) fbox(I, 'dark', 2, 2.6, d + 0.3, x - w / 2 + 4 + k * 6, yy, z); }
      // the imperial fora to the north: Caesar's, Augustus's with Mars Ultor, the Temple of Peace
      temple({x: -78, z: -110, ry: Math.PI, W: 22, L: 31, podH: 5, colH: 15, r: 0.7, nF: 8, mode: 'peri', back: false});
      for (const s of [-1, 1]) arcade(T(-78 + s * 26, 0, -125, Math.PI / 2), 'marble', -45, 45, 0, 2, 0, 14, 4, 8, 11);
      temple({x: 10, z: -175, ry: Math.PI, W: 36, L: 50, podH: 3.5, colH: 17.7, r: 0.9, nF: 8, mode: 'peri', back: false, statues: true});
      fbox(I, 'tuff', 110, 33, 4, 10, 16.5, -206);
      for (const s of [-1, 1]) arcade(T(10 + s * 40, 0, -170, Math.PI / 2), 'marble', -30, 30, 0, 2, 0, 9, 4, 9, 13);
      for (const s of [-1, 1]) arcade(T(125, 0, -112 + s * 40, s > 0 ? Math.PI : 0), 'marble', -45, 45, 0, 2, 0, 14, 4, 8, 11);
      put('leaf', new THREE.PlaneGeometry(85, 75).rotateX(-Math.PI / 2), T(125, 0.05, -112));
      // the Colosseum at the end of the valley
      const col = new THREE.CylinderGeometry(1, 1, 48, 80, 1, true); col.scale(94, 1, 78); put('stone', col, T(560, 24, -10));
      const top = new THREE.RingGeometry(0.62, 1, 80, 1); top.rotateX(-Math.PI / 2); top.scale(94, 1, 78); put('stone', top, T(560, 48, -10));
      // houses everywhere else
      for (let q = 0; q < 1100; q++) {
        const x = -600 + R() * 1300, z = -600 + R() * 1200;
        if (x > -110 && x < 260 && z > -215 && z < 75) continue;
        if (x > -230 && x < -110 && z > -110 && z < 90) continue;
        if (x > -60 && x < 200 && z > 60 && z < 190) continue;
        if (Math.abs(x - 560) < 110 && Math.abs(z + 10) < 95) continue;
        const w = 12 + R() * 16, d = 10 + R() * 14, h = 9 + R() * 12, y = H(x, z);
        if (Math.max(H(x - w / 2, z - d / 2), H(x + w / 2, z + d / 2), H(x - w / 2, z + d / 2), H(x + w / 2, z - d / 2)) - Math.min(H(x - w / 2, z - d / 2), H(x + w / 2, z + d / 2), H(x - w / 2, z + d / 2), H(x + w / 2, z - d / 2)) > 3) continue;
        box3(R() < 0.6 ? 'house' : R() < 0.5 ? 'house2' : 'brick', w, h, d, x, y + h / 2 - 1, z, (R() - 0.5) * 0.4);
        put('tile', new THREE.BoxGeometry(w + 0.6, 0.6, d + 0.6), T(x, y + h - 0.7, z, 0));
      }
      people(320, () => [-48 + R() * 88, -14 + R() * 30]);
      people(120, () => { const t = R(); return [-60 + t * 270, 8 - t * 6 + (R() - 0.5) * 6]; });
      for (const [x, z] of [[-18, -9], [-24, -11]]) tree(x, z, 'fig');
    } else {
      // the modern city to the north, the street over the imperial fora
      put('road', new THREE.PlaneGeometry(420, 24).rotateX(-Math.PI / 2), T(80, 9.05, -98, -0.08));
      temple({x: 10, z: -175, y: 0, ry: Math.PI, W: 36, L: 50, podH: 3.5, colH: 17.7, r: 0.9, nF: 8, mode: 'peri', back: false,
        keep: id => ['r1', 'r2', 'r3'].includes(id), podH2: 3.5, podKey: 'tuff', stepsToo: false});
      fbox(I, 'tuff', 110, 33, 4, 10, 16.5, -206);
      const col = new THREE.CylinderGeometry(1, 1, 48, 80, 1, true, -0.4, Math.PI * 1.45); col.scale(94, 1, 78); put('stone', col, T(560, 24, -10));
      const low = new THREE.CylinderGeometry(1, 1, 32, 80, 1, true); low.scale(88, 1, 72); put('brick', low, T(560, 16, -10));
      for (let q = 0; q < 1300; q++) {
        const x = -600 + R() * 1300, z = -600 + R() * 1200;
        if (x > -120 && x < 280 && z > -112 && z < 75) continue;
        if (x > -40 && x < 60 && z > -215 && z < -112) continue;
        if (x > -240 && x < -110 && z > -100 && z < 90) continue;
        if (x > -80 && x < 260 && z > 60 && z < 220) continue;
        if (Math.abs(x - 560) < 110 && Math.abs(z + 10) < 95) continue;
        const w = 14 + R() * 16, d = 12 + R() * 16, h = 15 + R() * 12, y = H(x, z);
        if (Math.max(H(x - w / 2, z - d / 2), H(x + w / 2, z + d / 2), H(x - w / 2, z + d / 2), H(x + w / 2, z - d / 2)) - Math.min(H(x - w / 2, z - d / 2), H(x + w / 2, z + d / 2), H(x - w / 2, z + d / 2), H(x + w / 2, z - d / 2)) > 3) continue;
        box3(['house', 'house2', 'house3'][Math.floor(R() * 3)], w, h, d, x, y + h / 2 - 1, z, (R() - 0.5) * 0.4);
        put('tile', new THREE.BoxGeometry(w + 0.6, 0.6, d + 0.6), T(x, y + h - 0.7, z));
      }
      // the Palatine and the Capitol slopes: pines, cypresses, brick ruins
      for (let q = 0; q < 260; q++) {
        let x, z;
        if (q < 170) { x = -80 + R() * 330; z = 72 + R() * 150; } else { x = -150 + R() * 50; z = -100 + R() * 190; }
        tree(x, z, R() < 0.7 ? 'pine' : 'cypress');
      }
      arcade(T(10, 0, 72, Math.PI), 'brick', -55, 55, 0, 4, 0, 11, 5, 12, 22);
      for (let q = 0; q < 40; q++) { const x = -60 + R() * 300, z = 95 + R() * 110, h = 3 + R() * 9; fbox(I, 'brick', 4 + R() * 10, h, 2 + R() * 3, x, H(x, z) + h / 2 - 1, z, R()); }
      for (const [x, z] of [[-30, -16], [12, 24], [75, 15], [-5, -24], [150, 5], [175, -15], [120, 10]]) tree(x, z, R() < 0.5 ? 'pine' : 'laurel');
      fragments(220, -50, 200, -30, 20);
      people(110, () => { const t = R(); return [-60 + t * 270, 8 - t * 6 + (R() - 0.5) * 5]; });
      people(70, () => [-48 + R() * 88, -12 + R() * 28]);
    }
  }
  function box3(key, w, h, d, x, y, z, ry) { put(key, new THREE.BoxGeometry(w, h, d), T(x, y, z, ry)); }
  function tree(x, z, kind) {
    const y = ground(x, z, ruin);
    if (kind === 'pine') { const h = 11 + R() * 6; put('bark', new THREE.CylinderGeometry(0.3, 0.45, h, 5), T(x, y + h / 2, z));
      const c = new THREE.SphereGeometry(5 + R() * 2, 9, 6); c.scale(1, 0.38, 1); put('leaf', c, T(x, y + h, z)); }
    else if (kind === 'cypress') { const h = 12 + R() * 5; put('leaf', new THREE.CylinderGeometry(0.2, 1.4, h, 7), T(x, y + h / 2, z)); }
    else { put('bark', new THREE.CylinderGeometry(0.25, 0.35, 3, 5), T(x, y + 1.5, z)); put('leaf', new THREE.SphereGeometry(2.6 + R(), 8, 6), T(x, y + 4.2, z)); }
  }

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const metal = key === 'gold' || key === 'bronze';
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: metal ? 0.38 : ['granite', 'granite2', 'porphyry', 'giallo'].includes(key) ? 0.5 : 0.85,
      metalness: metal ? 0.75 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'basalt', 'road'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
