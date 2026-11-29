// Core simulation: builds the Matter world from level data, runs the flock,
// camera, hazards, power-ups, checkpoints and the exit gate.

import { yAt, triangulate, convexMerge, centroid, clamp, simplify, simplifyClosed } from './geom.js';
import { Particles } from './particles.js';
import { SPR } from './assets.js';

const M = window.Matter;
const { Engine, Bodies, Body, Composite, Constraint, Query } = M;

// The world is always 720 tall; its width follows the screen's shape (16:9 → 1280,
// ultra-wide fold cover screens up to 1840). Live ES-module binding: importers see updates.
export let VIEW_W = 1280;
export const VIEW_H = 720;
export function setViewW(w) { VIEW_W = Math.round(w); }
export const BASE_R = 22;
export const STEP_MS = 1000 / 60;
const DT = 1 / 60;
const GRAVITY = 0.55;
const FLAP_V = 4.7;          // px/step upward impulse
const AIR = 0.018;
const FLAP_EVERY = 0.16;     // hold-to-flap repeat (s)
const MAX_FLOCK = 48;
const EDGE_T = 64;           // terrain edge body thickness
const FX_DUR = { grow: 9, shrink: 9, fast: 6, slow: 6 };
const SIZE = { grow: 1.8, shrink: 0.46 };

const CAT_TERRAIN = 0x0001, CAT_MOSS = 0x0002, CAT_PROP = 0x0004;

export const SCALES = { gate: 0.62, lantern: 0.62, flytrap: 0.8, orbR: 26 };

export class Game {
  constructor(level, hooks = {}) {
    this.level = level;
    this.hooks = hooks;
    this.stats = { time: 0, maxReached: 1, deaths: 0, saved: 0, retries: 0, glimmers: 0 };
    this.glimmerTotal = level.entities.filter((e) => e.type === 'glimmer').length;
    this.glimmersTaken = new Set();
    this.cpIndex = -1;
    this.result = null;
    this.build();
  }

  hook(name, ...a) { const f = this.hooks[name]; if (f) f(...a); }

  // ------------------------------------------------------------ build
  build() {
    const L = this.level;
    this.engine = Engine.create({ gravity: { x: 0, y: GRAVITY }, positionIterations: 10, velocityIterations: 8 });
    this.world = this.engine.world;
    this.time = 0;
    this.parts = new Particles();
    this.fx = { grow: 0, shrink: 0, fast: 0, slow: 0 };
    this.fxBlend = { slow: 0, fast: 0 };
    this.flapCool = 0;
    this.overTimer = 0;
    this.completing = false;
    this.completeTimer = 0;
    this.savedNow = 0;
    this.moss = [];
    this.staticBodies = [];
    this.toast = null;
    this.flash = 0;
    this.shake = 0;
    this.slowmo = 0;
    this.pulse = 0;
    this.impacts = [];   // {x,y,s} for renderer (bend/leaf), drained each frame
    this.ripples = [];

    // terrain
    const addStatic = (b) => { this.staticBodies.push(b); Composite.add(this.world, b); };
    const terrainOpts = { isStatic: true, friction: 0.35, restitution: 0, label: 'terrain', collisionFilter: { category: CAT_TERRAIN } };
    // Surface edges as mitered quads: neighbours share exact edges, so there are no
    // internal ledges for box corners to catch on.
    const edges = (poly, outwardDown) => {
      const n = poly.length, segN = [];
      for (let i = 0; i < n - 1; i++) {
        const dx = poly[i + 1][0] - poly[i][0], dy = poly[i + 1][1] - poly[i][1], l = Math.hypot(dx, dy) || 1;
        segN.push(outwardDown ? [-dy / l, dx / l] : [dy / l, -dx / l]);
      }
      const vN = [];
      for (let i = 0; i < n; i++) {
        const a = segN[Math.max(0, i - 1)], b = segN[Math.min(n - 2, i)];
        let mx = a[0] + b[0], my = a[1] + b[1];
        const ml = Math.hypot(mx, my) || 1; mx /= ml; my /= ml;
        const cosh = Math.max(0.5, mx * b[0] + my * b[1]); // miter length factor, clamped
        vN.push([mx / cosh, my / cosh]);
      }
      const convex = (q) => {
        let sg = 0;
        for (let i = 0; i < 4; i++) {
          const [ax, ay] = q[i], [bx, by] = q[(i + 1) % 4], [cx, cy] = q[(i + 2) % 4];
          const cr = (bx - ax) * (cy - by) - (by - ay) * (cx - bx);
          if (Math.abs(cr) < 1e-6) continue;
          if (!sg) sg = Math.sign(cr); else if (Math.sign(cr) !== sg) return false;
        }
        return true;
      };
      for (let i = 0; i < n - 1; i++) {
        const p0 = poly[i], p1 = poly[i + 1];
        if (Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 1) continue;
        const q = [p0, p1, [p1[0] + vN[i + 1][0] * EDGE_T, p1[1] + vN[i + 1][1] * EDGE_T], [p0[0] + vN[i][0] * EDGE_T, p0[1] + vN[i][1] * EDGE_T]];
        let body = null;
        if (convex(q)) {
          const [cx, cy] = centroid(q);
          body = Bodies.fromVertices(cx, cy, [q.map(([x, y]) => ({ x, y }))], terrainOpts);
          if (body) Body.setPosition(body, { x: cx, y: cy });
        }
        if (!body) {
          const dx = p1[0] - p0[0], dy = p1[1] - p0[1], len = Math.hypot(dx, dy), [nx, ny] = segN[i];
          body = Bodies.rectangle((p0[0] + p1[0]) / 2 + nx * EDGE_T / 2, (p0[1] + p1[1]) / 2 + ny * EDGE_T / 2, len + 2, EDGE_T, { ...terrainOpts, angle: Math.atan2(dy, dx) });
        }
        addStatic(body);
      }
    };
    edges(simplify(L.floor, 2.5), true);
    edges(simplify(L.ceiling, 2.5), false);
    // end walls
    addStatic(Bodies.rectangle(L.length + 40, 360, 80, 1200, terrainOpts));
    addStatic(Bodies.rectangle(-240, 360, 80, 1200, terrainOpts));
    for (const poly of L.rocks) {
      const pieces = convexMerge(triangulate(simplifyClosed(poly, 2)));
      for (const piece of pieces) {
        const [cx, cy] = centroid(piece);
        const b = Bodies.fromVertices(cx, cy, [piece.map(([x, y]) => ({ x, y }))], terrainOpts);
        if (b) { Body.setPosition(b, { x: cx, y: cy }); addStatic(b); }
      }
    }

    // entities
    this.orbs = []; this.wheels = []; this.traps = []; this.props = []; this.stones = [];
    this.vents = []; this.sleepers = []; this.glimmers = [];
    this.lights = []; this.rockfalls = []; this.rocks = [];
    L.entities.forEach((e, i) => this.addEntity(e, i));
    // storm state (Stormreach): wind gusts, lightning, rain lean
    this.wind = { x: 0, y: 0, warn: 0, gust: null, phase: 0 };
    this.lightning = 0; this.nextBolt = 3 + Math.random() * 3; this.bolt = null;
    this.water = (L.water || []).map(([x0, x1, y]) => ({ x0, x1, y }));
    // secrets: hidden glade, the old owl
    this.glade = L.glade ? { ...L.glade, cx: (L.glade.x0 + L.glade.x1) / 2, gy: L.glade.top + 58, taken: false } : null;
    this.owl = null;
    if (L.owl) { const cy = yAt(L.ceiling, L.owl.x); this.owl = { x: L.owl.x, branchY: cy - 4, y: cy + 58, near: 0, hover: 0, hooted: false, blink: 0, look: 0 }; }
    this.goldDrops = [];
    // most creatures this level can possibly hold (start + clones + sleepers)
    this.possible = 1 + L.entities.reduce((a, e) => a + (e.type === 'orb' && e.kind === 'clone' ? (e.n ?? 3) : e.type === 'sleeper' ? 1 : 0), 0);

    // impact feedback (thud, spores, leaves)
    M.Events.on(this.engine, 'collisionStart', (ev) => {
      for (const p of ev.pairs) {
        const A = p.bodyA.parent, B = p.bodyB.parent;
        const m = (A.plugin && A.plugin.moss) || (B.plugin && B.plugin.moss);
        const other = m && (m.body === A ? B : A);
        if (!m || (other.plugin && other.plugin.moss)) continue;
        const rvx = m.body.velocity.x - (other.velocity ? other.velocity.x : 0), rvy = m.body.velocity.y - (other.velocity ? other.velocity.y : 0);
        const rel = Math.hypot(rvx, rvy);
        // squish: deformation along the contact normal (pointing from the creature to the contact)
        let nx = p.collision.normal.x, ny = p.collision.normal.y;
        const sp0 = p.collision.supports && p.collision.supports[0];
        if (sp0) { const dx = sp0.x - m.body.position.x, dy = sp0.y - m.body.position.y; if (dx * nx + dy * ny < 0) { nx = -nx; ny = -ny; } }
        else if (m.body !== A) { nx = -nx; ny = -ny; }
        const vn = rvx * nx + rvy * ny; // closing speed along the normal (px/step)
        if (vn > 0.4) this.squish(m, nx, ny, vn);
        if (rel < 2.2 || this.time - (m.lastHit || 0) < 0.18) continue;
        m.lastHit = this.time;
        const sp = p.collision.supports && p.collision.supports[0];
        const x = sp ? sp.x : m.body.position.x, y = sp ? sp.y : m.body.position.y;
        const k = Math.min(1, (rel - 2) / 7);
        this.parts.burst(x, y, { n: 1 + Math.round(k * 3), kind: 'puff', color: L.palette.fog, speed: 40 + k * 70, life: 0.6, size: 2 + k * 3, drag: 0.9 });
        this.parts.burst(x, y, { n: 2 + Math.round(k * 6), kind: 'drop', color: '#0c0b0d', speed: 60 + k * 120, life: 0.6 + k * 0.4, size: 1.6 + k * 2.4, grav: 520, drag: 0.97, dir: Math.atan2(-ny, -nx), spread: 2.2 });
        if (k > 0.25) this.parts.burst(x, y, { n: 1 + Math.round(k * 2), kind: 'leaf', color: L.palette.petal || L.palette.rim, speed: 60, life: 2.6, size: 5, grav: 40, drag: 0.96 });
        this.impacts.push({ x, y, s: k });
        if (k > 0.75) this.shake = Math.max(this.shake, 2 * k);
        this.hook('thud', k, x - this.camX);
      }
    });

    this.checkpoints = L.checkpoints.map((c, i) => {
      const baseY = c.isle != null ? this.probe(c.x, c.isle, 1) : yAt(L.floor, c.x) + 6;
      return { ...c, baseY, lit: i <= this.cpIndex, glow: i <= this.cpIndex ? 1 : 0 };
    });
    const gx = L.gate.x;
    const gBase = (L.gate.y ?? yAt(L.floor, gx)) + 8;
    this.gate = { x: gx, baseY: gBase, portalY: gBase - (SPR.gate.h - SPR.gate.py) * SCALES.gate, pulse: 0 };

    this.decor = L.decor.map((d) => {
      let y;
      if (d.isle != null) y = this.probe(d.x, d.isle, d.top ? -1 : 1) + (d.top ? -6 : 8);
      else y = d.y ?? (d.top ? yAt(L.ceiling, d.x) - 10 : yAt(L.floor, d.x) + 12);
      return { ...d, y };
    });

    // camera + flock spawn
    let sx, sy;
    if (this.cpIndex >= 0) {
      const cp = this.checkpoints[this.cpIndex];
      sx = cp.x + 60;
      sy = cp.spawnY ?? (yAt(L.floor, sx) + yAt(L.ceiling, sx)) / 2;
      this.camX = clamp(cp.x - 380, 0, L.length - VIEW_W);
    } else {
      sx = L.start.x; sy = L.start.y; this.camX = 0;
    }
    this.camV = this.zoneSpeed();
    this.addMoss(sx, sy, 0, -2);
    const C = Game.cheats;
    if (C) {
      if (C.has('featherfall')) this.engine.gravity.y = GRAVITY * 0.55;
      if (C.has('bloom')) for (let i = 0; i < 9; i++) this.addMoss(sx - 30 + (i % 3) * 24, sy - 30 + ((i / 3) | 0) * 24, Math.random() - 0.5, -1 - Math.random());
    }
  }

  /** Cheat "wayfinder": carry the whole flock to the next lantern (or near the gate). */
  warpNext() {
    const n = Math.max(1, this.aliveCount());
    const next = this.checkpoints.findIndex((c, i) => i > this.cpIndex && c.x > this.camX + 200);
    if (next >= 0) {
      for (let j = 0; j <= next; j++) this.checkpoints[j].lit = true;
      this.cpIndex = next;
      const keep = Game.cheats; Game.cheats = null; // don't re-bloom on top of the carried flock
      this.build();
      Game.cheats = keep;
      if (keep && keep.has('featherfall')) this.engine.gravity.y = GRAVITY * 0.55;
      const m0 = this.moss.find((m) => m.alive);
      const { x, y } = m0.body.position;
      for (let i = 1; i < n; i++) this.addMoss(x - 30 + (i % 4) * 22, y - 30 + ((i / 4) | 0) * 22);
      return true;
    }
    const g = this.gate, L = this.level;
    this.camX = clamp(g.x - 760, 0, L.length - VIEW_W);
    let i = 0;
    for (const m of this.moss) {
      if (!m.alive) continue;
      Body.setPosition(m.body, { x: g.x - 300 + (i % 4) * 22, y: g.portalY - 20 + ((i / 4) | 0) * 22 });
      Body.setVelocity(m.body, { x: 1, y: 0 });
      i++;
    }
    return false;
  }

  // Find first static surface from (x,y) stepping in dir (+1 down, -1 up).
  probe(x, y, dir) {
    for (let i = 0; i < 260; i++) {
      const p = { x, y: y + dir * i * 2 };
      if (Query.point(this.staticBodies, p).length) return p.y;
    }
    return y;
  }

  addEntity(e, idx = 0) {
    const L = this.level;
    switch (e.type) {
      case 'vent': {
        const ceil = !!e.ceil;
        const baseY = ceil ? yAt(L.ceiling, e.x) - 2 : yAt(L.floor, e.x) + 4;
        this.vents.push({ x: e.x, baseY, dir: ceil ? 1 : -1, h: e.h, power: e.power, mouthY: baseY + (ceil ? 34 : -34) });
        break;
      }
      case 'sleeper':
        // rest on the surface found below the given point
        this.sleepers.push({ x: e.x, y: this.probe(e.x, e.y - 30, 1) - 20, awake: false, ph: Math.random() * 6, hat: !!e.hat });
        break;
      case 'light':
        // bioluminescent light source in the dark (glowing cap clusters, spore pools)
        this.lights.push({ x: e.x, y: e.y ?? (e.top ? yAt(L.ceiling, e.x) + 10 : yAt(L.floor, e.x) - 8), r: e.r || 190, top: !!e.top, ph: Math.random() * 6, kind: e.kind || 'cap' });
        break;
      case 'rockfall':
        // loose rocks drop from the ceiling while the camera passes (dust trickles first)
        this.rockfalls.push({ x: e.x, w: e.w || 140, every: e.every || 1.6, t: e.delay || 0, size: e.size || 20, warn: 0, active: false, next: null });
        break;
      case 'glimmer':
        if (!this.glimmersTaken.has(idx)) this.glimmers.push({ x: e.x, y: e.y, idx, ph: Math.random() * 6 });
        break;
      case 'orb':
        this.orbs.push({ ...e, r: e.big ? 36 : SCALES.orbR, phase: Math.random() * 6, taken: false, n: e.n ?? 3 });
        break;
      case 'thornwheel': {
        const w = { ...e, angle: 0, spin: e.spin ?? 1.5, t: 0, cx: e.x, cy: e.y };
        if (e.path) {
          let total = 0; const segs = [];
          for (let i = 0; i < e.path.length - 1; i++) {
            const a = e.path[i], b = e.path[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
            segs.push({ a, b, l, s: total }); total += l;
          }
          w.segs = segs; w.total = total;
        }
        this.wheels.push(w);
        break;
      }
      case 'flytrap': {
        const s = e.scale ?? SCALES.flytrap;
        const flip = !!e.flip;
        let baseY;
        if (e.isle != null) baseY = this.probe(e.x, e.isle, flip ? -1 : 1) + (flip ? -4 : 4);
        else baseY = e.y ?? (flip ? yAt(L.ceiling, e.x) - 6 : yAt(L.floor, e.x) + 6);
        const off = (SPR.flytrap.ay - SPR.flytrap.my) * s;
        this.traps.push({
          x: e.x, baseY, flip, s, state: 'open', t: 0, pop: 0,
          mx: e.x, my: baseY + (flip ? off : -off), kr: SPR.flytrap.r * s * 0.85,
        });
        break;
      }
      case 'crate': {
        const b = Bodies.rectangle(e.x, e.y, e.size, e.size, {
          density: 0.00038, friction: 0.2, frictionStatic: 0.3, frictionAir: 0.01, restitution: 0.05, label: 'crate', chamfer: { radius: e.size * 0.1 },
          collisionFilter: { category: CAT_PROP },
        });
        Composite.add(this.world, b);
        this.props.push({ kind: 'crate', body: b, size: e.size });
        break;
      }
      case 'boulder': {
        const b = Bodies.circle(e.x, e.y, e.r, {
          density: 0.0003, friction: 0.6, frictionAir: 0.002, restitution: 0.02, label: 'boulder',
          collisionFilter: { category: CAT_PROP },
        });
        Composite.add(this.world, b);
        this.props.push({ kind: 'boulder', body: b, r: e.r });
        break;
      }
      case 'log': {
        if (e.hinge) {
          // hanging gate: pivot at (x,y), log hangs straight down and swings when pushed
          const b = Bodies.rectangle(e.x, e.y + e.w / 2, e.w, e.h, {
            density: 0.00012, friction: 0.2, frictionAir: 0.012, label: 'log', chamfer: { radius: e.h * 0.45 },
            angle: Math.PI / 2, collisionFilter: { category: CAT_PROP, mask: CAT_MOSS | CAT_PROP },
          });
          Composite.add(this.world, [b, Constraint.create({ pointA: { x: e.x, y: e.y }, bodyB: b, pointB: { x: 0, y: -e.w / 2 }, stiffness: 1, length: 0 })]);
          // lower free end of the gate (local +x half-length rotated by the body's angle; hangs at angle π/2)
          b.plugin.hinge = { tipOf: (bb) => ({ x: bb.position.x + Math.cos(bb.angle) * e.w / 2, y: bb.position.y + Math.sin(bb.angle) * e.w / 2 }) };
          this.props.push({ kind: 'log', body: b, w: e.w, h: e.h, pin: { x: e.x, y: e.y } });
          break;
        }
        const b = Bodies.rectangle(e.x, e.y, e.w, e.h, {
          density: e.pin ? 0.00025 : 0.0012, friction: 0.4, frictionAir: e.pin ? 0.012 : 0.01, label: 'log', chamfer: { radius: e.h * 0.45 },
          angle: e.angle || 0, collisionFilter: { category: CAT_PROP, mask: e.pin ? CAT_MOSS | CAT_PROP : 0xffff },
        });
        Composite.add(this.world, b);
        if (e.pin) Composite.add(this.world, Constraint.create({ pointA: { x: e.x, y: e.y }, bodyB: b, pointB: { x: 0, y: 0 }, stiffness: 1, length: 0 }));
        this.props.push({ kind: 'log', body: b, w: e.w, h: e.h, pin: e.pin ? { x: e.x, y: e.y } : null });
        break;
      }
      case 'stone': {
        if (e.to && e.to[1] > e.y) {
          // crusher: travel exactly down to the local floor surface
          let fy = Infinity;
          for (let x = e.x - e.w / 2; x <= e.x + e.w / 2; x += 10) fy = Math.min(fy, yAt(L.floor, x));
          e = { ...e, to: [e.to[0], fy - e.h / 2 + 4] };
        }
        const b = Bodies.rectangle(e.x, e.y, e.w, e.h, {
          isStatic: true, friction: 0.5, label: 'stone', chamfer: { radius: 6 }, collisionFilter: { category: CAT_TERRAIN },
        });
        Composite.add(this.world, b);
        const st = { kind: 'stone', body: b, w: e.w, h: e.h, a: [e.x, e.y], b: e.to || null, period: e.period || 3, phase: e.phase || 0 };
        this.stones.push(st); this.props.push(st);
        break;
      }
      default: break;
    }
  }

  addMoss(x, y, vx = 0, vy = 0) {
    if (this.aliveCount() >= MAX_FLOCK) return null;
    const scale = this.targetScale();
    const r = BASE_R * scale;
    const body = Bodies.circle(x, y, r, {
      density: 0.0016, friction: 0.04, frictionStatic: 0.1, frictionAir: AIR, restitution: 0.18, label: 'moss',
      collisionFilter: { category: CAT_MOSS, mask: CAT_TERRAIN | CAT_PROP | CAT_MOSS },
    });
    Body.setVelocity(body, { x: vx, y: vy });
    Composite.add(this.world, body);
    const m = {
      body, r, alive: true, crush: 0, squash: 0, flapT: 9, anim: Math.random() * 8, voice: 0.86 + Math.random() * 0.34,
      tilt: 0, born: this.time, seed: Math.random(), spinPhase: Math.random() * 8, spinRate: 5, lastHit: 0, inWater: false,
      sqD: 0, sqV: 0, sqA: Math.PI / 2, jig: 0, jigT: 0,
    };
    body.plugin.moss = m;
    this.moss.push(m);
    this.stats.maxReached = Math.max(this.stats.maxReached, this.aliveCount() + this.savedNow);
    return m;
  }

  // Jelly impact deformation: kick a damped spring along the contact normal.
  squish(m, nx, ny, vn) {
    const kick = clamp(0.03 + vn * 0.045, 0.03, 0.38);
    const ang = Math.atan2(ny, nx);
    // several hits combine; the stronger one sets the axis
    if (kick > Math.abs(m.sqD) * 0.8) m.sqA = ang;
    m.sqV += kick * 17;
    if (kick > 0.18) m.jig = Math.max(m.jig, (kick - 0.15) * 0.18);
    // a tiny surprised "eep!" on a real bump (each fuzzball has its own voice pitch)
    if (kick > 0.16 && this.time - (m.lastSqueak || -9) > 0.4) {
      m.lastSqueak = this.time;
      this.hook('squeak', 'eep', m.body.position.x - this.camX, m.voice || 1);
    }
  }

  aliveCount() { let n = 0; for (const m of this.moss) if (m.alive) n++; return n; }
  alive() { return this.moss.filter((m) => m.alive); }

  targetScale() {
    const C = Game.cheats;
    if (C && C.has('colossus')) return SIZE.grow;
    if (C && C.has('pebble')) return 0.62;
    return this.fx.grow > 0 ? SIZE.grow : this.fx.shrink > 0 ? SIZE.shrink : 1; }

  zoneSpeed() {
    const zones = this.level.speed, cx = this.camX + VIEW_W / 2;
    let s = zones[0].s;
    for (const z of zones) if (cx >= z.x) s = z.s;
    return s;
  }

  speedMult() { return this.fx.fast > 0 ? 1.6 : this.fx.slow > 0 ? 0.6 : 1; }

  // ------------------------------------------------------------ actions
  // ---- render interpolation: physics runs at a fixed 60 Hz; the renderer blends
  // between the last two steps so motion is smooth on 90/120/144 Hz screens.
  snapshot() {
    const list = this._lerpList || (this._lerpList = []);
    list.length = 0;
    const all = Composite.allBodies(this.world);
    for (let i = 0; i < all.length; i++) {
      const b = all[i];
      if (b.label === 'terrain') continue;
      b._px = b.position.x; b._py = b.position.y; b._pa = b.angle;
      list.push(b);
    }
    this._pcamX = this.camX;
  }

  lerpBegin(a) {
    const list = this._lerpList;
    if (!list || a >= 0.999) { this._lerping = false; return; }
    this._lerping = true;
    for (let i = 0; i < list.length; i++) {
      const b = list[i], p = b.position;
      b._cx = p.x; b._cy = p.y; b._ca = b.angle;
      if (b._px === undefined || Math.abs(p.x - b._px) + Math.abs(p.y - b._py) > 120) { b._skip = true; continue; }
      b._skip = false;
      p.x = b._px + (p.x - b._px) * a; p.y = b._py + (p.y - b._py) * a;
      b.angle = b._pa + (b.angle - b._pa) * a;
    }
    this._ccamX = this.camX;
    if (this._pcamX !== undefined && Math.abs(this.camX - this._pcamX) < 120) this.camX = this._pcamX + (this.camX - this._pcamX) * a;
  }

  lerpEnd() {
    if (!this._lerping) return;
    const list = this._lerpList;
    for (let i = 0; i < list.length; i++) {
      const b = list[i];
      if (b._skip) continue;
      b.position.x = b._cx; b.position.y = b._cy; b.angle = b._ca;
    }
    this.camX = this._ccamX;
    this._lerping = false;
  }

  flap() {
    const camStep = this.camV / 60;
    let n = 0;
    for (const m of this.moss) {
      if (!m.alive) continue;
      const b = m.body, v = b.velocity;
      const vy = Math.min(v.y, 0) * 0.4 - FLAP_V * (m.r < BASE_R * 0.8 ? 0.66 : 1);
      const vx = v.x + Math.max(0, camStep * 1.5 - v.x) * 0.45 + 0.25;
      // Smooth stroke: 55% of the change lands immediately (instant response), the
      // rest is eased in over the next ~4 steps so the rise reads as a swim, not a snap.
      const dvy = vy - v.y, dvx = vx - v.x;
      Body.setVelocity(b, { x: v.x + dvx * 0.55, y: v.y + dvy * 0.55 });
      m.thrustY = (m.thrustY || 0) * 0.3 + dvy * 0.45;
      m.thrustX = (m.thrustX || 0) * 0.3 + dvx * 0.45;
      Body.setAngularVelocity(b, b.angularVelocity * 0.5);
      m.squash = 1; m.flapT = 0; m.spinRate = Math.min(70, m.spinRate + 34);
      if (Math.random() < 0.5) {
        this.parts.add({ x: b.position.x - m.r * 0.6, y: b.position.y + m.r * 0.3, vx: -40 - Math.random() * 30, vy: 30 + Math.random() * 40, kind: 'puff', color: this.level.palette.fog, size: m.r * 0.35, life: 0.6, drag: 0.92 });
      }
      n++;
    }
    if (n) this.hook('flap', n);
  }

  kill(m, cause = 'hit') {
    if (!m.alive) return;
    // cheat "glassheart": hazards and crushers can't break the flock (falling behind still can)
    if (Game.cheats && Game.cheats.has('glassheart') && (cause === 'hazard' || cause === 'crush' || cause === 'hit')) {
      m.crush = 0; m.sqD = 0.3;
      const v = m.body.velocity;
      Body.setVelocity(m.body, { x: -Math.abs(v.x) * 0.5 - 1.5, y: -Math.abs(v.y) * 0.5 - 2.5 });
      return;
    }
    m.alive = false;
    Composite.remove(this.world, m.body);
    const { x, y } = m.body.position;
    const pal = this.level.palette;
    this.stats.deaths++;
    if (x > this.camX - 60 && y < VIEW_H + 40) {
      this.parts.burst(x, y, { n: 14, kind: 'puff', color: '#1a1410', speed: 140, life: 0.9, size: m.r * 0.55, drag: 0.9 });
      this.parts.burst(x, y, { n: 12, kind: 'spark', color: pal.rim, speed: 220, life: 0.9, size: 3, drag: 0.93 });
      this.parts.burst(x, y, { n: 6, kind: 'feather', color: pal.fog, speed: 90, life: 2.2, size: 7, grav: 60, drag: 0.95 });
      this.parts.add({ x, y, kind: 'ring', color: pal.rim, size: m.r, life: 0.5 });
    }
    this.hook('death', cause, m.voice || 1, x - this.camX);
    if (cause === 'crush') this.shake = Math.max(this.shake, 3);
    if (!this.completing && this.aliveCount() === 0) { this.slowmo = 0.4; this.pulse = 1; }
  }

  save(m) {
    m.alive = false; m.saved = true;
    Composite.remove(this.world, m.body);
    this.savedNow++;
    const { x, y } = m.body.position;
    this.parts.burst(x, y, { n: 18, kind: 'spark', color: this.level.palette.accent, speed: 160, life: 1.1, size: 3.5, drag: 0.94 });
    this.hook('saved');
    if (!this.completing) { this.completing = true; this.completeTimer = 0; this.hook('gate'); }
  }

  applyOrb(o, m) {
    o.taken = true;
    const pal = this.level.palette;
    this.parts.burst(o.x, o.y, { n: 24, kind: 'spark', color: pal.accent, speed: 200, life: 1, size: 3.5 });
    this.parts.add({ x: o.x, y: o.y, kind: 'ring', color: pal.accent, size: o.r * 1.4, life: 0.7 });
    this.parts.add({ x: o.x, y: o.y, kind: 'ring', color: pal.rim, size: o.r * 2.2, life: 1.2 });
    this.hook('pickup', o.kind);
    const { x, y } = m.body.position;
    switch (o.kind) {
      case 'clone': {
        for (let i = 0; i < o.n; i++) {
          let px = x, py = y;
          for (let k = 0; k < 10; k++) {
            const a = Math.random() * Math.PI * 2, d = m.r * (1.6 + Math.random() * 1.8);
            const cx = x + Math.cos(a) * d, cy = y + Math.sin(a) * d;
            if (!Query.point(this.staticBodies, { x: cx, y: cy }).length && cy > 20 && cy < VIEW_H - 20) { px = cx; py = cy; break; }
          }
          const nm = this.addMoss(px, py, m.body.velocity.x + (Math.random() - 0.5) * 3, m.body.velocity.y - 1 - Math.random() * 2);
          if (nm) { nm.squash = 1; this.parts.burst(px, py, { n: 5, kind: 'spark', color: pal.rim, speed: 80, life: 0.6, size: 2.5 }); }
        }
        this.setToast(`+${o.n}`, x, y);
        break;
      }
      case 'grow': this.fx.grow = FX_DUR.grow; this.fx.shrink = 0; break;
      case 'shrink': this.fx.shrink = FX_DUR.shrink; this.fx.grow = 0; break;
      case 'fast': this.fx.fast = FX_DUR.fast; this.fx.slow = 0; break;
      case 'slow': this.fx.slow = FX_DUR.slow; this.fx.fast = 0; break;
      default: break;
    }
  }

  setToast(text, x, y) { this.toast = { text, x, y, t: 0 }; }

  // ------------------------------------------------------------ step
  step(input) {
    const L = this.level;
    this.time += DT;
    if (!this.completing) this.stats.time += DT;

    // effects
    for (const k in this.fx) if (this.fx[k] > 0) this.fx[k] = Math.max(0, this.fx[k] - DT);
    this.fxBlend.slow += ((this.fx.slow > 0 ? 1 : 0) - this.fxBlend.slow) * 0.05;
    this.fxBlend.fast += ((this.fx.fast > 0 ? 1 : 0) - this.fxBlend.fast) * 0.05;

    // camera
    const targetV = this.zoneSpeed() * this.speedMult();
    this.camV += (targetV - this.camV) * Math.min(1, DT * 2.2);
    const maxCam = L.length - VIEW_W;
    this.camX = Math.min(maxCam, this.camX + this.camV * DT);
    const camMoving = this.camX < maxCam;
    const camStep = camMoving ? this.camV / 60 : 0;

    // input
    this.flapCool -= DT;
    if (input && this.aliveCount() > 0) {
      if (input.pressed) { this.flap(); this.flapCool = FLAP_EVERY; }
      else if (input.holding && this.flapCool <= 0) { this.flap(); this.flapCool = FLAP_EVERY; }
    }

    // flock
    this.updateStorm(camMoving);

    const tScale = this.targetScale();
    const rightLimit = this.camX + VIEW_W - 90;
    for (const m of this.moss) {
      if (!m.alive) continue;
      const b = m.body;
      const tr = BASE_R * tScale;
      if (Math.abs(tr - m.r) > 0.05) {
        const nr = m.r + clamp((tr - m.r) * 0.07, -0.6, 0.6);
        Body.scale(b, nr / m.r, nr / m.r);
        m.r = nr;
      }
      let vx = b.velocity.x, vy = b.velocity.y;
      if (m.thrustY || m.thrustX) {
        const ty = m.thrustY * 0.42, tx = m.thrustX * 0.42;
        vy += ty; vx += tx; m.thrustY -= ty; m.thrustX -= tx;
        if (Math.abs(m.thrustY) < 0.02 && Math.abs(m.thrustX) < 0.02) m.thrustY = m.thrustX = 0;
      }
      // gentle forward drive (slightly slower than the camera: you must flap to keep up)
      // cancel Matter's horizontal air drag (it is meant for vertical floatiness only)
      vx /= (1 - AIR);
      vx += ((camMoving ? camStep * 0.9 : 1.3) - vx) * 0.05;
      if (this.wind.x || this.wind.y) { vx += this.wind.x * (m.r > 30 ? 0.45 : m.r < 14 ? 1.25 : 1); vy += this.wind.y * (m.r > 30 ? 0.5 : 1); }
      if (vy > 9) vy = 9;
      const sp = Math.hypot(vx, vy);
      if (sp > 13) { vx *= 13 / sp; vy *= 13 / sp; }
      const lim = rightLimit - m.r;
      if (b.position.x > lim) vx = Math.min(vx, camStep) - (b.position.x - lim) * 0.06;
      Body.setVelocity(b, { x: vx, y: vy });
      m.squash *= 0.86;
      // underdamped jelly spring (k≈260, c≈12): wobbles 2–3 times
      m.sqV += (-260 * m.sqD - 12 * m.sqV) * DT;
      m.sqD = clamp(m.sqD + m.sqV * DT, -0.22, 0.38);
      m.jig *= 0.93; m.jigT += DT;
      // propeller spin rate (frames/s): kick on flap, ease back to a lazy idle turn
      m.spinRate += (5 - m.spinRate) * 0.035;
      m.spinPhase = (m.spinPhase + m.spinRate * DT) % 8;
      m.flapT += DT;
      m.anim += DT;
      m.tilt += (clamp(vy * 0.045, -0.35, 0.35) + Math.sin(this.time * 2.3 + m.seed * 9) * 0.05 - m.tilt) * 0.12;
    }

    // moving things
    for (const s of this.stones) {
      if (!s.b) continue;
      const e = this.stoneE(s, this.time);
      const u = ((((this.time / s.period) + s.phase) % 1) + 1) % 1;
      s.pre = u > 0.33 && u < 0.45 ? (u - 0.33) / 0.12 : 0;
      if (s.pre > 0 && !s.rumbled) {
        s.rumbled = true;
        const bx = s.body.position.x;
        if (bx > this.camX - 100 && bx < this.camX + VIEW_W + 100) this.hook('rumble', bx - this.camX);
      }
      if (u < 0.3) s.rumbled = false;
      if (s.pre > 0 && Math.random() < 0.35) {
        const bx = s.body.position.x + (Math.random() - 0.5) * s.w * 0.8, by = s.body.position.y + s.h / 2;
        this.parts.add({ x: bx, y: by, vx: (Math.random() - 0.5) * 10, vy: 30 + Math.random() * 40, kind: 'puff', color: this.level.palette.fog, size: 2.5, life: 1, grav: 120, drag: 0.98 });
      }
      const pe = s.e ?? e;
      s.e = e;
      Body.setPosition(s.body, { x: s.a[0] + (s.b[0] - s.a[0]) * e, y: s.a[1] + (s.b[1] - s.a[1]) * e }, true);
      if (pe < 0.97 && e >= 0.97) {
        // slam: dust + thud
        const bx = s.body.position.x, by = s.body.position.y + s.h / 2;
        this.parts.burst(bx, by, { n: 14, kind: 'puff', color: this.level.palette.fog, speed: 120, life: 0.9, size: 10, dir: -Math.PI / 2, spread: Math.PI * 1.2, drag: 0.9 });
        if (bx > this.camX - 100 && bx < this.camX + VIEW_W + 100) this.hook('slam');
      }
    }
    for (const w of this.wheels) {
      w.t += DT;
      w.angle += w.spin * DT;
      if (w.segs) {
        const period = w.total * 2;
        let d = (w.t * w.speed) % period;
        if (d > w.total) d = period - d;
        for (const sg of w.segs) {
          if (d <= sg.s + sg.l) {
            const t = sg.l ? (d - sg.s) / sg.l : 0;
            w.x = sg.a[0] + (sg.b[0] - sg.a[0]) * t; w.y = sg.a[1] + (sg.b[1] - sg.a[1]) * t;
            break;
          }
        }
      } else if (w.orbit) {
        const a = w.t * w.speed;
        w.x = w.orbit[0] + Math.cos(a) * w.orbit[2]; w.y = w.orbit[1] + Math.sin(a) * w.orbit[2];
      }
    }

    // updraft vents push creatures along their column
    for (const v of this.vents) {
      for (const m of this.moss) {
        if (!m.alive) continue;
        const { x, y } = m.body.position;
        const dx = Math.abs(x - v.x);
        if (dx > 52) continue;
        const along = (v.mouthY - y) * -v.dir; // distance along the column
        if (along < -20 || along > v.h) continue;
        const k = (1 - dx / 52) * (1 - Math.max(0, along) / v.h) * v.power;
        const vy = m.body.velocity.y + v.dir * 0.55 * k;
        Body.setVelocity(m.body, { x: m.body.velocity.x, y: clamp(vy, -7, 7) });
      }
    }
    // mire water: drag + buoyancy, ripples
    for (const w of this.water) {
      for (const m of this.moss) {
        if (!m.alive) continue;
        const { x, y } = m.body.position;
        const inW = x > w.x0 && x < w.x1 && y + m.r * 0.6 > w.y;
        if (inW) {
          const v = m.body.velocity;
          Body.setVelocity(m.body, { x: v.x * 0.94, y: v.y * 0.88 - 0.22 });
          if (!m.inWater) { this.ripples.push({ x, y: w.y, t: 0, s: Math.min(1, Math.abs(v.y) / 5 + 0.3) }); this.hook('plop', x - this.camX); }
          else if (Math.random() < 0.04) this.ripples.push({ x, y: w.y, t: 0, s: 0.3 });
        }
        m.inWater = inW;
      }
    }
    for (const r of this.ripples) r.t += DT;
    if (this.ripples.length && this.ripples[0].t > 1.6) this.ripples.shift();

    Engine.update(this.engine, STEP_MS);

    // pushing assist: creatures leaning on a loose crate/boulder ahead of them shove it forward
    for (const pr of this.engine.pairs.list) {
      if (!pr.isActive || pr.isSensor) continue;
      const A = pr.bodyA.parent, B = pr.bodyB.parent;
      const m = (A.plugin && A.plugin.moss) || (B.plugin && B.plugin.moss);
      if (!m || !m.alive) continue;
      const o = m.body === A ? B : A;
      if (o.isStatic) continue;
      if (o.label === 'log' && o.plugin && o.plugin.hinge) {
        // hanging gate: a push anywhere swings it open (force at the free lower end)
        const tip = o.plugin.hinge.tipOf(o);
        if (tip.x < m.body.position.x - 4) continue;
        Body.applyForce(o, tip, { x: m.body.mass * 0.00055, y: 0 });
        continue;
      }
      if (o.label !== 'crate' && o.label !== 'boulder') continue;
      if (o.position.x < m.body.position.x + m.r * 0.3) continue;
      Body.applyForce(o, o.position, { x: m.body.mass * 0.00042, y: 0 });
    }

    // crush detection
    for (const m of this.moss) m._depth = 0;
    const pairs = this.engine.pairs.list;
    for (let i = 0; i < pairs.length; i++) {
      const p = pairs[i];
      if (!p.isActive || p.isSensor) continue;
      const A = p.bodyA.parent, B = p.bodyB.parent;
      const ma = A.plugin && A.plugin.moss, mb = B.plugin && B.plugin.moss;
      if (ma && !mb) ma._depth = Math.max(ma._depth, p.collision.depth);
      if (mb && !ma) mb._depth = Math.max(mb._depth, p.collision.depth);
      const rk = A.label === 'fallrock' ? A : B.label === 'fallrock' ? B : null, mm = ma || mb;
      if (rk && mm && rk.speed > 3.2 && !rk.plugin.spent) mm._rockHit = true;
    }

    const camL = this.camX;
    for (const m of this.moss) {
      if (!m.alive) continue;
      const { x, y } = m.body.position;
      if (m._depth > m.r * 0.42) {
        m.crush += m._depth > m.r * 0.8 ? 3 : 1;
        // squeezed between stones: a strained little squeak
        if (this.time - (m.lastSqueak || -9) > 0.28) { m.lastSqueak = this.time; this.hook('squeak', 'strain', x - this.camX, m.voice || 1); }
      } else m.crush = Math.max(0, m.crush - 1);
      if (m.crush > 7) { this.kill(m, 'crush'); continue; }
      if (m._rockHit) { m._rockHit = false; this.kill(m, 'rock'); continue; }
      if (camMoving && x + m.r < camL) { this.kill(m, 'left'); continue; }
      if (y - m.r > VIEW_H + 30) { this.kill(m, 'fall'); continue; }
      if (!isFinite(x) || !isFinite(y)) { this.kill(m, 'nan'); continue; }
      // hazards
      let dead = false;
      for (const w of this.wheels) {
        const dx = x - w.x, dy = y - w.y, rr = w.r * 0.9 + m.r * 0.82;
        if (dx * dx + dy * dy < rr * rr) { dead = true; break; }
      }
      if (!dead) {
        for (const t of this.traps) {
          const dx = x - t.mx, dy = y - t.my, d2 = dx * dx + dy * dy;
          if (t.state === 'open' && d2 < 110 * 110) { t.state = 'arm'; t.t = 0; this.hook('arm', t.x - this.camX); }
          if (t.state === 'snap' && d2 < (t.kr + m.r * 0.8) ** 2) { dead = true; break; }
        }
      }
      if (dead) { this.kill(m, 'hazard'); continue; }
      // orbs
      for (const o of this.orbs) {
        if (o.taken) continue;
        const oy = o.y + Math.sin(this.time * 2 + o.phase) * 6;
        const dx = x - o.x, dy = y - oy, rr = o.r + m.r;
        if (dx * dx + dy * dy < rr * rr) this.applyOrb(o, m);
      }
      // sleepers wake on touch
      for (const sl of this.sleepers) {
        if (sl.awake) continue;
        const dx = x - sl.x, dy = y - sl.y, rr = m.r + BASE_R + 6;
        if (dx * dx + dy * dy < rr * rr) {
          sl.awake = true;
          const nm = this.addMoss(sl.x, sl.y, m.body.velocity.x * 0.5, -2.5);
          if (nm) { nm.squash = 1; if (sl.hat) { nm.hat = true; this.hook('secret', 'hat'); } }
          this.parts.burst(sl.x, sl.y, { n: 16, kind: 'spark', color: L.palette.halo || L.palette.rim, speed: 110, life: 1, size: 3 });
          this.parts.add({ x: sl.x, y: sl.y, kind: 'ring', color: L.palette.rim, size: BASE_R * 1.2, life: 0.8 });
          this.setToast('+1', sl.x, sl.y);
          this.hook('wake');
        }
      }
      // glimmers
      for (let gi = this.glimmers.length - 1; gi >= 0; gi--) {
        const g = this.glimmers[gi];
        const dx = x - g.x, dy = y - g.y, rr = m.r + 14;
        if (dx * dx + dy * dy < rr * rr) {
          this.glimmers.splice(gi, 1);
          this.glimmersTaken.add(g.idx);
          this.stats.glimmers = this.glimmersTaken.size;
          this.parts.burst(g.x, g.y, { n: 8, kind: 'spark', color: L.palette.accent, speed: 70, life: 0.7, size: 2.5 });
          this.hook('glimmer', this.stats.glimmers);
        }
      }
      // gate
      // hidden glade's golden glimmer
      if (this.glade && !this.glade.taken) {
        const dx = x - this.glade.cx, dy = y - this.glade.gy;
        if (dx * dx + dy * dy < (m.r + 18) ** 2) {
          this.glade.taken = true;
          this.parts.burst(this.glade.cx, this.glade.gy, { n: 26, kind: 'spark', color: '#ffd27a', speed: 120, life: 1.3, size: 3.5 });
          this.parts.add({ x: this.glade.cx, y: this.glade.gy, kind: 'ring', color: '#ffd27a', size: 20, life: 1 });
          this.hook('glade', L.id);
        }
      }
      for (let gi = this.goldDrops.length - 1; gi >= 0; gi--) {
        const gd = this.goldDrops[gi], dx = x - gd.x, dy = y - gd.y;
        if (dx * dx + dy * dy < (m.r + 16) ** 2) {
          this.goldDrops.splice(gi, 1);
          this.parts.burst(gd.x, gd.y, { n: 20, kind: 'spark', color: '#ffd27a', speed: 110, life: 1.1, size: 3 });
          this.hook('goldglimmer');
        }
      }
      if (x >= this.gate.x) { this.save(m); continue; }
      // checkpoints
      for (let i = this.cpIndex + 1; i < this.checkpoints.length; i++) {
        const c = this.checkpoints[i];
        if (x > c.x) {
          for (let j = 0; j <= i; j++) this.checkpoints[j].lit = true;
          this.cpIndex = i;
          this.hook('checkpoint', i);
          this.parts.burst(c.x, c.baseY - (SPR.lantern.h - SPR.lantern.ly) * SCALES.lantern, { n: 20, kind: 'spark', color: L.palette.lantern || L.palette.accent, speed: 120, life: 1.2, size: 3 });
        }
      }
    }

    // flytrap timers
    for (const t of this.traps) {
      t.t += DT; t.pop *= 0.88;
      if (t.state === 'arm' && t.t > 0.35) { t.state = 'snap'; t.t = 0; t.pop = 1; this.hook('snap', t.x - this.camX); }
      else if (t.state === 'snap' && t.t > 1.2) { t.state = 'cool'; t.t = 0; }
      else if (t.state === 'cool' && t.t > 0.9) { t.state = 'open'; t.t = 0; }
    }
    for (const c of this.checkpoints) c.glow += ((c.lit ? 1 : 0) - c.glow) * 0.04;
    this.gate.pulse += DT;
    if (this.completing && this.savedNow >= this.possible) this.gate.gold = Math.min(1, (this.gate.gold || 0) + DT * 1.5);
    // the old owl: wakes as the flock nears; hoots after a 3 s visit and drops a golden glimmer
    if (this.owl) {
      const o = this.owl;
      let dmin = 1e9, dxs = 0;
      for (const m of this.moss) if (m.alive) { const d = Math.hypot(m.body.position.x - o.x, m.body.position.y - o.y); if (d < dmin) { dmin = d; dxs = m.body.position.x - o.x; } }
      o.near += ((dmin < 320 ? 1 : 0) - o.near) * 0.06;
      o.look += (Math.max(-1, Math.min(1, dxs / 200)) - o.look) * 0.08;
      o.blink = Math.max(0, o.blink - DT);
      if (Math.random() < 0.006 && o.near > 0.5) o.blink = 0.16;
      if (dmin < 120) o.hover += DT; else o.hover = Math.max(0, o.hover - DT * 0.5);
      if (o.hover >= 3 && !o.hooted) {
        o.hooted = true;
        this.goldDrops.push({ x: o.x + 6, y: o.y + 20, vy: 0, t: 0 });
        this.hook('owl');
      }
    }
    for (const gd of this.goldDrops) { gd.t += DT; gd.vy = Math.min(40, gd.vy + 30 * DT); gd.y = Math.min(gd.y + gd.vy * DT, yAt(L.floor, gd.x) - 30); gd.x += Math.sin(gd.t * 2) * 0.4; }
    this.shake *= 0.86; if (this.shake < 0.05) this.shake = 0;
    this.pulse *= 0.96;
    if (this.toast) { this.toast.t += DT; if (this.toast.t > 1.4) this.toast = null; }

    const alive = this.aliveCount();
    this.stats.maxReached = Math.max(this.stats.maxReached, alive + this.savedNow);

    // level end / game over
    if (this.completing) {
      this.completeTimer += DT;
      if (alive === 0 || this.completeTimer > 3.5) {
        if (!this.result) {
          this.stats.saved = this.savedNow;
          const stars = L.stars.filter((s) => this.savedNow >= s).length;
          this.result = { saved: this.savedNow, max: this.stats.maxReached, time: this.stats.time, stars, glimmers: this.stats.glimmers, glimmerTotal: this.glimmerTotal, full: this.savedNow >= this.possible, possible: this.possible };
          this.hook('complete', this.result);
        }
      }
    } else if (alive === 0) {
      this.overTimer += DT;
      if (this.overTimer > 1.6 && !this.overFired) { this.overFired = true; this.hook('gameover'); }
    }

    // ambient flock particles
    if (Math.random() < 0.3) {
      const al = this.moss.filter((m) => m.alive);
      if (al.length) {
        const m = al[(Math.random() * al.length) | 0];
        this.parts.add({ x: m.body.position.x, y: m.body.position.y + m.r * 0.5, vx: -20, vy: 10, kind: 'spark', color: L.palette.rim, size: 1.5, life: 0.7, drag: 0.97 });
      }
    }
    this.parts.update(DT);
  }

  // Crusher cycle (0..1 eased travel from a to b): rest up, slam down fast,
  // rest down, rise slowly. Gives a readable rhythm with a generous safe window.
  // ------------------------------------------------------------ storm (wind, lightning, rockfall)
  updateStorm(camMoving) {
    const L = this.level, S = L.storm;
    const cx = this.camX + VIEW_W / 2;
    // wind gusts: zones [{x0, x1, every, dur, x, y, warn}] – telegraphed by the rain leaning first
    this.wind.x *= 0.9; this.wind.y *= 0.9;
    if (Math.abs(this.wind.x) < 0.002) this.wind.x = 0;
    if (Math.abs(this.wind.y) < 0.002) this.wind.y = 0;
    this.wind.warn = Math.max(0, this.wind.warn - DT * 1.5);
    for (const z of (L.wind || [])) {
      if (cx < z.x0 || cx > z.x1) { z.t = 0; continue; }
      z.t = (z.t || 0) + DT;
      const cyc = z.every, u = z.t % cyc, warn = z.warn ?? 0.9, dur = z.dur ?? 1.4;
      if (u > cyc - warn) {
        if (!z.warned) { z.warned = true; this.hook('gust', Math.hypot(z.x, z.y)); }
        this.wind.warn = Math.max(this.wind.warn, 1 - (cyc - u) / warn);
        this.wind.lean = Math.atan2(z.y, z.x || 0.001);
      } else if (u < dur) {
        const k = Math.sin((u / dur) * Math.PI);
        this.wind.x = z.x * k * 0.16; this.wind.y = z.y * k * 0.16;
        this.wind.lean = Math.atan2(z.y, z.x || 0.001);
        z.warned = false;
      }
    }
    // lightning: random flashes in storm levels (also briefly reveals the dark)
    this.lightning = Math.max(0, this.lightning - DT * 2.6);
    if (S && S.lightning) {
      this.nextBolt -= DT;
      if (this.nextBolt <= 0) {
        this.nextBolt = (S.every || 5) * (0.6 + Math.random() * 0.9);
        this.lightning = 1;
        const bx = this.camX + 200 + Math.random() * (VIEW_W - 400);
        this.bolt = { x: bx, seed: Math.random() * 1000, t: 0 };
        this.hook('thunder', bx - this.camX);
      }
      if (this.bolt) { this.bolt.t += DT; if (this.bolt.t > 0.5) this.bolt = null; }
    }
    // rockfalls
    for (const rf of this.rockfalls) {
      const on = rf.x > this.camX - 60 && rf.x < this.camX + VIEW_W + 140;
      if (!on) continue;
      rf.t += DT;
      if (rf.next == null) rf.next = rf.x - rf.w / 2 + Math.random() * rf.w;
      const lead = 1.0;
      rf.warn = Math.max(0, 1 - (rf.every - rf.t) / lead);
      if (rf.warn > 0 && Math.random() < 0.4) {
        const cy = yAt(L.ceiling, rf.next);
        this.parts.add({ x: rf.next + (Math.random() - 0.5) * 16, y: cy + 4, vx: (Math.random() - 0.5) * 8, vy: 40 + Math.random() * 60, kind: 'drop', color: '#141210', size: 1.6, life: 0.9, grav: 400, drag: 0.98 });
      }
      if (rf.t >= rf.every) {
        rf.t = 0;
        const cy = yAt(L.ceiling, rf.next);
        const r = rf.size * (0.8 + Math.random() * 0.5);
        const b = Bodies.circle(rf.next, cy + r + 6, r, { density: 0.0012, friction: 0.5, restitution: 0.15, frictionAir: 0.004, label: 'fallrock', collisionFilter: { category: CAT_PROP } });
        Body.setVelocity(b, { x: (Math.random() - 0.5) * 0.6, y: 1.5 });
        Body.setAngularVelocity(b, (Math.random() - 0.5) * 0.2);
        Composite.add(this.world, b);
        this.rocks.push({ body: b, r, age: 0 });
        this.hook('rumble', rf.next - this.camX);
        rf.next = rf.x - rf.w / 2 + Math.random() * rf.w;
      }
    }
    for (let i = this.rocks.length - 1; i >= 0; i--) {
      const rk = this.rocks[i];
      rk.age += DT;
      // rocks that have landed and slowed are harmless rubble; old ones crumble away
      if (rk.age > 0.6 && rk.body.speed < 1.2) rk.body.plugin.spent = true;
      if (rk.age > 7 || rk.body.position.x < this.camX - 200 || rk.body.position.y > VIEW_H + 200) {
        Composite.remove(this.world, rk.body);
        this.rocks.splice(i, 1);
      }
    }
  }

  stoneE(s, time) {
    const u = ((((time / s.period) + s.phase) % 1) + 1) % 1;
    if (u < 0.45) return 0;
    if (u < 0.53) { const k = (u - 0.45) / 0.08; return k * k; }
    if (u < 0.7) return 1;
    const k = (u - 0.7) / 0.3; return 1 - k * k * (3 - 2 * k);
  }

  // respawn at last checkpoint (keeps stats)
  respawn() {
    this.stats.retries++;
    this.overFired = false;
    this.savedNow = 0;
    this.build();
  }

  restartLevel() {
    this.cpIndex = -1;
    this.stats = { time: 0, maxReached: 1, deaths: 0, saved: 0, retries: 0, glimmers: 0 };
    this.glimmersTaken = new Set();
    this.result = null;
    this.overFired = false;
    this.build();
  }
}

// Active cheat set (see cheats.js); main.js assigns it.
Game.cheats = null;
