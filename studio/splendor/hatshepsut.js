/* Procedural model of the mortuary temple of Hatshepsut at Deir el-Bahari, in metres, y up, x = east, z = south.
   The temple faces east, towards the Nile; the cliffs of the Theban mountain rise behind it, to the west.
   Simplified: three terraces joined by a central ramp, a colonnade (square pillars in front, in two rows) at the
   back of the lower and middle terraces, and on the top terrace a portico of pillars with statues of the queen
   as Osiris, with the sanctuary cut into the rock behind. build('splendor') is the temple around 1460 BC: painted
   colonnades and statues, the incense trees brought from Punt in pits along the lower terrace, an avenue of
   sphinxes and the ruined-looking (but then complete) temple of Mentuhotep II to the south. build('today') is the
   temple restored by the Polish-Egyptian mission: the pillars and some Osiris statues set back up, no paint on the
   outside, no trees, the Mentuhotep temple a low ruin, the car park and the visitors. */
import * as THREE from 'three';
import {mergeGeometries, mergeVertices} from 'three/addons/utils/BufferGeometryUtils.js';

export const COLORS = {
  splendor: {stone: 0xe6d6b4, stone2: 0xdcc9a4, rock: 0xc99d6c, rock2: 0xb98c5e, plateau: 0xc9a274, sand: 0xd8c09a, ground: 0xd2b78e,
    paving: 0xdccdb0, red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xf1ece0, skin: 0xa86b45, gold: 0xd9ae4c,
    dark: 0x2a2622, leaf: 0x5d6b38, bark: 0x6b5238, earth: 0x6f5640, rubble: 0xc7ae88,
    p1: 0xf2ede2, p2: 0xe8e1d0, p3: 0xb8955e, p4: 0x5a7f9c, base: 0xcdb892},
  today: {stone: 0xe0cfac, stone2: 0xd4c19b, rock: 0xc99d6c, rock2: 0xb98c5e, plateau: 0xc9a274, sand: 0xd4bb92, ground: 0xcfb48a,
    paving: 0xd8cbae, red: 0xa8402f, blue: 0x2f5d8c, green: 0x4f8a72, ochre: 0xd0a24a, white: 0xe6dccb, skin: 0xd6c6a6, gold: 0xb8954a,
    dark: 0x2a2622, leaf: 0x5d6b38, bark: 0x6b5238, earth: 0x6f5640, rubble: 0xc7ae88, road: 0x5a5856,
    car1: 0xd8d8d8, car2: 0x3a4a66, car3: 0xb59a2a, bus: 0xe9e4da,
    p1: 0x2f3e5c, p2: 0xe8e4da, p3: 0xb2413a, p4: 0x8c8466, base: 0xc4b089}
};

function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }

export function build(variant, opts = {}) {
  const C = COLORS[variant], ruin = variant === 'today', R = rng(41), lite = !!opts.lite, far = !!(opts.surroundings || opts.crowd) && !lite;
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

  /* the terraces: each a platform with a colonnade along its west side; x grows towards the river */
  const WID = 100, levels = [
    {x0: 40, x1: 150, y: 0},        // forecourt and lower terrace (ground level)
    {x0: -15, x1: 40, y: 7.5},      // middle terrace
    {x0: -60, x1: -15, y: 15}       // upper terrace
  ];
  for (const [k, L] of levels.entries()) if (k) box('stone2', L.x1 - L.x0, L.y, WID, (L.x0 + L.x1) / 2, L.y / 2, 0);
  // the retaining walls carry the colonnades: a row of square pillars in front, a second row behind
  function colonnade(xFront, y, h, n, pillar = 1.1, painted = true) {
    const half = WID / 2 - 4;
    for (const side of [-1, 1]) for (let k = 0; k < n; k++) {
      const z = side * (8 + k * (half - 8) / (n - 1));
      box('stone', pillar, h, pillar, xFront - 0.6, y + h / 2, z);
      box('stone', pillar, h, pillar, xFront - 4.2, y + h / 2, z);
    }
    for (const side of [-1, 1]) box('stone', 5.4, 1.1, half - 6, xFront - 2.4, y + h + 0.55, side * (half / 2 + 4));
    for (const side of [-1, 1]) box('stone', 1.2, h + 1.1, half - 6, xFront - 5.6, y + (h + 1.1) / 2, side * (half / 2 + 4));   // back wall with the reliefs
    if (painted && !ruin && !lite) for (const side of [-1, 1]) {
      for (let b = 0; b < 3; b++) box(['blue', 'ochre', 'red'][b], 0.08, 0.28, half - 6.2, xFront - 4.95, y + h - 0.6 - b * 0.34, side * (half / 2 + 4));
      for (let q = 0; q < 8; q++) box(q % 2 ? 'green' : 'red', 0.08, 1.8, 2.2, xFront - 4.95, y + 2.5, side * (10 + q * 5.2));   // the expedition to Punt, the divine birth
    }
  }
  colonnade(levels[1].x1, 0, 6.3, 11);
  colonnade(levels[2].x1, levels[1].y, 6.3, 11);
  // upper portico: pillars with the queen as Osiris in front, the granite gateway in the middle
  const UY = levels[2].y, UX = levels[2].x1;
  const osiris = new Set(ruin ? [0, 1, 2, 3, 6, 8, 9, 13, 14, 16, 18, 21, 22, 23] : null);
  for (let k = 0; k < 24; k++) {
    const z = -WID / 2 + 8 + k * (WID - 16) / 23; if (Math.abs(z) < 4) continue;
    box('stone', 1.3, 6.4, 1.3, UX - 1.2, UY + 3.2, z);
    if (!ruin || osiris.has(k)) {   // the statue, about 5 m tall, against the front of the pillar
      box(ruin ? 'stone' : 'white', 1.05, 3.6, 0.9, UX - 0.1, UY + 1.9, z);
      box(ruin ? 'stone' : 'skin', 0.75, 0.9, 0.85, UX - 0.1, UY + 4.15, z);
      put(ruin ? 'stone' : 'white', new THREE.CylinderGeometry(0.22, 0.42, 1.3, 8), T(UX - 0.1, UY + 5.25, z));   // the white crown of Upper Egypt
      if (!ruin) box('gold', 0.08, 0.5, 0.22, UX + 0.37, UY + 3.7, z);   // the beard and the crook
    }
  }
  box('stone', 3, 7.5, 18, UX - 1.2, UY + 7.0, -13); box('stone', 3, 7.5, 18, UX - 1.2, UY + 7.0, 13);
  box('stone2', 2.5, 1.6, WID - 12, UX - 1.4, UY + 7.2, 0);
  box(ruin ? 'stone2' : 'stone2', 4, 8, 7, UX - 3, UY + 4, 0); box('dark', 4.2, 5.4, 3, UX - 3, UY + 2.7, 0);   // the gate into the festival court
  // behind: the court of the upper terrace and the sanctuary cut into the cliff
  box('stone', 40, 8, 1.6, -38, UY + 4, -WID / 2 + 6); box('stone', 40, 8, 1.6, -38, UY + 4, WID / 2 - 6);
  box('stone', 1.6, 8, WID - 12, -58, UY + 4, 0);
  // side chapels of Hathor (south) and Anubis (north) on the middle terrace
  box('stone', 18, 6, 14, -6, levels[1].y + 3, WID / 2 - 9); box('stone', 14, 6, 12, -4, levels[1].y + 3, -WID / 2 + 8);
  // the central ramps, with low parapets
  const ramp = (xa, xb, ya, yb) => { const len = Math.hypot(xb - xa, yb - ya), sh = new THREE.Shape();
    sh.moveTo(xa, ya); sh.lineTo(xb, yb); sh.lineTo(xb, ya); sh.closePath();   // a solid wedge, filled under the slope
    const g = new THREE.ExtrudeGeometry(sh, {depth: 12, bevelEnabled: false}); g.translate(0, 0, -6); put('stone2', g);
    for (const s of [-1, 1]) put('stone', new THREE.BoxGeometry(len, 1.4, 0.9), M4().makeRotationZ(Math.atan2(yb - ya, xa - xb)).setPosition((xa + xb) / 2, (ya + yb) / 2 + 0.5, s * 6.2)); };
  ramp(levels[1].x1 + 36, levels[1].x1 - 0.5, 0, levels[1].y);
  ramp(levels[2].x1 + 30, levels[2].x1 - 0.5, levels[1].y, levels[2].y);
  if (!ruin && !lite) for (const s of [-1, 1]) {   // lions on the parapet ends
    box('stone', 2.6, 1.6, 1.0, levels[1].x1 + 36, 1.3, s * 6.2); box('stone', 2.6, 1.6, 1.0, levels[2].x1 + 30, levels[1].y + 1.3, s * 6.2);
  }

  /* the cliffs: a bay of limestone rising about 110 m behind the temple, drawn as a height field:
     a scree slope at the foot, a sheer face, then the desert plateau, with spurs that fade out towards the river */
  if (!lite) {
    const X0 = -900, X1 = 120, Z0 = -700, Z1 = 700, NX = 170, NZ = 180, H = 110, CX = 18, RX = 82, RZ = 125;
    const pos = [], idx = [];
    for (let i = 0; i <= NX; i++) for (let j = 0; j <= NZ; j++) {
      const x = X0 + (X1 - X0) * i / NX, z = Z0 + (Z1 - Z0) * j / NZ;
      const e = (Math.hypot((x - CX) / RX, z / RZ) - 1) * 70;                 // metres outside the bay
      const front = Math.min(1, Math.max(0, (70 - x + Math.abs(z) * 0.3) / 110));   // the spurs fade towards the east
      const n = Math.sin(x * 0.11 + z * 0.07) * Math.cos(z * 0.13 - x * 0.05) + 0.5 * Math.sin(z * 0.31 + x * 0.21);
      const face = THREE.MathUtils.smoothstep(e + n * 3, 4, 16), scree = THREE.MathUtils.smoothstep(e + n * 3, -10, 6) * 0.14;
      const ledge = Math.round(face * 6) / 6 * 0.25 + face * 0.75;            // horizontal strata on the face
      pos.push(x, Math.max(0, (Math.max(scree, ledge) * H + (face > 0.95 ? n * 4 : 0)) * front) - 0.05, z);
    }
    for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) { const a = i * (NZ + 1) + j, b = a + NZ + 1; idx.push(a, a + 1, b, b, a + 1, b + 1); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    put('rock', g, null);
  }

  /* the forecourt: Punt trees, the avenue, Mentuhotep's temple */
  const people = (n, region, keys) => {
    for (let q = 0; q < n; q++) {
      const [x, z, y = 0] = region(); const c = R(), key = keys ? keys[Math.floor(c * keys.length)] : (c < 0.45 ? 'p1' : c < 0.65 ? 'p2' : c < 0.85 ? 'p3' : 'p4'), h = 1.55 + R() * 0.2;
      put(key, new THREE.CylinderGeometry(0.17, 0.27, h, 6), T(x, y + h / 2, z));
      put(ruin ? 'p2' : 'skin', new THREE.SphereGeometry(0.12, 6, 4), T(x, y + h + 0.13, z));
    }
  };
  const ground = new THREE.PlaneGeometry(lite ? 1 : 3000, lite ? 1 : 3000); ground.rotateX(-Math.PI / 2);
  if (!lite) put('ground', ground, T(300, -0.02, 0));
  if (!ruin) {
    put('paving', new THREE.PlaneGeometry(110, WID).rotateX(-Math.PI / 2), T(95, 0.03, 0));
    put('paving', new THREE.PlaneGeometry(1000, 10).rotateX(-Math.PI / 2), T(650, 0.04, 0));
    if (!lite) {
      for (let x = 160; x < 900; x += 7) for (const s of [-1, 1]) {   // the sphinxes of the queen along the causeway
        box('stone', 3.6, 1.0, 1.4, x, 0.5, s * 7.5); box('stone', 2.2, 1.2, 1.1, x + 0.4, 1.6, s * 7.5); box('stone', 0.9, 1.0, 1.0, x - 1.1, 2.3, s * 7.5);
      }
      // the incense trees of Punt, planted in round pits on either side of the way
      for (let r = 0; r < 2; r++) for (let k = 0; k < 8; k++) for (const s of [-1, 1]) {
        const x = 62 + k * 10.5, z = s * (16 + r * 10);
        put('earth', new THREE.CylinderGeometry(1.6, 1.6, 0.2, 12), T(x, 0.1, z));
        put('bark', new THREE.CylinderGeometry(0.12, 0.2, 2.2, 6), T(x, 1.1, z));
        const c = new THREE.SphereGeometry(1.5 + R() * 0.4, 9, 6); c.scale(1.2, 0.6, 1.2); put('leaf', c, T(x, 2.6, z));
      }
      // two T-shaped pools with papyrus
      for (const s of [-1, 1]) { box('blue', 8, 0.15, 5, 140, 0.08, s * 30); box('leaf', 6, 0.9, 0.6, 140, 0.45, s * 32.2); }
      people(120, () => [50 + R() * 100, (R() - 0.5) * 12], ['p1', 'p2', 'p1', 'p3']);
      people(30, () => [levels[1].x0 + 2 + R() * 12, (R() - 0.5) * 80, levels[1].y], ['p1', 'p2', 'p1']);
      people(80, () => [200 + R() * 500, (R() - 0.5) * 9], ['p1', 'p2', 'p3', 'p1']);
    }
  } else if (!lite) {
    put('sand', new THREE.PlaneGeometry(130, WID + 20).rotateX(-Math.PI / 2), T(100, 0.03, 0));
    put('paving', new THREE.PlaneGeometry(260, 12).rotateX(-Math.PI / 2), T(280, 0.04, 0));
    // the pits of the trees can still be seen, empty; a couple of dead stumps
    for (let k = 0; k < 8; k++) for (const s of [-1, 1]) if (R() < 0.6) put('earth', new THREE.CylinderGeometry(1.6, 1.6, 0.12, 12), T(62 + k * 10.5, 0.06, s * 16));
    // the car park, the coaches and the electric trains that bring visitors up from the ticket office
    put('road', new THREE.PlaneGeometry(160, 90).rotateX(-Math.PI / 2), T(470, 0.04, 40));
    for (let k = 0; k < 24; k++) box(k % 3 ? ['car1', 'car2', 'car3'][k % 3] : 'bus', k % 3 ? 1.8 : 2.6, k % 3 ? 1.4 : 3.3, k % 3 ? 4.3 : 12, 410 + (k % 8) * 16, k % 3 ? 0.7 : 1.65, 20 + Math.floor(k / 8) * 18);
    for (let k = 0; k < 4; k++) box('bus', 2.2, 2.4, 6, 240 + k * 7, 1.2, 9);
    box('stone2', 40, 5, 22, 520, 2.5, -30);   // ticket office and shops
    people(150, () => [50 + R() * 230, (R() - 0.5) * 16], null);
    people(40, () => [levels[1].x0 + 2 + R() * 12, (R() - 0.5) * 90, levels[1].y], null);
    people(50, () => [levels[2].x0 + 30 + R() * 14, (R() - 0.5) * 80, levels[2].y], null);
  }
  if (!lite) {
    // the temple of Mentuhotep II (about 2000 BC), just to the south: a terraced temple, then whole, today a low ruin
    const mx = 105, mz = 125;
    if (!ruin) { box('stone', 60, 5, 46, mx, 2.5, mz); box('stone', 40, 6, 40, mx - 6, 8, mz); box('stone', 24, 8, 24, mx - 6, 15, mz);
      for (let k = 0; k < 12; k++) box('stone', 1.0, 4.6, 1.0, mx + 30.5, 2.3, mz - 20 + k * 3.6); }
    else { box('rubble', 60, 2.0, 46, mx, 1.0, mz); box('rubble', 40, 3.2, 40, mx - 6, 2.5, mz);
      for (let k = 0; k < 30; k++) box('rubble', 1 + R() * 2, 0.4 + R() * 1.6, 1 + R() * 2, mx - 30 + R() * 60, 0.3, mz - 23 + R() * 46); }
    // desert hills to the north and south, the green fields of the valley in the distance
    for (let k = 0; k < 30; k++) { const side = k % 2 ? -1 : 1, g = new THREE.SphereGeometry(40 + R() * 60, 10, 6); g.scale(1.6, 0.35 + R() * 0.25, 1);
      put('sand', g, T(160 + R() * 600, -6, side * (190 + R() * 300))); }
    put('leaf', new THREE.PlaneGeometry(1600, 3000).rotateX(-Math.PI / 2), T(1700, 0.02, 0));
  }
  if (lite) box('base', 230, 1.0, WID + 10, 40, -0.5, 0);

  const group = new THREE.Group();
  for (const key of Object.keys(buckets)) {
    let g = mergeGeometries(buckets[key], false);
    g = mergeVertices(g, 1e-3);
    const mat = new THREE.MeshStandardMaterial({color: C[key], roughness: key === 'gold' ? 0.35 : key.startsWith('car') || key === 'bus' ? 0.4 : 0.88,
      metalness: key === 'gold' ? 0.8 : 0, side: THREE.DoubleSide, name: key});
    const mesh = new THREE.Mesh(g, mat); mesh.name = key;
    mesh.castShadow = !['ground', 'paving', 'road', 'sand', 'plateau'].includes(key); mesh.receiveShadow = true;
    group.add(mesh);
  }
  return group;
}
