/* The Colossus of Rhodes, in metres, y up, x = east, z = south (the open sea is to the south and east).
   build('splendor'): about 280 BC, a bronze Helios about 33 m tall with a crown of rays, shading his eyes with his
   right hand, a cloak over his left arm, on a white marble pedestal about 15 m high by the entrance of the harbour;
   where it stood is not known, and it is shown here on the end of the harbour mole (never astride the entrance,
   which is a later legend). Ships, the harbour walls and towers, and the city rising to its acropolis.
   build('today'): Mandraki harbour, with the two columns bearing the bronze stag and doe at its entrance, the fort of
   St Nicholas with its windmills on the mole, yachts and the walls of the medieval town. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {ground: 0xb4a684, bronze: 0xc0904a},
  today: {ground: 0xa89d80, house: 0xf1ece0, house2: 0xe8d9bb, house3: 0xdcc49a, stone: 0xcdbb93}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 41), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, ell, column, pediment, roof, people, tree, boat, finish} = K;
  // the harbour: a basin to the north-west closed by two moles, the entrance between x = -20 and x = 20 at z = 0
  const mole = (x0, z0, x1, z1, w = 14, h = 2.2, key = 'stone') => { const l = Math.hypot(x1 - x0, z1 - z0), a = Math.atan2(z1 - z0, x1 - x0); box(key, l, h, w, (x0 + x1) / 2, h / 2 - 0.6, (z0 + z1) / 2, -a); };
  mole(-260, -60, -26, 0); mole(26, 0, 120, -240);
  if (!lite) put('water', new THREE.PlaneGeometry(6000, 6000).rotateX(-Math.PI / 2), T(0, 0.02, 0));
  if (!ruin) {
    // the pedestal: a stepped base and a tall white drum
    const PX = 30, PZ = -4;
    cyl('marble', 9, 9, 2.0, PX, 0, PZ, 24); cyl('marble', 7.2, 7.2, 1.0, PX, 2.0, PZ, 24);
    cyl('marble', 5.8, 6.4, 11, PX, 3.0, PZ, 24); cyl('marble', 6.8, 6.8, 1.0, PX, 14, PZ, 24);
    const B = 15, S = 33 / 33;   // the figure, about 33 m from the soles to the top of the head
    const F = M4().makeRotationY(-Math.PI / 2 - 0.35).setPosition(PX, B, PZ);   // facing the harbour entrance and the sea, south-west
    const at = (key, g, x, y, z, m) => put(key, g, F.clone().multiply(m ? T(x, y, z).multiply(m) : T(x, y, z)));
    const lim = (key, r0, r1, len, x, y, z, rx = 0, rz = 0) => { const g = new THREE.CylinderGeometry(r1, r0, len, 14); g.translate(0, len / 2, 0); at(key, g, x, y, z, M4().makeRotationFromEuler(new THREE.Euler(rx, 0, rz))); };
    const e = (key, a, b, c, x, y, z) => { const g = new THREE.SphereGeometry(1, 16, 10); g.scale(a, b, c); at(key, g, x, y, z); };
    // a tapered limb or trunk, flattened front to back (x) by sx
    const part = (key, r0, r1, len, x, y, z, rx = 0, rz = 0, sx = 1) => { const g = new THREE.CylinderGeometry(r1, r0, len, 16); g.translate(0, len / 2, 0); g.scale(sx, 1, 1); at(key, g, x, y, z, M4().makeRotationFromEuler(new THREE.Euler(rx, 0, rz))); };
    // legs, slightly apart, the left a little forward; a support of drapery behind the right leg
    part('bronze', 0.75, 0.55, 8.0, 0, 0.9, -1.7, 0, 0.02);  part('bronze', 1.25, 0.8, 8.3, 0, 8.9, -1.65, 0, 0.0);
    part('bronze', 0.75, 0.55, 8.0, 1.2, 0.9, 1.7, 0, -0.08); part('bronze', 1.25, 0.8, 8.3, 0.6, 8.9, 1.6, 0, -0.07);
    for (const [x, z] of [[0.5, -1.7], [1.7, 1.75]]) e('bronze', 1.5, 0.5, 0.75, x, 0.9, z);
    part('bronze', 1.8, 1.5, 12, -2.0, 0, -2.4, 0, 0, 0.8);
    // body: pelvis, torso widening to the chest, shoulders, neck, head
    part('bronze', 2.4, 2.2, 3.2, 0.2, 16.6, 0, 0, 0, 0.62);
    part('bronze', 2.2, 2.9, 6.4, 0.25, 19.6, 0, 0, 0, 0.55);
    e('bronze', 1.5, 1.2, 3.6, 0.2, 25.8, 0);
    part('bronze', 0.75, 0.7, 1.8, 0.3, 26.3, 0);
    e('bronze', 1.45, 1.95, 1.35, 0.45, 29.3, 0);
    e('bronze', 0.5, 0.6, 0.4, 1.8, 28.9, 0);                 // nose and brow
    for (let k = 0; k < 9; k++) { const a = (k - 4) * 0.34, g = new THREE.ConeGeometry(0.3, 2.4, 6); g.translate(0, 1.2, 0);
      at('gold', g, 0.3 + Math.cos(a) * 0.9, 30.6, Math.sin(a) * 1.3, M4().makeRotationX(Math.sin(a) * 0.7).multiply(M4().makeRotationZ(-Math.cos(a) * 0.5))); }   // the crown of rays
    // right arm raised to shade the eyes; left arm down, holding the cloak
    part('bronze', 0.7, 0.55, 5.6, 0.3, 25.9, 3.4, -1.25, 0.35); part('bronze', 0.55, 0.45, 4.8, 1.5, 29.0, 7.3, -2.45, 0.7);
    e('bronze', 0.7, 0.35, 0.9, 1.9, 30.2, 2.6);               // the hand at the brow
    part('bronze', 0.7, 0.55, 6.2, 0.3, 25.6, -3.5, 3.0, 0.05); part('bronze', 0.55, 0.45, 5.0, 0.6, 19.6, -3.8, 2.7, -0.2);
    { const g = new THREE.BoxGeometry(1.0, 10, 3.2); at('bronze', g, 0.6, 14.5, -4.6, M4().makeRotationX(0.06)); }   // the cloak hanging from the arm
    if (lite) box('base', 40, 1.0, 40, PX, -0.5, PZ);
  } else {
    // the stag and the doe on their columns at the harbour entrance
    for (const sd of [-1, 1]) {
      const x = sd * 26; cyl('stone', 2.4, 2.4, 1.2, x, 1.0, 0, 16); column('stone', x, 0, 2.2, 9, 0.8, {flutes: false, ionic: false});
      const y = 11.6;
      ell('bronze', 1.6, 0.85, 0.6, x, y + 2.4, 0, 12); for (const [dx, dz] of [[1, -0.3], [1, 0.3], [-1, -0.3], [-1, 0.3]]) put('bronze', new THREE.CylinderGeometry(0.1, 0.12, 1.8, 6), T(x + dx, y + 0.9, dz));
      const neck = new THREE.CylinderGeometry(0.3, 0.4, 1.6, 8); neck.rotateZ(sd > 0 ? 0.5 : -0.5); put('bronze', neck, T(x - sd * 1.6, y + 3.4, 0));
      ell('bronze', 0.6, 0.35, 0.3, x - sd * 2.1, y + 4.2, 0, 8);
      if (sd > 0) for (const dz of [-0.3, 0.3]) { const a = new THREE.CylinderGeometry(0.05, 0.08, 1.6, 4); a.rotateZ(-0.3); put('bronze', a, T(x - 2.0, y + 5.0, dz)); }   // antlers
    }
    // the fort of St Nicholas at the end of the eastern mole, and the windmills
    const fx = 120, fz = -250;
    cyl('stone', 22, 24, 10, fx, 0, fz + 30, 24); cyl('stone', 12, 12, 14, fx, 10, fz + 30, 20);
    if (!lite) for (let k = 0; k < 3; k++) { const x = 60 + k * 18, z = -120 - k * 36; cyl('house', 3.6, 4.2, 9, x, 1.6, z, 14); put('wood', new THREE.ConeGeometry(4.2, 3.2, 14), T(x, 12.2, z));
      for (let b = 0; b < 4; b++) { const s = new THREE.BoxGeometry(0.4, 9, 1.6); s.translate(0, 4.5, 0); put('sail', s, M4().makeRotationY(0.6).multiply(M4().makeRotationX(b * Math.PI / 2 + 0.3)).setPosition(x + 3.5, 10, z)); } }
    if (lite) box('base', 80, 1.0, 30, 0, -0.5, 0);
  }

  if (far) {
    // the shore and the city to the north, the acropolis hill to the west
    box('ground', 3000, 2.0, 1500, 0, 0.4, -260 - 750);
    box('paving', 600, 1.9, 30, -60, 0.4, -255);
    K.hill(-900, -1000, 500, 110, 5, ruin ? 'leaf' : 'rock'); K.hill(-300, -1500, 600, 140, 5, 'rock');
    for (let k = 0; k < 520; k++) {
      const x = -700 + R() * 1400, z = -270 - R() * 650; if (ruin && Math.abs(x + 120) < 200 && z > -560 && z < -270) continue;
      const w = 7 + R() * 8, d = 7 + R() * 7, h = 4 + R() * (ruin ? 8 : 5);
      box(R() < 0.5 ? 'house' : R() < 0.5 ? 'house2' : 'house3', w, h, d, x, 1.4 + h / 2, z, ruin ? 0 : R() * 0.3);
      if (!ruin) K.roof('tile', w + 0.4, d + 0.4, 1.6, x, 1.4 + h, z, R() * 0.3);
    }
    if (ruin) {
      // the walls of the medieval town and the Palace of the Grand Masters
      for (const [w, d, x, z] of [[400, 8, -120, -290], [8, 290, -320, -420], [8, 290, 80, -420], [400, 8, -120, -560]]) box('stone', w, 14, d, x, 7, z);
      box('stone', 70, 26, 60, -240, 13, -500); for (const [x, z] of [[-275, -530], [-205, -530], [-275, -470], [-205, -470]]) cyl('stone', 6, 6, 32, x, 0, z, 14);
      for (let k = 0; k < 22; k++) boat(-230 + k * 9.5, -232 + (k % 2) * 3, Math.PI / 2, 14 + R() * 6, R() < 0.6);
      for (let k = 0; k < 6; k++) boat(-150 + k * 40, 120 + R() * 80, R() * 3, 26, false);
      for (let k = 0; k < 30; k++) tree(-320 + k * 21, -262, 'palm', 1.4);
      people(60, () => [-300 + R() * 520, -258 + R() * 6, 1.4]);
      people(30, () => { const t = 0.08 + R() * 0.4; return [26 + 94 * t + (R() - 0.5) * 8, -240 * t + (R() - 0.5) * 6, 1.6]; });
    } else {
      // harbour towers and walls, warships and merchantmen
      for (const [x, z] of [[-26, 0], [26, 0], [-140, -38], [75, -120]]) cyl('stone', 6, 6, 14, x, 1.0, z, 16);
      for (let k = 0; k < 12; k++) boat(-200 + R() * 240, -60 - R() * 150, R() * 3, 22 + R() * 10, true);
      for (let k = 0; k < 6; k++) boat(-150 + k * 60, 90 + R() * 120, R() * 3, 24 + R() * 8, true);
      box('stone', 1200, 9, 6, -60, 4.5, -275);
      people(90, () => [-280 + R() * 500, -258 + R() * 6, 1.4]);
      K.keepOut([[30, -4, 10]]);
      people(36, () => { const t = 0.05 + R() * 0.4; return [26 + 94 * t + (R() - 0.5) * 8, -240 * t + (R() - 0.5) * 6, 1.6]; });
    }
  }
  return finish();
}
