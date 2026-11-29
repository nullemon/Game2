// Blender-rendered lettering. Every word on screen is spelled from carved 3D
// letters rendered in Blender (blender/glyphs.py) into atlases; this module lays
// them out with the font's own advance widths and kerning.

let META = null;
let META_SMALL = null;
const ATLAS = {};          // style -> image
const TINTED = new Map();  // `${style}|${color}` -> tinted canvas

export async function loadGlyphs(base = 'assets/ui/') {
  try {
    const r = await fetch(base + 'glyphs.json');
    META = await r.json();
  } catch (e) { META = null; return false; }
  // optional crisp atlas for small sizes (same cell layout; own metrics if provided)
  try { const r2 = await fetch(base + 'glyphs_small.json'); if (r2.ok) META_SMALL = await r2.json(); } catch (e) { /* optional */ }
  await Promise.all(['pale', 'ink', 'pale_small'].map((st) => new Promise((res) => {
    const im = new Image();
    im.onload = () => { ATLAS[st] = im; res(); };
    im.onerror = () => res();
    im.src = `${base}glyphs_${st}.png`;
  })));
  for (const M of [META, META_SMALL]) {
    if (!M) continue;
    M.index = {};
    [...M.chars].forEach((c, i) => { M.index[c] = i; });
  }
  return !!ATLAS.pale;
}

export const glyphsReady = () => !!(META && ATLAS.pale);

/** Width in px of `str` at em size `size`. */
export function measure(str, size) {
  if (!META) return str.length * size * 0.5;
  let w = 0, prev = '';
  for (const ch of str) {
    w += (META.adv[ch] ?? META.adv[' '] ?? 0.3) + (prev ? META.kern[prev + ch] || 0 : 0);
    prev = ch;
  }
  return w * size;
}

// Lighten/darken an atlas toward a colour once (for level-coloured labels).
function tinted(style, color) {
  const key = `${style}|${color}`;
  let c = TINTED.get(key);
  if (c) return c;
  const src = ATLAS[style];
  c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const g = c.getContext('2d');
  g.drawImage(src, 0, 0);
  g.globalCompositeOperation = 'multiply'; g.fillStyle = color; g.fillRect(0, 0, c.width, c.height);
  g.globalCompositeOperation = 'destination-in'; g.drawImage(src, 0, 0);
  // keep the carved highlights: blend half of the original back over
  g.globalCompositeOperation = 'source-over'; g.globalAlpha = 0.45; g.drawImage(src, 0, 0);
  TINTED.set(key, c);
  return c;
}

/**
 * Draw `str` with its baseline-middle at (x, y).
 * size: em size in px (cap height ≈ 0.7 em). style: 'pale' (neutral white) | 'ink' (black silhouette).
 * Returns the drawn width.
 */
export function drawText(ctx, str, x, y, { size = 24, style = 'pale', align = 'center', alpha = 1, tint = null } = {}) {
  str = String(str);
  if (!glyphsReady()) {
    ctx.font = `${size}px Georgia, serif`; ctx.textAlign = align; ctx.textBaseline = 'middle';
    ctx.fillStyle = `rgba(239,226,200,${alpha})`; ctx.fillText(str, x, y);
    return ctx.measureText(str).width;
  }
  if (style !== 'ink') style = 'pale';
  // small pale text uses the crisp, un-chipped atlas when present
  const small = style === 'pale' && size < 22 && ATLAS.pale_small;
  const M = small && META_SMALL ? META_SMALL : META;
  const img = small ? ATLAS.pale_small : tint ? tinted(style, tint) : (ATLAS[style] || ATLAS.pale);
  const { ppu, cellW, cellH, cols, em, origin } = M;
  const k = size / (em || ppu);          // atlas px -> screen px (em measured from the render)
  const cw = cellW * ppu, ch = cellH * ppu;
  const w = measure(str, size);
  let cx = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x;
  // vertical: place the visual middle of capitals (~0.35 em above baseline) at y
  const baseY = y + size * 0.35;
  const prevA = ctx.globalAlpha;
  ctx.globalAlpha = prevA * alpha;
  let prev = '';
  for (const c of str) {
    if (prev) cx += (M.kern[prev + c] || 0) * size;
    const i = M.index[c];
    if (i !== undefined && origin && origin[c]) {
      const col = i % cols, row = (i / cols) | 0;
      const sx = col * cw, sy = row * ch;
      const [ox, oy] = origin[c];        // pen origin / baseline of this glyph inside the atlas
      ctx.drawImage(img, sx, sy, cw, ch, cx - (ox - sx) * k, baseY - (oy - sy) * k, cw * k, ch * k);
    }
    cx += (M.adv[c] ?? M.adv[' ']) * size;
    prev = c;
  }
  ctx.globalAlpha = prevA;
  return w;
}
