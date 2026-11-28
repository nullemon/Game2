// Canvas renderer: parallax backdrop, terrain, props, flock, particles, overlays.

import { SPR, ORB_COLORS } from './assets.js';
import { VIEW_W, VIEW_H, SCALES } from './game.js';
import { yAt, signedArea, clamp } from './geom.js';

const TAU = Math.PI * 2;
const PARALLAX = { far: 0.12, mid: 0.3, near: 0.55 };

function hexToRgb(hex) {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
export const rgba = (hex, a) => { const [r, g, b] = hexToRgb(hex); return `rgba(${r},${g},${b},${a})`; };

export class Renderer {
  constructor(ctx, assets) {
    this.ctx = ctx;
    this.A = assets;
    this.glows = new Map();
    this.levelCache = null;
    this.debug = false;
    this.motes = [];
    for (let i = 0; i < 70; i++) {
      this.motes.push({ x: Math.random() * 1400, y: Math.random() * 720, d: 0.25 + Math.random() * 1.1, ph: Math.random() * TAU, s: 0.6 + Math.random() * 1.8, sp: 0.3 + Math.random() * 0.7 });
    }
    this.leaves = [];
    for (let i = 0; i < 12; i++) this.leaves.push(this.newLeaf(true));
    this.birds = null;
    this.birdTimer = 6 + Math.random() * 10;
    this.rcam = null;
    this.quality = 2; // 2 high, 1 medium (no shafts/grain), 0 low (also fewer mist bands)
    this.makeStatic();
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

  // Soft horizontal fog band, tiled, drifting slowly.
  drawMist(camX, pal, time, y, h, parallax, drift, alpha) {
    const ctx = this.ctx, img = this.mist(pal.fog);
    const k = h / img.height, tw = img.width * k * 1.6;
    ctx.globalAlpha = alpha;
    let x = -((((camX * parallax + time * drift) % tw) + tw) % tw);
    for (; x < VIEW_W; x += tw) ctx.drawImage(img, x, y, tw + 1, h);
    ctx.globalAlpha = 1;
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
    {
      const dir = Math.random() < 0.5 ? 1 : -1, n = 4 + ((Math.random() * 6) | 0);
      const members = [];
      for (let i = 0; i < n; i++) members.push({ dx: -dir * (i * 26 + Math.random() * 12), dy: (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 11 + Math.random() * 8, ph: Math.random() * TAU, s: 0.7 + Math.random() * 0.5 });
      this.birds = { x: dir > 0 ? -200 : VIEW_W + 200, y: 90 + Math.random() * 150, vx: dir * (40 + Math.random() * 25), t: 0, m: members };
    }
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

  makeStatic() {
    this.makeMist();
    const v = document.createElement('canvas'); v.width = 640; v.height = 360;
    const g = v.getContext('2d');
    const gr = g.createRadialGradient(320, 180, 90, 320, 180, 400);
    gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(0.6, 'rgba(0,0,0,0.16)'); gr.addColorStop(1, 'rgba(0,0,0,0.58)');
    g.fillStyle = gr; g.fillRect(0, 0, 640, 360);
    this.vignette = v;
    const n = document.createElement('canvas'); n.width = n.height = 128;
    const ng = n.getContext('2d'), id = ng.createImageData(128, 128);
    for (let i = 0; i < id.data.length; i += 4) { const c = Math.random() * 255; id.data[i] = id.data[i + 1] = id.data[i + 2] = c; id.data[i + 3] = 255; }
    ng.putImageData(id, 0, 0);
    this.grain = this.ctx.createPattern(n, 'repeat');
    const rock = this.A.get('rock');
    this.rockPat = this.ctx.createPattern(rock, 'repeat');
    const k = 320 / rock.width;
    if (this.rockPat.setTransform) this.rockPat.setTransform(new DOMMatrix().scale(k, k));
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

  drawGlow(x, y, radius, color, alpha) {
    if (alpha <= 0.002) return;
    const ctx = this.ctx;
    ctx.globalAlpha = Math.min(1, alpha);
    ctx.drawImage(this.glow(color), x - radius, y - radius, radius * 2, radius * 2);
    ctx.globalAlpha = 1;
  }

  newLeaf(init) {
    return { x: Math.random() * 1400, y: init ? Math.random() * 720 : -30, vx: -10 - Math.random() * 30, vy: 18 + Math.random() * 22, r: Math.random() * TAU, vr: (Math.random() - 0.5) * 2, s: 4 + Math.random() * 4, ph: Math.random() * TAU };
  }

  // ------------------------------------------------------------ level cache
  prepareLevel(game) {
    const L = game.level;
    if (this.levelCache && this.levelCache.level === L) return;
    const fill = new Path2D(), rim = new Path2D();
    const addPoly = (pts, closeTo) => {
      fill.moveTo(pts[0][0], pts[0][1]);
      for (const p of pts) fill.lineTo(p[0], p[1]);
      if (closeTo != null) { fill.lineTo(pts[pts.length - 1][0] + 300, closeTo); fill.lineTo(pts[0][0] - 300, closeTo); }
      fill.closePath();
      rim.moveTo(pts[0][0], pts[0][1]);
      for (const p of pts) rim.lineTo(p[0], p[1]);
      if (closeTo == null) rim.closePath();
    };
    addPoly([[-300, L.floor[0][1]], ...L.floor, [L.length + 300, L.floor[L.floor.length - 1][1]]], 900);
    addPoly([[-300, L.ceiling[0][1]], ...L.ceiling, [L.length + 300, L.ceiling[L.ceiling.length - 1][1]]], -200);
    for (const r of L.rocks) addPoly(r, null);

    // grass / hanging moss strips along surfaces
    const strips = [];
    let u = 0;
    const addStrip = (a, b, hanging, h) => {
      let [ax, ay] = a, [bx, by] = b;
      if (ax > bx) { [ax, ay, bx, by] = [bx, by, ax, ay]; }
      const len = Math.hypot(bx - ax, by - ay);
      if (len < 4) return;
      const ang = Math.atan2(by - ay, bx - ax);
      if (Math.abs(ang) > 1.0) return;
      strips.push({ ax, ay, len, ang, hanging, h, u, minX: Math.min(ax, bx) - 80, maxX: Math.max(ax, bx) + 80 });
      u += len;
    };
    const clear = (x) => yAt(L.floor, x) - yAt(L.ceiling, x);
    for (let i = 0; i < L.floor.length - 1; i++) {
      const a = L.floor[i], b = L.floor[i + 1];
      addStrip(a, b, false, clamp(clear((a[0] + b[0]) / 2) * 0.3, 12, 60));
    }
    for (let i = 0; i < L.ceiling.length - 1; i++) {
      const a = L.ceiling[i], b = L.ceiling[i + 1];
      addStrip(a, b, true, clamp(clear((a[0] + b[0]) / 2) * 0.25, 10, 52));
    }
    for (const r of L.rocks) {
      if (r.bare) continue;
      const ccw = signedArea(r) > 0; // screen coords: positive = clockwise visually
      for (let i = 0; i < r.length; i++) {
        const a = r[i], b = r[(i + 1) % r.length];
        const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
        // outward normal
        let nx = dy / len, ny = -dx / len;
        if (!ccw) { nx = -nx; ny = -ny; }
        if (ny < -0.55) addStrip(a, b, false, 44);
        else if (ny > 0.6) addStrip(a, b, true, 36);
      }
    }
    // rock outlines bounding boxes for culling
    this.levelCache = { level: L, fill, rim, strips };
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

  // Large soft light/shadow patches drifting across a layer (cloud shadows).
  drawCloudPatches(off, time, seed, pal) {
    const ctx = this.ctx, span = 2600;
    for (let i = 0; i < 3; i++) {
      const base = i * 870 + seed * 430;
      const x = ((((base - off - time * (7 + i * 2)) % span) + span) % span) - 500;
      const y = 300 + Math.sin(i * 2.1 + seed) * 120 + Math.sin(time * 0.05 + i) * 30;
      const r = 420 + i * 90;
      if ((i + seed) % 2) {
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(x, y, r, pal.fog, 0.035 + 0.02 * Math.sin(time * 0.13 + i));
        ctx.globalCompositeOperation = 'source-over';
      } else this.drawGlow(x, y, r, '#000000', 0.12 + 0.05 * Math.sin(time * 0.11 + i));
    }
    ctx.globalAlpha = 1;
  }

  // Flickering distant lantern / window lights embedded in a parallax layer.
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

  // Pre-rendered half-resolution strip of slanted beams (cheap to draw each frame).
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

  // Slanted soft light shafts, additive, very low alpha, slowly drifting.
  drawShafts(camX, pal, time, strength = 1) {
    if (this.quality < 2) return;
    const ctx = this.ctx;
    ctx.globalCompositeOperation = 'lighter';
    for (const [seed, par, drift, ph] of [[1, 0.35, 6, 0], [2, 0.5, -4, 2.1]]) {
      const layer = this.shaftLayer(pal.shaft || pal.rim, seed), span = layer.span;
      const breathe = Math.max(0, Math.sin(time * 0.13 + ph)) ** 1.5;
      ctx.globalAlpha = (0.015 + 0.07 * breathe) * strength;
      if (ctx.globalAlpha < 0.004) continue;
      let x = -((((camX * par - time * drift) % span) + span) % span);
      for (; x < VIEW_W; x += span) ctx.drawImage(layer, x, 0, span + 1, VIEW_H);
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  }

  drawBackdrop(key, camX, pal, shafts = 0, time = 0) {
    const ctx = this.ctx;
    const sky = this.A.get(`bg_${key}_sky`);
    const k = Math.max((VIEW_W * 1.15) / sky.width, VIEW_H / sky.height);
    const sw = sky.width * k, sh = sky.height * k;
    const sx = -Math.min(sw - VIEW_W, camX * 0.02);
    ctx.globalAlpha = 1;
    ctx.drawImage(sky, sx, (VIEW_H - sh) / 2, sw, sh);
    for (const l of ['far', 'mid', 'near']) {
      const img = this.A.get(`bg_${key}_${l}`);
      const kk = VIEW_H / img.height, tw = img.width * kk;
      let x = -((camX * PARALLAX[l]) % tw);
      // gentle breathing: tiny vertical drift + skew, stronger on nearer layers
      const amp = l === 'near' ? 1 : l === 'mid' ? 0.45 : 0;
      const dy = amp * (Math.sin(time * 0.33) * 3 + Math.sin(time * 0.71 + 1.3) * 1.2);
      const sk = amp * Math.sin(time * 0.27 + 0.6) * 0.006;
      if (amp) { ctx.save(); ctx.transform(1, 0, sk, 1, -sk * VIEW_H, dy); }
      for (; x < VIEW_W; x += tw) ctx.drawImage(img, x, amp ? -4 : 0, tw + 0.5, VIEW_H + (amp ? 8 : 0));
      if (amp) ctx.restore();
      if (pal && l !== 'far' && this.quality > 0) this.drawCloudPatches(camX * PARALLAX[l], time, l === 'mid' ? 0 : 1, pal);
      if (pal && l === 'mid' && pal.lights) this.drawLights(camX * PARALLAX.mid, time, pal, 0.6);
      if (pal && l === 'near' && pal.lights) this.drawLights(camX * PARALLAX.near, time, pal, 1);
      if (l === 'far' && pal) {
        if (pal.birds) this.drawBirds();
        if (this.quality > 0) this.drawMist(camX, pal, time, 190, 230, 0.2, 5, 0.1);
      }
      if (l === 'mid' && pal) this.drawMist(camX, pal, time, 340, 280, 0.42, 9, 0.17);
    }
    // overall grade: keep the world dusky so gameplay silhouettes read
    ctx.globalAlpha = 1; ctx.fillStyle = 'rgba(8,6,5,0.16)'; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
    if (shafts && pal) this.drawShafts(camX, pal, time, shafts);
  }

  drawFront(key, camX) {
    const ctx = this.ctx;
    const img = this.A.get(`fg_${key}`);
    const h = 280, kk = h / img.height, tw = img.width * kk;
    ctx.globalAlpha = 0.95;
    let x = -((camX * 1.3) % tw);
    const sk = Math.sin((this.time || 0) * 0.9) * 0.025 + Math.sin((this.time || 0) * 2.3) * 0.008;
    ctx.save(); ctx.transform(1, 0, sk, 1, -sk * VIEW_H, 0);
    for (; x < VIEW_W; x += tw) ctx.drawImage(img, x, VIEW_H - h + 6, tw + 0.5, h);
    ctx.restore();
    ctx.globalAlpha = 1;
  }

  drawAmbient(dt, camX, pal, time) {
    const ctx = this.ctx;
    ctx.globalCompositeOperation = 'lighter';
    const W = VIEW_W + 120;
    const ff = pal.life === 'fireflies';
    for (let i = 0; i < this.motes.length; i++) {
      const m = this.motes[i];
      if (ff && i % 2) continue;
      const wander = ff ? Math.sin(time * 0.31 * m.sp + m.ph * 2) * 60 : 0;
      const x = ((((m.x - camX * m.d * 0.6 - time * 8 * m.sp + wander) % W) + W) % W) - 60;
      const y = m.y + Math.sin(time * 0.4 * m.sp + m.ph) * (ff ? 40 : 26);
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
    // falling leaves
    for (let i = 0; i < this.leaves.length; i++) {
      const l = this.leaves[i];
      l.ph += dt; l.r += l.vr * dt;
      l.x += (l.vx + Math.sin(l.ph * 1.3) * 25) * dt - (this._lastCam != null ? (camX - this._lastCam) * 0.9 : 0);
      l.y += l.vy * dt;
      if (l.y > 740 || l.x < -40) { this.leaves[i] = this.newLeaf(false); this.leaves[i].x = Math.random() * 1500; continue; }
      if (l.x > 1400) l.x -= 1440;
      if (pal.life === 'fireflies' && i > 3) continue;
      ctx.save(); ctx.translate(l.x, l.y); ctx.rotate(l.r); ctx.scale(1, Math.sin(l.ph * 2.2));
      if (pal.life === 'petals') {
        ctx.fillStyle = rgba(pal.petal || pal.rim, 0.5);
        ctx.beginPath(); ctx.moveTo(-l.s, 0); ctx.quadraticCurveTo(0, -l.s * 0.8, l.s, 0); ctx.quadraticCurveTo(0, l.s * 0.5, -l.s, 0); ctx.fill();
      } else {
        ctx.fillStyle = 'rgba(14,10,8,0.85)';
        ctx.beginPath(); ctx.ellipse(0, 0, l.s, l.s * 0.45, 0, 0, TAU); ctx.fill();
        ctx.strokeStyle = rgba(pal.rim, 0.22); ctx.lineWidth = 0.8; ctx.stroke();
      }
      ctx.restore();
    }
    this._lastCam = camX;
  }

  drawPost(time, game, pal) {
    const ctx = this.ctx;
    if (game) {
      const s = game.fxBlend.slow;
      if (s > 0.01) {
        ctx.globalCompositeOperation = 'saturation';
        ctx.globalAlpha = 0.55 * s; ctx.fillStyle = '#808080'; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
        ctx.globalCompositeOperation = 'source-over';
        ctx.globalAlpha = 0.08 * s; ctx.fillStyle = '#b8a8ff'; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      }
      const f = game.fxBlend.fast;
      if (f > 0.01) {
        ctx.globalCompositeOperation = 'lighter';
        ctx.strokeStyle = rgba(pal.rim, 0.12 * f); ctx.lineWidth = 1;
        for (let i = 0; i < 18; i++) {
          const y = (i * 97.3) % 720, x = VIEW_W - (((time * 1500) + i * 331) % (VIEW_W + 400));
          ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 140 + (i % 3) * 60, y); ctx.stroke();
        }
        ctx.globalCompositeOperation = 'source-over';
      }
    }
    if (pal && pal.grade) {
      ctx.globalCompositeOperation = 'soft-light';
      ctx.globalAlpha = 0.32; ctx.fillStyle = pal.grade; ctx.fillRect(0, 0, VIEW_W, VIEW_H);
      ctx.globalCompositeOperation = 'source-over';
    }
    ctx.globalAlpha = 1;
    ctx.drawImage(this.vignette, 0, 0, VIEW_W, VIEW_H);
    // film grain
    if (this.quality < 2) return;
    ctx.save();
    ctx.globalAlpha = 0.045; ctx.globalCompositeOperation = 'overlay';
    ctx.translate((Math.random() * 128) | 0, (Math.random() * 128) | 0);
    ctx.fillStyle = this.grain; ctx.fillRect(-128, -128, VIEW_W + 128, VIEW_H + 128);
    ctx.restore();
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  }

  // ------------------------------------------------------------ world
  drawGame(game, dt) {
    const ctx = this.ctx, L = game.level, pal = L.palette, A = this.A;
    this.prepareLevel(game);
    if (this.rcam == null || Math.abs(game.camX - this.rcam) > 300) this.rcam = game.camX;
    else this.rcam += (game.camX - this.rcam) * Math.min(1, dt * 14 + 0.02);
    const cam = Math.round(this.rcam * 2) / 2, t = game.time;
    this.time = t;
    this.updateBirds(dt);
    const x0 = cam - 200, x1 = cam + VIEW_W + 200;
    const vis = (x, m = 0) => x > x0 - m && x < x1 + m;

    this.drawBackdrop(L.key, cam, pal, L.shafts === false ? 0 : (L.shafts ?? 1), t);

    ctx.save();
    ctx.translate(-cam, 0);

    // back decor
    for (const d of game.decor) {
      const img = A.get(`decor_${d.k}`);
      if (!img) continue;
      const k = d.h / img.height, w = img.width * k;
      if (!vis(d.x, w)) continue;
      ctx.save(); ctx.translate(d.x, d.y);
      const amp = d.k === 'vine' ? 0.05 : d.k.startsWith('tree') ? 0.012 : 0.03;
      ctx.rotate(Math.sin(t * (d.k === 'vine' ? 1.1 : 0.7) + d.x * 0.013) * amp);
      if (d.flip) ctx.scale(-1, 1);
      ctx.globalAlpha = 1;
      if (d.top) ctx.drawImage(img, -w / 2, 0, w, d.h);
      else ctx.drawImage(img, -w / 2, -d.h, w, d.h);
      ctx.restore();
    }

    // terrain
    const lc = this.levelCache;
    ctx.fillStyle = this.rockPat;
    ctx.fill(lc.fill);
    ctx.lineJoin = 'round';
    // lift the rock out of pure black into mossy stone tones, and give it volume:
    // lighter, moss-tinted band near the surface fading into darker depth.
    ctx.save();
    ctx.clip(lc.fill);
    ctx.globalCompositeOperation = 'screen';
    ctx.fillStyle = pal.rock || '#2a2a24';
    ctx.fillRect(x0, -40, x1 - x0, VIEW_H + 80);
    ctx.globalCompositeOperation = 'source-over';
    const band = pal.rockEdge || pal.rock || '#3a3a30';
    for (const [w, a] of [[90, 0.10], [46, 0.12], [18, 0.14]]) {
      ctx.strokeStyle = rgba(band, a); ctx.lineWidth = w; ctx.stroke(lc.rim);
    }
    // creature light spilling onto nearby rock
    ctx.globalCompositeOperation = 'lighter';
    let lit = 0;
    for (const m of game.moss) {
      if (!m.alive || lit++ > 18) continue;
      this.drawGlow(m.body.position.x, m.body.position.y, m.r * 7, pal.halo || '#ffcf94', 0.16);
    }
    ctx.globalCompositeOperation = 'source-over';
    ctx.globalAlpha = 1;
    ctx.restore();
    ctx.strokeStyle = rgba(pal.fog, 0.07); ctx.lineWidth = 12; ctx.stroke(lc.rim);
    ctx.strokeStyle = rgba(pal.rim, 0.16); ctx.lineWidth = 4.5; ctx.stroke(lc.rim);
    ctx.strokeStyle = rgba(pal.rim, 0.42); ctx.lineWidth = 1.3; ctx.stroke(lc.rim);

    // moving stones (drawn as terrain-ish props before grass)
    for (const s of game.stones) {
      const b = s.body;
      if (!vis(b.position.x, s.w)) continue;
      const img = A.get('stone');
      ctx.save(); ctx.translate(b.position.x, b.position.y); ctx.rotate(b.angle);
      const sx = s.w / SPR.stone.block, sy = s.h / SPR.stone.block;
      ctx.drawImage(img, -SPR.stone.size / 2 * sx, -SPR.stone.size / 2 * sy, SPR.stone.size * sx, SPR.stone.size * sy);
      ctx.strokeStyle = rgba(pal.rim, 0.35); ctx.lineWidth = 1.2;
      ctx.strokeRect(-s.w / 2 + 1, -s.h / 2 + 1, s.w - 2, s.h - 2);
      ctx.restore();
    }

    // grass strips
    const grass = A.get('grass_strip');
    const gk = 0.5;
    const tile = grass.width * gk;
    for (const s of lc.strips) {
      if (s.maxX < x0 || s.minX > x1) continue;
      ctx.save(); ctx.translate(s.ax, s.ay); ctx.rotate(s.ang);
      const h = s.h, sink = h * 0.13;
      if (s.hanging) ctx.scale(1, -1);
      const sk = Math.sin(t * 1.3 + s.ax * 0.004) * 0.09 + Math.sin(t * 2.9 + s.ax * 0.011) * 0.03;
      ctx.transform(1, 0, s.hanging ? -sk * 0.6 : sk, 1, 0, 0);
      let done = 0;
      while (done < s.len - 0.01) {
        const uu = (s.u + done) % tile;
        const w = Math.min(tile - uu, s.len - done);
        ctx.drawImage(grass, uu / gk, 0, w / gk, grass.height, done, -h + sink, w + 0.6, h);
        done += w;
      }
      ctx.restore();
    }

    // hints
    ctx.font = 'italic 500 22px "Cormorant Garamond", Georgia, serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const h of L.hints) {
      if (!vis(h.x, 300)) continue;
      const sxp = h.x - cam;
      const a = clamp(1 - Math.abs(sxp - 640) / 700, 0, 1) * 0.5;
      ctx.fillStyle = rgba(pal.text, a);
      ctx.fillText(h.t, h.x, h.y);
    }

    // lanterns
    const lan = A.get('lantern');
    const lcol = pal.lantern || pal.accent;
    for (const c of game.checkpoints) {
      if (!vis(c.x, 100)) continue;
      const S = SCALES.lantern;
      ctx.globalAlpha = 1;
      ctx.drawImage(lan, c.x - SPR.lantern.w / 2 * S, c.baseY - SPR.lantern.h * S, SPR.lantern.w * S, SPR.lantern.h * S);
      const ly = c.baseY - (SPR.lantern.h - SPR.lantern.ly) * S;
      const fl = 0.9 + 0.1 * Math.sin(t * 9 + c.x) * Math.sin(t * 3.3);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(c.x, ly, (50 + c.glow * 80) * fl, lcol, (0.18 + c.glow * 0.42) * fl);
      this.drawGlow(c.x, ly, 14 + c.glow * 6, lcol, 0.12 + c.glow * 0.3);
      ctx.globalCompositeOperation = 'source-over';
    }

    // gate
    const G = game.gate;
    if (vis(G.x, 300)) {
      const S = SCALES.gate, pulse = 0.5 + 0.5 * Math.sin(G.pulse * 2.2);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(G.x, G.portalY, 180 + pulse * 26, pal.rim, 0.22 + pulse * 0.08);
      this.drawGlow(G.x, G.portalY, 80, pal.accent, 0.32 + pulse * 0.1);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(A.get('gate'), G.x - SPR.gate.w / 2 * S, G.baseY - SPR.gate.h * S, SPR.gate.w * S, SPR.gate.h * S);
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 16; i++) {
        const a = G.pulse * (0.4 + (i % 4) * 0.12) + i * 2.4;
        const rr = 30 + ((G.pulse * 18 + i * 23) % 70);
        this.drawGlow(G.x + Math.cos(a) * rr * 0.7, G.portalY + Math.sin(a) * rr, 6, pal.accent, 0.5 * (1 - rr / 100));
      }
      this.drawGlow(G.x, G.portalY, 46, pal.accent, 0.1 + pulse * 0.06);
      ctx.globalCompositeOperation = 'source-over';
    }

    // orbs
    for (const o of game.orbs) {
      if (o.taken || !vis(o.x, 80)) continue;
      const y = o.y + Math.sin(t * 2 + o.phase) * 6;
      const col = ORB_COLORS[o.kind];
      const pulse = 0.85 + 0.15 * Math.sin(t * 3 + o.phase);
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(o.x, y, o.r * 4 * pulse, col, 0.3);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      const k = o.r / SPR.orb.r, sz = SPR.orb.size * k;
      ctx.save(); ctx.translate(o.x, y); ctx.rotate(Math.sin(t * 0.8 + o.phase) * 0.15);
      ctx.drawImage(A.get(`orb_${o.kind}`), -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
      if (o.kind === 'clone' && o.n > 1) {
        ctx.font = '600 15px "Cormorant Garamond", Georgia, serif';
        ctx.fillStyle = rgba(pal.text, 0.75); ctx.textAlign = 'center';
        ctx.fillText(`${o.n}`, o.x, y + o.r + 16);
      }
    }

    // dynamic props
    for (const p of game.props) {
      if (p.kind === 'stone') continue;
      const b = p.body;
      if (!vis(b.position.x, 300)) continue;
      ctx.save(); ctx.translate(b.position.x, b.position.y); ctx.rotate(b.angle);
      if (p.kind === 'crate') {
        const k = p.size / SPR.crate.side, sz = SPR.crate.size * k;
        ctx.drawImage(A.get('crate'), -sz / 2, -sz / 2, sz, sz);
      } else if (p.kind === 'boulder') {
        const k = p.r / SPR.boulder.r, sz = SPR.boulder.size * k;
        ctx.drawImage(A.get('boulder'), -sz / 2, -sz / 2, sz, sz);
      } else if (p.kind === 'log') {
        const sx = p.w / SPR.log.bw, sy = p.h / SPR.log.bh;
        ctx.drawImage(A.get('log'), -SPR.log.w / 2 * sx, -SPR.log.h / 2 * sy, SPR.log.w * sx, SPR.log.h * sy);
      }
      ctx.restore();
      if (p.pin) {
        ctx.fillStyle = '#0b0908'; ctx.strokeStyle = rgba(pal.rim, 0.6); ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(p.pin.x, p.pin.y, 7, 0, TAU); ctx.fill(); ctx.stroke();
      }
    }

    // thornwheels
    const tw = A.get('thornwheel');
    for (const w of game.wheels) {
      if (!vis(w.x, 120)) continue;
      if (w.segs || w.orbit) {
        ctx.strokeStyle = rgba(pal.rim, 0.12); ctx.lineWidth = 1; ctx.setLineDash([3, 7]);
        ctx.beginPath();
        if (w.segs) { ctx.moveTo(w.path[0][0], w.path[0][1]); for (const p of w.path) ctx.lineTo(p[0], p[1]); }
        else ctx.arc(w.orbit[0], w.orbit[1], w.orbit[2], 0, TAU);
        ctx.stroke(); ctx.setLineDash([]);
      }
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(w.x, w.y, w.r * 1.8, '#ff6a5a', 0.08);
      ctx.globalCompositeOperation = 'source-over';
      const k = w.r / SPR.thornwheel.r, sz = SPR.thornwheel.size * k;
      ctx.save(); ctx.translate(w.x, w.y); ctx.rotate(w.angle);
      ctx.drawImage(tw, -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
    }

    // flytraps
    for (const tr of game.traps) {
      if (!vis(tr.x, 160)) continue;
      const shut = tr.state === 'snap';
      const img = A.get(shut ? 'flytrap_shut' : 'flytrap_open');
      ctx.save(); ctx.translate(tr.x, tr.baseY);
      if (tr.flip) ctx.rotate(Math.PI);
      const s = tr.s * (1 + tr.pop * 0.1);
      const sway = shut ? 0 : Math.sin(t * 1.6 + tr.x) * 0.04;
      ctx.rotate(sway);
      ctx.scale(s, s);
      ctx.drawImage(img, -SPR.flytrap.ax, -SPR.flytrap.ay, SPR.flytrap.size, SPR.flytrap.size);
      ctx.restore();
      if (tr.state !== 'snap') {
        ctx.globalCompositeOperation = 'lighter';
        const ready = tr.state === 'open' ? 1 : 0.3;
        this.drawGlow(tr.mx, tr.my, 34, '#ff9a7a', 0.07 * ready + 0.04 * Math.sin(t * 4 + tr.x));
        ctx.globalCompositeOperation = 'source-over';
      }
    }

    // flock
    ctx.globalAlpha = 1;
    for (const m of game.moss) {
      if (!m.alive) continue;
      const { x, y } = m.body.position;
      ctx.globalCompositeOperation = 'lighter';
      this.drawGlow(x, y, m.r * 3.4, pal.halo || '#ffcf94', 0.13 + 0.03 * Math.sin(t * 2 + m.seed * 9));
      ctx.globalCompositeOperation = 'source-over';
      // samara propeller: frames are a spin cycle; fast after each flap, decaying to a slow idle turn
      const frame = Math.floor(m.spinPhase || 0) % 8;
      const img = A.get(`hero_${frame}`);
      const k = m.r / SPR.hero.r, sz = SPR.hero.size * k;
      const sq = Math.sin(m.squash * Math.PI) * 0.16 + m.squash * 0.06;
      const spawn = clamp((t - m.born) * 5, 0, 1);
      ctx.save(); ctx.translate(x, y); ctx.rotate(m.tilt);
      ctx.scale((1 + sq) * spawn, (1 - sq) * spawn);
      ctx.drawImage(img, -sz / 2, -sz / 2, sz, sz);
      ctx.restore();
    }

    // particles
    for (const p of game.parts.list) {
      if (!vis(p.x, 50)) continue;
      const k = 1 - p.age / p.life;
      if (p.kind === 'spark') {
        ctx.globalCompositeOperation = 'lighter';
        this.drawGlow(p.x, p.y, p.size * 3, p.color, k * 0.7);
        ctx.globalCompositeOperation = 'source-over';
      } else if (p.kind === 'puff') {
        ctx.globalAlpha = k * 0.55; ctx.fillStyle = p.color;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (1.4 - k * 0.6), 0, TAU); ctx.fill();
      } else if (p.kind === 'feather') {
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.rot);
        ctx.globalAlpha = Math.min(1, k * 2) * 0.85; ctx.fillStyle = '#16110d';
        ctx.beginPath(); ctx.ellipse(0, 0, p.size, p.size * 0.3, 0, 0, TAU); ctx.fill();
        ctx.strokeStyle = rgba(p.color, 0.5); ctx.lineWidth = 0.8; ctx.stroke();
        ctx.restore();
      } else if (p.kind === 'ring') {
        ctx.globalAlpha = k * 0.7; ctx.strokeStyle = p.color; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.size * (1 + (1 - k) * 1.8), 0, TAU); ctx.stroke();
      }
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';

    ctx.restore();
    // low mist in front of the terrain
    this.drawMist(cam, pal, t, 540, 220, 1.08, 14, 0.13);
    ctx.save(); ctx.translate(-cam, 0);

    // toast
    if (game.toast) {
      const tt = game.toast, a = clamp(1 - tt.t / 1.4, 0, 1);
      ctx.font = '500 26px "Cormorant Garamond", Georgia, serif';
      ctx.fillStyle = rgba(pal.text, a); ctx.textAlign = 'center';
      ctx.fillText(tt.text, tt.x, tt.y - 40 - tt.t * 30);
    }

    if (this.debug) this.drawDebug(game);
    ctx.restore();

    this.drawAmbient(dt, cam, pal, t);
    this.drawFront(L.key, cam);
    this.drawPost(t, game, pal);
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
    ctx.strokeStyle = 'rgba(255,255,255,0.8)';
    for (const o of game.orbs) if (!o.taken) { ctx.beginPath(); ctx.arc(o.x, o.y, o.r, 0, TAU); ctx.stroke(); }
    ctx.beginPath(); ctx.moveTo(game.gate.x, 0); ctx.lineTo(game.gate.x, VIEW_H); ctx.stroke();
  }

  // Title / menu backdrop: a slowly drifting level-1 panorama.
  drawPanorama(key, pal, camX, time, dt, shafts = 1) {
    this.time = time;
    this.updateBirds(dt);
    this.drawBackdrop(key, camX, pal, shafts, time);
    this.drawMist(camX, pal, time, 540, 220, 1.08, 14, 0.12);
    this.drawAmbient(dt, camX, pal, time);
    this.drawFront(key, camX);
    this.drawPost(time, null, pal);
  }
}
