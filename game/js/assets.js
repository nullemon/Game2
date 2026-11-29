// Asset loader. Every image is optional: a missing file is replaced by a
// procedural canvas of the same native size, so sprite metrics stay valid.

export const LEVEL_KEYS = ['amber', 'mire', 'rose', 'deep', 'storm'];
const SPRITES = [
  'grass_strip', 'thornwheel', 'boulder', 'crate', 'log', 'stone',
  'flytrap_open', 'flytrap_shut', 'gate', 'lantern',
  'orb_clone', 'orb_grow', 'orb_shrink', 'orb_fast', 'orb_slow',
  'decor_tree_a', 'decor_tree_b', 'decor_tree_c', 'decor_tree_d',
  'decor_fern', 'decor_mushroom', 'decor_vine', 'vent',
];
// Optional sprites: no fallback here (the renderer draws procedural ones).
const OPTIONAL = ['occluder_a', 'occluder_b', 'occluder_c', 'occluder_d', 'occluder_e', 'occluder_f', 'hang_a', 'hang_b', 'hang_c',
  ...['amber', 'mire', 'rose', 'deep', 'storm'].flatMap((k) => ['a', 'b', 'c'].map((c) => `decor_${k}_${c}`))];

// Native sprite metrics (binding contract with the art).
export const SPR = {
  hero: { size: 192, r: 56 },
  thornwheel: { size: 384, r: 168 },
  boulder: { size: 256, r: 118 },
  crate: { size: 192, side: 176 },
  log: { w: 768, h: 128, bw: 740, bh: 96 },
  stone: { size: 256, block: 240 },
  flytrap: { size: 256, ax: 128, ay: 250, mx: 128, my: 110, r: 60 },
  gate: { w: 384, h: 512, px: 192, py: 250 },
  lantern: { w: 128, h: 256, lx: 64, ly: 48 },
  orb: { size: 160, r: 60 },
};

export const ORB_COLORS = {
  clone: '#ffd88a', grow: '#9ff09a', shrink: '#c3a3ff', fast: '#8fe8ff', slow: '#ff9fbf',
};

const VIEW_H_PX = 720;
let filterOK = null;
function canvasFilterWorks() {
  if (filterOK !== null) return filterOK;
  try {
    const c = document.createElement('canvas'); c.width = c.height = 8;
    const g = c.getContext('2d');
    filterOK = 'filter' in g && (g.filter = 'blur(2px)', g.filter === 'blur(2px)');
  } catch (e) { filterOK = false; }
  return filterOK;
}

// Scale a layer to view height and blur it. Wrapping layers are padded with their
// own opposite edge first so the blur doesn't open a seam where the strip repeats.
function blurLayer(img, radius, wrap) {
  const k = wrap ? VIEW_H_PX / img.height : Math.min(1, 1280 * 1.5 / img.width);
  const w = Math.round(img.width * k), h = Math.round(img.height * k);
  const r = wrap ? radius : radius / k * (VIEW_H_PX / img.height) * k; // sky is drawn ~view size
  const pad = Math.ceil(r * 3) + 2;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d');
  const tmp = document.createElement('canvas');
  tmp.width = w + pad * 2; tmp.height = h;
  const t = tmp.getContext('2d');
  t.drawImage(img, pad, 0, w, h);
  if (wrap) { t.drawImage(img, pad - w, 0, w, h); t.drawImage(img, pad + w, 0, w, h); }
  else { t.drawImage(img, pad - 1, 0, 1, h, 0, 0, pad, h); t.drawImage(img, img.width - 1, 0, 1, img.height, pad + w, 0, pad, h); }
  if (r > 0.05 && canvasFilterWorks()) {
    g.filter = `blur(${r}px)`;
    g.drawImage(tmp, -pad, 0);
    g.filter = 'none';
  } else if (r > 0.05) {
    // fallback blur: downsample then upsample with smoothing
    const d = Math.max(1, r * 0.9);
    const s = document.createElement('canvas');
    s.width = Math.ceil(tmp.width / d); s.height = Math.ceil(h / d);
    const sg = s.getContext('2d'); sg.imageSmoothingQuality = 'high';
    sg.drawImage(tmp, 0, 0, s.width, s.height);
    g.imageSmoothingQuality = 'high';
    g.drawImage(s, 0, 0, s.width, s.height, -pad, 0, tmp.width, h);
  } else g.drawImage(tmp, -pad, 0);
  c.__dof = true;
  return c;
}

// Wide panoramas are cut into tiles no wider than this: many phone GPUs cannot
// hold a single 6800-px-wide texture, and smaller tiles upload/evict gracefully.
const TILE_W = 2048;

/** Scale a wrapping layer to view height, depth-blur it, and cut it into tiles.
 *  Returns { tiled: true, width, height, tiles: [{ c, x, w }] }. */
function blurLayerTiled(img, radius) {
  const k = VIEW_H_PX / img.height;
  const W = Math.round(img.width * k), H = VIEW_H_PX;
  const pad = Math.ceil(radius * 3) + 2;
  const tiles = [];
  for (let x0 = 0; x0 < W; x0 += TILE_W) {
    const w = Math.min(TILE_W, W - x0);
    const tmp = document.createElement('canvas');
    tmp.width = w + pad * 2; tmp.height = H;
    const t = tmp.getContext('2d');
    // the strip wraps, so neighbours across the seam come from the other end
    for (const off of [-W, 0, W]) t.drawImage(img, -x0 + pad + off, 0, W, H);
    const c = document.createElement('canvas');
    c.width = w; c.height = H;
    const g = c.getContext('2d');
    if (radius > 0.05 && canvasFilterWorks()) { g.filter = `blur(${radius}px)`; g.drawImage(tmp, -pad, 0); g.filter = 'none'; }
    else g.drawImage(tmp, -pad, 0);
    tiles.push({ c, x: x0, w });
  }
  return { tiled: true, __dof: true, width: W, height: H, tiles };
}

/** Draw a (possibly tiled) layer into the rect (dx, dy, dw, dh). */
export function drawLayer(ctx, layer, dx, dy, dw, dh) {
  if (!layer.tiled) { ctx.drawImage(layer, dx, dy, dw, dh); return; }
  const s = dw / layer.width;
  for (const t of layer.tiles) {
    const x = dx + t.x * s, w = t.w * s;
    if (x + w < -2 || x > 1900) continue; // view is at most 1840 logical px wide
    ctx.drawImage(t.c, x, dy, w + 0.6, dh);
  }
}

function loadImage(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}

// Small deterministic RNG.
export function rng(seed) {
  let s = (seed >>> 0) || 1;
  return () => {
    s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0;
    return s / 4294967296;
  };
}

export class Assets {
  constructor() {
    this.img = {};
    this.missing = [];
    this.palettes = {};
  }

  async load(palettes, onProgress) {
    this.palettes = palettes;
    const jobs = [];
    const add = (key, path) => jobs.push([key, path]);
    // Backgrounds are NOT loaded here: each level's panorama is loaded on demand
    // (ensureLevel) and released when another level is entered. Only small card
    // thumbnails for the level list are loaded up front.
    for (const k of LEVEL_KEYS) add(`card_${k}`, [`assets/ui/card_${k}.webp`, `assets/bg/${k}_sky.webp`]);
    add('rock', 'assets/tex/rock.png');
    for (let i = 0; i < 8; i++) add(`hero_${i}`, `assets/sprites/hero_${i}.png`);
    for (const s of SPRITES) add(s, `assets/sprites/${s}.png`);
    for (const s of OPTIONAL) add(s, `assets/sprites/${s}.png`);
    add('logo', 'assets/ui/logo.png');
    // Blender-rendered UI kit (blender/ui_art.py)
    for (const k of ['btn', 'btn_hover', 'btn_primary', 'panel', 'card_frame', 'card_frame_hi', 'toast', 'icon_bg', 'icon_bg_hover',
      'icon_sound_on', 'icon_sound_off', 'icon_pause', 'icon_fullscreen', 'icon_fullscreen_exit', 'icon_key', 'icon_back',
      'star_full', 'star_empty', 'thread', 'bead_lit', 'bead_off', 'bead_gate', 'bead_you', 'deck_pad', 'deck_pad_lit', 'glow_pool', 'pause_art']) add(`ui_${k}`, `assets/ui/${k}.png`);
    let done = 0;
    await Promise.all(jobs.map(async ([key, paths]) => {
      let im = null;
      for (const p of [].concat(paths)) { im = await loadImage(p); if (im) break; }
      if (im) this.img[key] = im; else this.missing.push([].concat(paths)[0]);
      done++;
      if (onProgress) onProgress(done / jobs.length);
    }));
    this.makeFallbacks();
  }

  /** Load, depth-blur and tile one level's backdrop; keeps at most `keep` levels resident. */
  async ensureLevel(k, keep = ['amber']) {
    this.levelsLoaded = this.levelsLoaded || new Map();
    const t = performance.now();
    if (!this.levelsLoaded.has(k)) {
      const p = (async () => {
        const L = ['sky', 'far', 'mid', 'near'];
        const ims = await Promise.all(L.map(async (l) => (await loadImage(`assets/bg/${k}_${l}.webp`)) || loadImage(`assets/bg/${k}_${l}.png`)));
        const fg = (await loadImage(`assets/fg/${k}_front.webp`)) || (await loadImage(`assets/fg/${k}_front.png`));
        const pal = this.palettes[k] || {};
        const DOF = { sky: 3.2, far: 2.4, mid: 1.3, near: 0.6 }; // blur radius in view pixels
        L.forEach((l, i) => {
          let im = ims[i];
          if (!im) im = l === 'sky' ? fbSky(pal) : fbHills(pal, i - 1, k.length * 31 + (i - 1) * 7);
          this.img[`bg_${k}_${l}`] = l === 'sky' ? blurLayer(im, DOF.sky, false) : blurLayerTiled(im, DOF[l]);
        });
        this.img[`fg_${k}`] = fg || fbFront(k.length * 13);
      })();
      this.levelsLoaded.set(k, p);
    }
    await this.levelsLoaded.get(k);
    // release other levels' panoramas (decoded backdrops are the biggest memory cost)
    for (const other of [...this.levelsLoaded.keys()]) {
      if (other === k || keep.includes(other)) continue;
      for (const l of ['sky', 'far', 'mid', 'near']) delete this.img[`bg_${other}_${l}`];
      delete this.img[`fg_${other}`];
      this.levelsLoaded.delete(other);
    }
    return performance.now() - t;
  }

  get(key) { return this.img[key]; }

  makeFallbacks() {
    const I = this.img;
    for (const k of LEVEL_KEYS) if (!I[`card_${k}`]) I[`card_${k}`] = fbSky(this.palettes[k] || {});
    if (!I.rock) I.rock = fbRock();
    for (let i = 0; i < 8; i++) if (!I[`hero_${i}`]) I[`hero_${i}`] = fbHero(i);
    const fb = {
      grass_strip: fbGrass, thornwheel: fbThornwheel, boulder: fbBoulder, crate: fbCrate,
      log: fbLog, stone: fbStone, flytrap_open: () => fbFlytrap(false), flytrap_shut: () => fbFlytrap(true),
      gate: fbGate, lantern: fbLantern,
      orb_clone: () => fbOrb('clone'), orb_grow: () => fbOrb('grow'), orb_shrink: () => fbOrb('shrink'),
      orb_fast: () => fbOrb('fast'), orb_slow: () => fbOrb('slow'),
      decor_tree_a: () => fbTree(1, 300, 520), decor_tree_b: () => fbTree(2, 260, 440),
      decor_tree_c: () => fbTree(3, 360, 600), decor_tree_d: () => fbTree(4, 200, 340),
      decor_fern: fbFern, decor_mushroom: fbMushroom, decor_vine: fbVine, vent: fbVent,
    };
    for (const [k, f] of Object.entries(fb)) if (!I[k]) I[k] = f();
  }
}

// ---------------------------------------------------------------- fallbacks
const SIL = '#0c0a09';

function fbSky(pal) {
  const c = canvas(480, 270), g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 270);
  const [a, b] = pal.sky || ['#3a2a28', '#d98c55'];
  gr.addColorStop(0, a); gr.addColorStop(1, b);
  g.fillStyle = gr; g.fillRect(0, 0, 480, 270);
  const sun = g.createRadialGradient(330, 170, 0, 330, 170, 160);
  sun.addColorStop(0, 'rgba(255,240,210,0.55)'); sun.addColorStop(1, 'rgba(255,240,210,0)');
  g.fillStyle = sun; g.fillRect(0, 0, 480, 270);
  return c;
}

function fbHills(pal, layer, seed) {
  const W = 1280, H = 540, c = canvas(W, H), g = c.getContext('2d');
  const r = rng(seed);
  const ph = [r() * 6, r() * 6, r() * 6];
  const base = [300, 350, 400][layer];
  const amp = [40, 55, 70][layer];
  const alpha = [0.35, 0.55, 0.8][layer];
  g.fillStyle = SIL; g.globalAlpha = alpha;
  g.beginPath(); g.moveTo(0, H);
  for (let x = 0; x <= W; x += 8) {
    const t = (x / W) * Math.PI * 2;
    const y = base - amp * (0.6 * Math.sin(t * 2 + ph[0]) + 0.3 * Math.sin(t * 5 + ph[1]) + 0.15 * Math.sin(t * 11 + ph[2]));
    g.lineTo(x, y);
  }
  g.lineTo(W, H); g.closePath(); g.fill();
  // trees
  const n = [14, 9, 6][layer];
  for (let i = 0; i < n; i++) {
    const x = ((i + r() * 0.6) / n) * W;
    const h = (60 + r() * 90) * (1 + layer * 0.4);
    const w = 3 + layer * 2;
    g.fillRect(x - w / 2, base - h, w, h + 60);
    g.beginPath(); g.ellipse(x, base - h, 12 + layer * 10, 30 + layer * 14, 0, 0, Math.PI * 2); g.fill();
  }
  if (pal.fog) {
    g.globalAlpha = 0.18 - layer * 0.05; g.globalCompositeOperation = 'source-atop';
    g.fillStyle = pal.fog; g.fillRect(0, 0, W, H);
  }
  return c;
}

function fbFront(seed) {
  const W = 1280, H = 210, c = canvas(W, H), g = c.getContext('2d');
  const r = rng(seed);
  g.fillStyle = '#050404';
  g.fillRect(0, H - 30, W, 30);
  for (let i = 0; i < 260; i++) {
    const x = r() * W, h = 20 + r() * r() * 150, lean = (r() - 0.5) * 30;
    g.beginPath(); g.moveTo(x - 4, H); g.quadraticCurveTo(x + lean * 0.3, H - h * 0.6, x + lean, H - h);
    g.quadraticCurveTo(x + lean * 0.3 + 3, H - h * 0.6, x + 4, H); g.fill();
    if (x < 30) { g.save(); g.translate(W, 0); g.beginPath(); g.moveTo(x - 4, H); g.quadraticCurveTo(x + lean * 0.3, H - h * 0.6, x + lean, H - h); g.quadraticCurveTo(x + lean * 0.3 + 3, H - h * 0.6, x + 4, H); g.fill(); g.restore(); }
  }
  return c;
}

function fbRock() {
  const S = 256, c = canvas(S, S), g = c.getContext('2d');
  g.fillStyle = '#0e0c0b'; g.fillRect(0, 0, S, S);
  const r = rng(77);
  for (let i = 0; i < 900; i++) {
    const x = r() * S, y = r() * S, s = 1 + r() * 6;
    g.fillStyle = r() < 0.5 ? 'rgba(40,34,28,0.25)' : 'rgba(0,0,0,0.35)';
    for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) { g.beginPath(); g.arc(x + dx, y + dy, s, 0, 7); g.fill(); }
  }
  return c;
}

function fbGrass() {
  const W = 1024, H = 128, c = canvas(W, H), g = c.getContext('2d');
  const r = rng(5);
  g.fillStyle = '#0d0b09';
  g.fillRect(0, H - 18, W, 18);
  for (let i = 0; i < 700; i++) {
    const x = r() * W, h = 10 + r() * r() * 100, lean = (r() - 0.5) * 18;
    const draw = (ox) => { g.beginPath(); g.moveTo(ox + x - 2.5, H - 14); g.quadraticCurveTo(ox + x + lean * 0.4, H - 14 - h * 0.6, ox + x + lean, H - 14 - h); g.quadraticCurveTo(ox + x + lean * 0.4 + 1.5, H - 14 - h * 0.6, ox + x + 2.5, H - 14); g.fill(); };
    draw(0); if (x < 30) draw(W); if (x > W - 30) draw(-W);
  }
  return c;
}

function fbHero(frame) {
  // Seed-pod creature with a samara propeller; frames 0..7 = one propeller half-turn.
  const S = 192, c = canvas(S, S), g = c.getContext('2d');
  const cx = 96, cy = 100, R = 56;
  // propeller (behind body top)
  const a = (frame / 8) * Math.PI;
  g.save(); g.translate(cx, cy - R + 4);
  g.fillStyle = '#2f5a52'; g.strokeStyle = '#7fb8a0'; g.lineWidth = 1.5;
  for (const s of [1, -1]) {
    const w = Math.cos(a) * 48 * s;
    g.beginPath(); g.moveTo(0, 0);
    g.quadraticCurveTo(w * 0.5, -18, w, -10 - Math.abs(Math.sin(a)) * 6);
    g.quadraticCurveTo(w * 0.6, -2, 0, 0); g.fill(); g.stroke();
  }
  g.fillStyle = '#1d3a34'; g.beginPath(); g.arc(0, 0, 6, 0, 7); g.fill();
  g.restore();
  // body
  const gr = g.createRadialGradient(cx - 8, cy + 10, 6, cx, cy, R);
  gr.addColorStop(0, '#ffcf7a'); gr.addColorStop(0.35, '#c58a4a'); gr.addColorStop(0.7, '#2f6a66'); gr.addColorStop(1, '#173a3c');
  g.fillStyle = gr; g.beginPath(); g.arc(cx, cy, R, 0, 7); g.fill();
  g.strokeStyle = 'rgba(170,230,210,0.5)'; g.lineWidth = 2; g.beginPath(); g.arc(cx, cy, R - 1, -2.6, -0.6); g.stroke();
  // eyes
  for (const ex of [-18, 16]) {
    g.fillStyle = '#f3ecdc'; g.beginPath(); g.ellipse(cx + ex + 10, cy - 8, 13, 15, 0, 0, 7); g.fill();
    g.fillStyle = '#10201f'; g.beginPath(); g.arc(cx + ex + 14, cy - 6, 7.5, 0, 7); g.fill();
    g.fillStyle = '#fff'; g.beginPath(); g.arc(cx + ex + 16, cy - 10, 2.4, 0, 7); g.fill();
  }
  return c;
}

function fbThornwheel() {
  const S = 384, c = canvas(S, S), g = c.getContext('2d');
  g.translate(192, 192); g.fillStyle = SIL;
  g.beginPath();
  const n = 18;
  for (let i = 0; i < n * 2; i++) {
    const a = (i / (n * 2)) * Math.PI * 2, rr = i % 2 ? 120 : 168;
    g.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
  }
  g.fill();
  g.fillStyle = '#1b1512'; g.beginPath(); g.arc(0, 0, 40, 0, 7); g.fill();
  return c;
}

function fbBoulder() {
  const c = canvas(256, 256), g = c.getContext('2d');
  g.fillStyle = '#151210'; g.beginPath(); g.arc(128, 128, 118, 0, 7); g.fill();
  g.strokeStyle = 'rgba(255,255,255,0.05)'; g.lineWidth = 6;
  g.beginPath(); g.arc(128, 128, 80, 0.5, 2.2); g.stroke();
  return c;
}

function fbCrate() {
  const c = canvas(192, 192), g = c.getContext('2d');
  g.fillStyle = '#17110c'; g.fillRect(8, 8, 176, 176);
  g.strokeStyle = '#2c2117'; g.lineWidth = 10; g.strokeRect(14, 14, 164, 164);
  g.beginPath(); g.moveTo(18, 18); g.lineTo(174, 174); g.moveTo(174, 18); g.lineTo(18, 174); g.stroke();
  return c;
}

function fbLog() {
  const c = canvas(768, 128), g = c.getContext('2d');
  g.fillStyle = '#17120e';
  g.beginPath(); g.roundRect(14, 16, 740, 96, 44); g.fill();
  g.strokeStyle = '#261d15'; g.lineWidth = 3;
  for (let i = 0; i < 5; i++) { g.beginPath(); g.moveTo(60 + i * 30, 40 + i * 8); g.lineTo(700 - i * 40, 40 + i * 8); g.stroke(); }
  return c;
}

function fbStone() {
  const c = canvas(256, 256), g = c.getContext('2d');
  g.fillStyle = '#1a1716'; g.beginPath(); g.roundRect(8, 8, 240, 240, 14); g.fill();
  g.strokeStyle = 'rgba(255,255,255,0.06)'; g.lineWidth = 4; g.strokeRect(30, 30, 196, 196);
  return c;
}

function fbFlytrap(shut) {
  const c = canvas(256, 256), g = c.getContext('2d');
  g.strokeStyle = SIL; g.lineWidth = 10; g.lineCap = 'round';
  g.beginPath(); g.moveTo(128, 250); g.quadraticCurveTo(110, 190, 128, 150); g.stroke();
  g.fillStyle = SIL;
  g.beginPath(); g.ellipse(100, 230, 28, 8, -0.4, 0, 7); g.ellipse(158, 228, 28, 8, 0.4, 0, 7); g.fill();
  g.save(); g.translate(128, 110);
  const open = shut ? 0.08 : 0.75;
  for (const s of [-1, 1]) {
    g.save(); g.rotate(s * open);
    g.beginPath(); g.ellipse(0, -s * 26, 58, 30, 0, s > 0 ? Math.PI : 0, s > 0 ? Math.PI * 2 : Math.PI); g.fill();
    g.fillStyle = '#5a1b1b';
    for (let i = -4; i <= 4; i++) { g.beginPath(); g.moveTo(i * 12 - 4, -s * 2); g.lineTo(i * 12, -s * 14); g.lineTo(i * 12 + 4, -s * 2); g.fill(); }
    g.fillStyle = SIL; g.restore();
  }
  g.restore();
  return c;
}

function fbGate() {
  const c = canvas(384, 512), g = c.getContext('2d');
  g.fillStyle = SIL;
  g.beginPath(); g.moveTo(60, 512); g.lineTo(100, 250); g.quadraticCurveTo(192, 40, 284, 250); g.lineTo(324, 512);
  g.lineTo(270, 512); g.lineTo(250, 260); g.quadraticCurveTo(192, 130, 134, 260); g.lineTo(114, 512); g.closePath(); g.fill();
  return c;
}

function fbLantern() {
  const c = canvas(128, 256), g = c.getContext('2d');
  g.fillStyle = SIL; g.fillRect(58, 60, 12, 196);
  g.fillRect(40, 250, 48, 6);
  g.beginPath(); g.moveTo(40, 30); g.lineTo(88, 30); g.lineTo(80, 72); g.lineTo(48, 72); g.closePath(); g.fill();
  g.fillStyle = '#b8945a'; g.beginPath(); g.arc(64, 48, 12, 0, 7); g.fill();
  return c;
}

function fbOrb(kind) {
  const c = canvas(160, 160), g = c.getContext('2d');
  const col = ORB_COLORS[kind];
  const gr = g.createRadialGradient(70, 66, 4, 80, 80, 60);
  gr.addColorStop(0, '#ffffff'); gr.addColorStop(0.35, col); gr.addColorStop(1, 'rgba(30,20,10,0.9)');
  g.fillStyle = gr; g.beginPath(); g.arc(80, 80, 60, 0, 7); g.fill();
  g.strokeStyle = 'rgba(255,255,255,0.6)'; g.lineWidth = 3; g.beginPath(); g.arc(80, 80, 58, 0, 7); g.stroke();
  g.fillStyle = 'rgba(20,12,6,0.8)'; g.strokeStyle = 'rgba(20,12,6,0.8)'; g.lineWidth = 6; g.lineCap = 'round';
  g.beginPath();
  if (kind === 'clone') { g.arc(66, 82, 12, 0, 7); g.arc(94, 82, 12, 0, 7); g.fill(); }
  else if (kind === 'grow') { g.moveTo(80, 58); g.lineTo(80, 102); g.moveTo(58, 80); g.lineTo(102, 80); g.stroke(); }
  else if (kind === 'shrink') { g.moveTo(58, 80); g.lineTo(102, 80); g.stroke(); }
  else if (kind === 'fast') { g.moveTo(62, 62); g.lineTo(82, 80); g.lineTo(62, 98); g.moveTo(84, 62); g.lineTo(104, 80); g.lineTo(84, 98); g.stroke(); }
  else { g.arc(80, 80, 18, 0, 7); g.moveTo(80, 80); g.lineTo(80, 68); g.stroke(); }
  return c;
}

function fbTree(seed, w, h) {
  const c = canvas(w, h), g = c.getContext('2d'), r = rng(seed * 101);
  g.fillStyle = SIL; g.strokeStyle = SIL; g.lineCap = 'round';
  const branch = (x, y, a, len, wd, d) => {
    const x2 = x + Math.cos(a) * len, y2 = y + Math.sin(a) * len;
    g.lineWidth = wd; g.beginPath(); g.moveTo(x, y); g.lineTo(x2, y2); g.stroke();
    if (d > 0) {
      branch(x2, y2, a - 0.3 - r() * 0.4, len * 0.72, wd * 0.65, d - 1);
      branch(x2, y2, a + 0.3 + r() * 0.4, len * 0.72, wd * 0.65, d - 1);
    } else { g.beginPath(); g.ellipse(x2, y2, 14 + r() * 16, 10 + r() * 12, r() * 3, 0, 7); g.fill(); }
  };
  branch(w / 2, h, -Math.PI / 2, h * 0.36, w * 0.07, 5);
  return c;
}

function fbVent() {
  // mossy stone blowhole, 256x128, opening at top-centre
  const c = canvas(256, 128), g = c.getContext('2d');
  g.fillStyle = '#0a0908';
  g.beginPath(); g.moveTo(10, 128); g.quadraticCurveTo(30, 40, 96, 22); g.lineTo(160, 22); g.quadraticCurveTo(226, 40, 246, 128); g.closePath(); g.fill();
  g.fillStyle = '#000'; g.beginPath(); g.ellipse(128, 26, 34, 10, 0, 0, 7); g.fill();
  g.strokeStyle = 'rgba(140,200,170,0.35)'; g.lineWidth = 2; g.beginPath(); g.ellipse(128, 26, 36, 11, 0, Math.PI, Math.PI * 2); g.stroke();
  return c;
}

function fbFern() {
  const c = canvas(220, 160), g = c.getContext('2d'), r = rng(9);
  g.strokeStyle = SIL; g.lineCap = 'round';
  for (let i = 0; i < 9; i++) {
    const a = -Math.PI / 2 + (i - 4) * 0.28, len = 90 + r() * 60;
    g.lineWidth = 4; g.beginPath(); g.moveTo(110, 160);
    g.quadraticCurveTo(110 + Math.cos(a) * len * 0.5, 160 + Math.sin(a) * len * 0.7, 110 + Math.cos(a) * len, 160 + Math.sin(a) * len * 0.8); g.stroke();
  }
  return c;
}

function fbMushroom() {
  const c = canvas(120, 140), g = c.getContext('2d');
  g.fillStyle = SIL; g.fillRect(52, 60, 16, 80);
  g.beginPath(); g.ellipse(60, 62, 52, 30, 0, Math.PI, Math.PI * 2); g.fill();
  g.fillStyle = 'rgba(255,220,170,0.5)';
  for (const [x, y] of [[40, 50], [70, 44], [86, 56]]) { g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill(); }
  return c;
}

function fbVine() {
  const c = canvas(80, 360), g = c.getContext('2d'), r = rng(3);
  g.strokeStyle = SIL; g.fillStyle = SIL; g.lineWidth = 4;
  g.beginPath(); g.moveTo(40, 0);
  for (let y = 0; y <= 340; y += 20) g.lineTo(40 + Math.sin(y * 0.03) * 12, y);
  g.stroke();
  for (let y = 20; y < 340; y += 26) {
    const x = 40 + Math.sin(y * 0.03) * 12, s = r() < 0.5 ? -1 : 1;
    g.beginPath(); g.ellipse(x + s * 10, y, 10, 4, s * 0.6, 0, 7); g.fill();
  }
  return c;
}
