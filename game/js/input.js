// Unified mouse / touch / keyboard input. Converts pointer coordinates into
// the 1280x720 logical space using the view transform supplied by main.js.

const FLAP_KEYS = new Set(['Space', 'ArrowUp', 'KeyW']);

export class Input {
  constructor(canvas, view) {
    this.canvas = canvas;
    this.view = view; // { scale, ox, oy } in CSS pixels
    this.pointers = new Map(); // pointerId -> {x,y,flap}
    this.keysDown = new Set();
    this.taps = [];      // logical {x,y} pointer presses this frame
    this.keyPress = [];  // key codes pressed this frame
    this.onGesture = null;

    const opts = { passive: false };
    canvas.addEventListener('pointerdown', (e) => this.down(e), opts);
    window.addEventListener('pointerup', (e) => this.up(e), opts);
    window.addEventListener('pointercancel', (e) => this.up(e), opts);
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    canvas.addEventListener('touchstart', (e) => e.preventDefault(), opts);
    window.addEventListener('keydown', (e) => {
      if (FLAP_KEYS.has(e.code) || e.code.startsWith('Arrow')) e.preventDefault();
      if (this.onGesture) this.onGesture();
      if (e.repeat) return;
      this.keysDown.add(e.code);
      this.keyPress.push(e.code);
    });
    window.addEventListener('keyup', (e) => this.keysDown.delete(e.code));
    window.addEventListener('blur', () => { this.keysDown.clear(); this.pointers.clear(); });
  }

  toLogical(e) {
    const v = this.view;
    return { x: (e.clientX - v.ox) / v.scale, y: (e.clientY - v.oy) / v.scale };
  }

  down(e) {
    e.preventDefault();
    if (this.onGesture) this.onGesture();
    try { this.canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    const p = this.toLogical(e);
    const rec = { x: p.x, y: p.y, flap: true, consumed: false };
    this.pointers.set(e.pointerId, rec);
    this.taps.push(rec);
  }

  up(e) { this.pointers.delete(e.pointerId); }

  // UI consumes a tap so that it does not also count as a flap.
  consumeTap(rec) { rec.consumed = true; rec.flap = false; }

  // Is a flap currently held (keyboard or any pointer not consumed by UI)?
  holding() {
    for (const k of FLAP_KEYS) if (this.keysDown.has(k)) return true;
    for (const p of this.pointers.values()) if (p.flap) return true;
    return false;
  }

  flapPressed() {
    if (this.keyPress.some((k) => FLAP_KEYS.has(k))) return true;
    return this.taps.some((t) => !t.consumed);
  }

  pressed(code) { return this.keyPress.includes(code); }

  endFrame() { this.taps.length = 0; this.keyPress.length = 0; }
}
