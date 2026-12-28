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
    const B = 15;   // the figure, about 33 m from the soles to the top of the head, standing in a gentle contrapposto
    const F = M4().makeRotationY(-Math.PI / 2 - 0.35).setPosition(PX, B, PZ);   // facing the harbour entrance and the sea, south-west
    // local axes of the figure: x forward (the way he looks), y up, z to his right
    const SEG = lite ? 12 : 24;
    let cur = M4();   // extra pose transform for the part being built (upper body lean, head turn)
    const at = (key, g, m) => put(key, g, F.clone().multiply(cur).multiply(m));
    const about = (px, py, pz, r) => T(px, py, pz).multiply(r).multiply(T(-px, -py, -pz));
    // contrapposto: the upper body leans over the weight-bearing right leg, the shoulders dip to that side
    const UPPER = T(0, 0, 0.35).multiply(about(0, 15.8, 0, M4().makeRotationX(0.05)));
    const HEAD = UPPER.clone().multiply(about(0.25, 29.4, 0, M4().makeRotationY(-0.22).multiply(M4().makeRotationZ(0.06))));
    const V = (p) => new THREE.Vector3(p[0], p[1], p[2]);
    const ball = (key, r, p, sx = 1, sy = 1, sz = 1) => { const g = new THREE.SphereGeometry(r, SEG, Math.round(SEG * 0.6)); g.scale(sx, sy, sz); at(key, g, T(p[0], p[1], p[2])); };
    // a tapered limb from a to b (radius r0 at a, r1 at b), flattened front to back by fx, rounded at both ends
    const bone = (key, pa, pb, r0, r1, fx = 1, ends = true) => {
      const A = V(pa), D = V(pb).sub(A), len = D.length();
      const g = new THREE.CylinderGeometry(r1, r0, len, SEG, 4); g.translate(0, len / 2, 0); g.scale(fx, 1, 1);
      const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), D.normalize());
      at(key, g, new THREE.Matrix4().compose(A, q, new THREE.Vector3(1, 1, 1)));
      if (ends) { ball(key, r0 * 0.98, pa, fx, 1, 1); ball(key, r1 * 0.98, pb, fx, 1, 1); }
    };
    // a body of revolution from a profile [y, half-width] with a depth/width ratio, smooth from hips to neck
    const lathe = (key, prof, depth, x = 0, z = 0) => {
      const g = new THREE.LatheGeometry(prof.map(([y, r]) => new THREE.Vector2(r, y)), SEG * 2); g.scale(1, 1, 1); g.rotateY(Math.PI / 2);
      g.scale(depth, 1, 1); at(key, g, T(x, 0, z));
    };
    cur = UPPER;
    // torso: hips, waist, ribcage, broad shoulders, closing at the neck
    lathe('bronze', [[14.6, 0.01], [14.7, 2.3], [15.6, 2.75], [16.8, 2.85], [18.2, 2.55], [19.6, 2.35], [21.0, 2.5], [22.6, 2.85],
      [24.2, 3.15], [25.6, 3.4], [26.6, 3.45], [27.3, 3.0], [27.8, 1.9], [28.0, 0.95], [28.05, 0.01]], 0.6);
    ball('bronze', 1.45, [0.95, 24.3, 1.35], 0.55, 0.75, 1); ball('bronze', 1.45, [0.95, 24.3, -1.35], 0.55, 0.75, 1);   // chest
    ball('bronze', 1.5, [0.75, 20.6, 0], 0.45, 1.2, 1.15);                                                               // belly
    ball('bronze', 1.25, [-0.55, 16.6, 1.05], 0.62, 0.9, 0.9); ball('bronze', 1.25, [-0.55, 16.6, -1.05], 0.62, 0.9, 0.9);   // buttocks
    ball('bronze', 1.2, [0, 27.1, 3.35], 0.85, 0.85, 1); ball('bronze', 1.2, [0, 27.1, -3.35], 0.85, 0.85, 1);         // shoulders
    // neck and head (Helios is young and beardless), hair, crown of seven rays; the head turned a little to his right, raised toward the sea
    bone('bronze', [0, 27.6, 0], [0.25, 29.4, 0], 0.95, 0.82, 1, false);
    cur = HEAD;
    ball('bronze', 1.5, [0.25, 30.9, 0], 1.0, 1.25, 0.86);                       // skull and face
    ball('bronze', 0.95, [0.75, 29.9, 0], 0.95, 0.85, 1.05);                      // jaw and chin
    ball('bronze', 1.58, [0.05, 31.25, 0], 0.98, 1.0, 0.9);                      // hair, a little fuller at the back
    if (!lite) {
      { const g = new THREE.ConeGeometry(0.28, 0.85, 8); g.rotateZ(-Math.PI / 2 + 0.35); at('bronze', g, T(1.55, 30.65, 0)); }   // nose
      for (const sd of [-1, 1]) { ball('dark', 0.16, [1.42, 31.1, sd * 0.5], 0.5, 0.7, 1.2); ball('bronze', 0.32, [1.3, 31.45, sd * 0.5], 0.6, 0.35, 1.3); }   // eyes and brows
      for (const sd of [-1, 1]) ball('bronze', 0.33, [0.05, 30.8, sd * 1.32], 0.6, 1, 0.45);   // ears
    }
    { const g = new THREE.TorusGeometry(1.42, 0.16, 8, SEG * 2); g.rotateX(Math.PI / 2); g.scale(1.02, 1, 0.9); at('gold', g, T(0.15, 32.0, 0)); }
    for (let k = 0; k < 7; k++) {
      const a = (k - 3) * 0.42, g = new THREE.ConeGeometry(0.34, 3.0, 8); g.translate(0, 1.5, 0);
      const dir = new THREE.Vector3(Math.cos(a) * 0.62, 0.78, Math.sin(a) * 0.62).normalize();
      const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
      at('gold', g, new THREE.Matrix4().compose(new THREE.Vector3(0.15 + Math.cos(a) * 1.25, 32.0, Math.sin(a) * 1.15), q, new THREE.Vector3(1, 1, 0.45)));
    }
    cur = M4();
    // legs: the weight on the right leg, the left relaxed, its knee a little forward and bent
    bone('bronze', [0, 16.25, 1.85], [0.1, 8.9, 1.5], 1.95, 1.12, 0.92);           // right thigh
    bone('bronze', [0.1, 8.9, 1.5], [-0.1, 5.2, 1.4], 1.12, 1.25, 0.92, false);  // calf
    bone('bronze', [-0.1, 5.2, 1.4], [-0.05, 1.0, 1.35], 1.25, 0.62, 0.92);     // shin to ankle
    bone('bronze', [0, 15.75, -1.25], [0.9, 9.1, -1.95], 1.9, 1.12, 0.92);          // left thigh
    bone('bronze', [0.9, 9.1, -1.95], [0.35, 5.3, -2.15], 1.12, 1.22, 0.92, false);
    bone('bronze', [0.35, 5.3, -2.15], [-0.35, 1.05, -2.35], 1.22, 0.62, 0.92);
    ball('bronze', 1.0, [-0.45, 6.4, 1.4], 0.75, 1.6, 0.95); ball('bronze', 1.0, [0.05, 6.5, -2.1], 0.75, 1.6, 0.95);   // calves
    ball('bronze', 0.85, [0.75, 0.55, 1.45], 1.9, 0.62, 0.9); ball('bronze', 0.85, [0.4, 0.55, -2.45], 1.9, 0.62, 0.9);   // feet
    cur = UPPER;
    // right arm raised, the hand shading the eyes; left arm lowered and bent, the cloak hanging from the forearm
    bone('bronze', [0, 27.0, 3.6], [1.9, 28.6, 5.1], 1.25, 0.95, 0.9);
    bone('bronze', [1.9, 28.6, 5.1], [2.15, 31.35, 1.55], 0.92, 0.58, 0.9);
    ball('bronze', 0.62, [2.05, 31.7, 0.85], 0.55, 0.35, 1.25);                  // hand over the brow
    bone('bronze', [0, 26.9, -3.6], [0.25, 21.6, -4.35], 1.25, 0.95, 0.9);
    bone('bronze', [0.25, 21.6, -4.35], [2.45, 19.4, -4.0], 0.92, 0.6, 0.9);
    ball('bronze', 0.6, [2.85, 19.2, -3.95], 1.1, 0.7, 0.65);                    // hand
    // the cloak: over the left shoulder, around the forearm, then falling in folds to the base, where it steadies the statue
    ball('bronze', 1.25, [0, 27.4, -3.0], 1.05, 0.55, 1.15);
    bone('bronze', [-0.6, 27.2, -2.8], [-0.9, 22.0, -4.6], 0.75, 1.05, 0.7);
    ball('bronze', 1.05, [2.2, 19.6, -4.25], 1.6, 0.6, 1.0);                   // the cloak gathered on the forearm
    // the falling cloth, in the figure's own frame: it starts where the forearm now is and hangs in a gentle curve,
    // gathered and narrow at the top, opening into deep, uneven folds and spreading on the base
    const hand = new THREE.Vector3(2.2, 19.2, -4.25).applyMatrix4(UPPER);
    cur = M4();
    {
      const NV = lite ? 10 : 28, NU = lite ? 28 : 80, pos = [], idx = [];
      const bot = [1.7, 0.15, -4.9];
      for (let j = 0; j <= NV; j++) {
        const v = j / NV, e = v * v * (3 - 2 * v);
        const cx = hand.x + (bot[0] - hand.x) * e + 0.5 * Math.sin(v * Math.PI), cy = hand.y + (bot[1] - hand.y) * v;
        const cz = hand.z + (bot[2] - hand.z) * e - 0.45 * Math.sin(v * Math.PI);
        const ra = 0.55 + 1.9 * Math.pow(v, 0.6) + 0.45 * Math.pow(v, 6), rb = 0.35 + 0.55 * v + 0.35 * Math.pow(v, 6);
        const tw = 0.5 * v;   // the cloth turns slowly as it falls
        for (let i = 0; i < NU; i++) {
          const th = i / NU * Math.PI * 2;
          const fold = (0.08 + 0.2 * v) * Math.sin(th * 5 + v * 2.2) + (0.04 + 0.08 * v) * Math.sin(th * 11 + 1.3 + v * 4);
          const lx = Math.cos(th) * ra * (1 + fold), lz = Math.sin(th) * rb * (1 + fold);
          pos.push(cx + lx * Math.cos(tw) - lz * Math.sin(tw), cy, cz + lx * Math.sin(tw) + lz * Math.cos(tw));
        }
      }
      for (let j = 0; j < NV; j++) for (let i = 0; i < NU; i++) { const a0 = j * NU + i, a1 = j * NU + (i + 1) % NU, b0 = a0 + NU, b1 = a1 + NU; idx.push(a0, b0, a1, a1, b0, b1); }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
      at('bronze', g, M4());
    }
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
