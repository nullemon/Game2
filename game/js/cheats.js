import { drawText } from './glyphtext.js';

// Cheat codes. Type a code on any menu screen (or during pause), or tap the
// small "~" mark in the bottom-right corner of the level-select screen to open
// the code box on touch devices. Entering a code again turns it off.
// Results earned with gameplay cheats active are shown but not saved as bests.

const STORE = 'mosswing_cheats_v1';

export const CHEATS = {
  glassheart: { name: 'Glass Heart', line: 'Hazards can\'t hurt you', gameplay: true },
  bloom:      { name: 'Bloom', line: 'Start every level with ten', gameplay: true },
  featherfall:{ name: 'Featherfall', line: 'Low gravity', gameplay: true },
  slowdream:  { name: 'Slow Dream', line: 'Half-speed game', gameplay: true },
  colossus:   { name: 'Colossus', line: 'Your flock stays big', gameplay: true },
  pebble:     { name: 'Pebble', line: 'Your flock stays tiny', gameplay: true },
  wayfinder:  { name: 'Wayfinder', line: 'Press N or tap under the top-right buttons to skip ahead', gameplay: true },
  pixels:     { name: 'Pixels', line: 'Retro pixel mode', gameplay: false },
  golden:     { name: 'Golden', line: 'Golden jelly skin', gameplay: false },
  mossmap:    { name: 'Moss Map', line: 'Secrets glow where they hide', gameplay: false },
};

export class Cheats {
  constructor(onToast) {
    this.onToast = onToast || (() => {});
    this.active = new Set();
    this.buf = '';
    try {
      const a = JSON.parse(localStorage.getItem(STORE) || '[]');
      if (Array.isArray(a)) a.forEach((k) => CHEATS[k] && this.active.add(k));
    } catch (e) { /* storage unavailable */ }
    this.listeners = [];
  }

  has(k) { return this.active.has(k); }
  get gameplayActive() { return [...this.active].some((k) => CHEATS[k].gameplay); }
  onChange(fn) { this.listeners.push(fn); }

  save() {
    try { localStorage.setItem(STORE, JSON.stringify([...this.active])); } catch (e) { /* ignore */ }
  }

  /** Returns true if the code was recognised. */
  enter(raw) {
    const code = String(raw || '').toLowerCase().replace(/[^a-z]/g, '');
    if (!code) return false;
    if (code === 'clear' || code === 'reset') {
      const had = this.active.size;
      this.active.clear(); this.save();
      this.onToast(had ? 'All cheats turned off' : 'No cheats were on', false);
      this.listeners.forEach((f) => f(null, false));
      return true;
    }
    const c = CHEATS[code];
    if (!c) return false;
    // size cheats exclude each other
    if (code === 'colossus') this.active.delete('pebble');
    if (code === 'pebble') this.active.delete('colossus');
    const on = !this.active.has(code);
    if (on) this.active.add(code); else this.active.delete(code);
    this.save();
    this.onToast(on ? `${c.name}: ${c.line}` : `${c.name} turned off`, on);
    this.listeners.forEach((f) => f(code, on));
    return true;
  }

  /** Feed typed letters (menus/pause). Returns the length of the code-prefix the
   *  buffer currently ends with (0 = these letters aren't spelling any code). */
  type(key) {
    if (!/^[a-z]$/i.test(key)) return 0;
    this.buf = (this.buf + key.toLowerCase()).slice(-16);
    for (const k of [...Object.keys(CHEATS), 'clear']) {
      if (this.buf.endsWith(k)) { this.buf = ''; this.enter(k); return -1; } // -1: a code just completed
    }
    return this.isLivePrefix();
  }

  isLivePrefix() {
    const codes = [...Object.keys(CHEATS), 'clear'];
    for (let n = Math.min(this.buf.length, 16); n >= 1; n--) {
      const tail = this.buf.slice(-n);
      if (codes.some((c) => c.startsWith(tail))) return n;
    }
    return 0;
  }

  /** On-screen code box (works with phone keyboards). Everything you see in it is
   *  Blender-made: carved letters (glyphtext) on rendered plaque/button frames. */
  openEntry() {
    if (document.getElementById('mw-code')) return;
    const wrap = document.createElement('div');
    wrap.id = 'mw-code';
    wrap.innerHTML = `
      <form>
        <canvas class="mw-label" width="520" height="70"></canvas>
        <div class="mw-field"><canvas class="mw-typed" width="520" height="70"></canvas>
          <input id="mw-code-in" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="16" aria-label="Cheat code" /></div>
        <div class="mw-code-row"><button type="submit" aria-label="OK"><canvas width="180" height="56"></canvas></button><button type="button" data-x aria-label="Cancel"><canvas width="180" height="56"></canvas></button></div>
      </form>`;
    document.body.appendChild(wrap);
    const input = wrap.querySelector('input');
    const paint = (cv, text, size, alpha = 1) => {
      const g = cv.getContext('2d'); g.clearRect(0, 0, cv.width, cv.height);
      drawText(g, text, cv.width / 2, cv.height / 2, { size, alpha });
    };
    paint(wrap.querySelector('.mw-label'), 'Enter a cheat code', 40);
    const btns = wrap.querySelectorAll('.mw-code-row canvas');
    paint(btns[0], 'OK', 34); paint(btns[1], 'Cancel', 34);
    const typed = wrap.querySelector('.mw-typed');
    let hint = '';
    const showTyped = () => paint(typed, input.value || hint || '…', 38, input.value ? 1 : 0.45);
    input.addEventListener('input', () => { hint = ''; showTyped(); });
    showTyped();
    const close = () => wrap.remove();
    wrap.querySelector('[data-x]').onclick = close;
    wrap.addEventListener('pointerdown', (e) => { if (e.target === wrap) close(); });
    wrap.querySelector('form').onsubmit = (e) => {
      e.preventDefault();
      if (!this.enter(input.value)) { input.value = ''; hint = 'Unknown code'; showTyped(); return; }
      close();
    };
    // keep game keys from firing while typing
    wrap.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Escape') close(); });
    setTimeout(() => input.focus(), 30);
  }
}
