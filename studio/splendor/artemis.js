/* The Temple of Artemis at Ephesus, in metres, y up, x = east (the long axis), z = south. The front faces west (-x).
   build('splendor') is the Hellenistic temple rebuilt after the fire of 356 BC: a marble platform of about 55 x 115 m
   with steps all round, a double row of Ionic columns some 18 m tall (eight across the front, twenty-one along each
   side), the lower drums of the front columns carved, a tiled roof and pediments, the great altar in front and the
   sanctuary around it. build('today') is the site by Selçuk: a marshy hollow with scattered blocks, the single column
   put back together from fragments, and Ayasuluk hill with its fortress and the Basilica of St John behind. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {ground: 0xb8ab84, leaf: 0x55663a, rock: 0xb6aa90},
  today: {ground: 0x8f9a62, marble: 0xd9d0bd, pmarble: 0xd4cab6, stone: 0xbdb39c, leaf: 0x56663a, rock: 0xaea48a, water: 0x51707a}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 31), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, column, pediment, roof, people, tree, finish} = K;
  const L = 115, W = 55, NI = 21, NJ = 8, COL = 18, RC = 0.9, STEPS = 10, SH = 0.3;
  const TOP = STEPS * SH;   // stylobate level
  const cx = i => -L / 2 + 4 + i * (L - 8) / (NI - 1), cz = j => -W / 2 + 4 + j * (W - 8) / (NJ - 1);

  if (!ruin) {
    // the stepped platform
    for (let s = 0; s < STEPS; s++) box('marble', L + (STEPS - s) * 1.0, SH, W + (STEPS - s) * 1.0, 0, s * SH + SH / 2, 0);
    // double peristyle: the outer ring and a second ring inside it
    for (let i = 0; i < NI; i++) for (let j = 0; j < NJ; j++) {
      const outer = i === 0 || i === NI - 1 || j === 0 || j === NJ - 1;
      const inner = (i === 1 || i === NI - 2 || j === 1 || j === NJ - 2) && !outer;
      if (!outer && !inner) continue;
      column('pmarble', cx(i), cz(j), TOP, COL, RC);
      // the famous carved lower drums on the front columns
      if (i <= 1 && !lite) cyl('pmarble', RC * 1.18, RC * 1.18, 2.2, cx(i), TOP + COL * 0.05, cz(j), 16);
    }
    // the cella (sekos), open to the sky inside according to some reconstructions; here roofed over its porch
    const CL = L - 22, CW = W - 22;
    box('marble', CL, COL, 1.4, 4, TOP + COL / 2, -CW / 2); box('marble', CL, COL, 1.4, 4, TOP + COL / 2, CW / 2);
    box('marble', 1.4, COL, CW, 4 + CL / 2, TOP + COL / 2, 0);
    for (const z of [-CW / 2, CW / 2]) box('marble', 1.4, COL, 8, 4 - CL / 2, TOP + COL / 2, z * 0.72);
    if (!lite) box('dark', 0.4, 12, 9, 4 - CL / 2 - 0.3, TOP + 6, 0);   // the great door
    // entablature: architrave, painted frieze, cornice
    const EH = 4.2, ET = TOP + COL;
    box('marble', L - 4.6, EH * 0.45, W - 4.6, 0, ET + EH * 0.225, 0);
    box('blue', L - 4.4, EH * 0.3, W - 4.4, 0, ET + EH * 0.6, 0);
    if (!lite) for (let k = 0; k < 60; k++) for (const z of [-(W - 4.4) / 2 - 0.02, (W - 4.4) / 2 + 0.02]) box('red', 0.8, EH * 0.22, 0.06, -L / 2 + 3 + k * (L - 6) / 59, ET + EH * 0.6, z);
    box('marble', L - 2.8, EH * 0.25, W - 2.8, 0, ET + EH * 0.875, 0);
    roof('tile', L - 2.8, W - 2.8, 8.5, 0, ET + EH, 0);
    for (const sd of [-1, 1]) {
      pediment('marble', W - 2.8, 8.5, 0.8, sd * (L / 2 - 1.8), ET + EH, 0, Math.PI / 2);
      if (!lite) pediment('blue', W - 8, 6.2, 0.3, sd * (L / 2 - 1.2), ET + EH + 0.6, 0, Math.PI / 2);
      if (!lite) for (const z of [-(W - 2.8) / 2, 0, (W - 2.8) / 2]) cyl('gold', 0.5, 0.2, 1.8, sd * (L / 2 - 1.6), ET + EH + (z ? 0 : 8.5), z, 8);   // acroteria
    }
    // the statue of the goddess inside (seen through the door)
    if (!lite) { cyl('gold', 1.4, 0.9, 6, 30, TOP, 0, 10); put('ivory', new THREE.SphereGeometry(0.7, 10, 8), T(30, TOP + 6.6, 0)); }
    // the great altar in front, west, with its court
    const AX = -L / 2 - 40;
    box('marble', 30, 1.5, 34, AX, 0.75, 0); box('marble', 20, 4.5, 26, AX - 3, 1.5 + 2.25, 0);
    if (!lite) for (let k = 0; k < 9; k++) column('pmarble', AX - 14, -13 + k * 3.25, 1.5, 6, 0.35, {flutes: false});
    if (!lite) { for (let k = 0; k < 5; k++) box('stone', 1.6, 1.1, 1.6, AX + 6, 6.6, -6 + k * 3); }
    if (lite) box('base', L + 110, 1.0, W + 30, -38, -0.5, 0);
  } else {
    // the hollow: the platform's remains lie well below today's ground, often under water
    if (!lite) { put('water', new THREE.PlaneGeometry(70, 46).rotateX(-Math.PI / 2), T(-6, -1.15, 4)); }
    box('stone', L - 10, 0.8, W - 12, 4, -1.0, 0);
    // the single column, re-erected from drums of different columns in 1973
    const cx0 = -L / 2 + 14, cz0 = 6;
    box('stone', 3.6, 1.6, 3.6, cx0, -0.6, cz0);
    for (let k = 0; k < 9; k++) cyl(k % 3 === 1 ? 'stone' : 'marble', RC * (k % 2 ? 0.96 : 1), RC * (k % 2 ? 0.98 : 0.95), 1.45, cx0, 0.2 + k * 1.45, cz0, 18);
    if (!lite) { const nest = new THREE.CylinderGeometry(1.1, 0.7, 0.6, 10); put('wood', nest, T(cx0, 0.2 + 9 * 1.45 + 0.3, cz0)); put('p1', new THREE.SphereGeometry(0.35, 8, 6), T(cx0, 0.2 + 9 * 1.45 + 0.85, cz0)); }   // the storks' nest
    // scattered blocks and drums
    for (let k = 0; k < (lite ? 20 : 70); k++) {
      const x = (R() - 0.5) * (L - 10), z = (R() - 0.5) * (W - 6);
      if (R() < 0.4) { const g = new THREE.CylinderGeometry(RC, RC, 1.2, 14); g.rotateZ(Math.PI / 2); put('marble', g, T(x, -0.4, z, R() * 3)); }
      else box(R() < 0.5 ? 'stone' : 'marble', 1 + R() * 2.5, 0.6 + R(), 1 + R() * 1.5, x, -0.5, z, R() * 3);
    }
    if (lite) box('base', L + 20, 1.0, W + 20, 0, -2.0, 0);
  }

  // ground and setting
  if (!lite) put('ground', new THREE.PlaneGeometry(4000, 4000).rotateX(-Math.PI / 2), T(0, ruin ? 0.0 : -0.01, 0));
  if (ruin && !lite) {   // the sunken site: banks around the hollow
    for (const [w, d, x, z] of [[L + 40, 10, 0, -W / 2 - 14], [L + 40, 10, 0, W / 2 + 14], [10, W + 18, -L / 2 - 18, 0], [10, W + 18, L / 2 + 18, 0]]) box('ground', w, 2.4, d, x, -1.25, z);
    put('ground', new THREE.PlaneGeometry(L + 30, W + 20).rotateX(-Math.PI / 2), T(0, -1.3, 0));
  }
  if (far) {
    // Ayasuluk hill, to the north-east, and the hills of Ephesus to the south
    const hill = K.hill;
    hill(330, -260, 170, 48, 3); hill(-300, 1200, 700, 170, 7); hill(1300, 500, 600, 150, 6); hill(-1300, -900, 600, 110, 6); hill(700, -1300, 600, 120, 6);
    if (ruin) {
      // the fortress on the hill and the basilica of St John below it
      for (let k = 0; k < 14; k++) { const a = k / 14 * Math.PI * 2; box('stone', 22, 8, 4, 330 + Math.cos(a) * 95, 52, -260 + Math.sin(a) * 75, -a + Math.PI / 2); }
      box('stone', 110, 10, 40, 230, 30, -170); for (let k = 0; k < 6; k++) column('stone', 180 + k * 18, -150, 40, 7, 0.5, {flutes: false});
      // the Isa Bey mosque and Selçuk town
      box('stone', 50, 14, 40, 140, 7, -90); cyl('stone', 2, 1.6, 30, 120, 0, -110, 10);
      for (let k = 0; k < 110; k++) {
        const x = 120 + R() * 600, z = -40 - R() * 500; if (Math.hypot(x - 330, z + 260) < 230) continue;
        const w = 8 + R() * 8, h = 6 + R() * 7; box(R() < 0.5 ? 'house' : 'house2', w, h, w * (0.7 + R() * 0.5), x, h / 2, z, R());
      }
      box('road', 900, 0.1, 9, 0, 0.05, -90);
      for (let k = 0; k < 40; k++) tree(-140 + R() * 320, (R() < 0.5 ? -1 : 1) * (60 + R() * 90), R() < 0.3 ? 'cypress' : 'round');
      people(26, () => [-80 + R() * 120, (R() < 0.5 ? -1 : 1) * (W / 2 + 20 + R() * 6)]);
    } else {
      // the sanctuary: a precinct wall, stoas, small buildings, sacred trees, and the city far off
      for (const [w, d, x, z] of [[340, 3, -40, -110], [340, 3, -40, 110], [3, 220, -210, 0], [3, 220, 130, 0]]) box('stone', w, 5, d, x, 2.5, z);
      for (let k = 0; k < 16; k++) column('pmarble', -190 + k * 20, -100, 0, 7, 0.4, {flutes: false});
      roof('tile', 320, 10, 2.5, -40, 7, -100);
      for (let k = 0; k < 10; k++) { const x = -200 + R() * 320, z = 60 + R() * 40; box('house3', 10 + R() * 8, 6, 9, x, 3, z, R() * 0.3); roof('tile', 12, 10, 2.5, x, 6, z, R() * 0.3); }
      for (let k = 0; k < 60; k++) { const x = -200 + R() * 320, z = (R() < 0.5 ? -1 : 1) * (45 + R() * 50); if (Math.abs(z) > 96) continue; tree(x, z, R() < 0.5 ? 'cypress' : 'round'); }
      people(220, () => { let x, z; do { x = -180 + R() * 280; z = (R() - 0.5) * 190; } while ((Math.abs(x) < L / 2 + 8 && Math.abs(z) < W / 2 + 8) || (Math.abs(x + L / 2 + 40) < 17 && Math.abs(z) < 19)); return [x, z]; });
      people(30, () => [-L / 2 - 26 + R() * 10, (R() - 0.5) * 30, 1.5]);
    }
  }
  return finish();
}
