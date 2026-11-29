// Level data for Mosswing. Levels are 720px tall and fully enclosed: a rock
// ceiling mass and a floor mass are always on screen; the flock flies inside.
//
// Each level:
//   floor / ceiling : dense polylines [[x,y],...] (x increasing) = the surface edge
//   rocks           : extra static polygons (crags, stalactites, floating chunks, walls)
//   speed           : camera speed zones [{x, s}] (px/s), x = camera centre
//   checkpoints     : lantern posts {x, isle?(probe start y), spawnY?}
//   entities        : orbs, hazards, props, vents, sleepers, glimmers (see game.js)
//   curtains        : [x0, x1] stretches with dense hanging root tangles
//   tense           : [x0, x1] hazard-dense stretches (music pulse layer)
//   water           : [x0, x1, y] mire pools (surface y)
//   light           : colour progression stops [t, fog, grade, hazeAlpha]
//   hints, gate, stars as before.

import { rng } from './assets.js';

// ---------------------------------------------------------------- noise
function vnoise(seed) {
  const r = rng(seed * 9973 + 7);
  const T = new Float32Array(512);
  for (let i = 0; i < 512; i++) T[i] = r() * 2 - 1;
  return (x) => {
    const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
    const a = T[i & 511], b = T[(i + 1) & 511];
    return a + (b - a) * u;
  };
}

// ---------------------------------------------------------------- edges
// Builds a dense organic surface line through key points.
// side: 'floor' (rocky jags point up) or 'ceil' (jags point down).
// A key with 's' as third element marks a straight section between two 's' keys.
function edge(keys, side, seed, { step = 20, amp = 1, jagEvery = 230, jagAmp = 22 } = {}) {
  const n1 = vnoise(seed), n2 = vnoise(seed + 1), n3 = vnoise(seed + 2), n4 = vnoise(seed + 3);
  const r = rng(seed * 131 + 17);
  const sgn = side === 'floor' ? -1 : 1; // direction "into the corridor"
  const x0 = keys[0][0], x1 = keys[keys.length - 1][0];
  // straight spans
  const straight = [];
  for (let i = 0; i < keys.length - 1; i++) if (keys[i][2] === 's' && keys[i + 1][2] === 's') straight.push([keys[i][0], keys[i + 1][0]]);
  const inStraight = (x) => straight.some(([a, b]) => x >= a && x <= b);
  const env = (x) => {
    let d = Infinity;
    for (const [a, b] of straight) { if (x >= a && x <= b) return 0; d = Math.min(d, Math.abs(x - a), Math.abs(x - b)); }
    return Math.max(0, Math.min(1, d / 90));
  };
  const base = (x) => {
    let i = 0;
    while (i < keys.length - 2 && keys[i + 1][0] < x) i++;
    const [ax, ay] = keys[i], [bx, by] = keys[i + 1];
    const t = Math.max(0, Math.min(1, (x - ax) / (bx - ax || 1)));
    const straightSeg = keys[i][2] === 's' && keys[i + 1][2] === 's';
    const e = straightSeg ? t : (1 - Math.cos(Math.PI * t)) / 2;
    return ay + (by - ay) * e;
  };
  // rocky jags (sharp triangular teeth and notches)
  const jags = [];
  for (let x = x0 + 80 + r() * jagEvery; x < x1 - 60; x += jagEvery * (0.45 + r() * 1.1)) {
    if (env(x) < 0.99) continue;
    const big = r() < 0.25;
    jags.push({ x, w: big ? 60 + r() * 70 : 18 + r() * 40, a: (big ? 1 : 0.5) * jagAmp * (0.5 + r() * 0.7) * (r() < 0.82 ? 1 : -0.6), skew: (r() - 0.5) * 0.6 });
  }
  const xs = new Set();
  for (let x = x0; x <= x1; x += step * (0.7 + r() * 0.6)) xs.add(Math.round(x));
  for (const k of keys) xs.add(k[0]);
  for (const j of jags) { xs.add(Math.round(j.x + j.skew * j.w * 0.5)); xs.add(Math.round(j.x - j.w / 2)); xs.add(Math.round(j.x + j.w / 2)); }
  for (const [a, b] of straight) { xs.add(a); xs.add(b); for (let x = a; x <= b; x += 9) xs.add(Math.round(x)); }
  const pts = [];
  for (const x of [...xs].sort((a, b) => a - b)) {
    if (x < x0 || x > x1) continue;
    const e = env(x);
    let y = base(x);
    // calm-but-organic spans (and their shoulders): lumps/roots bulge away from the corridor only
    const calm = 1 - e;
    if (calm > 0) {
      const lump = Math.abs(n1(x / 120) * 16 + n2(x / 47) * 7 + n3(x / 19) * 3) + Math.abs(n4(x / 300)) * 10;
      y -= sgn * lump * calm;
    }
    if (e > 0) {
      const n = n1(x / 260) * 26 + n2(x / 95) * 11 + n3(x / 33) * 4 + Math.abs(n4(x / 160)) * 10 * -sgn;
      y += n * e * amp;
      for (const j of jags) {
        const tip = j.x + j.skew * j.w * 0.5;
        const half = j.w / 2;
        if (x > j.x - half && x < j.x + half) {
          const t = x < tip ? (x - (j.x - half)) / (tip - (j.x - half)) : ((j.x + half) - x) / ((j.x + half) - tip);
          y += sgn * j.a * Math.max(0, Math.min(1, t)) ** 1.15 * e;
        }
      }
    }
    pts.push([x, Math.round(y)]);
  }
  return pts;
}

// Organic pointed rock (stalactite from the ceiling mass, or stalagmite/crag from the floor).
// base: y inside the rock mass; tip: [x,y] of the point.
function crag(x, base, w, tipX, tipY, seed) {
  const n = vnoise(seed + 50), r = rng(seed * 7 + 1);
  const left = [], right = [];
  const steps = Math.max(5, Math.round(Math.abs(tipY - base) / 22));
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const cx = x + (tipX - x) * t, y = base + (tipY - base) * t;
    const hw = (w / 2) * (1 - t) ** 0.85;
    const wob = n(i * 0.7) * hw * 0.28 + (r() < 0.18 ? (r() - 0.5) * hw * 0.5 : 0);
    const wob2 = n(i * 0.7 + 40) * hw * 0.28 + (r() < 0.18 ? (r() - 0.5) * hw * 0.5 : 0);
    left.push([Math.round(cx - hw + wob), Math.round(y)]);
    right.push([Math.round(cx + hw + wob2), Math.round(y)]);
  }
  left.pop(); right.pop();
  return [...left, [tipX, tipY], ...right.reverse()];
}

// Floating rock chunk: lumpy irregular top with rounded shoulders, a tapering
// underside that breaks into several jagged drips, and the odd notch.
function chunk(cx, top, w, depth, seed) {
  const n = vnoise(seed + 70), n2 = vnoise(seed + 71), r = rng(seed * 11 + 3);
  const pts = [];
  const xl = cx - w / 2, xr = cx + w / 2;
  // top surface (left -> right): lumps + small rocky steps
  for (let x = xl + 14; x <= xr - 14; x += 12) {
    const t = (x - xl) / w;
    const shoulder = Math.max(0, 1 - Math.min(t, 1 - t) / 0.12) ** 2 * depth * 0.22; // rounds the ends down
    pts.push([Math.round(x), Math.round(top + n(x / 46) * 8 + n2(x / 17) * 3 + shoulder + (r() < 0.08 ? -r() * 8 : 0))]);
  }
  // right shoulder curling under
  pts.push([Math.round(xr + 2), Math.round(top + depth * 0.2)]);
  pts.push([Math.round(xr - 4), Math.round(top + depth * 0.38)]);
  // underside (right -> left): base taper + 2-4 drips
  const drips = [];
  const nd = 2 + ((r() * 3) | 0);
  for (let k = 0; k < nd; k++) drips.push({ c: 0.18 + r() * 0.64, w: 0.05 + r() * 0.07, d: (k === 0 ? 0.55 : 0.2) + r() * 0.45 });
  for (let x = xr - 14; x > xl + 14; x -= 9) {
    const t = (x - xl) / w;
    let d = 0.42 + 0.5 * Math.sin(Math.PI * t) ** 1.6;
    for (const dp of drips) d += dp.d * Math.max(0, 1 - Math.abs(t - dp.c) / dp.w) ** 1.3;
    d += n(x / 13 + 9) * 0.07 + (r() < 0.15 ? r() * 0.1 : 0);
    pts.push([Math.round(x), Math.round(top + depth * Math.min(1.3, d))]);
  }
  pts.push([Math.round(xl + 4), Math.round(top + depth * 0.36)]);
  pts.push([Math.round(xl - 2), Math.round(top + depth * 0.18)]);
  return pts;
}

// Organic rock tongue for precise slits: a hanging (gap below) or standing (gap above)
// mass that tapers toward the gap like a stalactite/stalagmite, with big lumpy outer
// sides. The gap face keeps its exact y (it only bulges away from the gap).
function wall(x0, x1, y0, y1, seed, gapSide = y0 < 0 ? 'bottom' : 'top') {
  const n = vnoise(seed + 90), n2 = vnoise(seed + 91);
  const W = x1 - x0, cx = (x0 + x1) / 2;
  const hang = gapSide === 'bottom';
  const yRoot = hang ? y0 : y1, yGap = hang ? y1 : y0;
  const L = Math.abs(yGap - yRoot);
  const halfAt = (t) => (W / 2) * (1.35 - 0.62 * t ** 1.25);    // t: 0 at the root, 1 at the gap
  const side = (t, k) => n(t * 5 + k) * 34 + n2(t * 15 + k) * 10;
  const left = [], right = [];
  for (let i = 0; i <= 18; i++) {
    const t = i / 18, y = yRoot + (yGap - yRoot) * t * 0.92;
    left.push([Math.round(cx - halfAt(t) + side(t, 1)), Math.round(y)]);
    right.push([Math.round(cx + halfAt(t) + side(t, 5)), Math.round(y)]);
  }
  // rounded gap face (exact y at the slit, bulging back into the rock toward the corners)
  const tip = [];
  const hw = halfAt(1);
  for (let i = 0; i <= 14; i++) {
    const u = i / 14, x = cx + hw + (cx - hw - (cx + hw)) * u;
    const edgeK = Math.min(u, 1 - u);                       // 0 at the corners, 0.5 in the middle
    const back = Math.max(0, 0.22 - edgeK) / 0.22;          // round off the corners only
    const dy = back * back * L * 0.08 + (edgeK > 0.2 ? Math.abs(n(u * 9 + 3)) * 3 : 0);
    tip.push([Math.round(x), Math.round(hang ? yGap - dy : yGap + dy)]);
  }
  const pts = hang ? [...left.slice().reverse(), ...right.slice(0, 0)] : [];
  if (hang) return [[left[0][0] - 20, yRoot - 30], [right[0][0] + 20, yRoot - 30], ...right, ...tip, ...left.slice().reverse()];
  return [...left, ...tip.slice().reverse(), ...right.slice().reverse(), [right[0][0] + 20, yRoot + 30], [left[0][0] - 20, yRoot + 30]].reverse();
}

const bare = (poly) => { poly.bare = true; return poly; };

// Carve a hidden alcove up into the ceiling keys between x0 and x1 (top = alcove roof y).
function alcove(keys, x0, x1, top) {
  const at = (x) => { let i = 0; while (i < keys.length - 2 && keys[i + 1][0] < x) i++; const [ax, ay] = keys[i], [bx, by] = keys[i + 1]; return ay + (by - ay) * (x - ax) / (bx - ax || 1); };
  const c0 = at(x0 - 40), c1 = at(x1 + 40);
  const out = keys.filter((k) => k[0] < x0 - 40 || k[0] > x1 + 40);
  out.push([x0 - 40, Math.round(c0)], [x0 - 10, Math.round(c0 - 12)], [x0 + 12, top + 26], [x0 + 40, top, 's'], [x1 - 40, top, 's'], [x1 - 12, top + 26], [x1 + 10, Math.round(c1 - 12)], [x1 + 40, Math.round(c1)]);
  return out.sort((a, b) => a[0] - b[0]);
}

const orb = (kind, x, y, extra = {}) => ({ type: 'orb', kind, x, y, ...extra });
const wheel = (x, y, r, extra = {}) => ({ type: 'thornwheel', x, y, r, ...extra });
const trap = (x, extra = {}) => ({ type: 'flytrap', x, ...extra });
const crate = (x, y, size = 80) => ({ type: 'crate', x, y, size });
const boulder = (x, y, r) => ({ type: 'boulder', x, y, r });
const log = (x, y, w, h, extra = {}) => ({ type: 'log', x, y, w, h, ...extra });
const stone = (x, y, w, h, extra = {}) => ({ type: 'stone', x, y, w, h, ...extra });
// updraft vent on the floor (blows up) or ceiling (blows down); h = column length
const vent = (x, extra = {}) => ({ type: 'vent', x, h: 300, power: 1, ...extra });
const sleeper = (x, y, extra = {}) => ({ type: 'sleeper', x, y, ...extra });
// glimmers along a gentle arc
function glimmers(x0, y0, x1, y1, n = 5, bulge = -40) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const t = n === 1 ? 0.5 : i / (n - 1);
    out.push({ type: 'glimmer', x: Math.round(x0 + (x1 - x0) * t), y: Math.round(y0 + (y1 - y0) * t + Math.sin(t * Math.PI) * bulge) });
  }
  return out;
}

// ---------------------------------------------------------------- Level 1
function amberHollow() {
  const ceiling = edge(alcove([
    [0, 130], [600, 160], [1100, 120], [1500, 150], [2100, 175], [2600, 140], [3000, 165], [3400, 150],
    [3560, 175], [3700, 240], [3860, 165], [4300, 175], [4450, 360, 's'], [5150, 360, 's'], [5320, 160],
    [5780, 165], [5940, 360, 's'], [6460, 360, 's'], [6620, 175], [7000, 150], [7280, 160], [7500, 335],
    [7640, 382, 's'], [7940, 382, 's'], [8140, 175], [8500, 135], [9000, 150], [9800, 135],
  ], 1130, 1290, 38), 'ceil', 12);
  const floor = edge([
    [0, 575], [900, 560], [1300, 585], [1600, 580], [1900, 540], [2050, 475], [2200, 545], [2500, 580],
    [2800, 585], [3200, 575], [3550, 572], [3700, 522], [3850, 572], [4250, 590], [4450, 600, 's'], [5150, 600, 's'],
    [5400, 585], [5800, 600, 's'], [6250, 600, 's'], [6280, 640, 's'], [6310, 700, 's'], [6500, 700, 's'], [6530, 640, 's'],
    [6560, 598], [7000, 580], [7250, 530], [7520, 440], [7640, 422, 's'], [7940, 422, 's'], [8140, 590], [8600, 575],
    [9000, 585], [9300, 580, 's'], [9800, 580, 's'],
  ], 'floor', 11);
  return {
    id: 1, key: 'amber', name: 'Amber Hollow', length: 9800, shafts: 1,
    palette: {
      rim: '#ffcf8a', fog: '#ea9b63', ambient: '#ffc27a', accent: '#ffe0b0',
      sky: ['#5b3a33', '#f0a565'], text: '#ead8bf', life: 'leaves', birds: true, grade: '#ff9a50', halo: '#d2e3b2',
      rock: '#140f0b', light: [0.55, -0.83], lightPos: [0.64, 0.42], lightCore: '#fff0c8',
    },
    light: [[0, '#ea9b63', '#ff9a50', 0.17], [0.55, '#e88a55', '#ff8844', 0.18], [1, '#b8573a', '#c2452a', 0.2]],
    music: { chords: [[50, 57, 62, 66, 69], [47, 54, 59, 62, 66], [43, 50, 55, 59, 62, 66], [45, 52, 57, 61, 64]], len: 9, wave: 'triangle' },
    speed: [{ x: 0, s: 96 }, { x: 4000, s: 102 }, { x: 4700, s: 78 }, { x: 5500, s: 100 }, { x: 7300, s: 96 }, { x: 8300, s: 108 }],
    floor, ceiling,
    rocks: [
      crag(960, 0, 234, 975, 270, 1),
      crag(1720, 0, 324, 1730, 340, 2),
      crag(2380, 0, 360, 2370, 350, 3),
      crag(3080, 720, 270, 3095, 520, 4),
      crag(6880, 0, 216, 6890, 245, 5),
      chunk(8830, 300, 230, 95, 6),
      crag(9220, 720, 306, 9230, 505, 7),
    ],
    curtains: [[2600, 2900], [8250, 8600]],
    tense: [[2850, 3800], [6950, 8000]],
    glade: { x0: 1130, x1: 1290, top: 38 },
    owl: { x: 5340 },
    start: { x: 360, y: 340 },
    checkpoints: [{ x: 2700 }, { x: 4250 }, { x: 5450 }, { x: 6780 }, { x: 8300 }],
    entities: [
      ...glimmers(520, 380, 900, 300, 5, -30),
      orb('clone', 1320, 360, { n: 3 }),
      vent(1560, { h: 300 }),
      ...glimmers(1880, 300, 2220, 300, 4, -50),
      sleeper(2050, 445),
      wheel(2950, 520, 52, { spin: 1.2 }),
      wheel(3350, 300, 48, { spin: -1.4 }),
      orb('clone', 3350, 470, { n: 3 }),
      wheel(3710, 455, 46, { spin: 1.6 }),
      sleeper(3080, 492),
      orb('clone', 4380, 450, { n: 3 }),
      // crate tunnel: a loose crate to nudge, then a stack that seals the tunnel until
      // the flock topples it, then a half-height pile to shove over
      crate(4700, 560, 80),
      crate(4920, 560, 80), crate(4922, 480, 80), crate(4924, 401, 76),
      crate(5160, 560, 80), crate(5164, 482, 74),
      orb('grow', 5620, 400),
      boulder(6165, 495, 105),
      wheel(7050, 370, 42, { path: [[7050, 300], [7050, 440]], speed: 70, spin: 2 }),
      orb('shrink', 7330, 400),
      ...glimmers(7700, 402, 7900, 402, 3, 0),
      orb('clone', 8380, 380, { n: 4 }),
      sleeper(8830, 278),
      wheel(8720, 500, 46, { spin: -1.5 }),
      wheel(9080, 225, 44, { spin: 1.3 }),
      vent(8600, { h: 300 }),
    ],
    decor: [{ k: 'vine', x: 2000, h: 200, top: true }, { k: 'vine', x: 7150, h: 180, top: true }],
    hints: [
      { x: 560, y: 300, t: 'Tap or hold to fly' },
      { x: 1160, y: 250, t: 'Orbs add to your flock' },
      { x: 4400, y: 300, t: 'Push crates out of the way' },
      { x: 5600, y: 300, t: 'Grow big to shove the boulder' },
      { x: 7300, y: 260, t: 'Shrink to squeeze through' },
    ],
    gate: { x: 9460 },
    stars: [1, 5, 9],
  };
}

// ---------------------------------------------------------------- Level 2
function lanternMire() {
  const ceiling = edge(alcove([
    [0, 120], [800, 140], [1300, 110], [1700, 130], [2100, 120], [2350, 100], [2500, 100], [2700, 130],
    [2850, 140], [3400, 130], [4000, 140], [4250, 170], [4480, 300, 's'], [5250, 300, 's'], [5450, 140],
    [5800, 150], [6200, 130], [6600, 140], [6750, 100], [6900, 100], [7200, 140], [7700, 140], [8200, 125],
    [8800, 140], [8950, 300, 's'], [9350, 300, 's'], [9500, 150], [10200, 130],
  ], 5640, 5800, 42), 'ceil', 22);
  const floor = edge([
    [0, 570], [500, 575], [650, 625], [1150, 625], [1300, 580], [1700, 575], [2100, 585], [2300, 600], [2550, 600],
    [2700, 590], [2850, 600], [3400, 595], [4000, 600], [4300, 590], [4480, 600, 's'], [5250, 600, 's'], [5450, 590],
    [5800, 580], [5950, 628], [6350, 628], [6500, 590], [6650, 600], [6950, 600], [7300, 590], [7700, 600], [8200, 596],
    [8800, 600], [8950, 600, 's'], [9350, 600, 's'], [9500, 585], [10200, 575],
  ], 'floor', 21);
  const crusher = (x, phase) => stone(x, 230, 120, 300, { to: [x, 450], period: 4.4, phase });
  return {
    id: 2, key: 'mire', name: 'Lantern Mire', length: 10200, shafts: 0.7,
    palette: {
      rim: '#a2ffe2', fog: '#4a9c94', ambient: '#7fe0c8', accent: '#ffc46b',
      sky: ['#071a22', '#2c6b70'], text: '#cfe6dc', lantern: '#ffc46b', life: 'fireflies', firefly: '#d9ffa8', lights: true,
      grade: '#2a6f78', halo: '#b8e6c4', rock: '#09110f', light: [-0.35, -0.94], lightPos: [0.3, 0.32], lightCore: '#e6fff4',
    },
    light: [[0, '#4a9c94', '#2a6f78', 0.15], [0.5, '#63b8ac', '#3a8a90', 0.23], [1, '#3f8a88', '#255e6a', 0.17]],
    music: { chords: [[45, 52, 55, 60, 64], [41, 48, 53, 57, 64], [38, 45, 50, 53, 57, 60], [40, 47, 52, 55, 59]], len: 10, wave: 'sine' },
    speed: [{ x: 0, s: 100 }, { x: 2600, s: 104 }, { x: 4300, s: 98 }, { x: 5600, s: 108 }, { x: 7600, s: 104 }],
    floor, ceiling,
    water: [[640, 1160, 600], [5940, 6360, 604]],
    rocks: [
      chunk(1080, 270, 200, 80, 31),
      crag(1980, 0, 270, 1990, 290, 32),
      chunk(6350, 200, 230, 80, 33),
      crag(5600, 720, 306, 5610, 470, 34),
      crag(9640, 720, 270, 9650, 505, 35),
    ],
    curtains: [[3000, 3900], [6550, 6950]],
    tense: [[1350, 2550], [2900, 4000], [6150, 7200], [7800, 8650]],
    glade: { x0: 5640, x1: 5800, top: 42 },
    moon: true,
    start: { x: 360, y: 340 },
    checkpoints: [{ x: 2650 }, { x: 4180 }, { x: 5480 }, { x: 7350 }, { x: 8870 }],
    entities: [
      orb('clone', 900, 400, { n: 3 }),
      sleeper(1080, 248),
      trap(1450), trap(1800), trap(2150, { flip: true }), trap(2420), trap(2420, { flip: true }),
      ...glimmers(1550, 330, 1700, 330, 3, -30),
      stone(3050, 230, 120, 300, { to: [3050, 450], period: 5.2, phase: 0.62 }), orb('clone', 3260, 470, { n: 3 }), crusher(3480, 0.45), crusher(3880, 0.58),
      log(4720, 306, 280, 34, { hinge: true }),
      orb('clone', 4900, 450, { n: 2 }),
      log(5080, 306, 280, 34, { hinge: true }),
      orb('fast', 5760, 380),
      vent(5870, { h: 280 }),
      orb('clone', 6050, 470, { n: 3 }),
      ...glimmers(6000, 300, 6250, 260, 4, -30),
      trap(6250), wheel(6550, 300, 44, { path: [[6550, 220], [6550, 420]], speed: 105, spin: 2 }),
      sleeper(6350, 178),
      trap(6800), trap(6800, { flip: true }),
      wheel(7050, 400, 48, { path: [[7050, 480], [7050, 210]], speed: 140, spin: -2 }),
      orb('clone', 7520, 400, { n: 4 }),
      crusher(7900, 0.1), trap(8200), crusher(8520, 0.745),
      vent(9550, { h: 230 }),
      log(9150, 306, 280, 34, { hinge: true }),
      wheel(9800, 240, 40, { spin: 1.2 }),
      vent(7560, { ceil: true, h: 200, power: 0.7 }),
    ],
    decor: [{ k: 'vine', x: 1600, h: 220, top: true }, { k: 'vine', x: 5900, h: 160, top: true }],
    hints: [
      { x: 1250, y: 470, t: 'Let the trap snap, then fly past' },
      { x: 2800, y: 330, t: 'Wait for the stones to lift' },
    ],
    gate: { x: 9960 },
    stars: [1, 6, 11],
  };
}

// ---------------------------------------------------------------- Level 3
function rosefall() {
  const ceiling = edge(alcove([
    [0, 122], [700, 147], [1200, 117], [1700, 137], [2300, 117], [2900, 127], [3300, 107], [4300, 107],
    [4600, 147], [4950, 400, 's'], [5600, 400, 's'], [5750, 157], [5880, 300, 's'], [6200, 300, 's'],
    [6350, 137], [7000, 117], [7600, 127], [8300, 137], [8700, 162], [9300, 147], [9900, 162], [10100, 137], [10800, 127],
  ], 2440, 2600, 30), 'ceil', 42);
  const floor = edge([
    [0, 600], [700, 610], [1300, 600], [1700, 615], [2200, 605], [2900, 610], [3300, 600], [3500, 605],
    [3700, 600], [3900, 605], [4400, 610], [4700, 615], [4950, 622, 's'], [5330, 622, 's'], [5360, 650, 's'],
    [5390, 700, 's'], [5620, 700, 's'], [5650, 650, 's'], [5700, 622, 's'], [6300, 622, 's'], [6500, 605],
    [7500, 610], [7800, 605], [8300, 600], [8700, 615], [9300, 610], [9900, 615], [10200, 600], [10800, 600],
  ], 'floor', 41);
  const crusher = (x, phase) => stone(x, 230, 120, 300, { to: [x, 470], period: 3.8, phase });
  return {
    id: 3, key: 'rose', name: 'Rosefall', length: 10800, shafts: 1,
    palette: {
      rim: '#ffd8e4', fog: '#efb1ad', ambient: '#ffc8d4', accent: '#fff0f4',
      sky: ['#6f5677', '#f7c0b2'], text: '#eed8d4', life: 'petals', petal: '#e8a7b5', birds: true, grade: '#d9809a',
      halo: '#dbe4c8', rock: '#120b10', light: [0.25, -0.97], lightPos: [0.54, 0.38], lightCore: '#fff2e6',
    },
    light: [[0, '#c99aa8', '#9a6a90', 0.15], [0.5, '#efb1ad', '#d9809a', 0.18], [1, '#ffd2b8', '#ffb08a', 0.21]],
    music: { chords: [[41, 48, 53, 57, 60, 67], [40, 48, 52, 55, 59], [38, 45, 50, 53, 57, 64], [46, 53, 58, 62, 65, 69]], len: 8, wave: 'triangle' },
    speed: [{ x: 0, s: 108 }, { x: 3300, s: 88 }, { x: 4500, s: 108 }, { x: 7600, s: 100 }, { x: 8700, s: 112 }],
    floor, ceiling,
    rocks: [
      chunk(900, 420, 300, 105, 51),
      chunk(1350, 240, 220, 80, 52),
      chunk(1650, 500, 240, 70, 53),
      chunk(2750, 330, 160, 80, 54),
      chunk(6650, 470, 240, 70, 56),
      chunk(7020, 250, 220, 70, 57),
      chunk(7350, 480, 240, 75, 58),
      // shrink slit
      bare(wall(7880, 8160, -40, 330, 60)),
      bare(wall(7880, 8160, 370, 760, 61)),
      chunk(9480, 330, 130, 60, 59),
      crag(570, 0, 216, 585, 230, 62),
      crag(10300, 720, 288, 10290, 500, 63),
    ],
    curtains: [[2450, 2600], [8600, 8800]],
    tense: [[1850, 3000], [3400, 4450], [8800, 10200]],
    glade: { x0: 2440, x1: 2600, top: 30 },
    start: { x: 330, y: 330 },
    checkpoints: [
      { x: 3050 }, { x: 4560, spawnY: 400 }, { x: 6250, spawnY: 460 },
      { x: 7420, isle: 400, spawnY: 300 }, { x: 8300, spawnY: 360 },
    ],
    entities: [
      vent(1120, { h: 320 }),
      orb('clone', 1350, 180, { n: 3 }),
      sleeper(900, 395),
      orb('clone', 1650, 445, { n: 2 }),
      ...glimmers(1160, 410, 1520, 410, 4, 20),
      wheel(1980, 300, 44, { path: [[1980, 210], [1980, 500]], speed: 110, spin: 2 }),
      wheel(2350, 380, 48, { path: [[2230, 380], [2500, 380]], speed: 110, spin: -2 }),
      wheel(2750, 190, 40, { orbit: [2750, 360, 175], speed: 1.15, spin: 2.4 }),
      sleeper(2750, 306, { hat: true }),
      // slow-orb thorn field: four thorn gates along a clear, glimmer-lit line
      orb('slow', 3300, 340),
      ...glimmers(3380, 335, 3550, 330, 3, -10),
      wheel(3550, 176, 40, { spin: 0.8 }), wheel(3550, 486, 40, { spin: -0.8 }),
      ...glimmers(3620, 340, 3740, 405, 3, 0),
      wheel(3800, 254, 40, { spin: -0.8 }), wheel(3800, 566, 40, { spin: 0.8 }),
      orb('clone', 3800, 410, { n: 2 }),
      wheel(4050, 176, 40, { spin: 0.8 }), wheel(4050, 486, 40, { spin: -0.8 }),
      ...glimmers(3880, 395, 4000, 335, 3, 0),
      wheel(4300, 244, 40, { spin: -0.8 }), wheel(4300, 556, 40, { spin: 0.8 }),
      ...glimmers(4120, 335, 4240, 395, 3, 0),
      orb('grow', 4820, 420),
      boulder(5180, 526, 96),
      orb('clone', 5850, 470, { n: 2 }),
      log(6040, 306, 300, 34, { hinge: true }),
      orb('clone', 6450, 420, { n: 3 }),
      trap(6650, { isle: 380, scale: 0.7 }), trap(7020, { isle: 380, flip: true, scale: 0.7 }),
      trap(7330, { isle: 400, scale: 0.7 }),
      vent(6850, { h: 330 }),
      orb('shrink', 7700, 340),
      ...glimmers(7930, 350, 8110, 350, 3, 0),
      orb('clone', 8450, 360, { n: 8, big: true }),
      stone(8850, 230, 120, 300, { to: [8850, 470], period: 5, phase: 0.6 }), wheel(9150, 400, 44, { path: [[9150, 230], [9150, 500]], speed: 110, spin: 2 }),
      trap(9300, { scale: 0.8 }),
      wheel(9480, 360, 36, { orbit: [9480, 360, 112], speed: -1.0, spin: -2.4 }),
      crusher(9750, 0.89),
      wheel(10000, 300, 44, { path: [[10000, 540], [10000, 180]], speed: 160, spin: -2 }),
      sleeper(10300, 478),
    ],
    decor: [{ k: 'vine', x: 1350, h: 130, isle: 330, top: true }, { k: 'vine', x: 7020, h: 110, isle: 330, top: true }],
    hints: [
      { x: 3150, y: 250, t: 'Grab the slow orb for the thorns' },
    ],
    gate: { x: 10560 },
    stars: [1, 8, 13],
  };
}

// ---------------------------------------------------------------- Level 4
// Glowroot Deep: underground and dark. The flock's own glow, glowing cap clusters,
// spore vents and lanterns are the only light; thorns wait unseen until you near them.
const light = (x, extra = {}) => ({ type: 'light', x, ...extra });
function glowrootDeep() {
  const ceiling = edge(alcove([
    [0, 150], [500, 175], [900, 130], [1400, 160], [1800, 200], [2200, 150], [2650, 190], [3100, 140],
    [3600, 165], [4000, 140], [4500, 175], [5000, 150], [5500, 160], [5900, 185], [6450, 175], [6800, 160],
    [7050, 230], [7250, 300], [7550, 300], [7800, 170], [8300, 140], [8900, 160], [9400, 150], [10200, 140],
  ], 6160, 6320, 46), 'ceil', 72, { jagAmp: 26 });
  const floor = edge([
    [0, 590], [600, 575], [1000, 600], [1500, 585], [1750, 640], [2050, 650], [2300, 600], [2550, 645],
    [2850, 655], [3100, 600], [3600, 590], [4100, 605], [4600, 590], [5100, 600], [5500, 585], [5900, 600],
    [6400, 595], [6800, 590], [7050, 520], [7250, 470], [7550, 470], [7800, 590], [8300, 600], [8800, 590],
    [9300, 600], [9700, 585], [10200, 580],
  ], 'floor', 71, { jagAmp: 26 });
  const crusher = (x, phase) => stone(x, 220, 110, 280, { to: [x, 440], period: 4.8, phase });
  return {
    id: 4, key: 'deep', name: 'Glowroot Deep', length: 10200, shafts: 0.3,
    palette: {
      rim: '#9ff0e6', fog: '#2a5a64', ambient: '#5fd0c8', accent: '#c6a6ff',
      sky: ['#05101a', '#1a3a48'], text: '#d8f3ef', life: 'fireflies', firefly: '#a6fff0', lights: true,
      grade: '#1e4a58', halo: '#bde8e0', rock: '#06100f', light: [0.1, -1], lightPos: [0.5, 0.3], lightCore: '#d8fff8',
    },
    light: [[0, '#2a5a64', '#1e4a58', 0.12], [0.5, '#35505f', '#2a3e5a', 0.14], [1, '#2a6464', '#1e5458', 0.13]],
    music: { chords: [[43, 50, 55, 58, 62], [39, 46, 51, 55, 58], [41, 48, 53, 56, 60], [38, 45, 50, 53, 57]], len: 10, wave: 'sine' },
    speed: [{ x: 0, s: 88 }, { x: 1600, s: 96 }, { x: 3600, s: 90 }, { x: 5600, s: 96 }, { x: 7600, s: 100 }],
    dark: { level: 0.9, r: 180 },
    floor, ceiling,
    rocks: [
      crag(1250, 0, 250, 1260, 330, 81),
      crag(2400, 0, 230, 2410, 300, 82),
      crag(2650, 720, 220, 2660, 520, 83),
      chunk(3350, 400, 200, 70, 84),
      crag(4550, 720, 230, 4560, 470, 85),
      crag(8550, 0, 240, 8560, 290, 86),
      crag(9550, 720, 260, 9560, 500, 87),
      // shrink slit through the root knot
      bare(wall(7600, 7860, -40, 330, 88)),
      bare(wall(7600, 7860, 372, 760, 89)),
    ],
    curtains: [[6160, 6320]],
    tense: [[3700, 5400], [5900, 6700], [8000, 9100]],
    glade: { x0: 6160, x1: 6320, top: 46 },
    start: { x: 330, y: 360 },
    checkpoints: [{ x: 1650 }, { x: 3500 }, { x: 5500 }, { x: 7150, spawnY: 380 }, { x: 8950 }],
    entities: [
      light(620), light(1080, { top: true }), light(1500),
      orb('clone', 1350, 420, { n: 3 }),
      ...glimmers(700, 360, 1050, 330, 4, -30),
      // spore vents: lifted over crags in the dark
      vent(1900, { h: 320 }), light(1900, { r: 220, kind: 'pool' }),
      sleeper(2410, 300),
      vent(2900, { h: 330 }), light(2900, { r: 220, kind: 'pool' }),
      orb('clone', 3350, 340, { n: 2 }), sleeper(3350, 380),
      // hidden thorns: only seen when your glow (or a cap) reaches them
      light(3900, { top: true }),
      wheel(4050, 262, 40, { spin: 1.2 }),
      wheel(4350, 460, 44, { path: [[4350, 360], [4350, 520]], speed: 80, spin: -1.6 }),
      light(4650), ...glimmers(4420, 300, 4700, 300, 4, -20),
      wheel(4900, 260, 42, { spin: -1.3 }),
      wheel(5250, 470, 44, { spin: 1.5 }),
      light(5150, { top: true }),
      orb('clone', 5650, 400, { n: 3 }),
      // crushers (their runes glow, so they read in the dark)
      crusher(6000, 0.55), crusher(6450, 0.82),
      light(6250), light(6700, { top: true }),
      orb('shrink', 7350, 400),
      ...glimmers(7650, 351, 7820, 351, 3, 0),
      light(7520, { r: 160 }), light(7950),
      orb('clone', 8150, 380, { n: 4 }),
      trap(8350), trap(8700, { flip: true }), trap(9050),
      light(8500, { top: true }), light(8850),
      vent(9300, { h: 300 }), light(9300, { r: 220, kind: 'pool' }),
      wheel(9700, 300, 40, { spin: 1.4 }),
      sleeper(9850, 560),
    ],
    decor: [{ k: 'vine', x: 2200, h: 180, top: true }, { k: 'vine', x: 5000, h: 160, top: true }],
    hints: [
      { x: 560, y: 300, t: 'Your glow lights the way' },
      { x: 3700, y: 300, t: 'Thorns hide in the dark' },
    ],
    gate: { x: 9960 },
    stars: [1, 7, 12],
  };
}

// ---------------------------------------------------------------- Level 5
// Stormreach: the clifftops in a storm. Gusts shove the flock (the rain leans first),
// lightning lights the dark for a heartbeat, rocks shake loose from the overhangs.
const rockfall = (x, extra = {}) => ({ type: 'rockfall', x, ...extra });
function stormreach() {
  const ceiling = edge(alcove([
    [0, 120], [700, 150], [1300, 120], [1900, 160], [2500, 135], [3100, 180], [3700, 150], [4200, 130],
    [4800, 160], [5400, 130], [6000, 160], [6400, 210], [6700, 300], [7100, 300], [7400, 170], [8000, 140],
    [8600, 165], [9200, 140], [9800, 160], [10600, 130],
  ], 3900, 4060, 40), 'ceil', 92, { jagAmp: 30 });
  const floor = edge([
    [0, 590], [800, 600], [1400, 575], [1900, 600], [2400, 585], [2900, 620], [3400, 595], [3900, 600],
    [4500, 610], [5100, 590], [5600, 600], [6000, 590], [6400, 600], [6700, 600], [7100, 600], [7350, 640],
    [7600, 700], [7900, 700], [8100, 620], [8600, 595], [9200, 600], [9800, 590], [10600, 585],
  ], 'floor', 91, { jagAmp: 30 });
  const crusher = (x, phase) => stone(x, 200, 110, 300, { to: [x, 420], period: 4.6, phase });
  return {
    id: 5, key: 'storm', name: 'Stormreach', length: 10600, shafts: 0.2,
    palette: {
      rim: '#dfe6f0', fog: '#5a6a7e', ambient: '#8a9ab0', accent: '#ffe9b0',
      sky: ['#151a24', '#4a5668'], text: '#e6ebf2', life: 'leaves', birds: false,
      grade: '#4a5a70', halo: '#c8d4e0', rock: '#0b0c0f', light: [-0.2, -0.98], lightPos: [0.7, 0.25], lightCore: '#f2f6ff',
    },
    light: [[0, '#5a6a7e', '#4a5a70', 0.14], [0.5, '#4e5c70', '#3e4c62', 0.16], [1, '#6a7488', '#ffd890', 0.16]],
    music: { chords: [[40, 47, 52, 55, 59], [36, 43, 48, 52, 55], [38, 45, 50, 53, 57], [35, 42, 47, 50, 54]], len: 8, wave: 'triangle' },
    speed: [{ x: 0, s: 96 }, { x: 2400, s: 102 }, { x: 4200, s: 96 }, { x: 6200, s: 104 }, { x: 8300, s: 110 }],
    dark: { level: 0.55, r: 230 },
    storm: { lightning: true, every: 5.5 },
    // gust zones (camera-centre range): x/y = push direction & strength, every = cycle, warn = rain-lean lead
    wind: [
      { x0: 600, x1: 2400, every: 4.6, dur: 1.2, x: -0.38, y: 0, warn: 1.3 },
      { x0: 2400, x1: 4200, every: 3.8, dur: 1.3, x: -0.25, y: 0.5, warn: 1 },
      { x0: 6200, x1: 8300, every: 4.4, dur: 1.1, x: 0, y: -0.36, warn: 1.1 },
      { x0: 8300, x1: 10300, every: 3.8, dur: 1.1, x: -0.42, y: 0.18, warn: 1.1 },
    ],
    floor, ceiling,
    rocks: [
      crag(1100, 720, 260, 1110, 470, 101),
      chunk(1700, 330, 220, 80, 102),
      crag(3300, 0, 240, 3310, 300, 103),
      chunk(5000, 380, 240, 75, 104),
      crag(5650, 720, 240, 5660, 480, 105),
      crag(8900, 0, 250, 8910, 300, 106),
      chunk(9500, 420, 200, 70, 107),
    ],
    curtains: [[3900, 4060]],
    tense: [[2400, 4200], [4300, 6100], [8300, 10200]],
    glade: { x0: 3900, x1: 4060, top: 40 },
    start: { x: 330, y: 360 },
    checkpoints: [{ x: 2300 }, { x: 4150 }, { x: 6100 }, { x: 8250 }, { x: 9350, spawnY: 330 }],
    entities: [
      orb('clone', 900, 380, { n: 3 }),
      ...glimmers(1300, 330, 1600, 300, 4, -30),
      sleeper(1700, 300),
      rockfall(2800, { every: 2.5 }), rockfall(3500, { every: 2.3, delay: 1 }),
      orb('clone', 3100, 420, { n: 2 }),
      wheel(3750, 330, 40, { spin: 1.4 }),
      // lightning-lit stretch: thorns you see best in the flashes
      wheel(4600, 280, 42, { spin: -1.2 }),
      wheel(4950, 520, 44, { path: [[4950, 440], [4950, 540]], speed: 70, spin: 1.5 }),
      orb('fast', 5250, 300),
      wheel(5450, 250, 40, { spin: 1.3 }),
      wheel(5800, 380, 44, { path: [[5800, 260], [5800, 470]], speed: 110, spin: -1.8 }),
      orb('clone', 6150, 420, { n: 3 }),
      // updraft gusts under the crushers
      crusher(6800, 0.15), crusher(7200, 0.5),
      orb('grow', 7350, 420),
      boulder(7700, 560, 90),
      sleeper(8200, 560),
      orb('clone', 8450, 380, { n: 4 }),
      rockfall(8800, { every: 2.2 }),
      wheel(9100, 450, 42, { spin: -1.6 }),
      trap(9350, { isle: 400, scale: 0.7 }),
      wheel(9700, 280, 40, { orbit: [9700, 330, 120], speed: 1.2, spin: 2 }),
      rockfall(9950, { every: 2.1, delay: 0.7 }),
      sleeper(9500, 395),
    ],
    decor: [{ k: 'vine', x: 1900, h: 160, top: true }, { k: 'vine', x: 8000, h: 150, top: true }],
    hints: [
      { x: 650, y: 300, t: 'When the rain leans, a gust is coming' },
      { x: 2700, y: 260, t: 'Rocks fall where dust trickles' },
    ],
    gate: { x: 10360 },
    stars: [1, 8, 14],
  };
}

export const LEVELS = [amberHollow(), lanternMire(), rosefall(), glowrootDeep(), stormreach()];

export const PALETTES = Object.fromEntries(LEVELS.map((l) => [l.key, l.palette]));
