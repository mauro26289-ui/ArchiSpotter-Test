/* The Hanging Gardens of Babylon, in metres, y up, x = east, z = south; the Euphrates runs north-south to the west.
   Nobody knows whether or where they existed. build('splendor') follows the ancient descriptions (Diodorus, Strabo):
   about 600 BC, a square of terraces rising in steps beside the royal palace and the river, each held up by brick
   vaults, planted with palms, cypresses and other trees, watered by channels fed from the Euphrates by a lifting
   machine; the glazed blue Ishtar Gate, the city walls and the ziggurat Etemenanki in the distance.
   build('today'): the site of Babylon near Hillah: the walls of the Southern Palace rebuilt in the 1980s, low mounds
   of ruins, the replica of the Ishtar Gate, palm groves along the river and the former presidential palace on its
   artificial hill. */
import {kit} from './kit.js';

const COLORS = {
  splendor: {ground: 0xc8b48a, brick: 0xb88f5e, stone: 0xcbb48a, leaf: 0x4f6a30, leaf2: 0x6c8a38, water: 0x3f6f7d},
  today: {ground: 0xc2ae84, brick: 0xb39066, stone: 0xb8a27c, leaf: 0x55663a, leaf2: 0x6f7f3c, house: 0xd9cdb2, water: 0x5a7a72}
};

export function build(variant, opts = {}) {
  const K = kit(variant, opts, COLORS, 61), {THREE, ruin, R, lite, far, put, T, M4, box, cyl, ell, people, tree, finish} = K;
  if (!lite) put('ground', new THREE.PlaneGeometry(6000, 6000).rotateX(-Math.PI / 2), T(0, -0.01, 0));
  // the Euphrates, west of the palace
  if (!lite) put('water', new THREE.PlaneGeometry(130, 6000).rotateX(-Math.PI / 2), T(-210, 0.03, 0));
  if (!ruin) {
    // four terraces, each on a row of brick vaults (arches on the faces), with trees on every level
    const levels = [[120, 7], [96, 7], [72, 7], [48, 7]];
    let y = 0;
    levels.forEach(([w, h], n) => {
      box('brick', w, h, w, 0, y + h / 2, 0);
      box('stone', w + 1, 0.6, w + 1, 0, y + h + 0.3, 0);
      if (!lite) {
        const arches = Math.round(w / 6);
        for (let k = 0; k < arches; k++) for (let f = 0; f < 4; f++) {
          const a = f * Math.PI / 2, off = -w / 2 + 3 + k * (w - 6) / (arches - 1);
          const x = Math.cos(a) * (w / 2 + 0.05) - Math.sin(a) * off, z = Math.sin(a) * (w / 2 + 0.05) + Math.cos(a) * off;
          const g = new THREE.CylinderGeometry(1.6, 1.6, 0.2, 10, 1, false, 0, Math.PI); g.rotateX(Math.PI / 2); g.rotateY(Math.PI / 2);
          put('dark', g, T(x, y + h - 2.6, z, -a)); box('dark', 0.2, h - 3.2, 3.2, x, y + (h - 3.2) / 2, z, -a);
        }
        // hanging plants spilling over the edges
        for (let k = 0; k < Math.round(w / 2.5); k++) for (let f = 0; f < 4; f++) {
          const a = f * Math.PI / 2, off = -w / 2 + 1 + k * 2.5, x = Math.cos(a) * (w / 2 + 0.3) - Math.sin(a) * off, z = Math.sin(a) * (w / 2 + 0.3) + Math.cos(a) * off;
          if (R() < 0.7) { const l = 1.2 + R() * 3; box(R() < 0.5 ? 'leaf' : 'leaf2', 0.35, l, 0.7, x, y + h - l / 2 + 0.2, z, -a); }
        }
      }
      // trees on the terrace (the ring of ground left by the next level up)
      const next = levels[n + 1] ? levels[n + 1][0] : 0, top = y + h + 0.6;
      const count = lite ? 14 : 46;
      for (let k = 0; k < count; k++) {
        const t = R() * 4, f = Math.floor(t), u = t - f, rr = (w / 2 - 3 + (next ? next / 2 + 3 : 0)) / 2 + (R() - 0.5) * 2;
        const ring = next ? (w / 2 + next / 2) / 2 : R() * (w / 2 - 4);
        const along = (u - 0.5) * (w - 6), a = f * Math.PI / 2;
        const x = Math.cos(a) * ring - Math.sin(a) * along, z = Math.sin(a) * ring + Math.cos(a) * along;
        tree(x, z, R() < 0.35 ? 'palm' : R() < 0.5 ? 'cypress' : 'round', top);
      }
      y += h + 0.6;
    });
    // the water channel and the machine that lifted water from the river (a chain of buckets)
    box('water', 2.5, 0.4, 150, -66, 0.3, 0);
    box('brick', 8, y + 4, 8, -64, (y + 4) / 2, -40); box('wood', 2, y + 6, 2, -64, (y + 6) / 2, -45);
    box('water', 1.2, 0.3, 64, -60, y + 0.3, -40 + 0);
    // the palace beside the gardens, east and south
    box('brick', 160, 16, 110, 150, 8, 30); box('stone', 162, 1.2, 112, 150, 16.6, 30);
    if (!lite) for (let k = 0; k < 40; k++) box('brick', 2, 2, 2, 72 + k * 4, 18.2, -25.5);
    box('glaze', 60, 10, 0.6, 150, 7, -25.3);
    if (lite) box('base', 150, 1.0, 150, -10, -0.5, 0);
  } else {
    // mounds of ruins where the gardens are thought to have been, and the excavated vaults of the Southern Palace
    for (let k = 0; k < (lite ? 8 : 26); k++) { const g = new THREE.SphereGeometry(1, 12, 6, 0, Math.PI * 2, 0, Math.PI / 2); const r = 8 + R() * 18; g.scale(r, 1.2 + R() * 3, r * (0.6 + R() * 0.5)); put('ground', g, T((R() - 0.5) * 120, 0, (R() - 0.5) * 120, R() * 3)); }
    if (!lite) for (let k = 0; k < 14; k++) for (let j = 0; j < 3; j++) box('brick', 1.5, 3 + R(), 8, -30 + k * 4, 1.6, 10 + j * 10);   // the vaulted rooms
    // the Southern Palace walls rebuilt in the 1980s
    for (const [w, d, x, z] of [[160, 4, 150, -25], [160, 4, 150, 85], [4, 110, 70, 30], [4, 110, 230, 30], [80, 3, 150, 30], [3, 50, 120, 55]]) box('brick', w, 12, d, x, 6, z);
    if (!lite) for (let k = 0; k < 40; k++) box('brick', 2, 2, 2, 72 + k * 4, 13, -25);
    if (lite) box('base', 150, 1.0, 150, -10, -0.5, 0);
  }

  if (far) {
    // the Ishtar Gate to the north-east and the processional way; the ziggurat to the south; walls; the river banks
    const gx = 200, gz = -160;
    const gate = (s) => { box('glaze', 30 * s, 23 * s, 18 * s, gx, 11.5 * s, gz); box('dark', 6 * s, 14 * s, 19 * s, gx, 7 * s, gz);
      for (const sx of [-1, 1]) box('glaze', 10 * s, 26 * s, 12 * s, gx + sx * 20 * s, 13 * s, gz);
      if (!lite) for (let r = 0; r < 4; r++) for (let c = 0; c < 6; c++) box(r % 2 ? 'gold' : 'house', 1.6 * s, 1.2 * s, 0.1, gx - 12 * s + c * 4.8 * s, (4 + r * 4.5) * s, gz + 9.05 * s); };
    if (!ruin) {
      gate(1);
      box('paving', 16, 0.3, 900, gx, 0.15, gz - 450 + 9);
      for (const sx of [-1, 1]) box('glaze', 3, 12, 600, gx + sx * 12, 6, gz - 320);
      // Etemenanki, the great ziggurat, about 90 m, to the south
      const zx = 120, zz = 620; let zy = 0;
      for (const [w, h] of [[91, 33], [78, 18], [60, 9], [51, 6], [42, 6], [33, 6], [24, 15]]) { box(zy > 60 ? 'glaze' : 'brick', w, h, w, zx, zy + h / 2, zz); zy += h; }
      box('brick', 10, 33, 50, zx, 16.5, zz - 70);
      // the double city wall along the river and the town
      for (let k = 0; k < 400; k++) { const x = -120 + R() * 900, z = -700 + R() * 1500; if (Math.abs(x - 0) < 90 && Math.abs(z) < 90) continue; if (Math.abs(x - 150) < 90 && z > -40 && z < 100) continue; if (Math.hypot(x - zx, z - zz) < 90 || Math.abs(x - gx) < 30 || Math.hypot(x + 108, z - 95) < 40) continue;
        const w = 8 + R() * 10, h = 5 + R() * 5; box(R() < 0.5 ? 'house' : 'house2', w, h, w * (0.7 + R() * 0.5), x, h / 2, z); }
      for (const x of [-140, -126]) box('brick', 8, 14, 3000, x, 7, 0);
      for (let k = 0; k < 30; k++) cyl('brick', 5, 5, 18, -140, 0, -1400 + k * 100, 10);
      for (let k = 0; k < 120; k++) tree(-300 - R() * 400, (R() - 0.5) * 2400, 'palm');
      for (let k = 0; k < 6; k++) K.boat(-210 + (R() - 0.5) * 60, -300 + k * 110, 0, 14, true);
      K.keepOut([[0, 0, 64], [150, 30, 85]]);
      people(220, () => [-120 + R() * 400, -200 + R() * 400]);
    } else {
      gate(0.55);   // the smaller replica by the entrance
      // the presidential palace on its artificial hill to the west, beyond the river
      K.hill(-520, -120, 220, 40, 3, 'ground'); box('house', 120, 22, 70, -520, 50, -120); box('house', 40, 10, 40, -520, 66, -120);
      // palm groves on both banks, a village to the north
      for (let k = 0; k < 420; k++) { const z = (R() - 0.5) * 2400, x = R() < 0.55 ? -142 + R() * 70 : -285 - R() * 300; if (Math.abs(z) < 90 && x > -110) continue; tree(x, z, 'palm'); }
      for (let k = 0; k < 120; k++) { const x = -60 + R() * 260, z = -900 + R() * 600; const w = 8 + R() * 8, h = 3 + R() * 3; box(R() < 0.5 ? 'house' : 'house2', w, h, w * 0.8, x, h / 2, z, R()); }
      for (let k = 0; k < 60; k++) tree(-60 + R() * 260, -900 + R() * 600, 'palm');
      for (let k = 0; k < 160; k++) { const x = -70 + R() * 380, z = 110 + R() * 400; tree(x, z, R() < 0.85 ? 'palm' : 'round'); }
      for (let k = 0; k < 40; k++) { const x = -90 + R() * 80, z = -120 + R() * 200; if (Math.abs(x + 108) < 12 && Math.abs(z - 95) < 12) continue; if (x > -65) continue; tree(x, z, 'palm'); }
      box('road', 10, 0.1, 2000, 300, 0.05, 0); box('road', 600, 0.1, 10, 0, 0.05, -260);
      for (let k = 0; k < 4; k++) box(['car1', 'car2', 'car3'][k % 3], 4.4, 1.5, 1.9, gx - 30 + k * 7, 0.8, gz + 40);
      people(40, () => [80 + R() * 160, -20 + R() * 100]);
      people(20, () => [gx - 20 + R() * 40, gz + 15 + R() * 20]);
    }
  }
  return finish();
}
