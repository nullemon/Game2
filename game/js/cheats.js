// Cheat codes. Type a code on any menu screen (or during pause), or tap the
// small "~" mark in the bottom-right corner of the level-select screen to open
// the code box on touch devices. Entering a code again turns it off.
// Results earned with gameplay cheats active are shown but not saved as bests.

const STORE = 'mosswing_cheats_v1';

export const CHEATS = {
  glassheart: { name: 'Glass Heart', line: 'nothing here can break you', gameplay: true },
  bloom:      { name: 'Bloom', line: 'the flock begins ten strong', gameplay: true },
  featherfall:{ name: 'Featherfall', line: 'the air holds you gently', gameplay: true },
  slowdream:  { name: 'Slow Dream', line: 'time drifts at half a breath', gameplay: true },
  colossus:   { name: 'Colossus', line: 'grown large, and staying so', gameplay: true },
  pebble:     { name: 'Pebble', line: 'small enough for every crack', gameplay: true },
  wayfinder:  { name: 'Wayfinder', line: 'press N (or tap the top-right corner) to leap to the next lantern', gameplay: true },
  pixels:     { name: 'Pixels', line: 'the old way of seeing', gameplay: false },
  golden:     { name: 'Golden', line: 'a gilded skin, freely given', gameplay: false },
  mossmap:    { name: 'Moss Map', line: 'secrets glow where they hide', gameplay: false },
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
      this.onToast(had ? 'all cheats released' : 'no cheats to release', false);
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
    this.onToast(on ? `${c.name.toLowerCase()} — ${c.line}` : `${c.name.toLowerCase()} — released`, on);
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

  /** On-screen code box (works with phone keyboards). */
  openEntry() {
    if (document.getElementById('mw-code')) return;
    const wrap = document.createElement('div');
    wrap.id = 'mw-code';
    wrap.innerHTML = `
      <form>
        <label for="mw-code-in">whisper a word</label>
        <input id="mw-code-in" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="16" />
        <div class="mw-code-row"><button type="submit">speak</button><button type="button" data-x>close</button></div>
      </form>`;
    document.body.appendChild(wrap);
    const input = wrap.querySelector('input');
    const close = () => wrap.remove();
    wrap.querySelector('[data-x]').onclick = close;
    wrap.addEventListener('pointerdown', (e) => { if (e.target === wrap) close(); });
    wrap.querySelector('form').onsubmit = (e) => {
      e.preventDefault();
      if (!this.enter(input.value)) {
        input.value = '';
        input.placeholder = 'the moss does not know that word';
        return;
      }
      close();
    };
    // keep game keys from firing while typing
    wrap.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Escape') close(); });
    setTimeout(() => input.focus(), 30);
  }
}
