// Canvas renderer.
//
// Layering (back to front):
//   sky → far → mid → near (pre-blurred, breathing) → backlight glow → light shafts → mist
//   → back silhouettes (trees) → terrain chunks (black, cached) → water → edge dressing
//   (grass, clumps, roots, tendrils, vines) → gameplay objects → flock → particles
//   → screen-space motes / leaves → foreground occluders → front grass layer → grade / vignette / grain.
//
// The gameplay plane is a near-black silhouette; contrast comes from a luminous backdrop.

import { drawText } from './glyphtext.js';
import { SPR, ORB_COLORS, rng, drawLayer } from './assets.js';
import { VIEW_W, VIEW_H, SCALES } from './game.js';
import { yAt, signedArea, clamp } from './geom.js';

const TAU = Math.PI * 2;
const PARALLAX = { far: 0.12, mid: 0.3, near: 0.55 };
const CHUNK = 1024;
const BLACK = '#030303';

function hexToRgb(hex) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
export const rgba = (hex, a) => { const [r, g, b] = hexToRgb(hex); return `rgba(${r},${g},${b},${a})`; };
function mixHex(a, b, t) {
  const A = hexToRgb(a), B = hexToRgb(b);
  const c = A.map((v, i) => Math.round(v + (B[i] - v) * t));
  return '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');
}

// small smooth noise for deterministic placement
function vnoise(seed) {
  const r = rng(seed * 7717 + 3);
  const T = new Float32Array(256);
  for (let i = 0; i < 256; i++) T[i] = r() * 2 - 1;
  return (x) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return T[i & 255] + (T[(i + 1) & 255] - T[i & 255]) * u; };
}

export class Renderer {
  constructor(ctx, assets) {
    this.ctx = ctx;
    this.A = assets;
    this.glows = new Map();
    this.darkCache = new Map();
    this.levelCache = null;
    this.chunks = new Map();
    this.pixelScale = 1;
    this.debug = false;
    this.reduced = false;
    this.quality = 2; // 2 high, 1 medium (no shafts/grain), 0 low (fewer mist/cloud layers)
    this.motes = [];
    for (let i = 0; i < 70; i++) {
      this.motes.push({ x: Math.random() * 1400, y: Math.random() * 720, d: 0.25 + Math.random() * 1.1, ph: Math.random() * TAU, s: 0.6 + Math.random() * 1.8, sp: 0.3 + Math.random() * 0.7, ox: 0, oy: 0, vx: 0, vy: 0 });
    }
    this.leaves = [];
    for (let i = 0; i < 12; i++) this.leaves.push(this.newLeaf(true));
    this.birds = null;
    this.birdTimer = 6 + Math.random() * 10;
    this.rcam = null;
    this.skin = 'default';  // 'gold' once the three glades are found
    this.mossmap = false; // cheat: beacons on secrets
    this.season = null;     // 'winter' | 'halloween' | 'anniversary'
    this.star = null;       // shooting star (moon wink)
    this.makeStatic();
  }

  setPixelScale(ps) {
    ps = Math.max(1, Math.min(2, Math.round(ps * 4) / 4));
    if (ps !== this.pixelScale) { this.pixelScale = ps; this.chunks.clear(); }
  }

  // ------------------------------------------------------------ caches
  makeStatic() {
    this.makeMist();
    const v = document.createElement('canvas'); v.width = 640; v.height = 360;
    const g = v.getContext('2d');
    const gr = g.createRadialGradient(320, 180, 110, 320, 180, 390);
    gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(0.55, 'rgba(0,0,0,0.2)'); gr.addColorStop(1, 'rgba(0,0,0,0.85)');
    g.fillStyle = gr; g.fillRect(0, 0, 640, 360);
    // top/bottom merge into the black frame
    const tb = g.createLinearGradient(0, 0, 0, 360);
    tb.addColorStop(0, 'rgba(0,0,0,0.55)'); tb.addColorStop(0.16, 'rgba(0,0,0,0)'); tb.addColorStop(0.84, 'rgba(0,0,0,0)'); tb.addColorStop(1, 'rgba(0,0,0,0.6)');
    g.fillStyle = tb; g.fillRect(0, 0, 640, 360);
    this.vignette = v;
    const n = document.createElement('canvas'); n.width = n.height = 128;
    const ng = n.getContext('2d'), id = ng.createImageData(128, 128);
    for (let i = 0; i < id.data.length; i += 4) { const c = Math.random() * 255; id.data[i] = id.data[i + 1] = id.data[i + 2] = c; id.data[i + 3] = 255; }
    ng.putImageData(id, 0, 0);
    this.grain = this.ctx.createPattern(n, 'repeat');
  }

  // Sprite darkened toward black (cached once): gameplay-plane silhouettes.
  dark(key, amt = 0.86) {
    const ck = key + amt;
    let c = this.darkCache.get(ck);
    if (!c) {
      const img = this.A.get(key);
      if (!img) return null;
      c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
      const g = c.getContext('2d');
      g.drawImage(img, 0, 0);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = `rgba(3,3,3,${amt})`; g.fillRect(0, 0, c.width, c.height);
      this.darkCache.set(ck, c);
    }
    return c;
  }

  makeMist() {
    const W = 1024, H = 200, c = document.createElement('canvas'); c.width = W; c.height = H;
    const g = c.getContext('2d');
    let seed = 7;
    const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    for (let i = 0; i < 46; i++) {
      const x = rnd() * W, y = H * (0.35 + rnd() * 0.3), rx = 80 + rnd() * 160, ry = 26 + rnd() * 40, a = 0.12 + rnd() * 0.2;
      for (const ox of [-W, 0, W]) {
        g.save(); g.translate(x + ox, y); g.scale(rx / ry, 1);
        const gr = g.createRadialGradient(0, 0, 0, 0, 0, ry);
        gr.addColorStop(0, `rgba(255,255,255,${a})`); gr.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(0, 0, ry, 0, TAU); g.fill(); g.restore();
      }
    }
    this.mistBase = c;
  }

  mist(color) {
    const key = 'mist' + color;
    let c = this.glows.get(key);
    if (!c) {
      c = document.createElement('canvas'); c.width = this.mistBase.width; c.height = this.mistBase.height;
      const g = c.getContext('2d');
      g.drawImage(this.mistBase, 0, 0);
      g.globalCompositeOperation = 'source-in'; g.fillStyle = color; g.fillRect(0, 0, c.width, c.height);
      this.glows.set(key, c);
    }
    return c;
  }

  drawMist(camX, color, time, y, h, parallax, drift, alpha) {
    const ctx = this.ctx, img = this.mist(color);
    const tw = img.width * (h / img.height) * 1.6;
    ctx.globalAlpha = alpha;
    let x = -((((camX * parallax + time * drift) % tw) + tw) % tw);
    for (; x < VIEW_W; x += tw) ctx.drawImage(img, x, y, tw + 1, h);
    ctx.globalAlpha = 1;
  }

  glow(color) {
    let c = this.glows.get(color);
    if (!c) {
      c = document.createElement('canvas'); c.width = c.height = 128;
      const g = c.getContext('2d');
      const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
      gr.addColorStop(0, rgba(color, 1)); gr.addColorStop(0.25, rgba(color, 0.45));
      gr.addColorStop(0.6, rgba(color, 0.1)); gr.addColorStop(1, rgba(color, 0));
      g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
      this.glows.set(color, c);
    }
    return c;
  }

  // soft wide light (smoother falloff), used for the backlight
  softLight(color) {
    const key = 'soft' + color;
    let c = this.glows.get(key);
    if (!c) {
      c = document.createElement('canvas'); c.width = c.height = 256;
      const g = c.getContext('2d');
      const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
      gr.addColorStop(0, rgba(color, 1)); gr.addColorStop(0.3, rgba(color, 0.6));
      gr.addColorStop(0.65, rgba(color, 0.18)); gr.addColorStop(1, rgba(color, 0));
      g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
      this.glows.set(key, c);
    }
    return c;
  }

  drawGlow(x, y, radius, color, alpha) {
    if (alpha <= 0.002) return;
    // additive glows are the biggest fill cost after the backdrop: tighten them as quality drops
    // (the radius falls off quadratically, so -25% radius ≈ -44% pixels, compensated with alpha)
    const q = this.quality;
    if (q < 2) { radius *= q === 1 ? 0.75 : 0.55; alpha *= q === 1 ? 1.25 : 1.5; if (q === 0 && alpha < 0.06) return; }
    const ctx = this.ctx;
    ctx.globalAlpha = Math.min(1, alpha);
    ctx.drawImage(this.glow(color), x - radius, y - radius, radius * 2, radius * 2);
    ctx.globalAlpha = 1;
  }

  newLeaf(init) {
    return { x: Math.random() * 1400, y: init ? Math.random() * 720 : -30, vx: -10 - Math.random() * 30, vy: 18 + Math.random() * 22, r: Math.random() * TAU, vr: (Math.random() - 0.5) * 2, s: 4 + Math.random() * 4, ph: Math.random() * TAU };
  }

  // Colour/light state along the level (light progression), quantised for caching.
  lightState(L, camX) {
    const stops = L.light;
    const pal = L.palette;
    if (!stops) return { fog: pal.fog, grade: pal.grade, haze: 0.17 };
    const p = clamp((camX + VIEW_W / 2) / L.length, 0, 1);
    let i = 0;
    while (i < stops.length - 2 && stops[i + 1][0] < p) i++;
    const [t0, f0, g0, h0] = stops[i], [t1, f1, g1, h1] = stops[i + 1];
    const k = Math.round(clamp((p - t0) / (t1 - t0 || 1), 0, 1) * 12) / 12;
    return { fog: mixHex(f0, f1, k), grade: mixHex(g0, g1, k), haze: h0 + (h1 - h0) * k };
  }

  // ------------------------------------------------------------ level preparation
  prepareLevel(game) {
    const L = game.level;
    if (this.levelCache && this.levelCache.level === L) return;
    this.chunks.clear();
    const pal = L.palette;
    const R = rng(L.id * 1013 + 7), N = vnoise(L.id * 31 + 5), N2 = vnoise(L.id * 37 + 11);
    const light = pal.light || [0.4, -0.9];
    const ll = Math.hypot(light[0], light[1]);
    const lx = light[0] / ll, ly = light[1] / ll;

    const fill = new Path2D();
    const rimB = [new Path2D(), new Path2D(), new Path2D()]; // faint, light, lit
    const surfaces = []; // {a,b,nx,ny,kind:'floor'|'ceil'|'rock', bare}
    const floorPts = [[-300, L.floor[0][1]], ...L.floor, [L.length + 300, L.floor[L.floor.length - 1][1]]];
    const ceilPts = [[-300, L.ceiling[0][1]], ...L.ceiling, [L.length + 300, L.ceiling[L.ceiling.length - 1][1]]];
    const addFill = (pts, closeTo) => {
      fill.moveTo(pts[0][0], pts[0][1]);
      for (const p of pts) fill.lineTo(p[0], p[1]);
      if (closeTo != null) { fill.lineTo(pts[pts.length - 1][0], closeTo); fill.lineTo(pts[0][0], closeTo); }
      fill.closePath();
    };
    addFill(floorPts, 900); addFill(ceilPts, -200);
    for (const r of L.rocks) addFill(r, null);
    const addSurf = (a, b, nx, ny, kind, bare) => {
      surfaces.push({ a, b, nx, ny, kind, bare });
      const lit = nx * lx + ny * ly;
      const bucket = lit > 0.75 ? 2 : lit > 0.35 ? 1 : lit > 0 ? 0 : -1;
      if (bucket >= 0) { rimB[bucket].moveTo(a[0], a[1]); rimB[bucket].lineTo(b[0], b[1]); }
    };
    for (let i = 0; i < floorPts.length - 1; i++) {
      const a = floorPts[i], b = floorPts[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
      addSurf(a, b, dy / l, -dx / l, 'floor');
    }
    for (let i = 0; i < ceilPts.length - 1; i++) {
      const a = ceilPts[i], b = ceilPts[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
      addSurf(a, b, -dy / l, dx / l, 'ceil');
    }
    for (const r of L.rocks) {
      const cw = signedArea(r) > 0;
      for (let i = 0; i < r.length; i++) {
        const a = r[i], b = r[(i + 1) % r.length], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1;
        let nx = dy / l, ny = -dx / l;
        if (!cw) { nx = -nx; ny = -ny; }
        addSurf(a, b, nx, ny, 'rock', r.bare);
      }
    }

    // ----- edge dressing
    const clear = (x) => yAt(L.floor, x) - yAt(L.ceiling, x);
    const grass = [];   // dynamic black grass strips
    const hang = [];    // dynamic roots / tendrils / curling vines
    const statics = []; // baked into chunks: flowers, twigs, branch arms
    const curtains = L.curtains || [];
    const inCurtain = (x) => curtains.some(([a, b]) => x > a && x < b);
    let u = 0;
    for (let i = 0; i < surfaces.length; i++) {
      const s = surfaces[i];
      if (s.bare) continue;
      let [ax, ay] = s.a, [bx, by] = s.b;
      if (ax > bx) [ax, ay, bx, by] = [bx, by, ax, ay];
      const len = Math.hypot(bx - ax, by - ay);
      if (len < 3) continue;
      const ang = Math.atan2(by - ay, bx - ax);
      const mx = (ax + bx) / 2, my = (ay + by) / 2;
      if (s.ny < -0.5) {
        // upward-facing: grass, flowers, twigs
        const prev = surfaces[i - 1], next = surfaces[i + 1];
        const rocky = (prev && Math.abs(prev.ny - s.ny) + Math.abs(prev.nx - s.nx) > 0.6) || (next && Math.abs(next.ny - s.ny) + Math.abs(next.nx - s.nx) > 0.6);
        const dens = N(mx / 170) + 0.35;
        if (Math.abs(ang) < 0.62 && !rocky && dens > 0) {
          const room = s.kind === 'floor' ? clear(mx) : 400;
          const h = clamp((18 + 46 * (0.5 + 0.5 * N2(mx / 110))) * clamp(room / 420, 0.4, 1), 10, 64);
          grass.push({ ax, ay, len, ang, h, u, x: mx, y: my, bend: 0, bv: 0 });
          u += len;
          if (R() < 0.06) statics.push({ type: 'flower', x: mx, y: my, h: 18 + R() * 34, s: 4 + R() * 4, lean: (R() - 0.5) * 0.5 });
        } else if (R() < 0.3) statics.push({ type: 'twig', x: mx, y: my, h: 10 + R() * 22, lean: (R() - 0.5) * 1.2 });
      } else if (s.ny > 0.45) {
        // downward-facing: roots, tendrils, curling vines
        const dense = inCurtain(mx);
        const chance = dense ? 0.9 : 0.26;
        if (R() < chance * Math.min(1, len / 20)) {
          const room = s.kind === 'ceil' ? clear(mx) : 260;
          const maxLen = Math.min(dense ? 200 : 110, room * 0.32);
          const kind = R() < 0.55 ? 'tendril' : R() < 0.7 ? 'root' : 'curl';
          hang.push({ kind, x: mx + (R() - 0.5) * 10, y: my - 3, len: 14 + R() * maxLen, w: kind === 'root' ? 2.5 + R() * 3.5 : 1 + R() * 1.4, ph: R() * TAU, lean: (R() - 0.5) * 0.6, bend: 0, bv: 0, leaves: R() < 0.6 });
        }
        if (s.kind === 'ceil' && !dense && R() < 0.012 && clear(mx) > 330) {
          const dir = R() < 0.5 ? -1 : 1;
          statics.push({ type: 'arm', x: mx, y: my - 6, dir, reach: 60 + R() * 70, drop: 30 + R() * 50, w: 7 + R() * 5, seed: R() * 1000 });
        }
      }
    }
    // merge consecutive grass pieces into longer runs (fewer draw calls)
    const runs = [];
    for (const g of grass) {
      const last = runs[runs.length - 1];
      if (last) {
        const ex = last.ax + Math.cos(last.ang) * last.len, ey = last.ay + Math.sin(last.ang) * last.len;
        const contiguous = Math.abs(ex - g.ax) < 2 && Math.abs(ey - g.ay) < 2;
        if (contiguous && last.len + g.len < 150) {
          const bx = g.ax + Math.cos(g.ang) * g.len, by = g.ay + Math.sin(g.ang) * g.len;
          const nl = Math.hypot(bx - last.ax, by - last.ay), na = Math.atan2(by - last.ay, bx - last.ax);
          // deviation of the joint from the new chord
          const dev = Math.abs((ex - last.ax) * Math.sin(na) - (ey - last.ay) * Math.cos(na));
          if (dev < 3 && Math.abs(na) < 0.62) {
            last.len = nl; last.ang = na; last.h = (last.h + g.h) / 2;
            last.x = last.ax + Math.cos(na) * nl / 2; last.y = last.ay + Math.sin(na) * nl / 2;
            continue;
          }
        }
      }
      runs.push({ ...g });
    }
    grass.length = 0; grass.push(...runs);
    // clumps (fern / mushroom) and back trees on the floor
    const clumps = [], trees = [];
    for (let x = 200 + R() * 200; x < L.length - 100; x += 140 + R() * 300) {
      const y = yAt(L.floor, x), slope = Math.abs(yAt(L.floor, x + 20) - yAt(L.floor, x - 20)) / 40;
      if (slope > 0.5 || Math.abs(x - game.gate.x) < 160) continue;
      clumps.push({ k: R() < 0.62 ? 'fern' : 'mushroom', x, y: y + 6, h: 36 + R() * 56, flip: R() < 0.5, bend: 0, bv: 0 });
    }
    for (let x = 500 + R() * 600; x < L.length - 200; x += 900 + R() * 700) {
      const y = yAt(L.floor, x), slope = Math.abs(yAt(L.floor, x + 60) - yAt(L.floor, x - 60)) / 120;
      if (slope > 0.25 || clear(x) < 330 || Math.abs(x - game.gate.x) < 300) continue;
      // each biome has its own Blender-rendered tree set (decor_<biome>_a..c); fall back to the shared set
      const biome = ['a', 'b', 'c'].map((c) => `${L.key}_${c}`).filter((k) => this.A.get(`decor_${k}`));
      const k = biome.length ? biome[(R() * biome.length) | 0] : ['tree_a', 'tree_b', 'tree_c', 'tree_d'][(R() * 4) | 0];
      const h = k === 'tree_d' ? 170 + R() * 60 : 200 + R() * Math.min(220, clear(x) * 0.5);
      trees.push({ k, x, y: y + h * 0.07, h, flip: R() < 0.5 });
    }
    // foreground occluders (in parallax-1.6 space)
    const occ = [];
    const kinds = ['leaves', 'branch', 'frond', 'root'];
    for (let x = 1800 + R() * 800; x < L.length * 1.6; x += (1500 + R() * 1000) * 1.6) {
      const kind = kinds[(R() * 4) | 0];
      const top = kind === 'leaves' || kind === 'branch';
      occ.push({ x, kind, top, w: 300 + R() * 140, flip: R() < 0.5, idx: (R() * 6) | 0 });
    }
    this.levelCache = { level: L, fill, rimB, grass, hang, statics, clumps, trees, occ };
  }

  // ------------------------------------------------------------ terrain chunks
  getChunk(i, pal) {
    let c = this.chunks.get(i);
    if (c) return c;
    const lc = this.levelCache, ps = this.pixelScale;
    c = document.createElement('canvas');
    c.width = Math.ceil(CHUNK * ps); c.height = Math.ceil(VIEW_H * ps);
    const g = c.getContext('2d');
    g.setTransform(ps, 0, 0, ps, -i * CHUNK * ps, 0);
    g.fillStyle = BLACK;
    g.fill(lc.fill);
    // barely-visible rim on edges facing the light
    g.lineJoin = 'round'; g.lineCap = 'round';
    const rim = pal.rim;
    [[0, 0.05], [1, 0.1], [2, 0.18]].forEach(([b, a]) => { g.strokeStyle = rgba(rim, a); g.lineWidth = 1; g.stroke(lc.rimB[b]); });
    // static silhouette dressing (flowers, twigs, branch arms)
    g.fillStyle = BLACK; g.strokeStyle = BLACK;
    const x0 = i * CHUNK - 200, x1 = (i + 1) * CHUNK + 200;
    for (const s of lc.statics) {
      if (s.x < x0 || s.x > x1) continue;
      if (s.type === 'flower') {
        g.lineWidth = 1.4;
        const tx = s.x + Math.sin(s.lean) * s.h, ty = s.y - Math.cos(s.lean) * s.h;
        g.beginPath(); g.moveTo(s.x, s.y + 2); g.quadraticCurveTo(s.x, s.y - s.h * 0.5, tx, ty); g.stroke();
        for (let k = 0; k < 5; k++) {
          const a = (k / 5) * TAU;
          g.beginPath(); g.ellipse(tx + Math.cos(a) * s.s * 0.8, ty + Math.sin(a) * s.s * 0.8, s.s * 0.75, s.s * 0.4, a, 0, TAU); g.fill();
        }
      } else if (s.type === 'twig') {
        g.lineWidth = 1.6;
        const tx = s.x + Math.sin(s.lean) * s.h, ty = s.y - Math.cos(s.lean) * s.h;
        g.beginPath(); g.moveTo(s.x, s.y + 2); g.lineTo(tx, ty);
        g.moveTo((s.x + tx) / 2, (s.y + ty) / 2); g.lineTo((s.x + tx) / 2 + s.h * 0.35, (s.y + ty) / 2 - s.h * 0.3); g.stroke();
      } else if (s.type === 'arm') {
        // tapered branch arm reaching from the ceiling mass, with twigs and leaf clusters
        const r = rng(Math.floor(s.seed));
        const pts = [];
        const n = 9;
        for (let k = 0; k <= n; k++) {
          const t = k / n;
          pts.push([s.x + s.dir * s.reach * t, s.y + s.drop * Math.sin(t * Math.PI * 0.6) + (r() - 0.5) * 4, s.w * (1 - t * 0.85)]);
        }
        for (let k = 0; k < n; k++) {
          g.lineWidth = pts[k][2]; g.beginPath(); g.moveTo(pts[k][0], pts[k][1]); g.lineTo(pts[k + 1][0], pts[k + 1][1]); g.stroke();
          if (k > 2 && r() < 0.5) {
            const tx = pts[k][0] + s.dir * (8 + r() * 16), ty = pts[k][1] + 8 + r() * 18;
            g.lineWidth = 1.2; g.beginPath(); g.moveTo(pts[k][0], pts[k][1]); g.lineTo(tx, ty); g.stroke();
            g.beginPath(); g.ellipse(tx, ty + 3, 5, 2.4, 1.2, 0, TAU); g.fill();
          }
        }
        const e = pts[n];
        for (let k = 0; k < 6; k++) { g.beginPath(); g.ellipse(e[0] + (r() - 0.5) * 18, e[1] + (r() - 0.3) * 12, 6 + r() * 5, 3, r() * 3, 0, TAU); g.fill(); }
      }
    }
    this.chunks.set(i, c);
    return c;
  }

  drawTerrain(cam, pal) {
    const ctx = this.ctx;
    const i0 = Math.floor(cam / CHUNK), i1 = Math.floor((cam + VIEW_W) / CHUNK);
    for (let i = i0; i <= i1; i++) {
      const c = this.getChunk(i, pal);
      ctx.drawImage(c, i * CHUNK, 0, CHUNK, VIEW_H);
    }
    // prebuild the next chunk a little early; drop chunks well behind the camera
    if ((cam + VIEW_W) % CHUNK > CHUNK * 0.55 && !this.chunks.has(i1 + 1)) this.getChunk(i1 + 1, pal);
    for (const k of this.chunks.keys()) if (k < i0 - 1 || k > i1 + 2) this.chunks.delete(k);
  }

  // ------------------------------------------------------------ backdrop
  beam(color) {
    const key = 'beam' + color;
    let c = this.glows.get(key);
    if (!c) {
      c = document.createElement('canvas'); c.width = 64; c.height = 256;
      const g = c.getContext('2d');
      const h = g.createLinearGradient(0, 0, 64, 0);
      h.addColorStop(0, rgba(color, 0)); h.addColorStop(0.5, rgba(color, 1)); h.addColorStop(1, rgba(color, 0));
      g.fillStyle = h; g.fillRect(0, 0, 64, 256);
      g.globalCompositeOperation = 'destination-in';
      const v = g.createLinearGradient(0, 0, 0, 256);
      v.addColorStop(0, 'rgba(0,0,0,1)'); v.addColorStop(0.55, 'rgba(0,0,0,0.5)'); v.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = v; g.fillRect(0, 0, 64, 256);
      this.glows.set(key, c);
    }
    return c;
  }

  drawCloudPatches(off, time, seed, fog) {
    const ctx = this.ctx, span = 2600;
    for (let i = 0; i < 3; i++) {
      const base = i * 870 + seed * 430;
      const x = ((((base - off - time * (7 + i * 2)) % span) + span) % span) - 500;
      const y = 300 + Math.sin(i * 2.1 + seed) * 120 + Math.sin(time * 0.05 + i) * 30;
      const r = 420 + i * 90;
      if ((i + seed) % 2) {
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(x, y, r, fog, 0.035 + 0.02 * Math.sin(time * 0.13 + i));
        ctx.globalCompositeOperation = 'source-over';
      } else this.drawGlow(x, y, r, '#000000', 0.1 + 0.04 * Math.sin(time * 0.11 + i));
    }
    ctx.globalAlpha = 1;
  }

  drawLights(off, time, pal, depth) {
    const ctx = this.ctx, span = 2200, col = pal.lantern || pal.accent;
    ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 5; i++) {
      const base = (i * 467 + depth * 211) % span;
      const x = ((((base - off) % span) + span) % span) - 100;
      if (x < -60 || x > VIEW_W + 60) continue;
      const y = 470 + ((i * 53 + depth * 37) % 120) * depth;
      const fl = 0.7 + 0.2 * Math.sin(time * 7.3 + i * 4) * Math.sin(time * 2.9 + i) + 0.1 * Math.sin(time * 17 + i);
      this.drawGlow(x, y, (10 + depth * 14) * fl, col, 0.35 * fl * depth);
      this.drawGlow(x, y, (40 + depth * 40) * fl, col, 0.08 * fl);
    }
    ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
  }

  shaftLayer(color, seed) {
    const key = `shafts${color}${seed}`;
    let c = this.glows.get(key);
    if (!c) {
      const SPAN = 1900, H = 720, k = 0.5;
      c = document.createElement('canvas'); c.width = SPAN * k; c.height = H * k;
      const g = c.getContext('2d'), img = this.beam(color);
      g.scale(k, k); g.globalCompositeOperation = 'lighter';
      let r = seed * 9301 + 49297;
      const rnd = () => { r = (r * 9301 + 49297) % 233280; return r / 233280; };
      for (let i = 0; i < 5; i++) {
        const x = (i + 0.2 + rnd() * 0.6) * (SPAN / 5), w = 60 + rnd() * 120;
        for (const ox of [-SPAN, 0, SPAN]) {
          g.save(); g.globalAlpha = 0.5 + rnd() * 0.5;
          g.translate(x + ox, -40); g.rotate(-0.36 - rnd() * 0.08);
          g.drawImage(img, -w / 2, 0, w, 900); g.restore();
        }
      }
      c.span = SPAN;
      this.glows.set(key, c);
    }
    return c;
  }

  drawShafts(camX, pal, time, strength = 1) {
    if (this.quality < 2) return;
    const ctx = this.ctx;
    ctx.globalCompositeOperation = 'lighter';
    for (const [seed, par, drift, ph] of [[1, 0.35, 6, 0], [2, 0.5, -4, 2.1]]) {
      const layer = this.shaftLayer(pal.shaft || pal.rim, seed), span = layer.span;
      const breathe = Math.max(0, Math.sin(time * 0.13 + ph)) ** 1.5;
      ctx.globalAlpha = (0.02 + 0.08 * breathe) * strength;
      if (ctx.globalAlpha < 0.004) continue;
      let x = -((((camX * par - time * drift) % span) + span) % span);
      for (; x < VIEW_W; x += span) ctx.drawImage(layer, x, 0, span + 1, VIEW_H);
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  }

  // Backdrop with a luminous backlight in the open corridor.
  drawBackdrop(key, camX, pal, shafts = 0, time = 0, ls = null) {
    const ctx = this.ctx;
    ls = ls || { fog: pal.fog, grade: pal.grade, haze: 0.17 };
    const sky = this.A.get(`bg_${key}_sky`);
    const k = Math.max((VIEW_W * 1.15) / sky.width, VIEW_H / sky.height);
    const sw = sky.width * k, sh = sky.height * k;
    const sx = -Math.min(sw - VIEW_W, camX * 0.02);
    ctx.globalAlpha = 1;
    ctx.drawImage(sky, sx, (VIEW_H - sh) / 2, sw, sh);
    if (this.star) this.drawShootingStar(time);
    const sway = this.reduced ? 0.25 : 1;
    for (const l of ['far', 'mid', 'near']) {
      const img = this.A.get(`bg_${key}_${l}`);
      const kk = VIEW_H / img.height, tw = img.width * kk;
      let x = -((camX * PARALLAX[l]) % tw);
      const amp = (l === 'near' ? 1 : l === 'mid' ? 0.45 : 0) * sway;
      const dy = amp * (Math.sin(time * 0.33) * 3 + Math.sin(time * 0.71 + 1.3) * 1.2);
      const sk = amp * Math.sin(time * 0.27 + 0.6) * 0.006;
      if (amp) { ctx.save(); ctx.transform(1, 0, sk, 1, -sk * VIEW_H, dy); }
      for (; x < VIEW_W; x += tw) drawLayer(ctx, img, x, amp ? -4 : 0, tw + 0.5, VIEW_H + (amp ? 8 : 0));
      if (amp) ctx.restore();
      if (l !== 'far' && this.quality > 0) this.drawCloudPatches(camX * PARALLAX[l], time, l === 'mid' ? 0 : 1, ls.fog);
      if (l === 'mid' && pal.lights) this.drawLights(camX * PARALLAX.mid, time, pal, 0.6);
      if (l === 'near' && pal.lights) this.drawLights(camX * PARALLAX.near, time, pal, 1);
      if (l === 'far') {
        if (pal.birds) this.drawBirds();
        if (this.quality > 0) this.drawMist(camX, ls.fog, time, 190, 230, 0.2, 5, 0.1);
      }
    }
    // backlight: luminous glow behind the open corridor (screen blend keeps it painterly)
    const lp = pal.lightPos || [0.6, 0.42];
    const bx = VIEW_W * lp[0] - ((camX * 0.04) % 200) + 100, by = VIEW_H * lp[1];
    ctx.globalCompositeOperation = 'screen';
    ctx.globalAlpha = 0.5 + ls.haze;
    const s1 = this.softLight(ls.fog);
    ctx.drawImage(s1, bx - 820, by - 560, 1640, 1120);
    if (this.quality > 0) {
      ctx.globalAlpha = 0.5;
      const s2 = this.softLight(pal.lightCore || pal.accent);
      ctx.drawImage(s2, bx - 330, by - 280, 660, 560);
    }
    ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    if (shafts) this.drawShafts(camX, pal, time, shafts);
    // corridor mist (between backdrop and gameplay)
    this.drawMist(camX, ls.fog, time, 330, 280, 0.42, 9, 0.16);
    if (this.quality > 1) this.drawMist(camX, ls.fog, time, 470, 220, 0.75, 14, 0.12);
  }

  updateBirds(dt) {
    if (this.birds) {
      const b = this.birds;
      b.x += b.vx * dt; b.t += dt; b.y += Math.sin(b.t * 0.4) * 4 * dt;
      if ((b.vx > 0 && b.x > VIEW_W + 300) || (b.vx < 0 && b.x < -300)) { this.birds = null; this.birdTimer = 22 + Math.random() * 25; }
    } else if ((this.birdTimer -= dt) <= 0) this.spawnBirds();
  }

  spawnBirds() {
    if (this.birds) return;
    const dir = Math.random() < 0.5 ? 1 : -1, n = 4 + ((Math.random() * 6) | 0);
    const members = [];
    for (let i = 0; i < n; i++) members.push({ dx: -dir * (i * 26 + Math.random() * 12), dy: (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 11 + Math.random() * 8, ph: Math.random() * TAU, s: 0.7 + Math.random() * 0.5 });
    this.birds = { x: dir > 0 ? -200 : VIEW_W + 200, y: 140 + Math.random() * 130, vx: dir * (40 + Math.random() * 25), t: 0, m: members };
  }

  drawBirds() {
    const b = this.birds; if (!b) return;
    const ctx = this.ctx;
    ctx.strokeStyle = 'rgba(16,12,12,0.55)'; ctx.lineWidth = 1.2; ctx.lineCap = 'round';
    for (const m of b.m) {
      const x = b.x + m.dx, y = b.y + m.dy + Math.sin(b.t * 1.3 + m.ph) * 3;
      const f = Math.sin(b.t * 9 * m.s + m.ph), w = 7 * m.s;
      ctx.beginPath();
      ctx.moveTo(x - w, y - f * 4 * m.s); ctx.quadraticCurveTo(x - w * 0.4, y - 2 - f * 2, x, y);
      ctx.quadraticCurveTo(x + w * 0.4, y - 2 - f * 2, x + w, y - f * 4 * m.s);
      ctx.stroke();
    }
    ctx.lineCap = 'butt';
  }

  drawFront(key, camX) {
    const ctx = this.ctx;
    const img = this.dark(`fg_${key}`, 0.7);
    const h = 260, kk = h / img.height, tw = img.width * kk;
    let x = -((camX * 1.3) % tw);
    const t = this.time || 0, sw = this.reduced ? 0.3 : 1;
    const sk = (Math.sin(t * 0.9) * 0.025 + Math.sin(t * 2.3) * 0.008) * sw;
    ctx.save(); ctx.transform(1, 0, sk, 1, -sk * VIEW_H, 0);
    for (; x < VIEW_W; x += tw) ctx.drawImage(img, x, VIEW_H - h + 14, tw + 0.5, h);
    ctx.restore();
  }

  // ------------------------------------------------------------ occluders (parallax 1.6)
  occluderCanvas(kind, idx) {
    const spr = this.A.get(`occluder_${'abcdef'[idx % 6]}`);
    if (spr) return this.blurred('occ_spr' + idx, spr);
    const key = 'occ_' + kind;
    let c = this.glows.get(key);
    if (c) return c;
    // procedural silhouette at 1/5 size, then upscaled = cheap soft blur
    const W = 120, H = 90, small = document.createElement('canvas'); small.width = W; small.height = H;
    const g = small.getContext('2d'), r = rng(kind.length * 97);
    g.fillStyle = '#000'; g.strokeStyle = '#000'; g.lineCap = 'round';
    if (kind === 'leaves' || kind === 'branch') {
      g.lineWidth = 3; g.beginPath(); g.moveTo(10, 0); g.quadraticCurveTo(50, 30, 95, 38); g.stroke();
      for (let i = 0; i < (kind === 'leaves' ? 26 : 14); i++) {
        const t = r(), x = 10 + t * 85, y = t * 36 + r() * 26;
        g.beginPath(); g.ellipse(x, y, 7 + r() * 8, 3 + r() * 3, r() * 3, 0, TAU); g.fill();
      }
    } else if (kind === 'frond') {
      g.lineWidth = 2.5; g.beginPath(); g.moveTo(20, H); g.quadraticCurveTo(40, 30, 100, 12); g.stroke();
      for (let i = 0; i < 16; i++) {
        const t = i / 16, x = 20 + t * 80, y = H - t * 78 + t * t * 10;
        g.beginPath(); g.ellipse(x, y - 6, 9 * (1 - t * 0.6), 2.4, -0.9, 0, TAU); g.fill();
        g.beginPath(); g.ellipse(x + 4, y + 5, 9 * (1 - t * 0.6), 2.4, 0.5, 0, TAU); g.fill();
      }
    } else {
      g.lineWidth = 9; g.beginPath(); g.moveTo(0, H); g.bezierCurveTo(40, 40, 70, 90, 120, 30); g.stroke();
      g.lineWidth = 4; g.beginPath(); g.moveTo(60, 70); g.quadraticCurveTo(80, 40, 70, 15); g.stroke();
    }
    const tiny = document.createElement('canvas'); tiny.width = 48; tiny.height = 36;
    tiny.getContext('2d').drawImage(small, 0, 0, 48, 36);
    c = document.createElement('canvas'); c.width = W * 2; c.height = H * 2;
    const g2 = c.getContext('2d'); g2.imageSmoothingQuality = 'high';
    g2.drawImage(tiny, 0, 0, W * 2, H * 2);
    this.glows.set(key, c);
    return c;
  }

  blurred(key, img) {
    let c = this.glows.get(key);
    if (!c) {
      const k = 0.2, small = document.createElement('canvas');
      small.width = Math.max(1, Math.round(img.width * k)); small.height = Math.max(1, Math.round(img.height * k));
      const g = small.getContext('2d'); g.drawImage(img, 0, 0, small.width, small.height);
      g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(0,0,0,0.92)'; g.fillRect(0, 0, small.width, small.height);
      c = small; this.glows.set(key, c);
    }
    return c;
  }

  drawOccluders(cam) {
    if (!this.levelCache) return;
    const ctx = this.ctx, P = 1.6;
    for (const o of this.levelCache.occ) {
      const sx = o.x - cam * P;
      if (sx < -o.w - 100 || sx > VIEW_W + 100) continue;
      // Blender occluders are authored with their anchor edge: a, c, e hang from the top; b, d rise from the bottom.
      const sprIdx = o.top ? [0, 2, 4][o.idx % 3] : [1, 3][o.idx % 2];
      const spr = this.A.get(`occluder_${'abcdef'[sprIdx]}`);
      ctx.save();
      ctx.globalAlpha = 0.9;
      if (spr) {
        const img = this.blurred('occ_spr' + sprIdx, spr);
        const w = o.w * 1.45, h = w * (img.height / img.width);
        // only the outer ~55% pokes into view from the frame edge
        ctx.translate(sx + w / 2, 0);
        if (o.flip) ctx.scale(-1, 1);
        ctx.drawImage(img, -w / 2, o.top ? -h * 0.45 : VIEW_H - h * 0.55, w, h);
      } else {
        const img = this.occluderCanvas(o.kind, o.idx);
        const w = o.w, h = w * (img.height / img.width);
        ctx.translate(sx + w / 2, o.top ? h / 2 - h * 0.45 : VIEW_H - h / 2 + h * 0.45);
        ctx.scale(o.flip ? -1 : 1, o.top ? -1 : 1);
        ctx.drawImage(img, -w / 2, -h / 2, w, h);
      }
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }

  // ------------------------------------------------------------ ambience (screen space)
  drawAmbient(dt, camX, pal, time, flockScreen = []) {
    const ctx = this.ctx;
    ctx.globalCompositeOperation = 'lighter';
    const W = VIEW_W + 120;
    const ff = pal.life === 'fireflies';
    for (let i = 0; i < this.motes.length; i++) {
      const m = this.motes[i];
      if (ff && i % 2) continue;
      const wander = ff ? Math.sin(time * 0.31 * m.sp + m.ph * 2) * 60 : 0;
      let x = ((((m.x - camX * m.d * 0.6 - time * 8 * m.sp + wander) % W) + W) % W) - 60;
      let y = m.y + Math.sin(time * 0.4 * m.sp + m.ph) * (ff ? 40 : 26);
      // scatter from the flock (spring back afterwards)
      for (const f of flockScreen) {
        const dx = x + m.ox - f[0], dy = y + m.oy - f[1], d2 = dx * dx + dy * dy;
        if (d2 < 8100 && d2 > 1) { const d = Math.sqrt(d2), k = (1 - d / 90) * 900 * dt; m.vx += (dx / d) * k; m.vy += (dy / d) * k; }
      }
      m.vx += (-m.ox * 3 - m.vx * 2.2) * dt; m.vy += (-m.oy * 3 - m.vy * 2.2) * dt;
      m.ox += m.vx * dt; m.oy += m.vy * dt;
      x += m.ox; y += m.oy;
      let fl = 0.5 + 0.5 * Math.sin(time * 1.7 * m.sp + m.ph * 3);
      const r = m.s * (1 + m.d * 1.4);
      if (ff) {
        fl = Math.max(0, Math.sin(time * 0.9 * m.sp + m.ph * 5)) ** 3;
        this.drawGlow(x, y, r * 7, pal.firefly || pal.ambient, 0.05 + fl * 0.32);
        this.drawGlow(x, y, r * 1.6, '#fffbe0', fl * 0.4);
      } else this.drawGlow(x, y, r * 4, pal.ambient, 0.07 + fl * 0.13 * Math.min(1, m.d));
    }
    ctx.globalCompositeOperation = 'source-over';
    ctx.globalAlpha = 1;
    for (let i = 0; i < this.leaves.length; i++) {
      const l = this.leaves[i];
      l.ph += dt; l.r += l.vr * dt;
      l.x += (l.vx + Math.sin(l.ph * 1.3) * 25) * dt - (this._lastCam != null ? (camX - this._lastCam) * 0.9 : 0);
      l.y += l.vy * dt;
      if (l.y > 740 || l.x < -40) { this.leaves[i] = this.newLeaf(false); this.leaves[i].x = Math.random() * 1500; continue; }
      if (l.x > 1400) l.x -= 1440;
      if (this.season === 'winter') {
        ctx.globalAlpha = 0.75; ctx.fillStyle = '#f4f1ea';
        for (let k = 0; k < 5; k++) { const fx = (l.x + k * 467) % 1400, fy = (l.y + k * 241 + l.ph * k * 6) % 740; ctx.beginPath(); ctx.arc(fx + Math.sin(l.ph * 0.9 + k) * 8, fy, 1.6 + ((l.s + k) % 3) * 0.7, 0, TAU); ctx.fill(); }
        ctx.globalAlpha = 1; continue;
      }
      if (pal.life === 'fireflies' && i > 3) continue;
      this.drawLeafShape(l.x, l.y, l.r, Math.sin(l.ph * 2.2), l.s, pal);
    }
    this._lastCam = camX;
  }

  drawLeafShape(x, y, rot, sy, s, pal, color) {
    const ctx = this.ctx;
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(1, sy);
    if (pal.life === 'petals') {
      ctx.fillStyle = rgba(color || pal.petal || pal.rim, 0.55);
      ctx.beginPath(); ctx.moveTo(-s, 0); ctx.quadraticCurveTo(0, -s * 0.8, s, 0); ctx.quadraticCurveTo(0, s * 0.5, -s, 0); ctx.fill();
    } else {
      ctx.fillStyle = 'rgba(8,6,5,0.9)';
      ctx.beginPath(); ctx.ellipse(0, 0, s, s * 0.45, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = rgba(pal.rim, 0.2); ctx.lineWidth = 0.8; ctx.stroke();
    }
    ctx.restore();
  }

  drawPost(time, game, pal, ls) {
    const ctx = this.ctx;
    if (game) {
      const s = game.fxBlend.slow;
      if (s > 0.01) {
        ctx.globalCompositeOperation = 'saturation';
        ctx.globalAlpha = 0.55 * s; ctx.fillStyle = '#808080'; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
        ctx.globalCompositeOperation = 'source-over';
        ctx.globalAlpha = 0.07 * s; ctx.fillStyle = '#b8a8ff'; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      }
      const f = game.fxBlend.fast;
      if (f > 0.01) {
        ctx.globalCompositeOperation = 'lighter';
        ctx.strokeStyle = rgba(pal.rim, 0.1 * f); ctx.lineWidth = 1;
        for (let i = 0; i < 18; i++) {
          const y = 120 + ((i * 97.3) % 480), x = VIEW_W - (((time * 1500) + i * 331) % (VIEW_W + 400));
          ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 140 + (i % 3) * 60, y); ctx.stroke();
        }
        ctx.globalCompositeOperation = 'source-over';
      }
    }
    const grade = ls ? ls.grade : pal && pal.grade;
    if (grade) {
      ctx.globalCompositeOperation = 'soft-light';
      ctx.globalAlpha = 0.28; ctx.fillStyle = grade; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      ctx.globalCompositeOperation = 'source-over';
    }
    ctx.globalAlpha = 1;
    ctx.drawImage(this.vignette, 0, 0, VIEW_W, VIEW_H);
    if (game && game.pulse > 0.02) { ctx.globalAlpha = game.pulse * 0.6; ctx.drawImage(this.vignette, -60, -40, VIEW_W + 120, VIEW_H + 80); ctx.globalAlpha = 1; }
    if (this.quality < 2 || this.reduced || this.retro) return;
    ctx.save();
    ctx.globalAlpha = 0.04; ctx.globalCompositeOperation = 'overlay';
    ctx.translate((Math.random() * 128) | 0, (Math.random() * 128) | 0);
    ctx.fillStyle = this.grain; ctx.fillRect(-128, -128, VIEW_W + 128, VIEW_H + 128);
    ctx.restore();
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  }

  // spring-damped bend toward "away from nearby creatures"
  bendItems(items, flock, dt, x0, x1, reach = 60, impacts = []) {
    const k = this.reduced ? 0.4 : 1;
    for (const it of items) {
      if (it.x < x0 || it.x > x1) continue;
      let f = 0;
      for (const m of flock) {
        const dx = it.x - m[0], dy = it.y - m[1];
        if (Math.abs(dx) < reach && Math.abs(dy) < (it.h || it.len || 40) + 40) f += Math.sign(dx || 1) * (1 - Math.abs(dx) / reach) * Math.min(1, m[2] / 3 + 0.4);
      }
      for (const im of impacts) {
        const dx = it.x - im.x, dy = it.y - im.y;
        if (dx * dx + dy * dy < 120 * 120) it.bv += Math.sign(dx || 1) * im.s * 4;
      }
      it.bv += (f * 14 * k - it.bend * 38 - it.bv * 5.5) * dt;
      it.bend = clamp(it.bend + it.bv * dt, -0.7, 0.7);
    }
  }

  // ------------------------------------------------------------ world
  drawGame(game, dt) {
    const ctx = this.ctx, L = game.level, pal = L.palette, A = this.A;
    this.prepareLevel(game);
    if (this.rcam == null || Math.abs(game.camX - this.rcam) > 300) this.rcam = game.camX;
    else this.rcam += (game.camX - this.rcam) * Math.min(1, dt * 14 + 0.02);
    const t = game.time;
    this.time = t;
    this.updateBirds(dt);
    const ls = this.lightState(L, this.rcam);
    let sx = 0, sy = 0;
    if (game.shake > 0 && !this.reduced) { sx = (Math.random() - 0.5) * 2 * game.shake; sy = (Math.random() - 0.5) * 2 * game.shake; }
    const cam = Math.round(this.rcam * 2) / 2;
    const x0 = cam - 200, x1 = cam + VIEW_W + 200;
    const vis = (x, m = 0) => x > x0 - m && x < x1 + m;
    const lc = this.levelCache;
    const swayK = this.reduced ? 0.3 : 1;

    this.drawBackdrop(L.key, cam, pal, L.shafts === false ? 0 : (L.shafts ?? 1), t, ls);

    // flock positions for interaction
    const flock = [];
    for (const m of game.moss) if (m.alive) flock.push([m.body.position.x, m.body.position.y, m.body.speed]);
    const impacts = game.impacts.splice(0);

    ctx.save();
    ctx.translate(-cam + sx, sy);

    // back silhouettes (trees): solid black, part of the dark gameplay frame
    for (const d of lc.trees) {
      const img = this.dark(`decor_${d.k}`, 0.92);
      if (!img) continue;
      const k = d.h / img.height, w = img.width * k;
      if (!vis(d.x, w)) continue;
      ctx.save(); ctx.translate(d.x, d.y);
      ctx.rotate(Math.sin(t * 0.6 + d.x * 0.013) * 0.01 * swayK);
      if (d.flip) ctx.scale(-1, 1);
      ctx.drawImage(img, -w / 2, -d.h, w, d.h);
      ctx.restore();
    }
    ctx.globalAlpha = 1;

    // vent columns (behind terrain/mouth)
    for (const v of game.vents) {
      if (!vis(v.x, 100)) continue;
      ctx.globalCompositeOperation = 'lighter';
      const n = 16;
      for (let i = 0; i < n; i++) {
        const along = ((t * 90 * v.power + i * (v.h / n) + Math.sin(i * 7.3) * 20) % v.h);
        const a = (1 - along / v.h);
        const xx = v.x + Math.sin(t * 2 + i * 1.7) * (8 + along * 0.08);
        const yy = v.mouthY + v.dir * along;
        this.drawGlow(xx, yy, 6 + along * 0.05, ls.fog, 0.3 * a);
      }
      ctx.globalCompositeOperation = 'source-over';
      const col = this.mist(ls.fog);
      ctx.globalAlpha = 0.18;
      ctx.save(); ctx.translate(v.x, v.mouthY); ctx.rotate(v.dir > 0 ? Math.PI / 2 : -Math.PI / 2);
      ctx.drawImage(col, 0, -40, v.h, 80);
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    // terrain (black silhouette, cached chunks)
    this.drawTerrain(cam, pal);

    // moving stones
    for (const s of game.stones) {
      const b = s.body;
      if (!vis(b.position.x, s.w)) continue;
      const img = this.dark('stone', 0.88);
      const jit = s.pre ? (Math.random() - 0.5) * 2.4 * s.pre * swayK : 0;
      ctx.save(); ctx.translate(b.position.x + jit, b.position.y); ctx.rotate(b.angle);
      const kx = s.w / SPR.stone.block, ky = s.h / SPR.stone.block;
      ctx.drawImage(img, -SPR.stone.size / 2 * kx, -SPR.stone.size / 2 * ky, SPR.stone.size * kx, SPR.stone.size * ky);
      ctx.strokeStyle = rgba(pal.rim, 0.12 + (s.pre || 0) * 0.25); ctx.lineWidth = 1;
      ctx.strokeRect(-s.w / 2 + 1, -s.h / 2 + 1, s.w - 2, s.h - 2);
      ctx.restore();
    }

    // mire water
    for (const w of game.water) {
      if (w.x1 < x0 || w.x0 > x1) continue;
      ctx.fillStyle = 'rgba(2,5,5,0.92)';
      ctx.beginPath(); ctx.moveTo(w.x0, w.y);
      for (let x = w.x0; x <= w.x1; x += 16) ctx.lineTo(x, w.y + Math.sin(x * 0.03 + t * 1.4) * 1.2);
      ctx.lineTo(w.x1, w.y + 60); ctx.lineTo(w.x0, w.y + 60); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = rgba(pal.rim, 0.28); ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = w.x0 + 4; x <= w.x1 - 4; x += 8) {
        const y = w.y + Math.sin(x * 0.03 + t * 1.4) * 1.2;
        if (x === w.x0 + 4) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 6; i++) {
        const x = w.x0 + ((i * 97 + t * 14) % (w.x1 - w.x0));
        ctx.strokeStyle = rgba(ls.fog, 0.12); ctx.beginPath(); ctx.moveTo(x, w.y + 6 + i % 3 * 5); ctx.lineTo(x + 18 + i * 3, w.y + 6 + i % 3 * 5); ctx.stroke();
      }
      ctx.globalCompositeOperation = 'source-over';
    }
    for (const r of game.ripples) {
      const k = r.t / 1.6;
      ctx.strokeStyle = rgba(pal.rim, (1 - k) * 0.35 * r.s); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.ellipse(r.x, r.y, 6 + k * 60 * r.s, 1.5 + k * 6 * r.s, 0, 0, TAU); ctx.stroke();
    }

    // edge dressing: black grass
    this.bendItems(lc.grass, flock, dt, x0, x1, 55, impacts);
    const grass = this.dark('grass_strip', 1);
    const gk = 0.5, tile = grass.width * gk;
    for (const s of lc.grass) {
      if (s.x < x0 || s.x > x1) continue;
      ctx.save(); ctx.translate(s.ax, s.ay); ctx.rotate(s.ang);
      const h = s.h, sink = h * 0.14;
      const sk = (Math.sin(t * 1.3 + s.ax * 0.004) * 0.09 + Math.sin(t * 2.9 + s.ax * 0.011) * 0.03) * swayK + s.bend;
      ctx.transform(1, 0, sk, 1, 0, 0);
      const uu = s.u % tile;
      const w = Math.min(tile - uu, s.len);
      ctx.drawImage(grass, uu / gk, 0, w / gk, grass.height, 0, -h + sink, w + 0.8, h);
      if (w < s.len) ctx.drawImage(grass, 0, 0, (s.len - w) / gk, grass.height, w, -h + sink, s.len - w + 0.8, h);
      ctx.restore();
    }
    // clumps
    this.bendItems(lc.clumps, flock, dt, x0, x1, 60, impacts);
    for (const c of lc.clumps) {
      if (!vis(c.x, 60)) continue;
      const img = this.dark(`decor_${c.k}`, 0.97);
      const w = img.width * (c.h / img.height);
      ctx.save(); ctx.translate(c.x, c.y);
      ctx.rotate((Math.sin(t * 1.1 + c.x * 0.02) * 0.03) * swayK + c.bend * 0.6);
      if (c.flip) ctx.scale(-1, 1);
      ctx.drawImage(img, -w / 2, -c.h, w, c.h);
      ctx.restore();
    }
    // hanging roots, tendrils, curling vines
    this.bendItems(lc.hang, flock, dt, x0, x1, 50, impacts);
    // Blender-rendered hanging roots (sprites/hang_a..c): each cluster sways from its anchor.
    const hangImgs = ['hang_a', 'hang_b', 'hang_c'].map((k) => this.A.get(k)).filter(Boolean);
    if (hangImgs.length) {
      for (const hgi of lc.hang) {
        if (!vis(hgi.x, 60)) continue;
        const img = hangImgs[(Math.abs(Math.round(hgi.x * 7.13)) >> 2) % hangImgs.length];
        const h = Math.max(30, hgi.len * 1.6), w = img.width * (h / img.height);
        const rot = (Math.sin(t * 0.9 + hgi.ph) * 0.06 * swayK + hgi.bend * 0.8) + hgi.lean * 0.15;
        ctx.save(); ctx.translate(hgi.x, hgi.y - 4); ctx.rotate(rot);
        if (hgi.ph > Math.PI) ctx.scale(-1, 1);
        ctx.drawImage(img, -w / 2, 0, w, h);
        ctx.restore();
      }
    }
    // fallback (no sprites): batched thin tendrils / curls, thick roots and leaves
    ctx.strokeStyle = BLACK; ctx.fillStyle = BLACK; ctx.lineCap = 'round';
    const thin = new Path2D(), thick = new Path2D(), leaves = new Path2D();
    for (const hgi of (hangImgs.length ? [] : lc.hang)) {
      if (!vis(hgi.x, 40)) continue;
      const sw = (Math.sin(t * 0.9 + hgi.ph) * 0.08 * swayK + hgi.bend) * hgi.len;
      const tx = hgi.x + Math.sin(hgi.lean) * hgi.len * 0.4 + sw, ty = hgi.y + hgi.len;
      const P = hgi.kind === 'root' ? thick : thin;
      P.moveTo(hgi.x, hgi.y);
      P.quadraticCurveTo(hgi.x + sw * 0.3 + Math.sin(hgi.ph) * 6, hgi.y + hgi.len * 0.55, tx, ty);
      if (hgi.kind === 'curl') {
        const r0 = 3 + hgi.len * 0.05;
        for (let a = 0; a < TAU * 1.4; a += 0.45) { const rr = r0 * (1 - a / (TAU * 1.6)); P.lineTo(tx + Math.cos(a + hgi.ph) * rr - r0 * Math.cos(hgi.ph), ty + Math.sin(a + hgi.ph) * rr - r0 * Math.sin(hgi.ph)); }
      } else if (hgi.leaves) {
        for (let k = 1; k <= 3; k++) {
          const p = k / 4, lx = hgi.x + (tx - hgi.x) * p + (k % 2 ? 3 : -3), ly = hgi.y + hgi.len * p;
          leaves.moveTo(lx + 3.5, ly); leaves.ellipse(lx, ly, 3.5, 1.6, k % 2 ? 0.6 : -0.6, 0, TAU);
        }
      }
    }
    ctx.lineWidth = 1.5; ctx.stroke(thin);
    ctx.lineWidth = 4; ctx.stroke(thick);
    ctx.fill(leaves);
    // explicit vines from level data
    for (const d of game.decor) {
      const img = this.dark(`decor_${d.k}`, 0.95);
      if (!img) continue;
      const k = d.h / img.height, w = img.width * k;
      if (!vis(d.x, w)) continue;
      ctx.save(); ctx.translate(d.x, d.y);
      ctx.rotate(Math.sin(t * 1.1 + d.x * 0.013) * 0.05 * swayK);
      if (d.flip) ctx.scale(-1, 1);
      if (d.top) ctx.drawImage(img, -w / 2, 0, w, d.h); else ctx.drawImage(img, -w / 2, -d.h, w, d.h);
      ctx.restore();
    }

    // hints
    const introOn = game.stats && game.stats.time < 4.6 && game.stats.retries === 0;
    for (const h of L.hints) {
      if (!vis(h.x, 300) || introOn) continue;
      const a = clamp(1 - Math.abs(h.x - cam - VIEW_W / 2) / 700, 0, 1) * 0.8;
      if (a > 0.01) drawText(ctx, h.t, h.x, h.y, { size: 24, alpha: a });
    }

    // lanterns
    const lan = this.dark('lantern', 0.85);
    const pumpkin = this.season === 'halloween';
    const lcol = pumpkin ? '#ff8a2a' : (pal.lantern || pal.accent);
    for (const c of game.checkpoints) {
      if (!vis(c.x, 100)) continue;
      const S = SCALES.lantern;
      ctx.drawImage(lan, c.x - SPR.lantern.w / 2 * S, c.baseY - SPR.lantern.h * S, SPR.lantern.w * S, SPR.lantern.h * S);
      const ly = c.baseY - (SPR.lantern.h - SPR.lantern.ly) * S;
      const fl = 0.9 + 0.1 * Math.sin(t * 9 + c.x) * Math.sin(t * 3.3);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(c.x, ly, (40 + c.glow * 80) * fl, lcol, (0.12 + c.glow * 0.45) * fl);
      this.drawGlow(c.x, ly, 9 + c.glow * 5, lcol, 0.3 + c.glow * 0.5);
      ctx.globalCompositeOperation = 'source-over';
      if (pumpkin) {
        // faint carved face over the light
        ctx.fillStyle = 'rgba(20,8,2,0.75)';
        ctx.beginPath(); ctx.moveTo(c.x - 6, ly - 4); ctx.lineTo(c.x - 2, ly - 4); ctx.lineTo(c.x - 4, ly - 8); ctx.fill();
        ctx.beginPath(); ctx.moveTo(c.x + 2, ly - 4); ctx.lineTo(c.x + 6, ly - 4); ctx.lineTo(c.x + 4, ly - 8); ctx.fill();
        ctx.beginPath(); ctx.moveTo(c.x - 6, ly + 2); ctx.lineTo(c.x - 3, ly + 5); ctx.lineTo(c.x, ly + 2); ctx.lineTo(c.x + 3, ly + 5); ctx.lineTo(c.x + 6, ly + 2); ctx.lineTo(c.x, ly + 7); ctx.fill();
      }
    }

    // the old owl on its branch
    if (game.owl && vis(game.owl.x, 120)) this.drawOwl(game.owl, t, pal);
    // hidden glade: hanging stone shrine with its golden glimmer
    if (game.glade && vis(game.glade.cx, 200)) this.drawGladeShrine(game.glade, t);
    // cheat "mossmap": secrets breathe with a soft golden beacon
    if (this.mossmap) {
      const spots = [];
      if (game.glade && !game.glade.taken) spots.push([game.glade.cx, game.glade.gy]);
      if (game.owl && !game.owl.hooted) spots.push([game.owl.x, game.owl.y]);
      for (const sl of game.sleepers) if (!sl.awake) spots.push([sl.x, sl.y]);
      for (const [x, y] of spots) {
        if (!vis(x, 160)) continue;
        const k = 0.5 + 0.5 * Math.sin(t * 2.4);
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(x, y, 70 + 30 * k, '#ffd27a', 0.18 + 0.22 * k);
        ctx.globalCompositeOperation = 'source-over';
        ctx.strokeStyle = `rgba(255,210,122,${0.25 + 0.3 * k})`; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(x, y, 34 + 10 * k, 0, Math.PI * 2); ctx.stroke();
      }
    }
    // golden glimmers dropped by the owl
    ctx.globalCompositeOperation = 'lighter';
    for (const gd of game.goldDrops) { this.drawGlow(gd.x, gd.y, 30, '#ffc65a', 0.45); this.drawGlow(gd.x, gd.y, 6, '#fff6d8', 0.9); }
    ctx.globalCompositeOperation = 'source-over';

    // gate
    const G = game.gate;
    if (vis(G.x, 300)) {
      const S = SCALES.gate, pulse = 0.5 + 0.5 * Math.sin(G.pulse * 2.2);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(G.x, G.portalY, 180 + pulse * 26, pal.rim, 0.24 + pulse * 0.08);
      this.drawGlow(G.x, G.portalY, 80, pal.accent, 0.34 + pulse * 0.1);
      ctx.globalCompositeOperation = 'source-over';
      ctx.drawImage(this.dark('gate', 0.85), G.x - SPR.gate.w / 2 * S, G.baseY - SPR.gate.h * S, SPR.gate.w * S, SPR.gate.h * S);
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 18; i++) {
        const a = G.pulse * (0.5 + (i % 4) * 0.14) + i * 2.4;
        const rr = 30 + ((G.pulse * 18 + i * 23) % 70);
        this.drawGlow(G.x + Math.cos(a) * rr * 0.7, G.portalY + Math.sin(a) * rr, 6, pal.accent, 0.5 * (1 - rr / 100));
      }
      this.drawGlow(G.x, G.portalY, 46, pal.accent, 0.12 + pulse * 0.06);
      if (G.gold) {
        // full flock: the gate blooms gold
        this.drawGlow(G.x, G.portalY, 260 * G.gold + pulse * 30, '#ffc65a', 0.35 * G.gold);
        for (let i = 0; i < 10; i++) { const a = i / 10 * TAU + G.pulse * 0.4; this.drawGlow(G.x + Math.cos(a) * 110 * G.gold, G.portalY + Math.sin(a) * 140 * G.gold, 22, '#ffd98a', 0.4 * G.gold); }
      }
      ctx.globalCompositeOperation = 'source-over';
    }

    // glimmers
    ctx.globalCompositeOperation = 'lighter';
    for (const g of game.glimmers) {
      if (!vis(g.x, 30)) continue;
      const tw = 0.6 + 0.4 * Math.sin(t * 4 + g.ph);
      const yy = g.y + Math.sin(t * 1.6 + g.ph) * 3;
      this.drawGlow(g.x, yy, 16 * tw, pal.accent, 0.35);
      this.drawGlow(g.x, yy, 4, '#ffffff', 0.7 * tw);
    }
    ctx.globalCompositeOperation = 'source-over';

    // orbs (keep their glowing symbols)
    for (const o of game.orbs) {
      if (o.taken || !vis(o.x, 80)) continue;
      const y = o.y + Math.sin(t * 2 + o.phase) * 6;
      const col = ORB_COLORS[o.kind];
      const pulse = 0.85 + 0.15 * Math.sin(t * 3 + o.phase);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(o.x, y, o.r * 4 * pulse, col, 0.32);
      ctx.globalCompositeOperation = 'source-over';
      const k = o.r / SPR.orb.r, sz = SPR.orb.size * k;
      ctx.save(); ctx.translate(o.x, y); ctx.rotate(Math.sin(t * 0.8 + o.phase) * 0.15);
      ctx.drawImage(A.get(`orb_${o.kind}`), -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
      if (o.kind === 'clone' && o.n > 1) {
        drawText(ctx, `+${o.n}`, o.x, y + o.r + 16, { size: 20, alpha: 0.9 });
      }
    }

    // sleeping seedlings
    const sleepImg = this.sleeperSprite();
    for (const s of game.sleepers) {
      if (s.awake || !vis(s.x, 40)) continue;
      const br = 1 + Math.sin(t * 1.3 + s.ph) * 0.03;
      const k = BASE_DRAW_R / SPR.hero.r, sz = SPR.hero.size * k;
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(s.x, s.y, 46, pal.halo || '#cfe0b0', 0.07 + 0.04 * Math.sin(t * 1.3 + s.ph));
      const zt = ((t * 0.5 + s.ph) % 1);
      this.drawGlow(s.x + 14 + zt * 10, s.y - 20 - zt * 26, 3, pal.halo || '#cfe0b0', 0.5 * (1 - zt));
      ctx.globalCompositeOperation = 'source-over';
      ctx.save(); ctx.translate(s.x, s.y + (1 - br) * 20); ctx.scale(br, 2 - br);
      ctx.drawImage(sleepImg, -sz / 2, -sz / 2, sz, sz);
      if (s.hat) this.drawHat(BASE_DRAW_R, 0.15);
      ctx.restore();
    }

    // dynamic props (dark silhouettes)
    for (const p of game.props) {
      if (p.kind === 'stone') continue;
      const b = p.body;
      if (!vis(b.position.x, 300)) continue;
      ctx.save(); ctx.translate(b.position.x, b.position.y); ctx.rotate(b.angle);
      if (p.kind === 'crate') {
        const k = p.size / SPR.crate.side, sz = SPR.crate.size * k;
        ctx.drawImage(this.dark('crate', 0.85), -sz / 2, -sz / 2, sz, sz);
      } else if (p.kind === 'boulder') {
        const k = p.r / SPR.boulder.r, sz = SPR.boulder.size * k;
        ctx.drawImage(this.dark('boulder', 0.88), -sz / 2, -sz / 2, sz, sz);
      } else if (p.kind === 'log') {
        const kx = p.w / SPR.log.bw, ky = p.h / SPR.log.bh;
        ctx.drawImage(this.dark('log', 0.88), -SPR.log.w / 2 * kx, -SPR.log.h / 2 * ky, SPR.log.w * kx, SPR.log.h * ky);
      }
      ctx.restore();
      if (p.pin) {
        ctx.fillStyle = BLACK; ctx.strokeStyle = rgba(pal.rim, 0.35); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(p.pin.x, p.pin.y, 6, 0, TAU); ctx.fill(); ctx.stroke();
      }
    }

    // thornwheels with a faint dark-red pulse
    const twImg = this.dark('thornwheel', 0.9);
    for (const w of game.wheels) {
      if (!vis(w.x, 120)) continue;
      if (w.segs || w.orbit) {
        ctx.strokeStyle = rgba(pal.rim, 0.1); ctx.lineWidth = 1; ctx.setLineDash([3, 7]);
        ctx.beginPath();
        if (w.segs) { ctx.moveTo(w.path[0][0], w.path[0][1]); for (const p of w.path) ctx.lineTo(p[0], p[1]); }
        else ctx.arc(w.orbit[0], w.orbit[1], w.orbit[2], 0, TAU);
        ctx.stroke(); ctx.setLineDash([]);
      }
      const pz = 0.5 + 0.5 * Math.sin(t * 3 + w.x * 0.01);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(w.x, w.y, w.r * 1.6, '#b02a20', 0.06 + 0.06 * pz);
      ctx.globalCompositeOperation = 'source-over';
      const k = w.r / SPR.thornwheel.r, sz = SPR.thornwheel.size * k;
      ctx.save(); ctx.translate(w.x, w.y); ctx.rotate(w.angle);
      ctx.drawImage(twImg, -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
      ctx.strokeStyle = `rgba(150,36,28,${0.12 + 0.14 * pz})`; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(w.x, w.y, w.r * 0.97, 0, TAU); ctx.stroke();
    }

    // flytraps (black, glowing maw; shiver + brighten while arming)
    for (const tr of game.traps) {
      if (!vis(tr.x, 160)) continue;
      const shut = tr.state === 'snap';
      const arming = tr.state === 'arm' ? tr.t / 0.35 : 0;
      const img = this.dark(shut ? 'flytrap_shut' : 'flytrap_open', 0.82);
      ctx.globalCompositeOperation = 'lighter';
      const ready = tr.state === 'open' ? 1 : tr.state === 'arm' ? 1 + arming * 2.5 : 0.35;
      this.drawGlow(tr.mx, tr.my, 30 + arming * 14, '#ff7a5a', (0.08 + 0.03 * Math.sin(t * 4 + tr.x)) * ready);
      ctx.globalCompositeOperation = 'source-over';
      ctx.save(); ctx.translate(tr.x, tr.baseY);
      if (tr.flip) ctx.rotate(Math.PI);
      const s = tr.s * (1 + tr.pop * 0.1);
      const sway = shut ? 0 : Math.sin(t * 1.6 + tr.x) * 0.04 * swayK + (arming ? Math.sin(t * 70) * 0.05 * arming : 0);
      ctx.rotate(sway); ctx.scale(s, s);
      ctx.drawImage(img, -SPR.flytrap.ax, -SPR.flytrap.ay, SPR.flytrap.size, SPR.flytrap.size);
      ctx.restore();
    }

    // vent mouths
    const ventImg = this.dark('vent', 0.8);
    for (const v of game.vents) {
      if (!vis(v.x, 100)) continue;
      const S = 0.55;
      ctx.save(); ctx.translate(v.x, v.baseY); if (v.dir > 0) ctx.scale(1, -1);
      ctx.drawImage(ventImg, -128 * S, -128 * S, 256 * S, 128 * S);
      ctx.restore();
    }

    // flock
    for (const m of game.moss) {
      if (!m.alive) continue;
      const { x, y } = m.body.position;
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(x, y, m.r * 3.6, pal.halo || '#ffcf94', 0.16 + 0.03 * Math.sin(t * 2 + m.seed * 9));
      ctx.globalCompositeOperation = 'source-over';
      const frame = Math.floor(m.spinPhase || 0) % 8;
      const img = this.heroFrame(frame);
      const k = m.r / SPR.hero.r, sz = SPR.hero.size * k;
      const sq = Math.sin(m.squash * Math.PI) * 0.16 + m.squash * 0.06;
      const spawn = clamp((t - m.born) * 5, 0, 1);
      // impact squish along the contact normal (flattened against the surface), capped
      const d = clamp(m.sqD || 0, -0.2, 0.34), a = m.sqA || 0;
      const jig = 1 + (m.jig || 0) * Math.sin((m.jigT || 0) * 88);
      ctx.save();
      ctx.translate(x + Math.cos(a) * d * m.r * 0.55, y + Math.sin(a) * d * m.r * 0.55);
      if (Math.abs(d) > 0.004) { ctx.rotate(a); ctx.scale(1 - d, 1 + d * 0.8); ctx.rotate(-a); }
      ctx.rotate(m.tilt);
      const fx = clamp((1 + sq) * jig, 0.8, 1.25), fy = clamp((1 - sq) * (2 - jig), 0.78, 1.25);
      ctx.scale(fx * spawn, fy * spawn);
      ctx.drawImage(img, -sz / 2, -sz / 2, sz, sz);
      if (m.hat) this.drawHat(m.r, Math.sin(t * 3 + m.seed * 5) * 0.08 - m.tilt * 0.5);
      ctx.restore();
    }
    // hidden glade curtain: dense hanging roots in front of the alcove mouth (pass-through)
    if (game.glade && vis(game.glade.cx, 200)) this.drawGladeCurtain(game.glade, L, t, flock);

    // particles
    for (const p of game.parts.list) {
      if (!vis(p.x, 50)) continue;
      const k = 1 - p.age / p.life;
      if (p.kind === 'spark') {
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(p.x, p.y, p.size * 3, p.color, k * 0.7);
        ctx.globalCompositeOperation = 'source-over';
      } else if (p.kind === 'puff') {
        ctx.globalAlpha = k * 0.45; ctx.fillStyle = p.color;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (1.4 - k * 0.6), 0, TAU); ctx.fill();
        ctx.globalAlpha = 1;
      } else if (p.kind === 'feather' || p.kind === 'leaf') {
        ctx.globalAlpha = Math.min(1, k * 2);
        this.drawLeafShape(p.x, p.y, p.rot, Math.sin(p.age * 6 + p.rot), p.size, pal, p.kind === 'leaf' ? p.color : null);
        ctx.globalAlpha = 1;
      } else if (p.kind === 'drop') {
        ctx.globalAlpha = Math.min(1, k * 1.6); ctx.fillStyle = p.color;
        ctx.beginPath(); ctx.ellipse(p.x, p.y, p.size, p.size * (1 + Math.min(1.5, Math.abs(p.vy) / 260)), Math.atan2(p.vy, p.vx) - Math.PI / 2, 0, TAU); ctx.fill();
        ctx.globalAlpha = 1;
      } else if (p.kind === 'ring') {
        ctx.globalAlpha = k * 0.7; ctx.strokeStyle = p.color; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (1 + (1 - k) * 1.8), 0, TAU); ctx.stroke();
        ctx.globalAlpha = 1;
      }
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';

    // falling rocks (Stormreach)
    for (const rk of game.rocks || []) {
      const b = rk.body;
      if (!vis(b.position.x, 60)) continue;
      const k = rk.r / SPR.boulder.r, sz = SPR.boulder.size * k;
      ctx.save(); ctx.translate(b.position.x, b.position.y); ctx.rotate(b.angle);
      ctx.drawImage(this.dark('boulder', 0.9), -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
    }
    // bioluminescent light sources (Glowroot Deep): glowing cap clusters / spore pools
    for (const lt of game.lights || []) {
      if (!vis(lt.x, 120)) continue;
      const pulse = 0.75 + 0.25 * Math.sin(t * 1.7 + lt.ph);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(lt.x, lt.y + (lt.top ? 18 : -18), 46 * pulse, pal.rim, 0.35 * pulse);
      this.drawGlow(lt.x, lt.y + (lt.top ? 10 : -10), 16, '#ffffff', 0.35 * pulse);
      ctx.globalCompositeOperation = 'source-over';
      const img = this.dark('decor_mushroom', 0.95);
      if (img) {
        const h = 54, w = img.width * (h / img.height);
        ctx.save(); ctx.translate(lt.x, lt.y); if (lt.top) ctx.scale(1, -1);
        ctx.drawImage(img, -w / 2, -h + 6, w, h);
        ctx.restore();
      }
    }

    if (game.toast) {
      const tt = game.toast, a = clamp(1 - tt.t / 1.4, 0, 1);
      drawText(ctx, tt.text, tt.x, tt.y - 40 - tt.t * 30, { size: 30, alpha: a });
    }

    if (this.debug) this.drawDebug(game);
    ctx.restore();

    const flockScreen = flock.map((f) => [f[0] - cam, f[1]]);
    if (L.dark) this.drawDarkness(game, cam, t);
    if (L.storm) this.drawStorm(game, cam, t, dt);
    this.drawAmbient(dt, cam, pal, t, flockScreen);
    this.drawOccluders(cam);
    this.drawFront(L.key, cam);
    this.drawPost(t, game, pal, ls);
  }

  // ------------------------------------------------------------ Glowroot Deep: darkness
  // Everything beyond the flock's own light (and glowing caps, lanterns, orbs) sinks into
  // darkness; lightning or lit sources reveal what hides there.
  drawDarkness(game, cam, t) {
    const L = game.level, D = L.dark;
    let c = this.darkCanvas;
    if (!c || c.width !== Math.ceil(VIEW_W / 2)) { c = this.darkCanvas = document.createElement('canvas'); c.width = Math.ceil(VIEW_W / 2); c.height = VIEW_H / 2; }
    const g = c.getContext('2d');
    g.globalCompositeOperation = 'source-over';
    g.clearRect(0, 0, c.width, c.height);
    const level = (D.level ?? 0.9) * (1 - (game.lightning || 0) * 0.8);
    g.fillStyle = `rgba(1,3,6,${level})`; g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = 'destination-out';
    const hole = (x, y, r, a = 1) => {
      const sx = (x - cam) / 2, sy = y / 2, rr = r / 2;
      if (sx < -rr || sx > c.width + rr) return;
      const gr = g.createRadialGradient(sx, sy, rr * 0.15, sx, sy, rr);
      gr.addColorStop(0, `rgba(0,0,0,${a})`); gr.addColorStop(0.55, `rgba(0,0,0,${a * 0.75})`); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(sx, sy, rr, 0, TAU); g.fill();
    };
    const R0 = D.r || 175;
    for (const m of game.moss) if (m.alive) hole(m.body.position.x, m.body.position.y, R0 * Math.sqrt(m.r / BASE_DRAW_R) * (0.96 + 0.04 * Math.sin(t * 3 + m.seed * 7)));
    for (const lt of game.lights || []) hole(lt.x, lt.y + (lt.top ? 30 : -30), lt.r * (0.9 + 0.1 * Math.sin(t * 1.7 + lt.ph)), 0.95);
    for (const cp of game.checkpoints) hole(cp.x, cp.baseY - 120, cp.lit ? 230 : 120, cp.lit ? 0.95 : 0.6);
    for (const o of game.orbs) if (!o.taken) hole(o.x, o.y, 90, 0.7);
    for (const v of game.vents) hole(v.x, v.mouthY + v.dir * 60, 150, 0.65);
    for (const gl of game.glimmers) hole(gl.x, gl.y, 50, 0.6);
    for (const tr of game.traps) hole(tr.mx, tr.my, 70, tr.state === 'arm' || tr.state === 'snap' ? 0.8 : 0.35);
    if (game.gate) hole(game.gate.x, game.gate.portalY, 300, 0.95);
    const ctx = this.ctx;
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(c, 0, 0, VIEW_W, VIEW_H);
    // a faint cool tint of the light around the flock
    ctx.globalCompositeOperation = 'lighter';
    for (const m of game.moss) if (m.alive) this.drawGlow(m.body.position.x - cam, m.body.position.y, 110, L.palette.rim, 0.06);
    ctx.globalCompositeOperation = 'source-over';
  }

  // ------------------------------------------------------------ Stormreach: rain, wind lean, lightning
  drawStorm(game, cam, t, dt) {
    const ctx = this.ctx, W = game.wind || { x: 0, y: 0, warn: 0 };
    if (!this.rain) this.rain = Array.from({ length: 170 }, () => ({ x: Math.random() * 1900, y: Math.random() * VIEW_H, s: 0.7 + Math.random() * 0.6, l: 14 + Math.random() * 18 }));
    // rain leans hard into the coming gust (the telegraph), then streams with it
    const gustLean = (W.lean ?? 0.35);
    const k = Math.min(1, Math.max(W.warn || 0, Math.min(1, Math.hypot(W.x, W.y) * 6)));
    // fall direction: mostly down, slanted by the wind (gust x<0 pushes the rain left)
    const gx = Math.cos(gustLean), gy = Math.sin(gustLean);
    const vx0 = 0.22, vx = vx0 + (gx * 1.4 - vx0) * k, vy = 1 + Math.max(0, gy) * 0.4 * k;
    ctx.strokeStyle = 'rgba(205,214,228,0.28)'; ctx.lineWidth = 1.2;
    ctx.beginPath();
    const spd = 1100 * dt;
    for (const d of this.rain) {
      d.x += vx * spd * d.s - (game.camV || 0) * dt * 0.4; d.y += vy * spd * d.s;
      if (d.y > VIEW_H + 20) { d.y = -20; d.x = Math.random() * (VIEW_W + 300) - 150; }
      if (d.x < -200) d.x += VIEW_W + 400; else if (d.x > VIEW_W + 200) d.x -= VIEW_W + 400;
      ctx.moveTo(d.x, d.y); ctx.lineTo(d.x - vx * d.l * (1 + k), d.y - vy * d.l * (1 + k));
    }
    ctx.stroke();
    // lightning bolt + flash
    if (game.bolt) {
      const b = game.bolt, a = Math.max(0, 1 - b.t / 0.5), r = rng(Math.round(b.seed));
      let x = b.x - cam, y = 0;
      const pts = [[x, y]];
      while (y < 320 + r() * 200) { x += (r() - 0.5) * 46; y += 18 + r() * 26; pts.push([x, y]); }
      ctx.globalCompositeOperation = 'lighter';
      for (const [w, al] of [[7, 0.18], [2.2, 0.9]]) {
        ctx.strokeStyle = `rgba(225,235,255,${al * a})`; ctx.lineWidth = w; ctx.beginPath();
        pts.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py))); ctx.stroke();
      }
      ctx.globalCompositeOperation = 'source-over';
    }
    if (game.lightning > 0.01) {
      ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = `rgba(190,205,235,${game.lightning * 0.22})`; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      ctx.globalCompositeOperation = 'source-over';
    }
  }

  // golden jelly skin (unlocked by the three hidden glades)
  heroFrame(i) {
    const img = this.A.get(`hero_${i}`);
    if (this.skin !== 'gold' || !img) return img;
    const key = 'gold' + i;
    let c = this.glows.get(key);
    if (!c) {
      c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
      const g = c.getContext('2d');
      g.drawImage(img, 0, 0);
      g.globalCompositeOperation = 'color'; g.fillStyle = '#d9a23a'; g.fillRect(0, 0, c.width, c.height);
      g.globalCompositeOperation = 'screen'; g.fillStyle = 'rgba(120,80,20,0.55)'; g.fillRect(0, 0, c.width, c.height);
      g.globalCompositeOperation = 'destination-in'; g.drawImage(img, 0, 0);
      this.glows.set(key, c);
    }
    return c;
  }

  // tiny acorn-cap hat, drawn in the creature's local frame
  drawHat(r, tilt = 0) {
    const ctx = this.ctx;
    ctx.save(); ctx.translate(r * 0.05, -r * 0.86); ctx.rotate(tilt - 0.12);
    const w = r * 0.62, h = r * 0.42;
    ctx.fillStyle = '#5a3a1e';
    ctx.beginPath(); ctx.ellipse(0, 0, w, h, 0, Math.PI, TAU); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = 'rgba(30,16,6,0.8)'; ctx.lineWidth = 0.8;
    for (let k = -2; k <= 2; k++) { ctx.beginPath(); ctx.moveTo(k * w * 0.32 - w * 0.12, -h * 0.15); ctx.lineTo(k * w * 0.32 + w * 0.12, -h * 0.75 + Math.abs(k) * h * 0.18); ctx.stroke(); }
    ctx.fillStyle = '#3c2612'; ctx.fillRect(-w * 1.02, -h * 0.12, w * 2.04, h * 0.22);
    ctx.strokeStyle = '#3c2612'; ctx.lineWidth = 1.6; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(0, -h); ctx.quadraticCurveTo(2, -h - 5, 5, -h - 6); ctx.stroke();
    ctx.restore();
  }

  drawOwl(o, t, pal) {
    const ctx = this.ctx;
    ctx.fillStyle = BLACK; ctx.strokeStyle = BLACK; ctx.lineCap = 'round';
    // branch reaching out of the ceiling
    ctx.lineWidth = 7; ctx.beginPath(); ctx.moveTo(o.x - 70, o.branchY - 12); ctx.quadraticCurveTo(o.x - 30, o.y + 30, o.x + 50, o.y + 24); ctx.stroke();
    ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(o.x + 30, o.y + 25); ctx.lineTo(o.x + 58, o.y + 10); ctx.moveTo(o.x + 44, o.y + 24); ctx.lineTo(o.x + 60, o.y + 34); ctx.stroke();
    for (const [lx, ly] of [[58, 8], [62, 34], [-40, 10]]) { ctx.beginPath(); ctx.ellipse(o.x + lx, o.y + ly, 6, 2.6, 0.5, 0, TAU); ctx.fill(); }
    // body + head with ear tufts
    const bob = Math.sin(t * 1.2) * 1.2;
    ctx.beginPath(); ctx.ellipse(o.x, o.y + 2 + bob, 17, 24, 0, 0, TAU); ctx.fill();
    const hx = o.x + o.look * 3, hy = o.y - 22 + bob;
    ctx.beginPath(); ctx.ellipse(hx, hy, 16, 14, 0, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.moveTo(hx - 14, hy - 6); ctx.lineTo(hx - 12, hy - 20); ctx.lineTo(hx - 5, hy - 10); ctx.fill();
    ctx.beginPath(); ctx.moveTo(hx + 14, hy - 6); ctx.lineTo(hx + 12, hy - 20); ctx.lineTo(hx + 5, hy - 10); ctx.fill();
    // talons
    ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(o.x - 6, o.y + 24 + bob); ctx.lineTo(o.x - 6, o.y + 29); ctx.moveTo(o.x + 6, o.y + 24 + bob); ctx.lineTo(o.x + 6, o.y + 29); ctx.stroke();
    // eyes: glow when the flock is near, blink now and then
    const open = o.near * (o.blink > 0 ? 0.1 : 1);
    if (open > 0.03) {
      ctx.globalCompositeOperation = 'lighter';
      for (const ex of [-6, 6]) {
        this.drawGlow(hx + ex + o.look * 2, hy, 9, '#ffb84a', 0.5 * open);
        ctx.globalAlpha = open; ctx.fillStyle = '#ffd27a';
        ctx.beginPath(); ctx.ellipse(hx + ex + o.look * 2, hy, 3.2, 3.2 * Math.max(0.15, open), 0, 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    } else {
      ctx.strokeStyle = 'rgba(60,40,20,0.5)'; ctx.lineWidth = 1;
      for (const ex of [-6, 6]) { ctx.beginPath(); ctx.moveTo(hx + ex - 3, hy); ctx.lineTo(hx + ex + 3, hy); ctx.stroke(); }
    }
  }

  drawGladeShrine(gl, t) {
    const ctx = this.ctx, x = gl.cx, top = gl.top;
    ctx.strokeStyle = BLACK; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, top + 28); ctx.stroke();
    // tiny carved stone shrine hanging from a root
    ctx.fillStyle = '#0a0908';
    ctx.beginPath(); ctx.moveTo(x - 10, top + 28); ctx.lineTo(x + 10, top + 28); ctx.lineTo(x + 7, top + 44); ctx.lineTo(x - 7, top + 44); ctx.closePath(); ctx.fill();
    ctx.globalCompositeOperation = 'lighter';
    const fl = 0.85 + 0.15 * Math.sin(t * 2.3);
    this.drawGlow(x, top + 38, 34 * fl, '#ffc65a', 0.35);
    this.drawGlow(x, top + 38, 5, '#fff2cc', 0.8);
    if (!gl.taken) {
      const y = gl.gy + Math.sin(t * 1.7) * 3;
      this.drawGlow(x, y, 40, '#ffc65a', 0.5);
      this.drawGlow(x, y, 8, '#fff6d8', 0.95);
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  drawGladeCurtain(gl, L, t, flock) {
    const ctx = this.ctx;
    ctx.strokeStyle = BLACK; ctx.lineCap = 'round';
    const P = new Path2D(), Lv = new Path2D();
    for (let x = gl.x0 - 26; x <= gl.x1 + 26; x += 7) {
      const base = Math.max(gl.top, yAt(L.ceiling, x) - 6);
      const len = 70 + ((x * 37) % 50) + Math.max(0, yAt(L.ceiling, x) - gl.top) * 0.5;
      let push = 0;
      for (const f of flock) { const dx = x - f[0]; if (Math.abs(dx) < 50 && f[1] < base + len + 30) push += Math.sign(dx || 1) * (1 - Math.abs(dx) / 50) * 18; }
      const sw = Math.sin(t * 0.8 + x * 0.05) * 4 + push;
      P.moveTo(x, base); P.quadraticCurveTo(x + sw * 0.3, base + len * 0.6, x + sw, base + len);
      if ((x / 7) % 3 < 1) { Lv.moveTo(x + sw * 0.6 + 4, base + len * 0.7); Lv.ellipse(x + sw * 0.6, base + len * 0.7, 4, 1.8, 0.5, 0, TAU); }
    }
    ctx.lineWidth = 2.2; ctx.stroke(P);
    ctx.fillStyle = BLACK; ctx.fill(Lv);
  }

  drawShootingStar(time) {
    const st = this.star, ctx = this.ctx;
    st.t += 1 / 60;
    const k = st.t / 1.6;
    if (k > 1) { this.star = null; return; }
    const x = st.x0 + (st.x1 - st.x0) * k, y = st.y0 + (st.y1 - st.y0) * k;
    const a = Math.sin(k * Math.PI);
    const gr = ctx.createLinearGradient(x, y, x - (st.x1 - st.x0) * 0.18, y - (st.y1 - st.y0) * 0.18);
    gr.addColorStop(0, `rgba(255,255,240,${0.9 * a})`); gr.addColorStop(1, 'rgba(255,255,240,0)');
    ctx.strokeStyle = gr; ctx.lineWidth = 2; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - (st.x1 - st.x0) * 0.18, y - (st.y1 - st.y0) * 0.18); ctx.stroke();
    ctx.globalCompositeOperation = 'lighter';
    this.drawGlow(x, y, 14, '#fffbe8', 0.8 * a);
    ctx.globalCompositeOperation = 'source-over';
  }

  shootStar() { this.star = { t: 0, x0: 260, y0: 70, x1: 1100, y1: 260 }; }

  // title extras: anniversary lantern-balloons and the patient little jelly
  drawTitleExtras(t, dt, peek) {
    const ctx = this.ctx;
    if (this.season === 'anniversary') {
      for (let i = 0; i < 7; i++) {
        const x = (i * 197 + t * (12 + i * 2)) % 1400 - 60, y = 760 - ((t * (14 + i * 3) + i * 140) % 900);
        ctx.strokeStyle = 'rgba(20,12,8,0.6)'; ctx.lineWidth = 0.8;
        ctx.beginPath(); ctx.moveTo(x, y + 16); ctx.quadraticCurveTo(x + 4, y + 30, x - 2, y + 44); ctx.stroke();
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(x, y, 38, '#ffb04a', 0.35); this.drawGlow(x, y, 10, '#fff0c8', 0.6);
        ctx.globalCompositeOperation = 'source-over';
        ctx.fillStyle = 'rgba(60,24,8,0.55)'; ctx.beginPath(); ctx.ellipse(x, y, 9, 13, 0, 0, TAU); ctx.fill();
      }
    }
    if (peek != null && peek >= 0 && peek < 7) {
      // rise (0-1.2s), look around (1.2-4), wave (4-5.4), duck (5.4-7)
      const up = peek < 1.2 ? peek / 1.2 : peek < 5.4 ? 1 : Math.max(0, 1 - (peek - 5.4) / 1.2);
      const ease = up * up * (3 - 2 * up);
      const x = 980, y = 760 - ease * 92;
      const look = peek > 1.4 && peek < 4 ? Math.sign(Math.sin((peek - 1.4) * 2.2)) : 1;
      const img = this.heroFrame(Math.floor(t * 6) % 8);
      ctx.save(); ctx.translate(x, y); ctx.scale(look, 1);
      ctx.drawImage(img, -48, -48, 96, 96);
      ctx.restore();
      if (peek > 4 && peek < 5.4) {
        const w = Math.sin((peek - 4) * 14) * 0.6;
        ctx.strokeStyle = '#1a1020'; ctx.lineWidth = 3; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(x + 22, y + 6); ctx.quadraticCurveTo(x + 40, y - 6, x + 40 + Math.cos(w - 1) * 16, y - 18 + Math.sin(w) * 10); ctx.stroke();
      }
    }
  }

  sleeperSprite() {
    let c = this.glows.get('sleeper');
    if (!c) {
      const img = this.A.get('hero_0');
      c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
      const g = c.getContext('2d');
      g.drawImage(img, 0, 0);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = 'rgba(6,8,10,0.55)'; g.fillRect(0, 0, c.width, c.height);
      this.glows.set('sleeper', c);
    }
    return c;
  }

  drawDebug(game) {
    const ctx = this.ctx;
    ctx.lineWidth = 1;
    const bodies = window.Matter.Composite.allBodies(game.world);
    for (const b of bodies) {
      if (b.bounds.max.x < game.camX - 50 || b.bounds.min.x > game.camX + VIEW_W + 50) continue;
      ctx.strokeStyle = b.isStatic ? 'rgba(0,255,180,0.6)' : b.label === 'moss' ? 'rgba(255,255,0,0.9)' : 'rgba(80,160,255,0.9)';
      for (const part of b.parts.length > 1 ? b.parts.slice(1) : b.parts) {
        const v = part.vertices;
        ctx.beginPath(); ctx.moveTo(v[0].x, v[0].y);
        for (let i = 1; i < v.length; i++) ctx.lineTo(v[i].x, v[i].y);
        ctx.closePath(); ctx.stroke();
      }
    }
    ctx.strokeStyle = 'rgba(255,60,60,0.9)';
    for (const w of game.wheels) { ctx.beginPath(); ctx.arc(w.x, w.y, w.r * 0.9, 0, TAU); ctx.stroke(); }
    for (const t of game.traps) {
      ctx.strokeStyle = t.state === 'snap' ? 'rgba(255,60,60,0.9)' : 'rgba(255,160,60,0.6)';
      ctx.beginPath(); ctx.arc(t.mx, t.my, t.kr, 0, TAU); ctx.stroke();
      ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.arc(t.mx, t.my, 110, 0, TAU); ctx.stroke(); ctx.setLineDash([]);
    }
    ctx.strokeStyle = 'rgba(120,200,255,0.7)';
    for (const v of game.vents) ctx.strokeRect(v.x - 52, Math.min(v.mouthY, v.mouthY + v.dir * v.h), 104, v.h);
    ctx.strokeStyle = 'rgba(255,255,255,0.8)';
    for (const o of game.orbs) if (!o.taken) { ctx.beginPath(); ctx.arc(o.x, o.y, o.r, 0, TAU); ctx.stroke(); }
    ctx.beginPath(); ctx.moveTo(game.gate.x, 0); ctx.lineTo(game.gate.x, VIEW_H); ctx.stroke();
  }

  // Title / menu backdrop: a slow cinematic pan across the level-1 panorama.
  drawPanorama(L, camX, time, dt) {
    const pal = L.palette;
    this.time = time;
    this.updateBirds(dt);
    const ls = this.lightState(L, 0);
    this.drawBackdrop(L.key, camX, pal, L.shafts ?? 1, time, ls);
    this.drawAmbient(dt, camX, pal, time);
    this.drawFront(L.key, camX);
    this.drawPost(time, null, pal, ls);
  }
}

const BASE_DRAW_R = 22;
