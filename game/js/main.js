// Mosswing bootstrap: canvas scaling, state machine, fixed-step loop.

import { Assets } from './assets.js';
import { Sound } from './audio.js';
import { Input } from './input.js';
import { LEVELS, PALETTES } from './levels.js';
import { Game, VIEW_W, VIEW_H, setViewW } from './game.js';
import { Cheats, CHEATS } from './cheats.js';
import { loadGlyphs, drawText } from './glyphtext.js';
import { Renderer } from './render.js';
import { UI } from './ui.js';
import { Secrets, SECRETS, GLADES_TOTAL, season as seasonOf } from './secrets.js';

const SAVE_KEY = 'mosswing.v1';
function loadSave() {
  try { const s = JSON.parse(localStorage.getItem(SAVE_KEY)); if (s && s.levels) return s; } catch (e) { /* ignore */ }
  return { levels: {} };
}
function writeSave(s) { try { localStorage.setItem(SAVE_KEY, JSON.stringify(s)); } catch (e) { /* ignore */ } }
const SETTINGS_KEY = 'mosswing.settings';
const settings = (() => { try { return { quality: 'auto', ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') }; } catch (e) { return { quality: 'auto' }; } })();
function writeSettings() { try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (e) { /* ignore */ } }
const reducedMotion = (() => { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } })();

const params = new URLSearchParams(location.search);
const DEBUG = params.get('debug') === '1';
const START_LEVEL = parseInt(params.get('level'), 10);

const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d', { alpha: false });
const view = { scale: 1, ox: 0, oy: 0, dpr: 1, deck: null, w: 1, h: 1 };

// ---- foldables -------------------------------------------------------------
// The Android shell reports the hinge via window.__mwFold({ posture, hinge:{top,bottom} })
// (CSS px). Browsers with the Viewport Segments API are detected directly.
const fold = { posture: 'flat', hinge: null };
window.__mwFold = (info) => {
  fold.posture = (info && info.posture) || 'flat';
  fold.hinge = info && info.hinge ? info.hinge : null;
  resize();
};
function webHinge() {
  try {
    const segs = window.viewport && window.viewport.segments;
    if (segs && segs.length === 2 && segs[0].bottom <= segs[1].top + 1) return { top: segs[0].bottom, bottom: segs[1].top };
  } catch (e) { /* not supported */ }
  return null;
}

// Pixel budget per logical unit by quality: big phone/fold screens otherwise push
// 4–5 million pixels a frame, which is what makes motion stutter.
const PIXEL_CAP = [1.1, 1.3, 1.55];

function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  view.w = w; view.h = h;
  const hinge = (fold.posture === 'tabletop' && fold.hinge) || webHinge();
  let gh = h;
  view.deck = null;
  // Flex / tabletop mode: the game lives on the upper half, a control deck below the hinge
  if (hinge && hinge.top > h * 0.25 && hinge.top < h * 0.75 && w > h * 0.9) {
    gh = hinge.top;
    view.deck = { x: 0, y: hinge.bottom, w, h: h - hinge.bottom, hingeTop: hinge.top };
  }
  // world width follows the screen shape (cover screens are ~2.5:1): never narrower than 16:9
  setViewW(Math.max(1280, Math.min(1840, Math.round(720 * (w / gh)))));
  retroCanvas.width = Math.round(VIEW_W / 4);
  view.scale = Math.min(w / VIEW_W, gh / VIEW_H);
  view.ox = (w - VIEW_W * view.scale) / 2; view.oy = (gh - VIEW_H * view.scale) / 2;
  const q = renderer ? renderer.quality : 2;
  const dpr = Math.max(0.6, Math.min(window.devicePixelRatio || 1, 2.5, (PIXEL_CAP[q] ?? 1.55) / view.scale));
  canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  view.dpr = dpr;
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
  if (renderer) renderer.setPixelScale(view.scale * dpr);
  ui.textBoost = Math.max(1, Math.min(1.45, 0.72 / view.scale));
}
window.addEventListener('resize', resize);
try { screen.orientation && screen.orientation.addEventListener('change', () => setTimeout(resize, 60)); } catch (e) { /* ignore */ }
let renderer = null;

const assets = new Assets();
const sound = new Sound();
const input = new Input(canvas, view);
input.onGesture = () => sound.unlock();
canvas.addEventListener('pointermove', (e) => { const p = input.toLogical(e); ui.hover = { x: p.x - ui.ox, y: p.y }; });

const ui = new UI(ctx, assets);
let save = loadSave();
const secrets = new Secrets();
const SEASON = seasonOf(secrets.data.first, params.get('season'));

// retro easter egg: render at 320x180, quantise + ordered dither, upscale with nearest-neighbour
const retroCanvas = document.createElement('canvas'); retroCanvas.width = 320; retroCanvas.height = 180;
const rctx = retroCanvas.getContext('2d', { willReadFrequently: true });
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v / 16 - 0.5) * 48);
function retroQuantise() {
  const RW = retroCanvas.width;
  const img = rctx.getImageData(0, 0, RW, 180), d = img.data;
  for (let y = 0, i = 0; y < 180; y++) {
    for (let x = 0; x < RW; x++, i += 4) {
      const b = BAYER[(y & 3) * 4 + (x & 3)];
      for (let c = 0; c < 3; c++) { const v = d[i + c] + b; d[i + c] = v < 32 ? 0 : v < 96 ? 72 : v < 160 ? 136 : v < 216 ? 200 : 248; }
    }
  }
  rctx.putImageData(img, 0, 0);
}

resize();

const S = {
  state: 'loading', t: 0, load: 0,
  game: null, levelIdx: 0, sel: 0,
  result: null, resultT: 0, best: null,
  fade: 0, fadeDir: 0, fadeCb: null,
  acc: 0, panX: 0,
  fps: 60,
  toast: null, keyBuf: [], logoTaps: [], moonTaps: [], idle: 0, peek: -1,
  pendingHot: null, deckFlash: 0,
};

const cheats = new Cheats((text, on) => { sound.secretChime(); S.toast = { text, t: 0, label: on ? 'Cheat on' : 'Cheats' }; });
Game.cheats = cheats;
cheats.onChange((code, on) => {
  if (code === 'pixels' && on !== !!secrets.data.retro) toggleRetro();
  if (code === 'golden' && renderer) renderer.skin = on ? 'gold' : (secrets.goldUnlocked ? secrets.data.skin : 'default');
  if (code === 'mossmap' && renderer) renderer.mossmap = on;
  if (code === null && renderer) { renderer.mossmap = false; renderer.skin = secrets.goldUnlocked ? secrets.data.skin : 'default'; }
});
function cheatLine() {
  const on = [...cheats.active].map((k) => CHEATS[k].name);
  return on.length ? `Cheats on: ${on.join(', ')}` : '';
}

// a found secret: soft chime + one poetic line
function discover(id, line) {
  const fresh = id ? secrets.find(id) : true;
  if (!fresh) return false;
  sound.secretChime();
  S.toast = { text: line || SECRETS[id], t: 0, label: id ? `Secret found  ${secrets.count} of ${secrets.total}` : 'Secret found' };
  return true;
}
function toggleRetro() {
  secrets.set('retro', !secrets.data.retro);
  sound.setRetro(secrets.data.retro);
  if (!discover('retro')) { sound.secretChime(); S.toast = { text: secrets.data.retro ? 'Retro mode on' : 'Retro mode off', t: 0, label: 'Retro' }; }
}

function transition(cb, speed = 2.6) {
  if (S.fadeDir > 0 || S.fadeHold) return;
  S.fadeDir = speed; S.fadeCb = cb;
}

// Enter a level: its backdrop loads (and others are released) behind the fade.
function enterLevel(i) {
  return assets.ensureLevel(LEVELS[i].key).then(() => startLevel(i));
}

function startLevel(i) {
  S.levelIdx = i;
  const L = LEVELS[i];
  S.game = new Game(L, hooks);
  S.state = 'play'; S.t = 0; S.acc = 0;
  S.result = null;
  sound.setMusic(L.music);
  sound.setTrack(L.key);
  sound.setAmbience(L.key);
}

const hooks = {
  flap: (n) => sound.flap(n),
  pickup: (k) => sound.pickup(k),
  death: (cause, voice, sx) => sound.death(voice, sx),
  squeak: (kind, sx, voice) => sound.squeak(kind, sx, voice),
  checkpoint: () => sound.checkpoint(),
  gate: () => sound.gate(),
  saved: () => {},
  snap: (sx) => sound.snap(sx),
  arm: (sx) => sound.arm(sx),
  slam: () => sound.slam(),
  rumble: (sx) => sound.rumble(sx),
  thud: (k, sx) => sound.thud(k, sx),
  wake: () => sound.wake(),
  glimmer: (n) => sound.glimmer(n),
  plop: (sx) => sound.plop(sx),
  gust: (k) => sound.gust(k),
  thunder: (sx) => sound.thunder(sx),
  gameover: () => transition(() => { S.game.respawn(); }, 1.6),
  secret: (id) => discover(id),
  owl: () => { sound.hoot(); discover('owl'); },
  goldglimmer: () => { sound.secretChime(); S.toast = { text: 'The owl dropped a golden glimmer', t: 0, label: 'Gift' }; },
  glade: (lvl) => {
    if (!secrets.glade(lvl)) return;
    const n = secrets.gladeCount;
    if (n >= GLADES_TOTAL) { discover('glades'); setTimeout(() => { S.toast = { text: 'Tap the jelly on the level screen to wear it', t: 0, label: 'Golden jelly unlocked' }; }, 3200); }
    else discover(null, `Hidden glade ${n} of ${GLADES_TOTAL}`);
  },
  complete: (res) => {
    if (cheats.gameplayActive) {
      S.best = { ...(save.levels[S.game.level.id] || {}), isNew: false };
      S.result = res; S.resultT = 0; S.state = 'result';
      S.toast = { text: 'Cheats were on, so this run isn\'t saved as a best', t: 0, label: 'Cheats' };
      return;
    }
    if (res.full) discover('flock');
    const L = S.game.level;
    const prev = save.levels[L.id];
    const isNew = !prev || res.stars > prev.stars || res.saved > prev.saved;
    if (isNew || !prev) {
      save.levels[L.id] = {
        stars: Math.max(res.stars, prev ? prev.stars : 0),
        saved: Math.max(res.saved, prev ? prev.saved : 0),
        time: prev && prev.saved >= res.saved ? Math.min(prev.time, res.time) : res.time,
      };
    } else if (res.saved === prev.saved && res.time < prev.time) save.levels[L.id].time = res.time;
    writeSave(save);
    S.best = { ...save.levels[L.id], isNew };
    S.result = res; S.resultT = 0; S.state = 'result';
  },
};

function doAction(a) {
  sound.click();
  if (a === 'mute') { sound.toggleMute(); return; }
  if (a === 'volume') { sound.cycleVolume(); return; }
  if (a === 'quality') {
    const order = ['auto', 2, 1, 0];
    settings.quality = order[(order.indexOf(settings.quality) + 1) % order.length];
    renderer.quality = settings.quality === 'auto' ? 2 : settings.quality;
    writeSettings(); return;
  }
  if (a === 'fullscreen') { toggleFullscreen(); return; }
  if (a === 'codes') { cheats.openEntry(); return; }
  if (a === 'warp') { if (S.game && cheats.has('wayfinder')) S.game.warpNext(); return; }
  if (a === 'skin') { secrets.set('skin', secrets.data.skin === 'gold' ? 'default' : 'gold'); renderer.skin = secrets.data.skin; return; }
  if (a === 'pause') { if (S.state === 'play') S.state = 'pause'; return; }
  if (a === 'resume') { S.state = 'play'; return; }
  if (a === 'retry') { transition(() => { S.game.respawn(); S.state = 'play'; }); return; }
  if (a === 'restart') { transition(() => { S.game.restartLevel(); S.state = 'play'; S.result = null; }); return; }
  if (a === 'levels') { transition(() => { S.state = 'select'; S.game = null; sound.setMusic(LEVELS[0].music); sound.setTrack('title'); sound.setAmbience(LEVELS[0].key); }); return; }
  if (a === 'title') { transition(() => { S.state = 'title'; S.t = 0; S.game = null; sound.setMusic(LEVELS[0].music); sound.setTrack('title'); sound.setAmbience(LEVELS[0].key); }); return; }
  if (a === 'next') { transition(() => enterLevel(Math.min(LEVELS.length - 1, S.levelIdx + 1))); return; }
  if (a.startsWith('level:')) { const i = +a.split(':')[1]; transition(() => enterLevel(i)); }
}

function handleInput() {
  if (view.deck && S.deckButtons) {
    for (const tap of input.taps) {
      const cx = tap.x * view.scale + view.ox, cy = tap.y * view.scale + view.oy;
      const b = S.deckButtons.find((bb) => Math.hypot(cx - bb.x, cy - bb.y) < bb.r);
      if (b) { input.consumeTap(tap); doAction(b.action); }
    }
  }
  if (view.deck && S.state === 'play' && input.flapPressed()) S.deckFlash = 1;
  // UI taps first
  for (const tap of input.taps) {
    const b = ui.hit(tap.x, tap.y);
    if (b) { input.consumeTap(tap); doAction(b.action); }
  }
  // Letters typed on menus / pause may be cheat codes, so single-letter hotkeys there
  // wait ~0.35 s and are dropped if the next letters continue a code.
  const typing = S.state === 'title' || S.state === 'select' || S.state === 'pause';
  const hot = new Set();
  for (const c of input.keyPress) {
    if (!c.startsWith('Key')) continue;
    const live = typing ? cheats.type(c.slice(3)) : 0;
    if (!HOTKEYS.has(c)) continue;
    if (!typing) hot.add(c);
    else if (live < 0) S.pendingHot = null;           // that letter finished a code
    else if (live) S.pendingHot = { code: c, t: S.t }; // might be spelling a code: wait
    else { S.pendingHot = null; hot.add(c); }
  }
  if (typing && input.keyPress.some((c) => c.startsWith('Key')) && S.pendingHot && S.pendingHot.t !== S.t) S.pendingHot = null;
  if (S.pendingHot && S.t - S.pendingHot.t > 0.35) { hot.add(S.pendingHot.code); S.pendingHot = null; cheats.buf = ''; }
  const k = (c) => (HOTKEYS.has(c) ? hot.has(c) : input.pressed(c));
  if (input.keyPress.length || input.taps.length) S.idle = 0;
  for (const c of input.keyPress) { S.keyBuf.push(c); if (S.keyBuf.length > 8) S.keyBuf.shift(); }
  if (k('KeyM')) sound.toggleMute();
  if (k('KeyF')) toggleFullscreen();
  switch (S.state) {
    case 'title': {
      const code = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowLeft', 'ArrowRight'];
      if (S.keyBuf.length === 8 && S.keyBuf.every((c, i) => c === code[i])) { S.keyBuf.length = 0; toggleRetro(); break; }
      let begin = k('Enter') || k('Space') || k('KeyW');
      for (const tap of input.taps) {
        if (tap.consumed) continue;
        if (tap.x - ui.ox > 260 && tap.x - ui.ox < 1020 && tap.y > 230 && tap.y < 370) {
          // tapping the logo: 7 quick taps toggles the retro cartridge
          S.logoTaps = S.logoTaps.filter((tt) => S.t - tt < 3).concat(S.t);
          if (S.logoTaps.length >= 7) { S.logoTaps = []; toggleRetro(); }
        } else begin = true;
      }
      if (begin) { sound.click(); transition(() => { S.state = 'select'; }); }
      break;
    }
    case 'select':
      if (k('ArrowLeft')) S.sel = (S.sel + LEVELS.length - 1) % LEVELS.length;
      if (k('ArrowRight')) S.sel = (S.sel + 1) % LEVELS.length;
      if (k('Enter') || k('Space')) doAction(`level:${S.sel}`);
      for (let i = 0; i < Math.min(9, LEVELS.length); i++) if (k(`Digit${i + 1}`)) doAction(`level:${i}`);
      if (k('Escape')) doAction('title');
      break;
    case 'play':
      // moon wink (Lantern Mire): five quick taps on the moon
      if (S.game && S.game.level.moon) {
        const lp = S.game.level.palette.lightPos;
        for (const tap of input.taps) {
          if (Math.hypot(tap.x - lp[0] * VIEW_W, tap.y - lp[1] * VIEW_H) < 80) {
            S.moonTaps = S.moonTaps.filter((tt) => S.t - tt < 2.5).concat(S.t);
            if (S.moonTaps.length >= 5) { S.moonTaps = []; moonWink(); }
          }
        }
      }
      if (k('Escape') || k('KeyP')) S.state = 'pause';
      else if (k('KeyR')) doAction('retry');
      else if (k('KeyN') && cheats.has('wayfinder')) S.game.warpNext();
      // wayfinder on touch: tap the top-right corner below the buttons
      if (cheats.has('wayfinder')) for (const tap of input.taps) if (!tap.consumed && tap.x > VIEW_W - 130 && tap.y > 80 && tap.y < 170) { input.consumeTap(tap); S.game.warpNext(); }
      break;
    case 'pause':
      if (k('Escape') || k('KeyP') || k('Enter')) S.state = 'play';
      else if (k('KeyR')) doAction('retry');
      break;
    case 'result':
      if (S.resultT > 0.8) {
        if (k('Enter') || k('Space')) doAction(S.levelIdx < LEVELS.length - 1 ? 'next' : 'title');
        if (k('KeyR')) doAction('restart');
        if (k('Escape')) doAction('levels');
      }
      break;
    default: break;
  }
}

const HOTKEYS = new Set(['KeyM', 'KeyF', 'KeyR', 'KeyP', 'KeyN']);

let last = performance.now();
let fpsAcc = 0, fpsN = 0;
function frame(now) {
  requestAnimationFrame(frame);
  let dt = (now - last) / 1000; last = now;
  if (dt > 0.1) dt = 0.1;
  if (dt <= 0) dt = 0.0001;
  fpsAcc += dt; fpsN++;
  if (fpsAcc > 0.5) {
    S.fps = fpsN / fpsAcc; fpsAcc = 0; fpsN = 0;
    // adaptive quality: step down if the device struggles for a few seconds
    if (renderer && !document.hidden && settings.quality === 'auto' && (S.state === 'play' || S.state === 'title')) {
      S.slow = S.fps < 45 ? (S.slow || 0) + 1 : 0;
      if (S.slow >= 6 && renderer.quality > 0) { renderer.quality--; S.slow = 0; resize(); console.info(`[mosswing] quality -> ${renderer.quality}`); }
    }
  }
  S.t += dt;

  if (S.state !== 'loading') handleInput();

  // simulation
  if (S.state === 'play' || S.state === 'result') {
    const g = S.game;
    S.acc += cheats.has('slowdream') ? dt * 0.5 : dt;
    let steps = 0;
    let pressed = S.state === 'play' && input.flapPressed();
    const holding = S.state === 'play' && input.holding();
    if (g.slowmo > 0) { g.slowmo -= dt; S.acc -= dt * 0.65; }
    while (S.acc >= 1 / 60 && steps < 5) {
      g.snapshot();
      g.step(S.state === 'play' ? { pressed, holding } : null);
      pressed = false; S.acc -= 1 / 60; steps++;
    }
    if (steps === 5) S.acc = 0;
    sound.update(dt, g.speedMult());
    updateSoundscape(g);
  } else {
    sound.update(dt, 1);
    sound.setTension(0);
    if (S.state !== 'pause') sound.setLoops(0, 0, 0, 0);
  }
  if (S.state === 'result') S.resultT += dt;

  // fade
  if (S.fadeDir > 0) {
    S.fade += dt * S.fadeDir;
    if (S.fade >= 1) {
      S.fade = 1;
      const cb = S.fadeCb, dir = S.fadeDir; S.fadeCb = null;
      const r = cb ? cb() : null;
      // an async callback (loading a level) holds the screen dark until it's done
      if (r && typeof r.then === 'function') { S.fadeDir = 0; S.fadeHold = true; r.finally(() => { S.fadeHold = false; S.fadeDir = -dir; }); }
      else S.fadeDir = -dir;
    }
  } else if (S.fadeDir < 0) {
    S.fade += dt * S.fadeDir;
    if (S.fade <= 0) { S.fade = 0; S.fadeDir = 0; }
  }

  draw(dt);
  input.endFrame();
}

function draw(dt) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  // pure black outside the world so tall screens (fold inner display) melt into the cave frame
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, canvas.width, canvas.height);
  const k = view.scale * view.dpr;
  const retro = renderer && secrets.data.retro;
  if (retro) {
    renderer.ctx = rctx; ui.ctx = rctx; renderer.retro = true;
    rctx.setTransform(0.25, 0, 0, 0.25, 0, 0);
    rctx.imageSmoothingEnabled = true;
    rctx.fillStyle = '#060504'; rctx.fillRect(0, 0, VIEW_W, VIEW_H);
    drawScene(rctx, dt);
    retroQuantise();
    renderer.ctx = ctx; ui.ctx = ctx; renderer.retro = false;
    ctx.setTransform(k, 0, 0, k, view.ox * view.dpr, view.oy * view.dpr);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(retroCanvas, 0, 0, VIEW_W, VIEW_H);
    ctx.imageSmoothingEnabled = true;
    if (view.deck) drawDeck(dt);
    return;
  }
  ctx.setTransform(k, 0, 0, k, view.ox * view.dpr, view.oy * view.dpr);
  drawScene(ctx, dt);
  if (view.deck) drawDeck(dt);
}

function drawScene(ctx, dt) {
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 0, VIEW_W, VIEW_H); ctx.clip();
  ui.beginFrame();
  ui.ox = (VIEW_W - 1280) / 2;
  const uiFrame = (fn) => { ctx.save(); ctx.translate(ui.ox, 0); fn(); ctx.restore(); };
  if (S.state === 'loading') {
    uiFrame(() => ui.drawLoading(S.load));
  } else if (S.state === 'title' || S.state === 'select') {
    const L = LEVELS[0];
    S.panX += dt * 26;
    renderer.drawPanorama(L, S.panX, S.t, dt);
    if (S.state === 'title') {
      // patience: idle 45 s and a small jelly peeks up from the bottom edge
      S.idle += dt;
      if (S.idle > 45 && S.peek < 0) { S.peek = 0; }
      if (S.peek >= 0) { S.peek += dt; if (S.peek > 1.5 && !secrets.has('patience')) discover('patience'); if (S.peek > 7) { S.peek = -1; S.idle = -60; } }
      renderer.drawTitleExtras(S.t, dt, S.peek);
      uiFrame(() => ui.drawTitle(S.t, L.palette, sound.muted, isFullscreen()));
    } else {
      renderer.drawTitleExtras(S.t, dt, -1);
      uiFrame(() => ui.drawSelect(S.t, LEVELS, save, assets, S.sel, sound.muted, { secrets: secrets.count, total: secrets.total, gold: secrets.goldUnlocked, skin: secrets.data.skin, cheats: cheatLine() }));
    }
  } else if (S.game) {
    // blend between the last two physics steps (smooth on 90/120 Hz screens)
    const alpha = S.state === 'pause' ? 1 : Math.max(0, Math.min(1, S.acc * 60));
    S.game.lerpBegin(alpha);
    try { renderer.drawGame(S.game, S.state === 'pause' ? 0 : dt); } finally { S.game.lerpEnd(); }
    if (S.state === 'play') { if (!view.deck && hudLift() === 0) uiFrame(() => ui.drawHUD(S.game, sound.muted, DEBUG ? S.fps : null)); }
    else if (S.state === 'pause') uiFrame(() => ui.drawPause(S.game.level.palette, sound, settings.quality));
    else if (S.state === 'result') uiFrame(() => ui.drawResult(S.resultT, S.game.level, S.result, S.best, S.levelIdx === LEVELS.length - 1));
  }
  if (S.toast) {
    S.toast.t += dt;
    uiFrame(() => ui.drawSecretToast(S.toast.text, S.toast.t, S.toast.label));
    if (S.toast.t > 4.5) S.toast = null;
  }
  if (S.fade > 0) { const fe = S.fade * S.fade * (3 - 2 * S.fade); ctx.fillStyle = `rgba(0,0,0,${fe})`; ctx.fillRect(0, 0, VIEW_W, VIEW_H); }
  ctx.restore();
  // tall screens: the HUD rises into the black band above the world (outside the clip)
  const lift = hudLift();
  if (lift && S.state === 'play' && S.game && !view.deck) {
    ctx.save(); ctx.translate(ui.ox, -lift); ui.oy = -lift;
    ui.drawHUD(S.game, sound.muted, DEBUG ? S.fps : null);
    ui.oy = 0; ctx.restore();
  }
}

// how far (logical px) the HUD can move up into a letterbox band on tall screens
function hudLift() {
  const band = view.oy / view.scale;
  return band > 50 ? Math.min(band * 0.75, 100) : 0;
}

// ---- Flex mode control deck (lower half of a half-folded phone) ----------------
const DECK_TEXT = '#efeee9';
const deckRgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
function drawDeck(dt) {
  const d = view.deck, dpr = view.dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const g = S.game, pal = g ? g.level.palette : LEVELS[0].palette;
  // body: deep black with a faint glow leaking from the hinge, like light under a door
  const bg = ctx.createLinearGradient(0, d.hingeTop, 0, d.y + d.h);
  bg.addColorStop(0, deckRgba(pal.rim, 0.16)); bg.addColorStop(0.08, '#0a0807'); bg.addColorStop(1, '#040303');
  ctx.fillStyle = bg; ctx.fillRect(0, d.hingeTop, d.w, d.y + d.h - d.hingeTop);
  const cx = d.w / 2, top = d.y, H = d.h, W = d.w;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  S.deckButtons = [];
  S.deckFlash = Math.max(0, S.deckFlash - dt * 2.5);
  if (!g || S.state !== 'play') {
    const logo = assets.get('logo');
    if (logo) { const lw = Math.min(W * 0.6, 560), lh = lw * logo.height / logo.width; ctx.drawImage(logo, cx - lw / 2, top + H * 0.38 - lh / 2, lw, lh); }
    drawText(ctx, S.state === 'pause' ? 'Paused' : 'Flex mode', cx, top + H * 0.72, { size: Math.min(30, H * 0.1), alpha: 0.75 });
    return;
  }
  const L = g.level, pad = Math.min(W, H) * 0.06;
  // left: flock
  const hero = assets.get('hero_0'), hs = Math.min(64, H * 0.24);
  ctx.drawImage(hero, pad, top + pad, hs, hs);
  ctx.fillStyle = deckRgba(DECK_TEXT, 0.95); ctx.textAlign = 'left';
  drawText(ctx, `× ${g.aliveCount()}`, pad + hs + 10, top + pad + hs / 2, { size: Math.round(hs * 0.7), align: 'left' });
  // power-ups with countdown rings
  let ex = pad + 22;
  const ey = top + pad + hs + 42;
  for (const k of ['grow', 'shrink', 'fast', 'slow']) {
    const v = g.fx[k]; if (v <= 0) continue;
    const img = assets.get(`orb_${k}`), r = 16, dur = { grow: 9, shrink: 9, fast: 6, slow: 6 }[k];
    ctx.drawImage(img, ex - r, ey - r, r * 2, r * 2);
    ctx.strokeStyle = deckRgba(pal.rim, 0.8); ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(ex, ey, r + 5, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * (v / dur)); ctx.stroke();
    ex += 50;
  }
  // centre: the level as a thread with lanterns and the gate
  const px0 = W * 0.3, px1 = W * 0.68, py = top + H * 0.32;
  drawText(ctx, L.name, (px0 + px1) / 2, py - 28, { size: Math.min(32, H * 0.1) });
  const prog = Math.min(1, (g.camX + VIEW_W / 2) / L.length);
  ui.ctx = ctx; ui.drawThread(g, px0, px1, py, prog, pal, 1.4);

  // right: the wing pad, which breathes and flares on every stroke
  const pr = Math.min(H * 0.3, W * 0.09), pxc = W - pad - pr - 10, pyc = top + H * 0.55;
  const flare = S.deckFlash;
  const glow = ctx.createRadialGradient(pxc, pyc, pr * 0.2, pxc, pyc, pr * (1.6 + flare * 0.5));
  glow.addColorStop(0, deckRgba(pal.rim, 0.22 + 0.35 * flare)); glow.addColorStop(1, deckRgba(pal.rim, 0));
  ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(pxc, pyc, pr * 2.2, 0, Math.PI * 2); ctx.fill();
  const padImg = assets.get('ui_deck_pad'), padLit = assets.get('ui_deck_pad_lit');
  if (padImg) {
    const ps = pr * 2.4 * (1 - 0.05 * flare + 0.015 * Math.sin(S.t * 2));
    ctx.drawImage(padImg, pxc - ps / 2, pyc - ps / 2, ps, ps);
    if (padLit && flare > 0.01) { ctx.globalAlpha = flare; ctx.drawImage(padLit, pxc - ps / 2, pyc - ps / 2, ps, ps); ctx.globalAlpha = 1; }
  } else {
    ctx.strokeStyle = deckRgba(pal.rim, 0.5 + 0.4 * flare); ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(pxc, pyc, pr * (1 - 0.06 * flare + 0.02 * Math.sin(S.t * 2)), 0, Math.PI * 2); ctx.stroke();
  }
  drawText(ctx, 'Fly', pxc, pyc, { size: 30, alpha: 0.9 });
  // small pause + mute
  const bs = 18, by = top + pad + 6;
  const btn = (x, label, action) => {
    const bg = assets.get('ui_icon_bg'), ic = assets.get(action === 'pause' ? 'ui_icon_pause' : sound.muted ? 'ui_icon_sound_off' : 'ui_icon_sound_on');
    if (bg && ic) { const s2 = bs * 2.5; ctx.drawImage(bg, x - s2 / 2, by - s2 / 2, s2, s2); ctx.drawImage(ic, x - s2 / 2, by - s2 / 2, s2, s2); }
    else {
      ctx.strokeStyle = deckRgba(DECK_TEXT, 0.45); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(x, by, bs, 0, Math.PI * 2); ctx.stroke();
      drawText(ctx, label, x, by + 1, { size: 18, alpha: 0.85 });
    }
    S.deckButtons.push({ x, y: by, r: bs + 10, action });
  };
  btn(W - pad - bs, 'II', 'pause');
  btn(W - pad - bs * 3 - 12, sound.muted ? '×' : '♪', 'mute');
}

function moonWink() {
  renderer.shootStar();
  sound.musicBox();
  if (!discover('moon')) S.toast = { text: SECRETS.moon, t: 0 };
}

function isFullscreen() { return !!(document.fullscreenElement || document.webkitFullscreenElement); }
function toggleFullscreen() {
  try {
    if (isFullscreen()) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    else { const el = document.documentElement; (el.requestFullscreen || el.webkitRequestFullscreen).call(el); }
  } catch (e) { /* not supported */ }
}

// spatial loops (thornwheel whirr, vent whoosh) and the tension pulse
function updateSoundscape(g) {
  const al = g.moss.filter((m) => m.alive);
  if (!al.length) { sound.setLoops(0, 0, 0, 0); sound.setTension(0); return; }
  const cx = al.reduce((a, m) => a + m.body.position.x, 0) / al.length, cy = al.reduce((a, m) => a + m.body.position.y, 0) / al.length;
  let wv = 0, wp = 0, vv = 0, vp = 0;
  for (const w of g.wheels) { const d = Math.hypot(w.x - cx, w.y - cy), v = Math.max(0, 1 - d / 420); if (v > wv) { wv = v; wp = (w.x - g.camX - 640) / 640; } }
  for (const v of g.vents) { const d = Math.hypot(v.x - cx, (v.mouthY + v.dir * v.h / 2) - cy), k = Math.max(0, 1 - d / 380); if (k > vv) { vv = k; vp = (v.x - g.camX - 640) / 640; } }
  sound.setLoops(wv * wv, wp, vv, vp);
  const mid = g.camX + VIEW_W / 2;
  const tense = (g.level.tense || []).some(([a, b]) => mid > a - 200 && mid < b) || !!(g.wind && g.wind.warn);
  sound.setTension(tense ? 1 : 0);
}

window.addEventListener('blur', () => { if (S.state === 'play') S.state = 'pause'; });
document.addEventListener('visibilitychange', () => {
  if (document.hidden && S.state === 'play') S.state = 'pause';
  if (sound.ctx) { if (document.hidden) sound.ctx.suspend(); else sound.ctx.resume(); }
});

// debug / test hook
window.__mw = { sound, cheats, fold, view,
  get state() { return S.state; },
  get game() { return S.game; },
  get S() { return S; },
  levels: LEVELS,
  get renderer() { return renderer; },
  start(n) { return enterLevel(n - 1); },
  teleport(x, y) {
    const g = S.game; if (!g) return;
    const m = g.moss.find((mm) => mm.alive); if (!m) return;
    g.camX = Math.max(0, Math.min(g.level.length - VIEW_W, x - 640));
    window.Matter.Body.setPosition(m.body, { x, y }); window.Matter.Body.setVelocity(m.body, { x: 0, y: 0 });
  },
  toGate() { const g = S.game; this.teleport(g.gate.x - 40, g.gate.portalY); },
  action: doAction,
  secrets,
  retro: () => toggleRetro(),
  moon: () => moonWink(),
  peek: () => { S.state = 'title'; S.idle = 46; S.peek = -1; },
  setSeason: (s) => { renderer.season = s; },
};

(async function boot() {
  requestAnimationFrame(frame);
  await Promise.all([assets.load(PALETTES, (p) => { S.load = p; }), loadGlyphs()]);
  renderer = new Renderer(ctx, assets);
  renderer.debug = DEBUG;
  renderer.season = SEASON;
  renderer.skin = secrets.goldUnlocked ? secrets.data.skin : 'default';
  if (cheats.has('golden')) renderer.skin = 'gold';
  renderer.mossmap = cheats.has('mossmap');
  resize();
  sound.retro = !!secrets.data.retro;
  if (SEASON) setTimeout(() => discover('seasons', SEASON === 'winter' ? 'It\'s snowing in the hollows' : SEASON === 'halloween' ? 'The lanterns are grinning tonight' : 'One year of flying. Thank you!'), 2500);
  renderer.reduced = reducedMotion;
  renderer.setPixelScale(view.scale * view.dpr);
  if (settings.quality !== 'auto') renderer.quality = settings.quality;
  sound.onEvent = (name) => {
    const key = S.game ? S.game.level.key : LEVELS[0].key;
    if (name === 'bird' && PALETTES[key].birds && Math.random() < 0.6) renderer.spawnBirds();
  };
  sound.setAmbience(LEVELS[0].key);
  if (params.get('q')) renderer.quality = +params.get('q');
  sound.setMusic(LEVELS[0].music);
  sound.setTrack('title');
  await assets.ensureLevel('amber');
  if (START_LEVEL >= 1 && START_LEVEL <= LEVELS.length) await enterLevel(START_LEVEL - 1);
  else { S.state = 'title'; S.t = 0; }
  if (assets.missing.length) console.info(`[mosswing] ${assets.missing.length} assets missing, using procedural fallbacks`);
})();
