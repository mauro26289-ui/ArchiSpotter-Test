/* The Temple of Zeus at Olympia and the statue by Phidias, in metres, y up, x = east (the long axis), z = south.
   The temple: a Doric peripteros of 6 x 13 columns, 10.4 m tall, on a stylobate of 64.1 x 27.7 m, its entrance
   to the east. Inside, a cella with two storeys of columns and, at the back, the seated Zeus, about 12 m high,
   of ivory (the skin) and gold (the robe) over a wooden frame, on a throne, a Victory in his right hand and a
   sceptre with an eagle in his left, on a dark base with a shallow pool of oil in front.
   build('splendor') shows the temple about 400 BC in the sanctuary (the Altis): the Heraion, the treasuries,
   statues, plane trees and olive trees, the hill of Kronos. build('today') shows the ruin: the platform, the
   drums of the columns lying where the earthquakes threw them, the column put back up in 2004, the pines. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {stone: 0xe2d6bc, stone2: 0xd2c3a2, ground: 0xb5a77f, dark: 0x1f1c1a, ivory: 0xd9bf98},
  today: {stone: 0xbfb39a, stone2: 0xb4a78d, ground: 0x93955e, leaf: 0x4b5e34}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 17), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, ell, column, pediment, roof, people, tree, finish} = K;
  const L = 64.1, W = 27.7, NI = 13, NJ = 6, COL = 10.43, RC = 1.12, ST = 3, SH = 0.5, TOP = ST * SH + 1.5;
  const cx = i => -L / 2 + 2.3 + i * (L - 4.6) / (NI - 1), cz = j => -W / 2 + 2.3 + j * (W - 4.6) / (NJ - 1);
  // the platform: a foundation and three steps
  box('stone2', L + 6, 1.5, W + 6, 0, 0.75, 0);
  for (let s = 0; s < ST; s++) box('stone', L + (ST - s) * 1.0, SH, W + (ST - s) * 1.0, 0, 1.5 + s * SH + SH / 2, 0);
  const CL = 46, CW = 16, cell0 = -L / 2 + 6.5;   // cella from x = cell0 to cell0 + CL
  const sun = opts.view === 'interior';
  if (!ruin) {
    for (let i = 0; i < NI; i++) for (let j = 0; j < NJ; j++) if (i === 0 || i === NI - 1 || j === 0 || j === NJ - 1)
      column('stone', cx(i), cz(j), TOP, COL, RC, {ionic: false});
    // cella walls, with the pronaos and opisthodomos (two columns in antis at each end)
    for (const z of [-CW / 2, CW / 2]) box('stone', CL, COL, 1.0, cell0 + CL / 2, TOP + COL / 2, z);
    box('stone', 1.0, COL, CW, cell0 + 9, TOP + COL / 2, 0);               // the back wall of the cella (west)
    for (const sd of [-1, 1]) box('stone', 1.0, COL, (CW - 6) / 2, cell0 + CL - 9, TOP + COL / 2, sd * (CW / 2 - (CW - 6) / 4));   // front wall with the door
    for (const x of [cell0 + 0.5, cell0 + CL - 0.5]) for (const z of [-2.6, 2.6]) column('stone', x, z, TOP, COL, 0.95, {ionic: false});
    // inside: two rows of seven columns in two storeys, a gallery between them
    for (let k = 0; k < 7; k++) for (const z of [-4.2, 4.2]) {
      const x = cell0 + 11 + k * 3.8;
      column('stone', x, z, TOP, 6.2, 0.45, {ionic: false, flutes: false}); box('stone', 1.3, 0.5, 1.3, x, TOP + 6.45, z);
      column('stone', x, z, TOP + 6.7, 3.7, 0.33, {ionic: false, flutes: false});
    }
    for (const z of [-4.2, 4.2]) box('stone', 27, 0.5, 2.0, cell0 + 22.4, TOP + 6.45, z);
    // the entablature: architrave, triglyph frieze, cornice; tiled roof and the pediments
    const ET = TOP + COL;
    // a hollow frame, so the entablature does not fill the cella above the statue
    const ring = (key, l, w, h, y, t) => { for (const sd of [-1, 1]) { box(key, l, h, t, 0, y, sd * (w - t) / 2); box(key, t, h, w - 2 * t, sd * (l - t) / 2, y, 0); } };
    ring('stone', L - 2.6, W - 2.6, 1.6, ET + 0.8, 3.2);
    ring('blue', L - 2.4, W - 2.4, 1.7, ET + 2.45, 3.2);
    if (!lite) for (let k = 0; k < 52; k++) for (const z of [-(W - 2.4) / 2 - 0.03, (W - 2.4) / 2 + 0.03]) box('dark', 0.5, 1.5, 0.08, -L / 2 + 1.6 + k * (L - 3.2) / 51, ET + 2.45, z);
    box('stone', L - 1.6, 0.6, W - 1.6, 0, ET + 3.6, 0);
    roof('tile', L - 1.6, W - 1.6, 4.2, 0, ET + 3.9, 0);
    box(sun ? 'wood' : 'stone', CL - 2, 0.4, CW - 1, cell0 + CL / 2, ET + 3.4, 0);   // the coffered ceiling
    for (const sd of [-1, 1]) {
      pediment('stone', W - 1.6, 4.2, 0.6, sd * (L / 2 - 0.9), ET + 3.9, 0, Math.PI / 2);
      if (!lite) { pediment('red', W - 5, 3.2, 0.2, sd * (L / 2 - 0.55), ET + 4.2, 0, Math.PI / 2);
        for (let k = 0; k < 13; k++) { const z = -W / 2 + 4 + k * (W - 8) / 12, h = 3.0 * (1 - Math.abs(z) / ((W - 5) / 2)) + 0.4; box('marble', 0.5, h * 0.8, 0.8, sd * (L / 2 - 0.4), ET + 4.25 + h * 0.4, z); } }
      cyl('gold', 0.7, 0.3, 2.2, sd * (L / 2 - 0.9), ET + 3.9 + 4.2, 0, 8);
    }
    // the statue, at the back (west) of the cella, facing east
    const SX = cell0 + 12.5, SY = TOP;
    box('dark', 9.5, 1.1, 6.6, SX, SY + 0.55, 0);                         // the base of dark Eleusinian stone
    box('dark', 7.5, 0.08, 6.4, SX + 9, SY + 0.04, 0);                     // the pool of oil (black limestone)
    if (!lite) for (const sd of [-1, 1]) box('marble', 7.9, 0.3, 0.2, SX + 9, SY + 0.15, sd * 3.3);
    const B = SY + 1.1;
    // throne: seat, legs, back, armrests (ebony and gold)
    box('wood', 4.6, 0.6, 5.6, SX - 0.2, B + 3.0, 0);
    for (const [dx, dz] of [[-2, -2.5], [-2, 2.5], [2, -2.5], [2, 2.5]]) box('gold', 0.6, 3.0, 0.6, SX - 0.2 + dx, B + 1.5, dz);
    box('wood', 0.8, 7.6, 5.6, SX - 2.6, B + 6.4, 0); box('gold', 0.9, 0.5, 5.8, SX - 2.6, B + 10.3, 0);
    for (const sd of [-1, 1]) { box('gold', 3.8, 0.4, 0.5, SX - 0.6, B + 4.9, sd * 2.75); box('gold', 0.5, 1.6, 0.5, SX + 1.1, B + 4.0, sd * 2.75); }
    box('gold', 2.2, 0.5, 4.0, SX + 3.4, B + 0.25, 0);                     // footstool
    // the god: lower body draped in the gold mantle, bare ivory chest, beard, wreath
    for (const sd of [-0.95, 0.95]) {
      const thigh = new THREE.CylinderGeometry(0.72, 0.85, 3.4, 12); thigh.rotateZ(Math.PI / 2); put('gold', thigh, T(SX + 0.9, B + 3.9, sd));
      put('gold', new THREE.CylinderGeometry(0.55, 0.75, 3.6, 12), T(SX + 2.6, B + 2.0, sd));
      box('ivory', 1.5, 0.5, 0.75, SX + 3.1, B + 0.7, sd);                // feet in gold sandals, here ivory toes
    }
    box('gold', 3.6, 1.2, 1.4, SX + 0.7, B + 3.9, 0);                    // the mantle over the lap
    box('gold', 0.5, 3.4, 2.6, SX + 2.6, B + 2.1, 0);                    // and falling between the knees
    ell('ivory', 0.85, 1.8, 1.2, SX - 1.0, B + 6.5, 0, 16);                // chest
    ell('ivory', 0.65, 0.55, 1.95, SX - 1.0, B + 8.0, 0, 14);                // shoulders
    ell('gold', 1.0, 2.0, 0.7, SX - 1.0, B + 6.6, -0.95, 14);            // the mantle over the left shoulder
    put('ivory', new THREE.CylinderGeometry(0.42, 0.5, 1.3, 10), T(SX - 0.7, B + 9.1, 0));
    ell('ivory', 0.8, 0.95, 0.75, SX - 0.5, B + 10.3, 0, 16);
    if (!lite) for (const sd of [-0.28, 0.28]) box('dark', 0.1, 0.12, 0.2, SX + 0.28, B + 10.45, sd);               // head
    ell('gold', 0.42, 0.55, 0.6, SX - 0.05, B + 9.7, 0, 12);              // the beard (gilded)
    ell('gold', 0.8, 0.4, 0.8, SX - 0.7, B + 11.0, 0, 12);                // hair
    put('leaf', new THREE.TorusGeometry(0.78, 0.12, 6, 18).rotateX(Math.PI / 2), T(SX - 0.55, B + 10.8, 0));   // olive wreath
    // right arm forward with the Victory; left arm up holding the sceptre topped by an eagle
    const armR = new THREE.CylinderGeometry(0.4, 0.5, 3.0, 10); armR.rotateZ(Math.PI / 2 + 0.25); put('ivory', armR, T(SX + 0.4, B + 5.4, 1.75));
    box('gold', 0.5, 1.6, 0.5, SX + 1.9, B + 6.4, 1.75); put('ivory', new THREE.SphereGeometry(0.28, 8, 6), T(SX + 1.9, B + 7.45, 1.75));
    for (const sd of [-1, 1]) box('gold', 0.9, 0.06, 0.45, SX + 1.75, B + 7.0, 1.75 + sd * 0.4, sd * 0.4);   // her wings
    const armL = new THREE.CylinderGeometry(0.4, 0.5, 2.6, 10); armL.rotateX(-0.5); put('ivory', armL, T(SX - 0.7, B + 7.2, -2.2));
    put('gold', new THREE.CylinderGeometry(0.12, 0.12, 11, 8), T(SX - 0.3, B + 5.6, -2.7));
    ell('gold', 0.35, 0.3, 0.55, SX - 0.3, B + 11.3, -2.7, 8);
    if (lite) box('base', L + 12, 1.0, W + 12, 0, -0.5, 0);
  } else {
    // the column put back up in 2004, near the south-west corner
    column('stone', cx(0), cz(NJ - 1), TOP, COL, RC, {ionic: false});
    // the drums of the other columns lie in rows, as the earthquakes threw them down
    for (let i = 0; i < NI; i++) for (let j = 0; j < NJ; j++) {
      if (!(i === 0 || i === NI - 1 || j === 0 || j === NJ - 1) || (i === 0 && j === NJ - 1)) continue;
      const out = j === 0 ? -1 : j === NJ - 1 ? 1 : 0, along = i === 0 ? -1 : i === NI - 1 ? 1 : 0;
      const a = out ? (out > 0 ? Math.PI / 2 : -Math.PI / 2) : (along > 0 ? 0 : Math.PI);
      const n = lite ? 3 : 6, keep = R();
      if (keep < 0.25) { cyl('stone', RC, RC * 0.95, 1.0 + R() * 1.5, cx(i), TOP, cz(j), 16); continue; }
      for (let k = 0; k < n; k++) {
        const d = 2.0 + k * 1.75, g = new THREE.CylinderGeometry(RC * 0.95, RC, 1.6, 16); g.rotateZ(Math.PI / 2);
        const x = cx(i) + Math.cos(a) * d * (out ? 0.15 : 1), z = cz(j) + Math.sin(a) * d;
        put('stone', g, T(x + (R() - 0.5) * 0.6, RC * 0.9 + (k < 2 ? 0.8 : 0), z, a + (R() - 0.5) * 0.4 + Math.PI / 2 * (out ? 1 : 0)));
      }
      if (!lite && R() < 0.5) box('stone', 2.5, 1.0, 2.5, cx(i) + Math.cos(a) * 12, 0.5, cz(j) + Math.sin(a) * 12, R());   // a capital
    }
    // the cella floor and the base of the statue, still visible
    box('stone2', CL, 0.3, CW, cell0 + CL / 2, TOP - 0.1, 0); box('dark', 9.5, 0.4, 6.6, cell0 + 12.5, TOP + 0.2, 0);
    if (lite) box('base', L + 30, 1.0, W + 30, 0, -0.5, 0);
  }
  if (!lite) put('ground', new THREE.PlaneGeometry(4000, 4000).rotateX(-Math.PI / 2), T(0, -0.01, 0));

  if (far) {
    const hk = ruin ? 'leaf' : 'rock';
    K.hill(-60, -230, 110, 55, 3, hk);   // the hill of Kronos, north
    K.hill(900, -900, 600, 150, 5, hk); K.hill(-1000, 800, 600, 130, 5, hk); K.hill(1100, 900, 500, 110, 5, hk);
    // the Heraion, north-west, and the treasuries terrace under the hill
    const hx = -95, hz = -75;
    box('stone', 52, 1.2, 20, hx, 0.6, hz);
    for (let i = 0; i < 16; i++) for (const z of [-8.5, 8.5]) column(ruin ? 'stone' : 'stone', hx - 24 + i * 3.2, hz + z, 1.2, ruin && (i % 3) ? 1.5 + R() : 5.2, 0.55, {ionic: false, part: ruin && (i % 3) ? 0.3 : 1});
    for (const x of [-24, 24]) for (const z of [-5.5, -2, 2, 5.5]) column('stone', hx + x, hz + z, 1.2, ruin ? 1.5 : 5.2, 0.55, {ionic: false, part: ruin ? 0.3 : 1});
    if (!ruin) { box('brick', 40, 5.2, 10, hx, 1.2 + 2.6, hz); box('stone', 52, 1.0, 20, hx, 6.9, hz); roof('tile', 52, 20, 2.8, hx, 7.4, hz); }
    for (let k = 0; k < 11; k++) { const x = -60 + k * 13, z = -120; box('stone', 10, ruin ? 0.8 : 6, 9, x, ruin ? 0.4 : 3, z); if (!ruin) { roof('tile', 9.5, 10.5, 1.8, x, 6, z, Math.PI / 2); pediment('stone', 10, 1.8, 0.4, x, 6, z + 4.6); } }
    if (!ruin) {
      // the Altis: its wall, statues and votive bronze Zeuses, the great altar of ash, plane and olive trees
      for (const [w, d, x, z] of [[260, 2, 10, -100], [260, 2, 10, 110], [2, 210, -120, 5], [2, 210, 140, 5]]) box('stone', w, 3.2, d, x, 1.6, z);
      for (let k = 0; k < 40; k++) { const x = -110 + R() * 240, z = (R() < 0.5 ? -1 : 1) * (W / 2 + 10 + R() * 70); if (Math.abs(z) > 98) continue; box('stone', 1.4, 1.6, 1.4, x, 0.8, z); put('bronze', new THREE.CylinderGeometry(0.3, 0.4, 2.2, 8), T(x, 2.7, z)); }
      cyl('stone2', 8, 6, 4, -45, 0, -45, 18); cyl('dark', 5.5, 3, 2.2, -45, 4, -45, 14);   // the great altar of Zeus, built of ash
      for (let k = 0; k < 70; k++) { const x = -115 + R() * 250, z = (R() - 0.5) * 205; if (Math.abs(x) < L / 2 + 8 && Math.abs(z) < W / 2 + 8) continue; if (Math.hypot(x - hx, z - hz) < 32) continue; tree(x, z, R() < 0.6 ? 'round' : 'cypress'); }
      K.keepOut([[-45, -45, 10], [hx, hz, 30]]);
      people(200, () => { let x, z; do { x = -115 + R() * 250; z = (R() - 0.5) * 200; } while (Math.abs(x) < L / 2 + 6 && Math.abs(z) < W / 2 + 6); return [x, z]; });
      people(24, () => [L / 2 + 5 + R() * 10, (R() - 0.5) * 20]);
      if (sun) people(14, () => [cell0 + 28 + R() * 14, (R() - 0.5) * 6, TOP], true);
    } else {
      // pines over the ruins, paths and visitors
      for (let k = 0; k < 90; k++) { const x = -150 + R() * 320, z = (R() - 0.5) * 260; if (Math.abs(x) < L / 2 + 14 && Math.abs(z) < W / 2 + 14) continue; if (Math.hypot(x - hx, z - hz) < 32) continue; tree(x, z, R() < 0.7 ? 'pine' : 'round'); }
      box('paving', 200, 0.05, 4, 10, 0.03, 26); box('paving', 4, 0.05, 160, 48, 0.03, 0);
      people(60, () => [-60 + R() * 140, 24 + R() * 5]);
      people(30, () => [44 + R() * 8, (R() - 0.5) * 120]);
    }
  }
  return finish();
}
