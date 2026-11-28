// Level data for Mosswing. Levels are 720px tall; x runs from 0 to `length`.
//
// Each level:
//   floor / ceiling : polylines [[x,y],...] spanning the whole level (x increasing)
//   rocks           : extra static polygons (islands, stalactites, slabs)
//   speed           : camera speed zones [{x, s}] (px/s), x = camera centre
//   checkpoints     : lantern posts {x, y?(base, default floor), spawnY?}
//   entities        : orbs, hazards and physics props (see game.js build())
//   decor           : non-colliding silhouettes {k, x, h, flip?, y?}
//   hints           : faint world-space text {x, y, t}
//   gate            : {x, y?(base)}     stars: saved-count thresholds [1★, 2★, 3★]

import { rng } from './assets.js';

// ---------------------------------------------------------------- helpers
// Smoothly interpolates key points and adds deterministic organic wobble.
// A key with a third element 's' is "sharp": the segment between two sharp
// keys stays perfectly straight (used for tunnels and slabs).
function organic(keys, { step = 110, amp = 12, seed = 1 } = {}) {
  const r = rng(seed * 7919 + 13);
  const out = [];
  for (let i = 0; i < keys.length - 1; i++) {
    const [x0, y0, f0] = keys[i], [x1, y1, f1] = keys[i + 1];
    if (i === 0) out.push([x0, y0]);
    if (f0 === 's' && f1 === 's') { out.push([x1, y1]); continue; }
    const n = Math.max(1, Math.round((x1 - x0) / step));
    for (let k = 1; k <= n; k++) {
      const t = k / n;
      const e = (1 - Math.cos(Math.PI * t)) / 2;
      let y = y0 + (y1 - y0) * e;
      if (k < n) y += (r() * 2 - 1) * amp * Math.sin(Math.PI * t);
      const x = x0 + (x1 - x0) * t + (k < n ? (r() - 0.5) * step * 0.3 : 0);
      out.push([Math.round(x), Math.round(y)]);
    }
  }
  return out;
}

// Organic closed blob (floating isle).
function blob(cx, cy, rx, ry, seed, { n = 12, jag = 0.16, flatTop = 0 } = {}) {
  const r = rng(seed * 31 + 5);
  const pts = [];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    let k = 1 + (r() * 2 - 1) * jag;
    let y = Math.sin(a) * ry * k;
    // islands: flatter top, deeper hanging underside
    if (y < 0) y *= 1 - flatTop; else y *= 1 + flatTop * 0.9;
    pts.push([Math.round(cx + Math.cos(a) * rx * k), Math.round(cy + y)]);
  }
  return pts;
}

// Stalactite hanging from `top` (should be above the ceiling line).
function stalactite(x, top, w, tipY, seed, lean = 0) {
  const r = rng(seed * 17 + 3);
  const pts = [[x - w / 2, top]];
  const steps = 4;
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    pts.push([Math.round(x - (w / 2) * (1 - t) + lean * t + (r() - 0.5) * 10), Math.round(top + (tipY - top) * t)]);
  }
  pts.push([x + w * 0.04 + lean, tipY - 4]);
  for (let i = steps - 1; i >= 1; i--) {
    const t = i / steps;
    pts.push([Math.round(x + (w / 2) * (1 - t) + lean * t + (r() - 0.5) * 10), Math.round(top + (tipY - top) * t)]);
  }
  pts.push([x + w / 2, top]);
  return pts;
}

// Straight slab (rectangle-ish block with slightly bevelled corners).
function slab(x0, y0, x1, y1) {
  const b = 8;
  return [[x0 + b, y0], [x1 - b, y0], [x1, y0 + b], [x1, y1 - b], [x1 - b, y1], [x0 + b, y1], [x0, y1 - b], [x0, y0 + b]];
}

// Mark a rock as having no grass / hanging moss drawn on it.
const bare = (poly) => { poly.bare = true; return poly; };

const orb = (kind, x, y, extra = {}) => ({ type: 'orb', kind, x, y, ...extra });
const wheel = (x, y, r, extra = {}) => ({ type: 'thornwheel', x, y, r, ...extra });
const trap = (x, extra = {}) => ({ type: 'flytrap', x, ...extra });
const crate = (x, y, size = 80) => ({ type: 'crate', x, y, size });
const boulder = (x, y, r) => ({ type: 'boulder', x, y, r });
const log = (x, y, w, h, extra = {}) => ({ type: 'log', x, y, w, h, ...extra });
const stone = (x, y, w, h, extra = {}) => ({ type: 'stone', x, y, w, h, ...extra });

// ---------------------------------------------------------------- Level 1
function amberHollow() {
  const floor = organic([
    [0, 620], [1200, 605], [1600, 612], [1900, 560], [2050, 480], [2200, 560], [2500, 622],
    [2800, 630], [3200, 618], [3550, 600], [3700, 545], [3850, 600], [4200, 625],
    [4450, 622, 's'], [5150, 622, 's'], [5400, 615], [5800, 622, 's'], [6250, 622, 's'],
    [6290, 660], [6330, 790, 's'], [6470, 790, 's'], [6510, 650], [6560, 622],
    [7000, 618], [7380, 622], [7640, 422, 's'], [7940, 422, 's'], [8140, 610],
    [8600, 615], [9000, 605], [9400, 622, 's'], [9800, 622, 's'],
  ], { seed: 11, amp: 12 });
  const ceiling = organic([
    [0, 70], [1500, 85], [2600, 92], [3400, 100], [3700, 235], [3900, 110], [4300, 95],
    [4450, 360, 's'], [5150, 360, 's'], [5350, 110], [5780, 110], [5940, 382, 's'], [6460, 382, 's'],
    [6620, 120], [7280, 110], [7640, 382, 's'], [7940, 382, 's'], [8140, 160],
    [8500, 90], [9800, 80],
  ], { seed: 12, amp: 14 });
  return {
    id: 1, key: 'amber', name: 'Amber Hollow', length: 9800, shafts: 1,
    palette: {
      rim: '#ffcf8a', fog: '#ea9b63', ambient: '#ffc27a', accent: '#ffe0b0',
      sky: ['#5b3a33', '#f0a565'], text: '#ead8bf', life: 'leaves', birds: true, grade: '#ff9a50', halo: '#d2e3b2', rock: '#2b2419', rockEdge: '#4a4026',
    },
    music: { chords: [[50, 57, 62, 66, 69], [47, 54, 59, 62, 66], [43, 50, 55, 59, 62, 66], [45, 52, 57, 61, 64]], len: 9, wave: 'triangle' },
    speed: [{ x: 0, s: 96 }, { x: 4000, s: 102 }, { x: 7300, s: 96 }, { x: 8300, s: 108 }],
    floor, ceiling,
    rocks: [
      stalactite(1720, 40, 170, 330, 1, 10),
      stalactite(2380, 40, 190, 340, 2, -12),
      stalactite(3300, 50, 120, 220, 3),
      blob(8820, 330, 110, 40, 4, { flatTop: 0.3 }),
    ],
    start: { x: 360, y: 340 },
    checkpoints: [{ x: 2700 }, { x: 4250 }, { x: 5450 }, { x: 6780 }, { x: 8300 }],
    entities: [
      orb('clone', 1320, 380, { n: 3 }),
      wheel(2950, 560, 58, { spin: 1.2 }),
      wheel(3350, 330, 52, { spin: -1.4 }),
      orb('clone', 3350, 520, { n: 3 }),
      wheel(3710, 480, 50, { spin: 1.6 }),
      orb('clone', 4380, 470, { n: 3 }),
      crate(4660, 575, 90), crate(4665, 486, 88), crate(4930, 557, 130), crate(4940, 457, 70),
      crate(5080, 582, 80),
      orb('grow', 5620, 420),
      boulder(6165, 517, 105),
      wheel(7050, 300, 46, { path: [[7050, 270], [7050, 470]], speed: 80, spin: 2 }),
      orb('shrink', 7330, 420),
      orb('clone', 8380, 380, { n: 4 }),
      wheel(8720, 470, 52, { spin: -1.5 }),
      wheel(9080, 200, 56, { spin: 1.3 }),
    ],
    decor: [
      { k: 'tree_a', x: 220, h: 470 }, { k: 'fern', x: 560, h: 120 }, { k: 'tree_d', x: 880, h: 330, flip: true },
      { k: 'mushroom', x: 1080, h: 80 }, { k: 'tree_b', x: 1480, h: 420 }, { k: 'fern', x: 2580, h: 130 },
      { k: 'vine', x: 2000, h: 230, top: true }, { k: 'vine', x: 2900, h: 260, top: true },
      { k: 'tree_c', x: 3080, h: 520 }, { k: 'mushroom', x: 3500, h: 70 }, { k: 'tree_d', x: 4140, h: 300 },
      { k: 'fern', x: 5320, h: 120 }, { k: 'tree_a', x: 5560, h: 430, flip: true }, { k: 'vine', x: 6000, h: 140, top: true },
      { k: 'tree_b', x: 6700, h: 440 }, { k: 'mushroom', x: 6900, h: 90 }, { k: 'vine', x: 7150, h: 220, top: true },
      { k: 'fern', x: 8250, h: 120 }, { k: 'tree_c', x: 8560, h: 500, flip: true }, { k: 'tree_a', x: 9250, h: 480 },
      { k: 'fern', x: 9600, h: 130 }, { k: 'mushroom', x: 9680, h: 80 },
    ],
    hints: [
      { x: 560, y: 300, t: 'tap  ·  or hold  ·  to fly' },
      { x: 1160, y: 250, t: 'gather the lost' },
      { x: 2780, y: 300, t: 'thorns end every flight' },
      { x: 4400, y: 300, t: 'nudge what blocks the way' },
      { x: 5600, y: 300, t: 'grow heavy  ·  shove the stone' },
      { x: 7300, y: 260, t: 'become small' },
    ],
    gate: { x: 9460 },
    stars: [1, 5, 9],
  };
}

// ---------------------------------------------------------------- Level 2
function lanternMire() {
  const floor = organic([
    [0, 628], [1000, 620], [1300, 632], [2500, 628], [2850, 636, 's'], [4000, 636, 's'],
    [4300, 625], [4480, 600, 's'], [5250, 600, 's'], [5450, 630], [5800, 625],
    [6300, 640], [6800, 625], [7300, 632], [7700, 636, 's'], [8800, 636, 's'],
    [8950, 600, 's'], [9350, 600, 's'], [9500, 630], [10200, 628],
  ], { seed: 21, amp: 10 });
  const ceiling = organic([
    [0, 78], [2500, 85], [2850, 82, 's'], [4000, 82, 's'], [4300, 120], [4480, 300, 's'],
    [5250, 300, 's'], [5450, 100], [7700, 82, 's'], [8800, 82, 's'], [8950, 300, 's'],
    [9350, 300, 's'], [9500, 95], [10200, 80],
  ], { seed: 22, amp: 12 });
  const crusher = (x, phase, extra = {}) => stone(x, 230, 120, 300, { to: [x, 486], period: 4.4, phase, ...extra });
  return {
    id: 2, key: 'mire', name: 'Lantern Mire', length: 10200, shafts: 0.7,
    palette: {
      rim: '#a2ffe2', fog: '#4a9c94', ambient: '#7fe0c8', accent: '#ffc46b',
      sky: ['#071a22', '#2c6b70'], text: '#cfe6dc', lantern: '#ffc46b', life: 'fireflies', firefly: '#d9ffa8', lights: true, grade: '#2a6f78', halo: '#b8e6c4', rock: '#14282a', rockEdge: '#24463f',
    },
    music: { chords: [[45, 52, 55, 60, 64], [41, 48, 53, 57, 64], [38, 45, 50, 53, 57, 60], [40, 47, 52, 55, 59]], len: 10, wave: 'sine' },
    speed: [{ x: 0, s: 100 }, { x: 2600, s: 104 }, { x: 4300, s: 98 }, { x: 5600, s: 108 }, { x: 7600, s: 104 }],
    floor, ceiling,
    rocks: [
      blob(1100, 300, 90, 34, 31, { flatTop: 0.2 }),
      stalactite(2000, 40, 150, 250, 32),
      blob(6350, 230, 120, 40, 33, { flatTop: 0.3 }),
    ],
    start: { x: 360, y: 340 },
    checkpoints: [{ x: 2650 }, { x: 4180 }, { x: 5520 }, { x: 7350 }, { x: 8870 }],
    entities: [
      orb('clone', 900, 400, { n: 3 }),
      trap(1450), trap(1800), trap(2150, { flip: true }), trap(2420), trap(2420, { flip: true }),
      crusher(3050, 0.39), orb('clone', 3260, 420, { n: 3 }), crusher(3480, 0.45), crusher(3880, 0.58),
      log(4720, 450, 290, 36, { pin: true, angle: Math.PI / 2 }),
      orb('clone', 4900, 450, { n: 2 }),
      log(5080, 450, 290, 36, { pin: true, angle: Math.PI / 2 }),
      orb('fast', 5760, 400),
      orb('clone', 6050, 470, { n: 3 }),
      trap(6250), wheel(6550, 300, 46, { path: [[6550, 170], [6550, 470]], speed: 150, spin: 2 }),
      trap(6800), trap(6800, { flip: true }),
      wheel(7050, 400, 48, { path: [[7050, 520], [7050, 200]], speed: 140, spin: -2 }),
      orb('clone', 7520, 400, { n: 4 }),
      crusher(7900, 0.1), trap(8200), trap(8200, { flip: true }), crusher(8520, 0.745),
      log(9150, 450, 290, 36, { pin: true, angle: Math.PI / 2 }),
      log(9700, 520, 360, 34, { pin: true, angle: 0.0 }),
      wheel(9700, 300, 44, { spin: 1.2 }),
    ],
    decor: [
      { k: 'tree_b', x: 250, h: 460 }, { k: 'mushroom', x: 520, h: 90 }, { k: 'fern', x: 700, h: 120 },
      { k: 'tree_d', x: 1250, h: 320 }, { k: 'vine', x: 1600, h: 250, top: true }, { k: 'tree_a', x: 2600, h: 470, flip: true },
      { k: 'mushroom', x: 2780, h: 80 }, { k: 'vine', x: 3260, h: 120, top: true }, { k: 'tree_c', x: 4150, h: 520 },
      { k: 'fern', x: 5420, h: 130 }, { k: 'tree_b', x: 5650, h: 430 }, { k: 'mushroom', x: 6000, h: 100 },
      { k: 'vine', x: 6900, h: 160, top: true }, { k: 'tree_d', x: 7300, h: 330, flip: true }, { k: 'fern', x: 7600, h: 110 },
      { k: 'tree_a', x: 9550, h: 480 }, { k: 'mushroom', x: 9950, h: 90 }, { k: 'tree_c', x: 10120, h: 520, flip: true },
    ],
    hints: [
      { x: 520, y: 300, t: 'the mire is watching' },
      { x: 1250, y: 470, t: 'lure them  ·  then slip past' },
      { x: 2800, y: 330, t: 'wait for the stones to rise' },
      { x: 4450, y: 250, t: 'push the gates' },
    ],
    gate: { x: 9860 },
    stars: [1, 6, 11],
  };
}

// ---------------------------------------------------------------- Level 3
function rosefall() {
  const floor = organic([
    [0, 640], [800, 660], [1300, 700], [1700, 740], [2200, 760], [2900, 760], [3200, 700],
    [3400, 690], [4400, 690], [4700, 650], [4950, 622, 's'], [5330, 622, 's'], [5360, 660],
    [5400, 790, 's'], [5620, 790, 's'], [5660, 660], [5700, 625], [6300, 625], [6600, 760],
    [7500, 760], [7800, 700], [8600, 690], [9000, 720], [9800, 700], [10200, 650], [10800, 640],
  ], { seed: 41, amp: 14 });
  const ceiling = organic([
    [0, 50], [1200, 40], [2900, 46], [3400, 60], [4300, 60], [4600, 110], [4950, 400, 's'],
    [5600, 400, 's'], [5750, 120], [5880, 300, 's'], [6200, 300, 's'], [6350, 70],
    [7600, 40], [8600, 50], [10800, 46],
  ], { seed: 42, amp: 14 });
  const crusher = (x, phase) => stone(x, 230, 120, 300, { to: [x, 520], period: 3.8, phase });
  return {
    id: 3, key: 'rose', name: 'Rosefall', length: 10800, shafts: 1,
    palette: {
      rim: '#ffd8e4', fog: '#efb1ad', ambient: '#ffc8d4', accent: '#fff0f4',
      sky: ['#6f5677', '#f7c0b2'], text: '#eed8d4', life: 'petals', petal: '#e8a7b5', birds: true, grade: '#d9809a', halo: '#dbe4c8', rock: '#2a1f28', rockEdge: '#47333f',
    },
    music: { chords: [[41, 48, 53, 57, 60, 67], [40, 48, 52, 55, 59], [38, 45, 50, 53, 57, 64], [46, 53, 58, 62, 65, 69]], len: 8, wave: 'triangle' },
    speed: [{ x: 0, s: 108 }, { x: 3300, s: 88 }, { x: 4500, s: 108 }, { x: 7600, s: 100 }, { x: 8700, s: 112 }],
    floor, ceiling,
    rocks: [
      blob(900, 450, 170, 50, 51, { flatTop: 0.35 }),
      blob(1350, 230, 120, 40, 52, { flatTop: 0.3 }),
      blob(1650, 560, 130, 45, 53, { flatTop: 0.35 }),
      blob(2750, 360, 85, 42, 54, { flatTop: 0.2 }),
      blob(3700, 640, 200, 60, 55, { flatTop: 0.3 }),
      blob(6650, 540, 150, 45, 56, { flatTop: 0.35 }),
      blob(7020, 250, 130, 42, 57, { flatTop: 0.3 }),
      blob(7380, 560, 140, 45, 58, { flatTop: 0.35 }),
      // shrink slit
      bare(slab(7880, -20, 8160, 330)),
      bare(slab(7880, 370, 8160, 760)),
      blob(9480, 360, 70, 30, 59, { flatTop: 0.2 }),
    ],
    start: { x: 330, y: 300 },
    checkpoints: [
      { x: 3050 }, { x: 4560, spawnY: 400 }, { x: 6250, spawnY: 460 },
      { x: 7450, isle: 420, spawnY: 360 }, { x: 8300, spawnY: 360 },
    ],
    entities: [
      orb('clone', 1350, 150, { n: 3 }),
      orb('clone', 1650, 460, { n: 2 }),
      wheel(1980, 300, 46, { path: [[1980, 160], [1980, 600]], speed: 150, spin: 2 }),
      wheel(2350, 380, 48, { path: [[2230, 380], [2500, 380]], speed: 110, spin: -2 }),
      wheel(2750, 190, 40, { orbit: [2750, 360, 175], speed: 1.15, spin: 2.4 }),
      orb('slow', 3260, 380),
      wheel(3520, 240, 50), wheel(3620, 520, 46), wheel(3800, 360, 44, { spin: -1 }),
      wheel(3960, 160, 50), wheel(4010, 560, 48), wheel(4180, 400, 44, { spin: 1.2 }),
      orb('clone', 3880, 450, { n: 2 }),
      wheel(4330, 230, 48), wheel(4330, 610, 44),
      orb('grow', 4820, 420),
      boulder(5180, 523, 96),
      orb('clone', 5850, 470, { n: 2 }),
      log(6040, 462, 300, 34, { pin: true, angle: Math.PI / 2 }),
      orb('clone', 6450, 420, { n: 3 }),
      trap(6650, { isle: 420, scale: 0.7 }), trap(7020, { isle: 380, flip: true, scale: 0.7 }),
      trap(7330, { isle: 420, scale: 0.7 }),
      orb('shrink', 7700, 340),
      orb('clone', 8450, 360, { n: 8, big: true }),
      crusher(8850, 0), wheel(9150, 400, 46, { path: [[9150, 180], [9150, 600]], speed: 170, spin: 2 }),
      trap(9300, { scale: 0.8 }),
      wheel(9480, 360, 38, { orbit: [9480, 360, 140], speed: -1.4, spin: -2.4 }),
      crusher(9750, 0.89),
      wheel(10000, 300, 44, { path: [[10000, 560], [10000, 150]], speed: 160, spin: -2 }),
    ],
    decor: [
      { k: 'tree_a', x: 200, h: 470 }, { k: 'fern', x: 600, h: 120 }, { k: 'mushroom', x: 900, h: 70, isle: 300 },
      { k: 'vine', x: 1350, h: 130, isle: 320, top: true }, { k: 'tree_d', x: 1650, h: 230, isle: 420 },
      { k: 'vine', x: 2600, h: 200, top: true }, { k: 'tree_b', x: 3050, h: 420, flip: true },
      { k: 'fern', x: 3650, h: 110, isle: 450 }, { k: 'tree_c', x: 4650, h: 500 }, { k: 'mushroom', x: 5800, h: 90 },
      { k: 'tree_d', x: 6250, h: 300 }, { k: 'fern', x: 6700, h: 100, isle: 420 }, { k: 'vine', x: 7020, h: 120, isle: 380, top: true },
      { k: 'mushroom', x: 7420, h: 70, isle: 420 }, { k: 'tree_b', x: 8550, h: 440 }, { k: 'tree_a', x: 10350, h: 480, flip: true },
      { k: 'fern', x: 10650, h: 130 },
    ],
    hints: [
      { x: 520, y: 260, t: 'the isles drift on rose light' },
      { x: 3150, y: 250, t: 'slow the world  ·  thread the thorns' },
      { x: 8350, y: 220, t: 'gather everyone  ·  for the last flight' },
    ],
    gate: { x: 10460 },
    stars: [1, 8, 13],
  };
}

export const LEVELS = [amberHollow(), lanternMire(), rosefall()];

export const PALETTES = Object.fromEntries(LEVELS.map((l) => [l.key, l.palette]));
