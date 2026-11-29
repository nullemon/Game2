// Canvas UI. Everything visible is Blender-made: carved-stone lettering spelled from
// rendered glyph atlases (glyphtext.js) and a rendered UI kit (buttons, panels,
// frames, icons, stars, the progress vine; blender/ui_art.py) drawn as 9-slices.
// The ink-drawn shapes below are only fallbacks if a kit image is missing.

import { VIEW_W, VIEW_H } from './game.js';
import { rgba } from './render.js';
import { ORB_COLORS, SPR } from './assets.js';
import { drawText, measure } from './glyphtext.js';

const TAU = Math.PI * 2;
// touch-first device (phone, tablet, the Android app): hide desktop-only affordances
const IS_TOUCH = (() => { try { return matchMedia('(pointer: coarse)').matches || /; wv\)/.test(navigator.userAgent); } catch (e) { return false; } })();
const TEXT = '#efeee9';   // neutral pale
export const INK = '#000000';  // black silhouette lettering
const GOLD = '#ffffff';    // (no gold in the silhouette direction)
const FX_ICON = ['grow', 'shrink', 'fast', 'slow'];
const FX_DUR = { grow: 9, shrink: 9, fast: 6, slow: 6 };

export function fmtTime(s) {
  const m = Math.floor(s / 60), r = Math.floor(s % 60);
  return `${m}:${String(r).padStart(2, '0')}`;
}

// tiny deterministic noise so hand-drawn outlines stay still between frames
function hash(n) { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); }

export class UI {
  constructor(ctx, assets) {
    this.ctx = ctx;
    this.A = assets;
    this.buttons = [];
    this.hover = null;
    // Laid out in a centred 1280-wide frame; main.js translates by ox on wider screens.
    this.ox = 0;
    this.oy = 0; // vertical offset applied while drawing (HUD lifted into a top band)
    this.textBoost = 1; // set by main.js from the screen's physical scale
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

  isHover(x, y, w, h) {
    const p = this.hover;
    return !!p && p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h;
  }

  /** All text is spelled from Blender-rendered letters (glyphtext.js): neutral pale
   *  letters by default, black silhouette letters (`color: INK`) over bright scenery. */
  text(str, x, y, { size = 24, alpha = 1, color = TEXT, align = 'center', font = 'body' } = {}) {
    // small labels grow on physically small screens (phones, fold cover screen)
    const boost = size < 26 ? this.textBoost : 1;
    drawText(this.ctx, str, x, y, { size: (font === 'display' ? size * 0.92 : size * 0.8) * boost, style: color === INK ? 'ink' : 'pale', align, alpha });
  }

  /** Draw a Blender-rendered 9-slice frame (src inset `si` px) into a rect with screen inset `di`. */
  nine(key, x, y, w, h, si, di) {
    const img = this.A.get(`ui_${key}`);
    if (!img) return false;
    const ctx = this.ctx, W = img.width, H = img.height;
    di = Math.min(di, w / 2, h / 2);
    const sx = [0, si, W - si, W], sy = [0, si, H - si, H];
    const dx = [x, x + di, x + w - di, x + w], dy = [y, y + di, y + h - di, y + h];
    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
      const sw = sx[c + 1] - sx[c], sh = sy[r + 1] - sy[r], dw = dx[c + 1] - dx[c], dh = dy[r + 1] - dy[r];
      if (sw > 0 && sh > 0 && dw > 0 && dh > 0) ctx.drawImage(img, sx[c], sy[r], sw, sh, dx[c], dy[r], dw, dh);
    }
    return true;
  }

  /** A wobbly, pen-drawn rounded rectangle (fallback when the Blender kit is missing). */
  inkRect(x, y, w, h, r, seed, { fill = null, stroke = TEXT, alpha = 0.6, width = 1.6 } = {}) {
    const ctx = this.ctx;
    const pts = [];
    const n = Math.max(24, Math.round((w + h) / 9));
    for (let i = 0; i < n; i++) {
      const t = i / n;
      // walk the rounded-rect perimeter
      const per = 2 * (w + h - 4 * r) + TAU * r;
      let d = t * per, px, py;
      const sides = [w - 2 * r, (Math.PI / 2) * r, h - 2 * r, (Math.PI / 2) * r, w - 2 * r, (Math.PI / 2) * r, h - 2 * r, (Math.PI / 2) * r];
      let k = 0;
      while (k < 7 && d > sides[k]) { d -= sides[k]; k++; }
      switch (k) {
        case 0: px = x + r + d; py = y; break;
        case 1: { const a = -Math.PI / 2 + d / r; px = x + w - r + Math.cos(a) * r; py = y + r + Math.sin(a) * r; break; }
        case 2: px = x + w; py = y + r + d; break;
        case 3: { const a = d / r; px = x + w - r + Math.cos(a) * r; py = y + h - r + Math.sin(a) * r; break; }
        case 4: px = x + w - r - d; py = y + h; break;
        case 5: { const a = Math.PI / 2 + d / r; px = x + r + Math.cos(a) * r; py = y + h - r + Math.sin(a) * r; break; }
        case 6: px = x; py = y + h - r - d; break;
        default: { const a = Math.PI + d / r; px = x + r + Math.cos(a) * r; py = y + r + Math.sin(a) * r; }
      }
      const j = (hash(seed + i * 3.1) - 0.5) * 2.4;
      pts.push([px + j, py + (hash(seed + i * 7.7) - 0.5) * 2.4]);
    }
    const path = () => { ctx.beginPath(); pts.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py))); ctx.closePath(); };
    if (fill) { path(); ctx.fillStyle = fill; ctx.fill(); }
    ctx.lineJoin = 'round';
    path(); ctx.strokeStyle = rgba(stroke, alpha); ctx.lineWidth = width; ctx.stroke();
    // a second, offset pass like a pen going over the line again
    ctx.save(); ctx.translate((hash(seed + 99) - 0.5) * 2, (hash(seed + 98) - 0.5) * 2);
    path(); ctx.strokeStyle = rgba(stroke, alpha * 0.35); ctx.lineWidth = width * 0.8; ctx.stroke();
    ctx.restore();
  }

  inkCircle(x, y, r, seed, { fill = null, stroke = TEXT, alpha = 0.6, width = 1.6 } = {}) {
    const ctx = this.ctx, n = 28;
    const path = (o) => {
      ctx.beginPath();
      for (let i = 0; i <= n; i++) {
        const a = (i / n) * TAU, rr = r + (hash(seed + (i % n) * 2.3 + o) - 0.5) * 2.2;
        const px = x + Math.cos(a) * rr, py = y + Math.sin(a) * rr;
        i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
      }
      ctx.closePath();
    };
    if (fill) { path(0); ctx.fillStyle = fill; ctx.fill(); }
    path(0); ctx.strokeStyle = rgba(stroke, alpha); ctx.lineWidth = width; ctx.stroke();
    path(5); ctx.strokeStyle = rgba(stroke, alpha * 0.35); ctx.lineWidth = width * 0.8; ctx.stroke();
  }

  /** A hand-inked brush line (tapered, slightly wavy). */
  line(x0, y0, x1, y1, color = TEXT, alpha = 0.35, w = 1.4) {
    const ctx = this.ctx, n = 16, seed = x0 * 0.13 + y0 * 0.71;
    ctx.fillStyle = rgba(color, alpha);
    ctx.beginPath();
    const top = [], bot = [];
    for (let i = 0; i <= n; i++) {
      const t = i / n, x = x0 + (x1 - x0) * t, y = y0 + (y1 - y0) * t + (hash(seed + i) - 0.5) * 1.2;
      const th = w * (0.35 + Math.sin(t * Math.PI) * 0.9);
      top.push([x, y - th / 2]); bot.push([x, y + th / 2]);
    }
    top.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    bot.reverse().forEach(([x, y]) => ctx.lineTo(x, y));
    ctx.closePath(); ctx.fill();
  }

  panel(x, y, w, h, alpha = 0.5) {
    if (this.nine('panel', x - 24, y - 24, w + 48, h + 48, 96, 64)) return;
    this.inkRect(x, y, w, h, 14, x * 0.37 + y, { fill: `rgba(0,0,0,${alpha})`, alpha: 0.3 });
  }

  button(label, x, y, w, h, action, { accent = TEXT, primary = false } = {}) {
    const hov = this.isHover(x, y, w, h);
    const seed = x * 0.91 + y * 0.37 + label.length;
    if (!this.nine(hov ? 'btn_hover' : primary ? 'btn_primary' : 'btn', x - 6, y - 6, w + 12, h + 12, 48, Math.min(26, h / 2)))
      this.inkRect(x, y, w, h, Math.min(16, h / 2), seed, {
      fill: hov ? 'rgba(20,20,20,0.82)' : `rgba(0,0,0,${primary ? 0.82 : 0.7})`,
      stroke: primary ? accent : TEXT, alpha: hov ? 0.95 : primary ? 0.8 : 0.5, width: primary ? 2 : 1.6,
    });
    this.text(label, x + w / 2, y + h / 2 + 1, { size: h > 40 ? 23 : 19, font: 'display', alpha: hov ? 1 : 0.92, color: primary ? accent : TEXT, shadow: false });
    this.buttons.push({ x, y: y + this.oy, w, h, action });
  }

  star(x, y, r, filled, color, alpha = 1) {
    const ctx = this.ctx, seed = x * 0.3 + y;
    const simg = this.A.get(filled ? 'ui_star_full' : 'ui_star_empty');
    if (simg) {
      // the lit / unlit look is baked into the Blender sprites; no runtime glow
      const s = r * 2.6, prev = ctx.globalAlpha;
      ctx.globalAlpha = prev * alpha;
      ctx.drawImage(simg, x - s / 2, y - s / 2, s, s);
      ctx.globalAlpha = prev;
      return;
    }
    ctx.beginPath();
    for (let i = 0; i < 10; i++) {
      const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = (i % 2 ? r * 0.45 : r) * (1 + (hash(seed + i) - 0.5) * 0.12);
      ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
    }
    ctx.closePath();
    ctx.lineJoin = 'round';
    if (filled) { ctx.fillStyle = rgba(color, 0.95 * alpha); ctx.fill(); }
    ctx.strokeStyle = rgba(filled ? color : TEXT, (filled ? 0.9 : 0.45) * alpha); ctx.lineWidth = 1.6; ctx.stroke();
  }

  iconButton(kind, x, y, r, action, muted) {
    const ctx = this.ctx;
    const hov = this.isHover(x - r, y - r, r * 2, r * 2);
    const bg = this.A.get(hov ? 'ui_icon_bg_hover' : 'ui_icon_bg');
    const glyphKey = kind === 'pause' ? 'ui_icon_pause' : kind === 'fullscreen' ? (muted ? 'ui_icon_fullscreen_exit' : 'ui_icon_fullscreen') : (muted ? 'ui_icon_sound_off' : 'ui_icon_sound_on');
    const gimg = this.A.get(glyphKey);
    if (bg && gimg) {
      const s = r * 2.5;
      ctx.drawImage(bg, x - s / 2, y - s / 2, s, s);
      ctx.drawImage(gimg, x - s / 2, y - s / 2, s, s);
      this.buttons.push({ x: x - r - 6, y: y - r - 6 + this.oy, w: r * 2 + 12, h: r * 2 + 12, action: kind });
      return;
    }
    this.inkCircle(x, y, r, x * 0.7 + y, { fill: hov ? 'rgba(20,20,20,0.75)' : 'rgba(0,0,0,0.55)', alpha: hov ? 0.9 : 0.55 });
    ctx.strokeStyle = rgba(TEXT, 0.88); ctx.fillStyle = rgba(TEXT, 0.88); ctx.lineWidth = 2; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath();
    if (kind === 'pause') {
      ctx.moveTo(x - 4.5, y - 7); ctx.lineTo(x - 4, y + 7); ctx.moveTo(x + 4, y - 7.5); ctx.lineTo(x + 4.5, y + 7);
      ctx.stroke();
    } else if (kind === 'fullscreen') {
      const d = muted ? -1 : 1, q = 7, e = 4; // `muted` doubles as "is fullscreen"
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        const cx = x + sx * q, cy = y + sy * q;
        ctx.moveTo(cx - sx * e * d, cy); ctx.lineTo(cx, cy); ctx.lineTo(cx, cy - sy * e * d);
      }
      ctx.stroke();
    } else {
      // speaker: a little filled horn
      ctx.moveTo(x - 9, y - 3); ctx.lineTo(x - 5, y - 3.5); ctx.lineTo(x + 1, y - 8.5); ctx.lineTo(x + 0.5, y + 8.5); ctx.lineTo(x - 5, y + 3.5); ctx.lineTo(x - 9, y + 3); ctx.closePath();
      ctx.fill();
      ctx.beginPath();
      if (muted) { ctx.moveTo(x + 5, y - 4); ctx.lineTo(x + 11, y + 4); ctx.moveTo(x + 11, y - 4); ctx.lineTo(x + 5, y + 4); }
      else { ctx.moveTo(x + 5, y - 4); ctx.quadraticCurveTo(x + 9, y, x + 5, y + 4); ctx.moveTo(x + 8, y - 7.5); ctx.quadraticCurveTo(x + 14, y, x + 8, y + 7.5); }
      ctx.stroke();
    }
    ctx.lineCap = 'butt';
    this.buttons.push({ x: x - r - 6, y: y - r - 6 + this.oy, w: r * 2 + 12, h: r * 2 + 12, action: kind });
  }

  // ------------------------------------------------------------ screens
  drawLoading(p) {
    // no text: just a vine-thin progress line (glyph atlases are still loading)
    const ctx = this.ctx;
    ctx.fillStyle = '#000'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    this.line(540, 360, 740, 360, TEXT, 0.15, 2);
    if (p > 0.01) this.line(540, 360, 540 + 200 * p, 360, TEXT, 0.7, 2.4);
  }

  drawLogo(cx, cy, w, alpha = 1) {
    const logo = this.A.get('logo');
    const ctx = this.ctx;
    if (!logo) { this.text('Mosswing', cx, cy, { size: 96, font: 'display', alpha }); return; }
    const h = w * (logo.height / logo.width);
    ctx.globalAlpha = alpha;
    ctx.drawImage(logo, cx - w / 2, cy - h / 2, w, h);
    ctx.globalAlpha = 1;
  }

  drawTitle(t, pal, muted, fs = false) {
    const k = Math.min(1, Math.max(0, (t - 0.4) / 2.4)), a = k * k * (3 - 2 * k);
    // a soft pool of light behind the black silhouette wordmark, then the wordmark settles in
    const pool = this.A.get('ui_glow_pool');
    if (pool) { this.ctx.globalAlpha = 0.85 * a; this.ctx.drawImage(pool, 640 - 620, 300 - 210, 1240, 420); this.ctx.globalAlpha = 1; }
    this.drawLogo(640, 300 + (1 - a) * 14, 760, a);
    const pulse = 0.7 + 0.3 * Math.sin(t * 2.4);
    this.ctx.globalAlpha = a;
    if (!this.nine('btn', 520, 512, 240, 72, 48, 30)) this.inkRect(530, 518, 220, 58, 22, 41, { fill: 'rgba(0,0,0,0.72)', alpha: 0.45 * pulse });
    this.ctx.globalAlpha = 1;
    this.text('Tap to start', 640, 548, { size: 30, font: 'display', alpha: (0.88 + 0.12 * Math.sin(t * 2.4)) * a, shadow: false });
    this.iconButton('mute', this.right - 44, 44, 20, 'mute', muted);
    // phones/app are already fullscreen: only offer the toggle on a desktop browser
    if (!IS_TOUCH) this.iconButton('fullscreen', this.right - 96, 44, 20, 'fullscreen', fs);
  }

  /** A found secret / cheat: a little label card at the bottom of the screen. */
  drawSecretToast(text, t, label = 'Secret found') {
    const a = Math.min(1, t / 0.4) * Math.min(1, Math.max(0, (4.5 - t) / 0.8));
    if (a <= 0) return;
    const ctx = this.ctx;
    const w = Math.max(300, measure(text, 24 * 0.94) + 70), h = 74, x = 640 - w / 2, y = 604 + (1 - Math.min(1, t / 0.4)) * 16;
    ctx.globalAlpha = a;
    if (!this.nine('toast', x - 16, y - 12, w + 32, h + 24, 56, 30)) this.inkRect(x, y, w, h, 16, 7, { fill: 'rgba(0,0,0,0.86)', stroke: GOLD, alpha: 0.55 });
    this.text(label, 640, y + 22, { size: 17, font: 'display', color: GOLD, alpha: 0.95, shadow: false });
    this.text(text, 640, y + 50, { size: 24, alpha: 0.95, shadow: false });
    ctx.globalAlpha = 1;
  }

  drawSelect(t, levels, save, assets, sel, muted, extra = {}) {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(0,0,0,0.42)'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    this.text('Choose a level', 640, 108, { size: 44, font: 'display', alpha: 0.95 });
    // cards shrink to fit however many levels there are (3 → 330 wide, 5 → ~220 wide)
    const N = levels.length, gap = N > 3 ? 22 : 40;
    const cw = Math.min(330, (1200 - gap * (N - 1)) / N), ch = N > 3 ? 340 : 380, ks = cw / 330;
    const x0 = 640 - (cw * N + gap * (N - 1)) / 2;
    levels.forEach((L, i) => {
      const x = x0 + i * (cw + gap), y = 178;
      const hov = this.isHover(x, y, cw, ch) || sel === i;
      // preview window into the level
      ctx.save();
      ctx.beginPath(); ctx.roundRect(x, y, cw, ch, 16); ctx.clip();
      // pre-composed thumbnail of the level (assets/ui/card_<key>.webp)
      const card = assets.get(`card_${L.key}`);
      const k = Math.max(cw / card.width, ch / card.height) * (hov ? 1.05 : 1);
      ctx.globalAlpha = hov ? 1 : 0.85;
      ctx.drawImage(card, x + cw / 2 - (card.width * k) / 2, y + ch / 2 - (card.height * k) / 2, card.width * k, card.height * k);
      const g = ctx.createLinearGradient(0, y + ch * 0.4, 0, y + ch);
      g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,0.92)');
      ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(x, y, cw, ch);
      ctx.restore();
      if (!this.nine(hov ? 'card_frame_hi' : 'card_frame', x - 22, y - 22, cw + 44, ch + 44, 72, 52))
        this.inkRect(x, y, cw, ch, 16, i * 13 + 5, { stroke: hov ? L.palette.rim : TEXT, alpha: hov ? 0.85 : 0.35, width: hov ? 2.2 : 1.6 });
      const fy = (v) => y + ch - (380 - v);   // keep the text block anchored to the card bottom
      this.text(`Level ${i + 1}`, x + cw / 2, fy(236), { size: 20, alpha: 0.9 });
      this.text(L.name, x + cw / 2, fy(274), { size: Math.min(36, 30 * ks + 6), font: 'display' });
      const best = save.levels[L.id];
      for (let s = 0; s < 3; s++) this.star(x + cw / 2 - 32 + s * 32, fy(318), 12, best && best.stars > s, L.palette.rim);
      this.text(best ? (N > 3 ? `${best.saved} saved, ${fmtTime(best.time)}` : `Best: ${best.saved} saved in ${fmtTime(best.time)}`) : 'Not played yet', x + cw / 2, fy(352), { size: 19, alpha: 0.75 });
      this.buttons.push({ x, y, w: cw, h: ch, action: `level:${i}` });
    });
    this.button('Back', this.left + 36, 30, 120, 44, 'title');
    this.iconButton('mute', this.right - 44, 52, 20, 'mute', muted);
    this.text('Tap a level to play', 640, 600, { size: 19, alpha: 0.55 });
    // little cheat box opener: a hand-drawn key
    const kx = this.right - 46, ky = 662;
    const kbg = this.A.get('ui_icon_bg'), kic = this.A.get('ui_icon_key');
    if (kbg && kic) { ctx.drawImage(kbg, kx - 25, ky - 25, 50, 50); ctx.drawImage(kic, kx - 25, ky - 25, 50, 50); }
    else {
      this.inkCircle(kx, ky, 20, 31, { fill: 'rgba(0,0,0,0.5)', alpha: 0.4 });
      ctx.strokeStyle = rgba(TEXT, 0.6); ctx.lineWidth = 2; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.arc(kx - 5, ky, 5, 0, TAU); ctx.moveTo(kx, ky); ctx.lineTo(kx + 10, ky); ctx.moveTo(kx + 7, ky); ctx.lineTo(kx + 7, ky + 5); ctx.moveTo(kx + 10, ky); ctx.lineTo(kx + 10, ky + 4); ctx.stroke();
      ctx.lineCap = 'butt';
    }
    this.buttons.push({ x: kx - 26, y: ky - 26, w: 52, h: 52, action: 'codes' });
    if (extra.total) this.text(`Secrets: ${extra.secrets} of ${extra.total}`, this.right - 80, 662, { size: 19, align: 'right', alpha: extra.secrets ? 0.85 : 0.5, color: GOLD });
    if (extra.cheats) this.text(extra.cheats, 640, 690, { size: 17, alpha: 0.7, color: GOLD });
    if (extra.gold) {
      // the golden jelly: tap to wear it
      const img = this.A.get('hero_0'), x = this.left + 66, y = 662, on = extra.skin === 'gold';
      ctx.save();
      this.inkCircle(x, y, 26, 17, { fill: on ? 'rgba(255,200,100,0.2)' : 'rgba(0,0,0,0.45)', stroke: GOLD, alpha: on ? 0.85 : 0.4 });
      ctx.globalAlpha = on ? 1 : 0.6;
      ctx.drawImage(img, x - 24, y - 24, 48, 48);
      if (on) { ctx.globalCompositeOperation = 'color'; ctx.fillStyle = 'rgba(217,162,58,0.7)'; ctx.beginPath(); ctx.arc(x, y, 18, 0, TAU); ctx.fill(); }
      ctx.restore();
      this.text(on ? 'Golden jelly' : 'Tap for gold', x + 38, y + 1, { size: 18, align: 'left', alpha: 0.75, color: GOLD });
      this.buttons.push({ x: x - 30, y: y - 30, w: 60, h: 60, action: 'skin' });
    }
  }

  drawHUD(game, muted, debugFps) {
    const ctx = this.ctx, pal = game.level.palette;
    const n = game.aliveCount();
    const L0 = this.left;
    // flock count: the jelly and a big hand-printed number
    const hero = this.A.get('hero_0');
    ctx.drawImage(hero, L0 + 20, 10, 66, 66);
    this.text(`× ${n}`, L0 + 88, 44, { size: 40, font: 'display', align: 'left' });
    // effects with countdown rings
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
      ctx.strokeStyle = rgba(TEXT, 0.15); ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(ex, 45, r + 5, 0, TAU); ctx.stroke();
      ctx.strokeStyle = rgba(ORB_COLORS[k], 0.95);
      ctx.beginPath(); ctx.arc(ex, 45, r + 5, -Math.PI / 2, -Math.PI / 2 + TAU * (v / FX_DUR[k])); ctx.stroke();
      ex += 54;
    }
    // progress thread: lanterns and the gate
    const Lv = game.level, px0 = 470, px1 = 810, py = 32;
    const prog = Math.min(1, (game.camX + VIEW_W / 2) / Lv.length);
    this.drawThread(game, px0, px1, py, prog, pal, 1);

    this.iconButton('pause', this.right - 44, 44, 20, 'pause');
    this.iconButton('mute', this.right - 96, 44, 20, 'mute', muted);

    // level intro card
    if (game.stats.time < 4 && game.stats.retries === 0 && n > 0) {
      const t = game.stats.time, a = Math.min(1, t / 0.8) * Math.min(1, (4 - t) / 1.2);
      this.text(`Level ${game.level.id}`, 640, 132, { size: 26, alpha: 0.85 * a });
      this.text(game.level.name, 640, 180, { size: 64, font: 'display', alpha: 0.95 * a });
    }
    // flock lost
    if (n === 0 && !game.completing) {
      const a = Math.min(1, game.overTimer / 0.6);
      this.text('Your flock is lost', 640, 326, { size: 52, font: 'display', alpha: 0.95 * a });
      this.text('Back to the last lantern…', 640, 380, { size: 24, alpha: 0.7 * a });
    }
    if (debugFps != null) {
      this.text(`${debugFps.toFixed(0)} fps   bodies ${window.Matter.Composite.allBodies(game.world).length}   x ${Math.round(game.camX)}`, L0 + 30, 96, { size: 16, align: 'left', alpha: 0.8 });
    }
  }

  /** Level progress: a Blender vine with lantern beads, the gate ring and "you". */
  drawThread(game, px0, px1, py, prog, pal, k = 1) {
    const ctx = this.ctx, Lv = game.level;
    const vine = this.A.get('ui_thread');
    if (vine) {
      ctx.drawImage(vine, px0 - 10, py - 18 * k, px1 - px0 + 20, 36 * k);
    } else {
      this.line(px0, py, px1, py, TEXT, 0.25, 2.2);
      this.line(px0, py, px0 + (px1 - px0) * prog, py, pal.rim, 0.75, 2.6);
    }
    const bead = (key, x, s, fb) => { const im = this.A.get(key); if (im) ctx.drawImage(im, x - s / 2, py - s / 2, s, s); else fb(); };
    for (const c of game.checkpoints) {
      const x = px0 + (px1 - px0) * (c.x / Lv.length);
      bead(c.lit ? 'ui_bead_lit' : 'ui_bead_off', x, 24 * k, () => {
        ctx.fillStyle = rgba(c.lit ? (pal.lantern || pal.accent) : TEXT, c.lit ? 0.95 : 0.4);
        ctx.beginPath(); ctx.arc(x, py, 3.4 * k, 0, TAU); ctx.fill();
      });
    }
    const gx = px0 + (px1 - px0) * (game.gate.x / Lv.length);
    bead('ui_bead_gate', gx, 30 * k, () => this.inkCircle(gx, py, 6 * k, 3, { stroke: pal.rim, alpha: 0.85, width: 1.8 }));
    const yx = px0 + (px1 - px0) * prog;
    bead('ui_bead_you', yx, 34 * k, () => { ctx.fillStyle = rgba(TEXT, 1); ctx.beginPath(); ctx.arc(yx, py, 4.5 * k, 0, TAU); ctx.fill(); });
  }

  drawPause(pal, sound, quality = 'auto') {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(0,0,0,0.62)'; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    // the jelly dozing on a root swing (Blender illustration) on the left, buttons on the right
    const art = this.A.get('ui_pause_art');
    const bx = art ? 700 : 510;
    if (art) {
      const pool = this.A.get('ui_glow_pool');
      if (pool) { ctx.globalAlpha = 0.35; ctx.drawImage(pool, 60, 250, 640, 300); ctx.globalAlpha = 1; }
      ctx.drawImage(art, 20, 120, 900, 500);
    }
    this.text('Paused', bx + 130, 190, { size: 60, font: 'display' });
    this.button('Resume', bx, 260, 260, 52, 'resume', { primary: true, accent: pal.rim });
    this.button('Back to lantern', bx, 324, 260, 48, 'retry');
    this.button('Restart level', bx, 384, 260, 48, 'restart');
    this.button('Level select', bx, 444, 260, 48, 'levels');
    const vol = sound.muted ? 'off' : sound.volume > 0.8 ? 'loud' : sound.volume > 0.5 ? 'medium' : 'quiet';
    this.button(`Sound: ${vol}`, bx - 40, 514, 166, 44, 'volume');
    const qn = { auto: 'auto', 2: 'high', 1: 'medium', 0: 'low' }[quality];
    this.button(`Quality: ${qn}`, bx + 134, 514, 166, 44, 'quality');
  }

  drawResult(t, level, res, best, isLast) {
    const ctx = this.ctx, pal = level.palette;
    const a = Math.min(1, t / 0.8);
    ctx.fillStyle = `rgba(0,0,0,${0.5 * a})`; ctx.fillRect(this.left, 0, VIEW_W, VIEW_H);
    ctx.globalAlpha = a;
    this.panel(390, 122, 500, 486, 0.72);
    this.text(level.name, 640, 178, { size: 44, font: 'display' });
    this.text('Your flock made it home', 640, 220, { size: 22, alpha: 0.75 });
    for (let s = 0; s < 3; s++) {
      const k = Math.min(1, Math.max(0, (t - 0.5 - s * 0.35) * 3));
      this.star(576 + s * 64, 282, 22 * (0.7 + 0.3 * k), s < res.stars && k > 0, pal.rim, Math.max(0.3, k));
    }
    const col = (x, v, label, al = 1) => {
      this.text(v, x, 362, { size: 44, font: 'display', alpha: al });
      this.text(label, x, 398, { size: 19, alpha: 0.6 });
    };
    col(526, `${res.saved}`, 'saved');
    col(640, `${res.max}`, 'collected', 0.8);
    col(754, fmtTime(res.time), 'time', 0.8);
    if (res.glimmerTotal) this.text(`Glimmers: ${res.glimmers} of ${res.glimmerTotal}`, 640, 434, { size: 20, alpha: 0.8, color: pal.accent });
    if (res.full) this.text('Nobody left behind. The gate turns gold.', 640, 96, { size: 24, alpha: 0.9 * Math.min(1, t / 1.5), color: GOLD });
    const next = level.stars.find((s) => res.saved < s);
    this.text(next ? `Save ${next} to earn the next star` : best && best.isNew ? 'New best!' : 'All stars earned', 640, 466, { size: 21, alpha: 0.75 });
    const bw = 140, by = 516;
    this.button('Retry', 414, by, bw, 48, 'restart');
    this.button('Levels', 570, by, bw, 48, 'levels');
    if (!isLast) this.button('Next', 726, by, bw, 48, 'next', { primary: true, accent: pal.rim });
    else this.button('Title', 726, by, bw, 48, 'title', { primary: true, accent: pal.rim });
    ctx.globalAlpha = 1;
  }
}
