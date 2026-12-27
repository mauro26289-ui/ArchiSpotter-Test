/* The Mausoleum at Halicarnassus (Bodrum), in metres, y up, x = east, z = south (the harbour is to the south).
   build('splendor'): the tomb of Mausolus about 350 BC, about 45 m high, after the usual reconstruction from Pliny:
   a high stepped podium with sculpture friezes and statues, a colonnade of 36 Ionic columns round the burial chamber,
   a stepped pyramid of 24 steps and a marble chariot with four horses on top, in its walled court above the harbour
   of Halicarnassus. build('today'): the site, a sunken rectangle with the rock-cut foundations, blocks and column
   drums, among the white houses of Bodrum, with the castle of St Peter in the harbour. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {ground: 0xb8a985, house: 0xe0d2b4, house2: 0xd5c09a},
  today: {ground: 0xa59a78, marble: 0xd9d1c0, pmarble: 0xd6cdbb, house: 0xf4f1ea, house2: 0xece6da, house3: 0xe7dcc8}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 23), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, ell, column, pediment, people, tree, boat, finish} = K;
  const PL = 38, PW = 32, PH = 20;            // the podium
  const NI = 11, NJ = 9, COL = 11.5, RC = 0.55;
  if (!ruin) {
    // stepped podium: three tiers, with friezes (painted blue background) and statues on the ledges
    const tiers = [[PL + 4, 3, PW + 4], [PL + 2, 9, PW + 2], [PL, 8, PW]];
    let y = 0;
    for (const [l, h, w] of tiers) { box('marble', l, h, w, 0, y + h / 2, 0); y += h; }
    if (!lite) for (const [yy, l, w] of [[11.2, PL + 2.05, PW + 2.05], [18.6, PL + 0.05, PW + 0.05]]) {
      box('blue', l, 1.6, w, 0, yy, 0);
      for (let k = 0; k < 40; k++) for (const sd of [-1, 1]) { box('pmarble', 0.5, 1.2, 0.08, -l / 2 + 1 + k * (l - 2) / 39, yy, sd * (w / 2 + 0.02)); }
      for (let k = 0; k < 34; k++) for (const sd of [-1, 1]) { box('pmarble', 0.08, 1.2, 0.5, sd * (l / 2 + 0.02), yy, -w / 2 + 1 + k * (w - 2) / 33); }
    }
    // statues standing on the ledges of the podium
    if (!lite) for (const [yy, l, w] of [[3, PL + 3, PW + 3], [12, PL + 1.5, PW + 1.5]])
      for (let k = 0; k < 14; k++) for (const sd of [-1, 1]) {
        const x = -l / 2 + 1.5 + k * (l - 3) / 13; cyl('pmarble', 0.35, 0.3, 2.2, x, yy, sd * (l === 0 ? 0 : w / 2 - 0.4), 8); put('pmarble', new THREE.SphereGeometry(0.25, 8, 6), T(x, yy + 2.45, sd * (w / 2 - 0.4)));
      }
    // the colonnade round the chamber
    const top = PH, cx = i => -PL / 2 + 1.5 + i * (PL - 3) / (NI - 1), cz = j => -PW / 2 + 1.5 + j * (PW - 3) / (NJ - 1);
    box('marble', PL - 6, COL, PW - 6, 0, top + COL / 2, 0);   // the chamber walls
    for (let i = 0; i < NI; i++) for (let j = 0; j < NJ; j++) if (i === 0 || i === NI - 1 || j === 0 || j === NJ - 1) column('pmarble', cx(i), cz(j), top, COL, RC);
    // statues between the columns
    if (!lite) for (let i = 0; i < NI - 1; i++) for (const sd of [-1, 1]) { const x = (cx(i) + cx(i + 1)) / 2; cyl('pmarble', 0.32, 0.28, 2.4, x, top, sd * (PW / 2 - 1.5), 8); put('pmarble', new THREE.SphereGeometry(0.24, 8, 6), T(x, top + 2.65, sd * (PW / 2 - 1.5))); }
    // entablature
    const ET = top + COL;
    box('marble', PL - 1, 1.2, PW - 1, 0, ET + 0.6, 0);
    box('blue', PL - 0.9, 0.9, PW - 0.9, 0, ET + 1.65, 0);
    box('marble', PL + 0.2, 0.5, PW + 0.2, 0, ET + 2.35, 0);
    // the stepped pyramid, 24 steps
    const P0 = ET + 2.6, steps = 24, sh = 0.29;
    for (let s = 0; s < steps; s++) { const f = 1 - s / steps * 0.62; box('marble', (PL - 0.5) * f, sh, (PW - 0.5) * f, 0, P0 + s * sh + sh / 2, 0); }
    // the chariot with four horses and two figures
    const Q = P0 + steps * sh;
    box('marble', 9, 1.0, 6, 0, Q + 0.5, 0);
    for (let k = 0; k < 4; k++) {
      const z = -2.1 + k * 1.4, H = Q + 1.0;
      ell('pmarble', 2.0, 0.9, 0.55, 1.4, H + 2.2, z, 10);                       // body
      for (const [dx, dz] of [[2.6, -0.25], [2.6, 0.25], [0.2, -0.25], [0.2, 0.25]]) put('pmarble', new THREE.CylinderGeometry(0.16, 0.2, 2.0, 6), T(1.4 + dx - 1.4, H + 1.0, z + dz));
      const neck = new THREE.CylinderGeometry(0.35, 0.5, 1.8, 8); neck.rotateZ(-0.6); put('pmarble', neck, T(3.7, H + 3.2, z));
      ell('pmarble', 0.75, 0.35, 0.3, 4.4, H + 3.9, z, 8);
    }
    box('bronze', 3, 1.4, 3.6, -2.2, Q + 1.7, 0);
    for (const z of [-0.8, 0.8]) { cyl('pmarble', 0.45, 0.4, 3.2, -2.4, Q + 2.4, z, 8); put('pmarble', new THREE.SphereGeometry(0.35, 8, 6), T(-2.4, Q + 5.9, z)); }
    if (lite) box('base', PL + 16, 1.0, PW + 16, 0, -0.5, 0);
    else {
      // the walled court with its propylon on the north side
      box('paving', 105, 0.4, 242 * 0 + 80, 0, 0.2, 0);
      for (const [w, d, x, z] of [[105, 1.6, 0, -40], [105, 1.6, 0, 40], [1.6, 80, -52.5, 0], [1.6, 80, 52.5, 0]]) box('stone', w, 4, d, x, 2, z);
      box('marble', 14, 9, 6, -20, 4.5, -40); for (let k = 0; k < 4; k++) column('pmarble', -24.5 + k * 3, -43.2, 0, 8, 0.4);
      pediment('marble', 14, 2.5, 6, -20, 9, -40);
    }
  } else {
    // the sunken site: the foundation cut in the rock, with blocks, drums and fragments
    box('pit', PL + 4, 0.2, PW + 4, 0, -2.4, 0);
    for (const [w, d, x, z] of [[PL + 6, 2, 0, -(PW + 4) / 2], [PL + 6, 2, 0, (PW + 4) / 2], [2, PW + 4, -(PL + 4) / 2, 0], [2, PW + 4, (PL + 4) / 2, 0]]) box('rock', w, 2.6, d, x, -1.2, z);
    for (let k = 0; k < (lite ? 25 : 70); k++) {
      const x = (R() - 0.5) * (PL + 18), z = (R() - 0.5) * (PW + 18), inPit = Math.abs(x) < PL / 2 + 1 && Math.abs(z) < PW / 2 + 1, y0 = inPit ? -2.3 : 0.2;
      if (R() < 0.3) { const g = new THREE.CylinderGeometry(RC, RC, 1.0, 14); g.rotateZ(Math.PI / 2); put('marble', g, T(x, y0 + RC, z, R() * 3)); }
      else box(R() < 0.6 ? 'stone' : 'marble', 0.8 + R() * 2, 0.5 + R() * 0.8, 0.6 + R() * 1.4, x, y0 + 0.4, z, R() * 3);
    }
    // a few column pieces stood up by the excavators, and the museum shelter
    for (let k = 0; k < 4; k++) column('marble', -14 + k * 4, PW / 2 + 9, 0.2, 2 + R() * 2, RC, {part: 0.6});
    box('stone', 26, 5, 10, 40, 2.5, -38); box('tile', 27, 0.6, 11, 40, 5.3, -38);
    if (lite) box('base', PL + 30, 1.0, PW + 30, 0, -3.0, 0);
  }
  if (!lite && !ruin) put('ground', new THREE.PlaneGeometry(5000, 5000).rotateX(-Math.PI / 2), T(0, -0.01, 0));
  if (!lite && ruin) {   // the ground with a hole for the sunken site
    const hx = (PL + 6) / 2, hz = (PW + 6) / 2, G = 2500;
    for (const [w, d, x, z] of [[2 * G, G - hz, 0, -(G + hz) / 2], [2 * G, G - hz, 0, (G + hz) / 2], [G - hx, 2 * hz, -(G + hx) / 2, 0], [G - hx, 2 * hz, (G + hx) / 2, 0]])
      put('ground', new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2), T(x, -0.01, z));
  }

  if (far) {
    // the harbour to the south, the town on the slopes, the castle (today) on its peninsula
    put('water', new THREE.PlaneGeometry(4000, 2500).rotateX(-Math.PI / 2), T(0, 0.03, 260 + 1250));
    box('sand', 4000, 0.4, 20, 0, 0.0, 250);
    K.hill(-900, -700, 600, 140, 6); K.hill(700, -800, 600, 150, 6); K.hill(-1800, 400, 600, 120, 5); K.hill(1600, 300, 500, 110, 5);
    const town = (n, x0, x1, z0, z1, avoid) => {
      for (let k = 0; k < n; k++) {
        const x = x0 + R() * (x1 - x0), z = z0 + R() * (z1 - z0); if (avoid(x, z)) continue;
        const w = 7 + R() * 7, d = 7 + R() * 6, h = ruin ? 5 + R() * 4 : 4 + R() * 3;
        box(R() < 0.5 ? 'house' : R() < 0.5 ? 'house2' : 'house3', w, h, d, x, h / 2, z, ruin ? R() * 0.3 : 0);
        if (!ruin) K.roof('tile', w + 0.4, d + 0.4, 1.6, x, h, z); else if (!lite && R() < 0.3) box('leaf2', w * 0.5, 0.3, d * 0.5, x, h + 0.15, z);
      }
    };
    if (ruin) {
      town(520, -450, 450, -380, 230, (x, z) => Math.abs(x) < 70 && Math.abs(z) < 56);
      // the castle of St Peter on its peninsula, south-east, built with the stones of the mausoleum
      const cx0 = 330, cz0 = 360;
      box('sand', 200, 1.2, 150, cx0, 0.4, cz0);
      for (const [w, d, x, z] of [[150, 4, 0, -60], [150, 4, 0, 60], [4, 120, -75, 0], [4, 120, 75, 0]]) box('stone', w, 12, d, cx0 + x, 6, cz0 + z);
      for (const [x, z, h] of [[-20, -10, 30], [25, 15, 26], [-50, 40, 18], [55, -40, 20]]) box('stone', 14, h, 14, cx0 + x, h / 2, cz0 + z);
      for (let k = 0; k < 14; k++) boat(-300 + k * 40, 300 + R() * 60, R() * 0.3, 14 + R() * 8, true);
      box('road', 1000, 0.1, 10, 0, 0.06, 64); box('road', 10, 0.1, 400, -80, 0.06, -100);
      for (let k = 0; k < 40; k++) tree(-100 + R() * 200, (R() < 0.5 ? -1 : 1) * (52 + R() * 20), R() < 0.4 ? 'palm' : 'round');
      for (let k = 0; k < 6; k++) box(['car1', 'car2', 'car3'][k % 3], 4.4, 1.5, 1.9, -60 + k * 22, 0.8, 68);
      people(24, () => [(R() - 0.5) * 60, PW / 2 + 6 + R() * 8]);
    } else {
      town(420, -500, 500, -420, 230, (x, z) => Math.abs(x) < 62 && Math.abs(z) < 48);
      for (let k = 0; k < 10; k++) boat(-300 + k * 60, 320 + R() * 120, R() * 0.4, 18 + R() * 6, true);
      for (let k = 0; k < 20; k++) { const x = (R() < 0.5 ? -1 : 1) * (30 + R() * 20), z = (R() - 0.5) * 70; if (Math.hypot(x - 38, z - 36) < 14) continue; tree(x, z, 'cypress'); }
      people(120, () => { let x, z; do { x = (R() - 0.5) * 100; z = (R() - 0.5) * 76; } while (Math.abs(x) < PL / 2 + 4 && Math.abs(z) < PW / 2 + 4); return [x, z, 0.4]; });
    }
  }
  return finish(['pit']);
}
