/* Shared pieces for the simpler models (the seven wonders): geometry buckets by material, placing helpers, people,
   trees and the final group. Coordinates in metres, y up, x = east, z = south, as in the other models. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const BASE_COLORS = {
  marble: 0xf3ede2, pmarble: 0xf1e9da, stone: 0xd9cfbb, stone2: 0xcdbf9f, ground: 0xb4a888, paving: 0xd8d0c0, tile: 0xb4643f,
  bronze: 0xb98a3c, gold: 0xd6aa48, ivory: 0xf0e4c8, dark: 0x2a2622, rock: 0xb9ad98, leaf: 0x56663a, leaf2: 0x6f7f3c, bark: 0x5b4534,
  road: 0x5a5856, base: 0xcfc3a8, pit: 0x9c8f74, sand: 0xd6c39a, brick: 0xb08a5c, glaze: 0x2f5f9c, water: 0x3f6f7d, red: 0x9c3b2c, blue: 0x2e4f86,
  house: 0xe6dcc8, house2: 0xd9c7a6, house3: 0xe2cfa4, wood: 0x7a5a3c, sail: 0xefe6d2, hull: 0x8a6a48, fire: 0xffb347,
  car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xa83a32, p1: 0xeee8da, p2: 0x9c5a4c, p3: 0xbfa070, p4: 0x6f7d92, skin: 0xb88a68
};

export function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function kit(variant, opts = {}, colors = {}, seed = 7) {
  const C = Object.assign({}, BASE_COLORS, colors[variant] || {});
  const ruin = variant === 'today', R = rng(seed), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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
  const cyl = (key, r0, r1, h, x, y, z, s = 16, open = false) => put(key, new THREE.CylinderGeometry(r1, r0, h, s, 1, open), T(x, y + h / 2, z));
  const ell = (key, rx, ry, rz, x, y, z, s = 16, M) => { const g = new THREE.SphereGeometry(1, s, Math.max(4, Math.round(s * 0.6))); g.scale(rx, ry, rz); put(key, g, (M || M4()).clone().multiply(T(x, y, z))); };
  const seg = lite ? 10 : 18;
  /* an Ionic or Doric column on a base; part < 1 leaves a broken stump */
  function column(key, x, z, y0, h, r, {part = 1, ionic = true, flutes = !lite} = {}) {
    const base = ionic ? h * 0.05 : 0, capH = h * (ionic ? 0.06 : 0.07), sh = (h - base - capH) * part;
    if (base) cyl(key, r * 1.35, r * 1.3, base, x, y0, z, seg);
    const s = new THREE.CylinderGeometry(r * 0.84, r, sh, seg, 1, true);
    if (flutes) { const p = s.attributes.position;
      for (let v = 0; v < p.count; v++) { const a = Math.atan2(p.getZ(v), p.getX(v)), k = 1 - 0.035 * Math.max(0, Math.cos(a * (ionic ? 24 : 20))); p.setX(v, p.getX(v) * k); p.setZ(v, p.getZ(v) * k); } }
    put(key, s, T(x, y0 + base + sh / 2, z), true);
    if (part < 1) return;
    const top = y0 + h - capH;
    if (ionic) { box(key, r * 2.7, capH * 0.55, r * 1.9, x, top + capH * 0.3, z); for (const sd of [-1, 1]) put(key, new THREE.CylinderGeometry(capH * 0.42, capH * 0.42, r * 1.9, 10), M4().makeRotationX(Math.PI / 2).setPosition(x + sd * r * 1.25, top + capH * 0.25, z)); box(key, r * 2.2, capH * 0.3, r * 2.2, x, top + capH * 0.85, z); }
    else { cyl(key, r * 0.86, r * 1.25, capH * 0.6, x, top, z, seg); box(key, r * 2.6, capH * 0.4, r * 2.6, x, top + capH * 0.8, z); }
  }
  const pediment = (key, w, h, d, x, y, z, ry = 0) => {
    const tri = new THREE.Shape(); tri.moveTo(-w / 2, 0); tri.lineTo(w / 2, 0); tri.lineTo(0, h); tri.closePath();
    const g = new THREE.ExtrudeGeometry(tri, {depth: d, bevelEnabled: false}); g.translate(0, 0, -d / 2);
    put(key, g, T(x, y, z, ry));
  };
  /* a roof with two slopes along x (ridge along x) */
  const roof = (key, l, w, h, x, y, z, ry = 0) => {
    const tri = new THREE.Shape(); tri.moveTo(-w / 2, 0); tri.lineTo(w / 2, 0); tri.lineTo(0, h); tri.closePath();
    const g = new THREE.ExtrudeGeometry(tri, {depth: l, bevelEnabled: false}); g.translate(0, 0, -l / 2); g.rotateY(Math.PI / 2);
    put(key, g, T(x, y, z, ry));
  };
  let keepOut = [];
  const people = (n, region, ancient = !ruin) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); if (keepOut.some(([kx, kz, kr]) => Math.hypot(x - kx, z - kz) < kr)) continue;
      const c = R(), key = c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4', h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, ancient ? 0.3 : 0.24, h, 6), T(x, y + h / 2, z));
      put('skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };
  function tree(x, z, kind = 'round', y = 0) {
    if (kind === 'pine') { const h = 10 + R() * 5; put('bark', new THREE.CylinderGeometry(0.3, 0.45, h, 5), T(x, y + h / 2, z));
      const c = new THREE.SphereGeometry(4.5 + R() * 2, 9, 6); c.scale(1, 0.4, 1); put('leaf', c, T(x, y + h, z)); }
    else if (kind === 'cypress') { const h = 9 + R() * 5; put('leaf', new THREE.CylinderGeometry(0.2, 1.2, h, 7), T(x, y + h / 2, z)); }
    else if (kind === 'palm') { const h = 8 + R() * 6; put('bark', new THREE.CylinderGeometry(0.22, 0.32, h, 5), T(x, y + h / 2, z));
      for (let k = 0; k < 7; k++) { const f = new THREE.BoxGeometry(4.2, 0.12, 0.8); f.translate(2.1, 0, 0); f.rotateZ(-0.45); put('leaf', f, T(x, y + h, z, k * 0.9)); } }
    else { const s = 0.7 + R() * 0.6; put('bark', new THREE.CylinderGeometry(0.25 * s, 0.35 * s, 3 * s, 5), T(x, y + 1.5 * s, z));
      put(R() < 0.5 ? 'leaf' : 'leaf2', new THREE.SphereGeometry(2.8 * s + R(), 8, 6), T(x, y + 4.2 * s, z)); }
  }
  function boat(x, z, ry, len = 14, sail = true) {
    const hull = new THREE.CylinderGeometry(len / 2, len / 2, 1, 12, 1, false, 0, Math.PI); hull.scale(1, 1, 0.22); hull.rotateX(Math.PI / 2); hull.rotateZ(Math.PI);
    put('hull', hull, T(x, 0.6, z, ry));
    if (sail) { put('wood', new THREE.CylinderGeometry(0.12, 0.15, len * 0.8, 5), T(x, len * 0.4 + 0.5, z, ry)); box('sail', 0.1, len * 0.45, len * 0.5, x, len * 0.45, z, ry + Math.PI / 2); }
  }
  /* low, uneven hills: several flattened, wobbled domes jittered around a centre */
  function hill(x, z, r, h, n = 5, key = 'rock') {
    for (let k = 0; k < n; k++) { const g = new THREE.SphereGeometry(1, 18, 8, 0, Math.PI * 2, 0, Math.PI / 2);
      const p = g.attributes.position; for (let v = 0; v < p.count; v++) p.setY(v, p.getY(v) * (0.8 + 0.4 * Math.sin(p.getX(v) * 7 + k) * Math.cos(p.getZ(v) * 5)));
      const rr = r * (0.5 + R() * 0.5); g.scale(rr, h * (0.6 + R() * 0.5), rr * (0.6 + R() * 0.4)); put(key, g, T(x + (R() - 0.5) * r, 0, z + (R() - 0.5) * r * 0.6, R() * 3)); }
  }
  function finish(extraDark = []) {
    const group = new THREE.Group();
    for (const key of Object.keys(buckets)) {
      let g = mergeGeometries(buckets[key], false);
      g = mergeVertices(g, 1e-3);
      const metal = key === 'gold' || key === 'bronze';
      const mat = new THREE.MeshStandardMaterial({color: C[key] ?? 0xff00ff, roughness: metal ? 0.38 : key === 'water' ? 0.1 : key === 'ivory' ? 0.5 : key.startsWith('car') ? 0.4 : 0.85,
        metalness: metal ? 0.75 : 0, side: THREE.DoubleSide, name: key,
        emissive: key === 'fire' ? 0xff8a20 : 0x000000, emissiveIntensity: key === 'fire' ? 1.2 : 0});
      const mesh = new THREE.Mesh(g, mat); mesh.name = key;
      mesh.castShadow = !['ground', 'paving', 'road', 'water', 'sand', ...extraDark].includes(key); mesh.receiveShadow = true;
      group.add(mesh);
    }
    return group;
  }
  return {THREE, C, ruin, R, lite, far, put, M4, T, box, cyl, ell, seg, column, pediment, roof, people, tree, boat, hill, finish,
    keepOut: (list) => { keepOut = list; }};
}
