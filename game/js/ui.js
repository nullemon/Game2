// Minimal, elegant canvas UI: thin lines, small caps, warm off-white.

import { VIEW_W, VIEW_H } from './game.js';
import { rgba } from './render.js';
import { ORB_COLORS, SPR } from './assets.js';

const TAU = Math.PI * 2;
const SERIF = '"Cormorant Garamond", "Cormorant", Garamond, Georgia, serif';
// Cormorant's old-style figures make "1" read like a roman numeral; numbers use lining figures.
const NUM = 'Marcellus, "Cormorant Garamond", Georgia, serif';
const TEXT = '#e6d6bd'; // warm, muted parchment
const ROMAN = ['I', 'II', 'III', 'IV'];
const FX_ICON = ['grow', 'shrink', 'fast', 'slow'];
const FX_DUR = { grow: 9, shrink: 9, fast: 6, slow: 6 };

export function fmtTime(s) {
  const m = Math.floor(s / 60), r = Math.floor(s % 60);
  return `${m}:${String(r).padStart(2, '0')}`;
}

export class UI {
  constructor(ctx, assets) {
    this.ctx = ctx;
    this.A = assets;
    this.buttons = [];
    this.hover = null;
    // The UI is laid out in a centred 1280-wide frame; on wider screens (fold cover
    // screens) main.js translates by `ox`, and edge items use left/right.
    this.ox = 0;
    this.oy = 0; // vertical offset applied while drawing (HUD lifted into a top band)
  }

  get left() { return -this.ox; }
  get right() { return VIEW_W - this.ox; }

  beginFrame() { this.buttons = []; }

  hit(x, y) {
    x -= this.ox;
    for (let i = this.buttons.length - 1; i >= 0; i--) {
      const b = this.buttons[i];
      if (x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) return b;
    }
    return null;
  }

  text(str, x, y, { size = 24, weight = 500, alpha = 1, color = TEXT, align = 'center', spacing = 0, italic = false, caps = false, base = 'middle', num = false } = {}) {
    const ctx = this.ctx;
    ctx.font = `${italic ? 'italic ' : ''}${num ? 400 : weight} ${num ? Math.round(size * 0.82) : size}px ${num ? NUM : SERIF}`;
    ctx.textAlign = align; ctx.textBaseline = base;
    ctx.fillStyle = rgba(color, alpha);
    const s = caps ? str.toUpperCase() : str;
    if ('letterSpacing' in ctx) {
      ctx.letterSpacing = `${spacing}px`;
      // letterSpacing adds trailing space; compensate when centred
      const dx = align === 'center' ? spacing / 2 : align === 'right' ? spacing : 0;
      ctx.fillText(s, x + dx, y);
      ctx.letterSpacing = '0px';
    } else ctx.fillText(s, x, y);
  }

  line(x0, y0, x1, y1, color = TEXT, alpha = 0.35, w = 1) {
    const ctx = this.ctx;
    ctx.strokeStyle = rgba(color, alpha); ctx.lineWidth = w;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  }

  panel(x, y, w, h, alpha = 0.32) {
    const ctx = this.ctx;
    ctx.fillStyle = `rgba(10,8,7,${alpha})`;
    ctx.beginPath(); ctx.roundRect(x, y, w, h, 3); ctx.fill();
    ctx.strokeStyle = rgba(TEXT, 0.22); ctx.lineWidth = 1; ctx.stroke();
  }

  button(label, x, y, w, h, action, { accent = TEXT, primary = false } = {}) {
    const ctx = this.ctx;
    const hov = this.hover && this.hover.x >= x && this.hover.x <= x + w && this.hover.y >= y && this.hover.y <= y + h;
    ctx.fillStyle = `rgba(12,9,8,${hov ? 0.5 : 0.3})`;
    ctx.beginPath(); ctx.roundRect(x, y, w, h, h / 2); ctx.fill();
    ctx.strokeStyle = rgba(primary ? accent : TEXT, hov ? 0.8 : primary ? 0.6 : 0.32); ctx.lineWidth = 1; ctx.stroke();
    this.text(label, x + w / 2, y + h / 2 + 1, { size: 19, weight: 600, spacing: 3.5, caps: true, alpha: hov ? 1 : 0.85, color: primary ? accent : TEXT });
    this.buttons.push({ x, y: y + this.oy, w, h, action });
  }

  star(x, y, r, filled, color, alpha = 1) {
    const ctx = this.ctx;
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = i % 2 ? r * 0.42 : r;
      ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
    }
    ctx.closePath();
    if (filled) { ctx.fillStyle = rgba(color, 0.9 * alpha); ctx.fill(); }
    ctx.strokeStyle = rgba(filled ? color : TEXT, (filled ? 0.9 : 0.4) * alpha); ctx.lineWidth = 1; ctx.stroke();
  }

  iconButton(kind, x, y, r, action, muted) {
    const ctx = this.ctx;
    ctx.strokeStyle = rgba(TEXT, 0.45); ctx.lineWidth = 1;
    ctx.fillStyle = 'rgba(10,8,7,0.25)';
    ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = rgba(TEXT, 0.8); ctx.lineWidth = 1.4; ctx.lineCap = 'round';
    ctx.beginPath();
    if (kind === 'pause') { ctx.moveTo(x - 4, y - 7); ctx.lineTo(x - 4, y + 7); ctx.moveTo(x + 4, y - 7); ctx.lineTo(x + 4, y + 7); }
    else if (kind === 'fullscreen') {
      const d = muted ? -1 : 1, q = 7, e = 3; // muted flag reused as "is fullscreen"
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        const cx = x + sx * q, cy = y + sy * q;
        ctx.moveTo(cx - sx * e * d, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy - sy * e * d);
      }
    } else {
      ctx.moveTo(x - 9, y - 3); ctx.lineTo(x - 5, y - 3); ctx.lineTo(x, y - 8); ctx.lineTo(x, y + 8); ctx.lineTo(x - 5, y + 3); ctx.lineTo(x - 9, y + 3); ctx.closePath();
      if (muted) { ctx.moveTo(x + 4, y - 4); ctx.lineTo(x + 10, y + 4); ctx.moveTo(x + 10, y - 4); ctx.lineTo(x + 4, y + 4); }
      else { ctx.moveTo(x + 4, y - 4); ctx.quadraticCurveTo(x + 8, y, x + 4, y + 4); ctx.moveTo(x + 7, y - 7); ctx.quadraticCurveTo(x + 13, y, x + 7, y + 7); }
    }
    ctx.stroke(); ctx.lineCap = 'butt';
    this.buttons.push({ x: x - r - 6, y: y - r - 6 + this.oy, w: r * 2 + 12, h: r * 2 + 12, action: kind });
  }

  // ------------------------------------------------------------ screens
  drawLoading(p) {
    const ctx = this.ctx;
    ctx.fillStyle = '#0b0907'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    this.text('mosswing', 640, 330, { size: 30, spacing: 12, caps: true, alpha: 0.6 });
    this.line(540, 380, 740, 380, TEXT, 0.15);
    this.line(540, 380, 540 + 200 * p, 380, TEXT, 0.6);
  }

  drawTitle(t, pal, muted, fs = false) {
    const k = Math.min(1, Math.max(0, (t - 0.6) / 3.2)), a = k * k * (3 - 2 * k);
    this.text('MOSSWING', 640, 300, { size: 104, weight: 500, spacing: 26 + (1 - a) * 18, alpha: 0.86 * a });
    this.line(520, 372, 760, 372, pal.rim, 0.45 * a);
    this.text('a flight through the hollows', 640, 402, { size: 24, italic: true, alpha: 0.7 * a });
    const blink = 0.45 + 0.35 * Math.sin(t * 2.2);
    this.text('tap to begin', 640, 560, { size: 20, weight: 600, spacing: 6, caps: true, alpha: blink * a });
    this.iconButton('mute', this.right - 44, 44, 18, 'mute', muted);
    this.iconButton('fullscreen', this.right - 92, 44, 18, 'fullscreen', fs);
  }

  drawSecretToast(text, t) {
    const a = Math.min(1, t / 0.6) * Math.min(1, Math.max(0, (4.5 - t) / 1));
    if (a <= 0) return;
    const ctx = this.ctx;
    const g = ctx.createLinearGradient(0, 600, 0, 690);
    g.addColorStop(0, 'rgba(6,5,4,0)'); g.addColorStop(0.5, `rgba(6,5,4,${0.45 * a})`); g.addColorStop(1, 'rgba(6,5,4,0)');
    ctx.fillStyle = g; ctx.fillRect(this.left, 600, VIEW_W, 90);
    this.text('✧', 640, 626, { size: 14, alpha: 0.7 * a, color: '#ffd27a' });
    this.text(text, 640, 652, { size: 24, italic: true, alpha: 0.9 * a, color: '#f2dfb8' });
  }

  drawSelect(t, levels, save, assets, sel, muted, extra = {}) {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(8,6,5,0.35)'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    this.text('choose a hollow', 640, 112, { size: 22, weight: 600, spacing: 8, caps: true, alpha: 0.8 });
    this.line(560, 140, 720, 140, TEXT, 0.3);
    const cw = 330, ch = 380, gap = 40;
    const x0 = 640 - (cw * 3 + gap * 2) / 2;
    levels.forEach((L, i) => {
      const x = x0 + i * (cw + gap), y = 190;
      const hov = (this.hover && this.hover.x >= x && this.hover.x <= x + cw && this.hover.y >= y && this.hover.y <= y + ch) || sel === i;
      // preview
      ctx.save();
      ctx.beginPath(); ctx.roundRect(x, y, cw, ch, 3); ctx.clip();
      const sky = assets.get(`bg_${L.key}_sky`);
      const k = Math.max(cw / sky.width, ch / sky.height) * (hov ? 1.04 : 1);
      ctx.globalAlpha = hov ? 0.95 : 0.75;
      ctx.drawImage(sky, x + cw / 2 - (sky.width * k) / 2, y + ch / 2 - (sky.height * k) / 2, sky.width * k, sky.height * k);
      for (const l of ['far', 'mid', 'near']) {
        const im = assets.get(`bg_${L.key}_${l}`), kk = (ch * 1.25) / im.height;
        ctx.drawImage(im, 0, 0, cw / kk, im.height, x, y - ch * 0.2, cw, ch * 1.25);
      }
      const g = ctx.createLinearGradient(0, y + ch * 0.35, 0, y + ch);
      g.addColorStop(0, 'rgba(8,6,5,0)'); g.addColorStop(1, 'rgba(8,6,5,0.88)');
      ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(x, y, cw, ch);
      ctx.restore();
      ctx.strokeStyle = rgba(hov ? L.palette.rim : TEXT, hov ? 0.75 : 0.25); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.roundRect(x, y, cw, ch, 3); ctx.stroke();
      this.text(ROMAN[i], x + cw / 2, y + 250, { size: 20, weight: 600, spacing: 4, alpha: 0.6, color: L.palette.rim });
      this.text(L.name, x + cw / 2, y + 285, { size: 34, weight: 500, alpha: 0.96 });
      const best = save.levels[L.id];
      for (let s = 0; s < 3; s++) this.star(x + cw / 2 - 30 + s * 30, y + 326, 9, best && best.stars > s, L.palette.rim);
      this.text(best ? `best  ${best.saved} saved  ·  ${fmtTime(best.time)}` : 'unflown', x + cw / 2, y + 355, { size: 17, italic: true, alpha: 0.6 });
      this.buttons.push({ x, y, w: cw, h: ch, action: `level:${i}` });
    });
    this.button('back', this.left + 40, 32, 120, 40, 'title');
    this.iconButton('mute', this.right - 44, 52, 18, 'mute', muted);
    // tiny '~' mark: opens the code box (touch-friendly cheat entry)
    this.text('~', this.right - 30, 650, { size: 26, alpha: 0.35 });
    this.buttons.push({ x: this.right - 56, y: 624, w: 52, h: 52, action: 'codes' });
    if (extra.cheats) this.text(extra.cheats, 640, 676, { size: 14, weight: 600, spacing: 3, caps: true, alpha: 0.5, color: '#ffd27a' });
    this.text('1 · 2 · 3  or  tap a hollow', 640, 640, { size: 16, spacing: 3, caps: true, alpha: 0.38 });
    if (extra.total) this.text(`secrets  ${extra.secrets} / ${extra.total}`, this.right - 70, 690, { size: 14, weight: 600, spacing: 3, caps: true, align: 'right', alpha: extra.secrets ? 0.55 : 0.3, color: '#ffd27a' });
    if (extra.gold) {
      // the golden jelly: tap to wear it
      const img = this.A.get('hero_0'), x = this.left + 70, y = 668, on = extra.skin === 'gold';
      ctx.save(); ctx.globalAlpha = on ? 1 : 0.55;
      ctx.fillStyle = on ? 'rgba(255,200,100,0.18)' : 'rgba(10,8,7,0.3)';
      ctx.beginPath(); ctx.arc(x, y, 26, 0, TAU); ctx.fill();
      ctx.strokeStyle = rgba('#ffd27a', on ? 0.8 : 0.35); ctx.lineWidth = 1; ctx.stroke();
      ctx.drawImage(img, x - 24, y - 24, 48, 48);
      if (on) { ctx.globalCompositeOperation = 'color'; ctx.fillStyle = 'rgba(217,162,58,0.7)'; ctx.beginPath(); ctx.arc(x, y, 18, 0, TAU); ctx.fill(); }
      ctx.restore();
      this.text(on ? 'golden' : 'jelly', x + 40, y + 2, { size: 14, weight: 600, spacing: 3, caps: true, align: 'left', alpha: 0.5, color: '#ffd27a' });
      this.buttons.push({ x: x - 30, y: y - 30, w: 60, h: 60, action: 'skin' });
    }
  }

  drawHUD(game, muted, debugFps) {
    const ctx = this.ctx, pal = game.level.palette;
    const n = game.aliveCount();
    // flock count
    const hero = this.A.get('hero_0');
    ctx.globalAlpha = 0.95;
    const L0 = this.left;
    ctx.drawImage(hero, L0 + 30, 22, 46, 46);
    ctx.globalAlpha = 1;
    this.text(`${n}`, L0 + 82, 46, { size: 30, weight: 600, align: 'left', alpha: 0.92, num: true });
    this.text('flock', L0 + 84 + (n > 9 ? 34 : 18), 48, { size: 14, weight: 600, spacing: 3, caps: true, align: 'left', alpha: 0.45 });
    // effects
    let ex = L0 + 190;
    for (const k of FX_ICON) {
      const v = game.fx[k];
      if (v <= 0) continue;
      const img = this.A.get(`orb_${k}`), r = 16;
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = 0.3; ctx.fillStyle = rgba(ORB_COLORS[k], 0.5);
      ctx.beginPath(); ctx.arc(ex, 45, r + 6, 0, TAU); ctx.fill();
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = v < 1.5 ? 0.5 + 0.5 * Math.sin(game.time * 14) : 1;
      const sz = SPR.orb.size * (r / SPR.orb.r);
      ctx.drawImage(img, ex - sz / 2, 45 - sz / 2, sz, sz);
      ctx.globalAlpha = 1;
      ctx.strokeStyle = rgba(TEXT, 0.15); ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(ex, 45, r + 5, 0, TAU); ctx.stroke();
      ctx.strokeStyle = rgba(ORB_COLORS[k], 0.9);
      ctx.beginPath(); ctx.arc(ex, 45, r + 5, -Math.PI / 2, -Math.PI / 2 + TAU * (v / FX_DUR[k])); ctx.stroke();
      ex += 52;
    }
    // progress line
    const L = game.level, px0 = 470, px1 = 810, py = 30;
    this.line(px0, py, px1, py, TEXT, 0.18);
    const prog = Math.min(1, (game.camX + VIEW_W / 2) / L.length);
    this.line(px0, py, px0 + (px1 - px0) * prog, py, pal.rim, 0.55);
    for (const c of game.checkpoints) {
      const x = px0 + (px1 - px0) * (c.x / L.length);
      ctx.fillStyle = rgba(c.lit ? (pal.lantern || pal.accent) : TEXT, c.lit ? 0.9 : 0.35);
      ctx.beginPath(); ctx.arc(x, py, 2.2, 0, TAU); ctx.fill();
    }
    const gx = px0 + (px1 - px0) * (game.gate.x / L.length);
    ctx.strokeStyle = rgba(pal.rim, 0.7); ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(gx, py, 4, 0, TAU); ctx.stroke();
    ctx.fillStyle = rgba(TEXT, 0.95);
    ctx.beginPath(); ctx.arc(px0 + (px1 - px0) * prog, py, 3, 0, TAU); ctx.fill();

    this.iconButton('pause', this.right - 44, 44, 18, 'pause');
    this.iconButton('mute', this.right - 92, 44, 18, 'mute', muted);

    // level intro
    if (game.stats.time < 4 && game.stats.retries === 0 && n > 0) {
      const t = game.stats.time, a = Math.min(1, t / 0.8) * Math.min(1, (4 - t) / 1.2);
      const idx = game.level.id - 1;
      this.text(ROMAN[idx] || '', 640, 250, { size: 20, weight: 600, spacing: 6, alpha: 0.7 * a, color: pal.rim });
      this.text(game.level.name, 640, 300, { size: 64, weight: 500, spacing: 6, alpha: 0.95 * a });
    }
    // lost
    if (n === 0 && !game.completing) {
      const a = Math.min(1, game.overTimer / 0.6);
      this.text('the flock is lost', 640, 330, { size: 40, italic: true, alpha: 0.85 * a });
      this.text('returning to the last lantern', 640, 378, { size: 16, weight: 600, spacing: 4, caps: true, alpha: 0.45 * a });
    }
    if (debugFps != null) {
      this.text(`${debugFps.toFixed(0)} fps  ·  bodies ${window.Matter.Composite.allBodies(game.world).length}  ·  x ${Math.round(game.camX)}`, L0 + 30, 92, { size: 15, weight: 600, align: 'left', alpha: 0.8 });
    }
  }

  drawPause(pal, sound, quality = 'auto') {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(6,5,4,0.66)'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    this.text('paused', 640, 220, { size: 46, italic: true, alpha: 0.92 });
    this.line(580, 258, 700, 258, pal.rim, 0.45);
    this.button('resume', 520, 300, 240, 46, 'resume', { primary: true, accent: pal.rim });
    this.button('last lantern', 520, 360, 240, 46, 'retry');
    this.button('restart', 520, 420, 240, 46, 'restart');
    this.button('hollows', 520, 480, 240, 46, 'levels');
    const vol = sound.muted ? 'muted' : sound.volume > 0.8 ? 'full' : sound.volume > 0.5 ? 'soft' : 'hush';
    this.button(`sound · ${vol}`, 410, 540, 220, 36, 'volume');
    const qn = { auto: 'auto', 2: 'high', 1: 'medium', 0: 'low' }[quality];
    this.button(`quality · ${qn}`, 650, 540, 220, 36, 'quality');
    this.text('esc  resume  ·  r  last lantern  ·  m  mute', 640, 610, { size: 15, spacing: 3, caps: true, alpha: 0.4 });
  }

  drawResult(t, level, res, best, isLast) {
    const ctx = this.ctx, pal = level.palette;
    const a = Math.min(1, t / 0.8);
    ctx.fillStyle = `rgba(6,5,4,${0.5 * a})`; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    ctx.globalAlpha = a;
    this.panel(400, 130, 480, 470, 0.4);
    this.text(level.name, 640, 190, { size: 40, weight: 500, alpha: 0.95 });
    this.text('the flock is home', 640, 230, { size: 20, italic: true, alpha: 0.65 });
    this.line(560, 258, 720, 258, pal.rim, 0.45);
    for (let s = 0; s < 3; s++) {
      const k = Math.min(1, Math.max(0, (t - 0.5 - s * 0.35) * 3));
      this.star(580 + s * 60, 310, 20 * (0.7 + 0.3 * k), s < res.stars && k > 0, pal.rim, Math.max(0.3, k));
    }
    this.text(`${res.saved}`, 530, 385, { size: 44, weight: 500, num: true });
    this.text('saved', 530, 420, { size: 14, weight: 600, spacing: 4, caps: true, alpha: 0.5 });
    this.text(`${res.max}`, 640, 385, { size: 44, weight: 500, alpha: 0.7, num: true });
    this.text('gathered', 640, 420, { size: 14, weight: 600, spacing: 4, caps: true, alpha: 0.5 });
    this.text(fmtTime(res.time), 750, 385, { size: 44, weight: 500, alpha: 0.7, num: true });
    this.text('time', 750, 420, { size: 14, weight: 600, spacing: 4, caps: true, alpha: 0.5 });
    if (res.glimmerTotal) this.text(`glimmers  ${res.glimmers} / ${res.glimmerTotal}`, 640, 448, { size: 15, weight: 600, spacing: 3, caps: true, alpha: 0.55, color: pal.accent });
    if (res.full) this.text('every seed carried home  ·  the gate remembers gold', 640, 108, { size: 20, italic: true, alpha: 0.8 * Math.min(1, t / 1.5), color: '#ffd27a' });
    const next = level.stars.find((s) => res.saved < s);
    this.text(next ? `save ${next} for the next star` : best && best.isNew ? 'a new best' : 'every star is yours', 640, 478, { size: 17, italic: true, alpha: 0.6 });
    const bw = 136, by = 516;
    this.button('retry', 420, by, bw, 44, 'restart');
    this.button('hollows', 572, by, bw, 44, 'levels');
    if (!isLast) this.button('next', 724, by, bw, 44, 'next', { primary: true, accent: pal.rim });
    else this.button('title', 724, by, bw, 44, 'title', { primary: true, accent: pal.rim });
    ctx.globalAlpha = 1;
  }
}
