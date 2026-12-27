/* The Lighthouse of Alexandria, in metres, y up, x = east, z = south (the city is to the south, the open sea north).
   build('splendor'): about 250 BC, after the reconstruction of Hermann Thiersch (1909): on the eastern tip of the
   island of Pharos, a walled court with corner towers, a square tower of about 60 m with many windows and tritons
   at its corners, an octagonal tower of about 30 m, a round lantern with the fire, and a statue on top, more than
   100 m in all; the causeway (Heptastadion) to the city, ships in the harbour. build('today'): the Citadel of
   Qaitbay, built in 1477 on the same spot: a square keep with round corner towers and a small minaret inside a
   ring of walls and towers, the Corniche of Alexandria with its buildings and fishing boats. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {ground: 0xc9b98f, marble: 0xefe7d6, stone: 0xe3d7bd},
  today: {ground: 0xbcae88, stone: 0xd6c39b, stone2: 0xc9b285, house: 0xe9e2d2, house2: 0xd8c8a8, house3: 0xc9b9a0}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 53), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, ell, column, pediment, roof, people, tree, boat, finish} = K;
  // the island tip: a low rocky platform
  const isle = new THREE.CylinderGeometry(120, 130, 3, 28); isle.scale(1, 1, 0.8);
  put(ruin ? 'paving' : 'rock', isle, T(0, -1.0, 0));
  if (!lite) put('water', new THREE.PlaneGeometry(8000, 8000).rotateX(-Math.PI / 2), T(0, 0.02, 0));
  if (!ruin) {
    // the court: a wall with corner towers
    const CW = 160;
    box('stone', CW, 0.6, CW, 0, 0.8, 0);
    for (const [w, d, x, z] of [[CW, 3, 0, -CW / 2], [CW, 3, 0, CW / 2], [3, CW, -CW / 2, 0], [3, CW, CW / 2, 0]]) box('stone', w, 9, d, x, 4.5, z);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) { box('stone', 9, 13, 9, sx * CW / 2, 6.5, sz * CW / 2); }
    box('dark', 8, 6, 3.2, 0, 3.5, CW / 2);
    // the square tower, tapering slightly, with windows and a cornice
    const H1 = 60, B0 = 1.1, W0 = 31, W1 = 27;
    const sq = new THREE.CylinderGeometry(W1 / Math.SQRT2, W0 / Math.SQRT2, H1, 4, 1); sq.rotateY(Math.PI / 4);
    put('marble', sq, T(0, B0 + H1 / 2, 0), true);
    box('marble', W0 + 4, 3, W0 + 4, 0, B0 + 1.5, 0);
    if (!lite) for (let r = 0; r < 9; r++) for (let c = 0; c < 4; c++) for (let f = 0; f < 4; f++) {
      const y = B0 + 6 + r * 6, w = W0 - (W0 - W1) * (y - B0) / H1, a = f * Math.PI / 2, off = -w / 2 + 4.5 + c * (w - 9) / 3;
      box('dark', 0.2, 2.6, 1.4, Math.cos(a) * (w / 2 + 0.05) - Math.sin(a) * off, y, Math.sin(a) * (w / 2 + 0.05) + Math.cos(a) * off, -a);
    }
    box('marble', W1 + 3, 2.2, W1 + 3, 0, B0 + H1 + 1.1, 0);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) { cyl('bronze', 0.7, 0.5, 3.4, sx * (W1 / 2), B0 + H1 + 2.2, sz * (W1 / 2), 8); }   // tritons blowing conches at the corners
    // the octagonal tower
    const H2 = 30, Y2 = B0 + H1 + 2.2;
    put('marble', new THREE.CylinderGeometry(8.2, 9.2, H2, 8, 1), T(0, Y2 + H2 / 2, 0), true);
    box('marble', 20, 1.6, 20, 0, Y2 + H2 + 0.8, 0);
    // the round lantern with its columns, the fire, and the statue on a small dome
    const Y3 = Y2 + H2 + 1.6;
    cyl('marble', 6, 6.5, 1.5, 0, Y3, 0, 20);
    for (let k = 0; k < 8; k++) { const a = k / 8 * Math.PI * 2; column('marble', Math.cos(a) * 5, Math.sin(a) * 5, Y3 + 1.5, 7, 0.4, {flutes: false}); }
    ell('fire', 3.2, 2.8, 3.2, 0, Y3 + 4.2, 0, 14);
    cyl('marble', 6.2, 6.2, 1.2, 0, Y3 + 8.5, 0, 20);
    put('marble', new THREE.SphereGeometry(5.5, 18, 8, 0, Math.PI * 2, 0, Math.PI / 2), T(0, Y3 + 9.7, 0));
    cyl('bronze', 0.9, 0.7, 5.5, 0, Y3 + 15.2, 0, 10); ell('bronze', 0.6, 0.75, 0.6, 0, Y3 + 21.3, 0, 10);
    put('bronze', new THREE.CylinderGeometry(0.1, 0.1, 5, 6), T(0.9, Y3 + 18.5, 0));
    if (lite) box('base', 180, 1.0, 180, 0, -0.5, 0);
  } else {
    // the Citadel of Qaitbay: outer walls with round towers, the square keep with corner towers and a minaret
    const OW = 150, OD = 130;
    for (const [w, d, x, z] of [[OW, 4, 0, -OD / 2], [OW, 4, 0, OD / 2], [4, OD, -OW / 2, 0], [4, OD, OW / 2, 0]]) box('stone2', w, 10, d, x, 5, z);
    for (let k = 0; k < 10; k++) { const x = -OW / 2 + k * OW / 9; for (const z of [-OD / 2, OD / 2]) cyl('stone2', 4, 4, 12, x, 0, z, 14); }
    box('stone', 30, 17, 30, 0, 8.5, 0);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) { cyl('stone', 4.5, 4.5, 20, sx * 15, 0, sz * 15, 16); if (!lite) for (let k = 0; k < 10; k++) { const a = k / 10 * Math.PI * 2; box('stone', 1.2, 1.3, 1.2, sx * 15 + Math.cos(a) * 4, 20.6, sz * 15 + Math.sin(a) * 4, -a); } }
    if (!lite) for (let k = 0; k < 14; k++) for (const f of [-1, 1]) box('stone', 1.4, 1.2, 1.4, -13 + k * 2, 17.6, f * 15);   // battlements
    cyl('stone', 1.6, 1.3, 14, 4, 17, -4, 10); put('stone', new THREE.ConeGeometry(1.5, 3, 10), T(4, 32.5, -4));
    box('dark', 4, 6, 0.6, 0, 3, 15.2);
    box('paving', OW - 8, 0.3, OD - 8, 0, 0.6, 0);
    if (lite) box('base', 170, 1.0, 150, 0, -0.5, 0);
  }

  if (far) {
    // the city along the shore to the south, the causeway (or today the road) out to the island
    box('ground', 6000, 2.0, 3000, 0, -0.2, 420 + 1500);
    box(ruin ? 'road' : 'stone', 22, 1.6, 300, -160, 0.2, 260);
    if (ruin) {
      box('road', 4000, 0.3, 24, 0, 0.9, 440); box('paving', 4000, 0.3, 10, 0, 0.9, 425);
      for (let k = 0; k < 600; k++) {
        const x = -1500 + R() * 3000, z = 470 + R() * 700, w = 14 + R() * 18, d = 12 + R() * 14, h = 18 + R() * 30;
        box(R() < 0.5 ? 'house' : R() < 0.5 ? 'house2' : 'house3', w, h, d, x, h / 2, z);
      }
      for (let k = 0; k < 40; k++) boat(-600 + R() * 1000, 180 + R() * 200, R() * 3, 8 + R() * 4, false);
      for (let k = 0; k < 30; k++) tree(-1500 + k * 100, 436, 'palm', 1);
      people(80, () => [(R() - 0.5) * 120, (R() - 0.5) * 100, 0.8]);
      people(80, () => [-600 + R() * 1200, 422 + R() * 6, 1]);
    } else {
      for (let k = 0; k < 500; k++) {
        const x = -1500 + R() * 3000, z = 460 + R() * 800, w = 10 + R() * 12, d = 10 + R() * 12, h = 5 + R() * 7;
        box(R() < 0.5 ? 'house' : 'house2', w, h, d, x, h / 2, z, R() * 0.2);
        if (R() < 0.5) K.roof('tile', w + 0.4, d + 0.4, 2, x, h, z, R() * 0.2);
      }
      for (let k = 0; k < 6; k++) { const x = -800 + k * 300; box('marble', 40, 18, 30, x, 9, 520); for (let c = 0; c < 8; c++) column('marble', x - 17 + c * 4.8, 504, 0, 12, 0.6); }
      box('stone', 4000, 8, 6, 0, 4, 450);
      for (let k = 0; k < 18; k++) boat(-600 + R() * 1000, 160 + R() * 240, R() * 3, 24 + R() * 10, true);
      people(60, () => [(R() - 0.5) * 140, 30 + R() * 45, 1.4]);
    }
  }
  return finish();
}
