// Mosswing bootstrap: canvas scaling, state machine, fixed-step loop.

import { Assets } from './assets.js';
import { Sound } from './audio.js';
import { Input } from './input.js';
import { LEVELS, PALETTES } from './levels.js';
import { Game, VIEW_W, VIEW_H } from './game.js';
import { Renderer } from './render.js';
import { UI } from './ui.js';

const SAVE_KEY = 'mosswing.v1';
function loadSave() {
  try { const s = JSON.parse(localStorage.getItem(SAVE_KEY)); if (s && s.levels) return s; } catch (e) { /* ignore */ }
  return { levels: {} };
}
function writeSave(s) { try { localStorage.setItem(SAVE_KEY, JSON.stringify(s)); } catch (e) { /* ignore */ } }

const params = new URLSearchParams(location.search);
const DEBUG = params.get('debug') === '1';
const START_LEVEL = parseInt(params.get('level'), 10);

const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d', { alpha: false });
const view = { scale: 1, ox: 0, oy: 0, dpr: 1 };

function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
  canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  view.scale = Math.min(w / VIEW_W, h / VIEW_H);
  view.ox = (w - VIEW_W * view.scale) / 2; view.oy = (h - VIEW_H * view.scale) / 2;
  view.dpr = dpr;
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
}
window.addEventListener('resize', resize);
resize();

const assets = new Assets();
const sound = new Sound();
const input = new Input(canvas, view);
input.onGesture = () => sound.unlock();
canvas.addEventListener('pointermove', (e) => { ui.hover = input.toLogical(e); });

let renderer = null;
const ui = new UI(ctx, assets);
let save = loadSave();

const S = {
  state: 'loading', t: 0, load: 0,
  game: null, levelIdx: 0, sel: 0,
  result: null, resultT: 0, best: null,
  fade: 0, fadeDir: 0, fadeCb: null,
  acc: 0, panX: 0,
  fps: 60,
};

function transition(cb, speed = 2.6) {
  if (S.fadeDir > 0) return;
  S.fadeDir = speed; S.fadeCb = cb;
}

function startLevel(i) {
  S.levelIdx = i;
  const L = LEVELS[i];
  S.game = new Game(L, hooks);
  S.state = 'play'; S.t = 0; S.acc = 0;
  S.result = null;
  sound.setMusic(L.music);
  sound.setAmbience(L.key);
}

const hooks = {
  flap: (n) => sound.flap(n),
  pickup: (k) => sound.pickup(k),
  death: () => sound.death(),
  checkpoint: () => sound.checkpoint(),
  gate: () => sound.gate(),
  saved: () => {},
  snap: () => sound.snap(),
  slam: () => sound.slam(),
  gameover: () => transition(() => { S.game.respawn(); }, 1.6),
  complete: (res) => {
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
  if (a === 'pause') { if (S.state === 'play') S.state = 'pause'; return; }
  if (a === 'resume') { S.state = 'play'; return; }
  if (a === 'retry') { transition(() => { S.game.respawn(); S.state = 'play'; }); return; }
  if (a === 'restart') { transition(() => { S.game.restartLevel(); S.state = 'play'; S.result = null; }); return; }
  if (a === 'levels') { transition(() => { S.state = 'select'; S.game = null; sound.setMusic(LEVELS[0].music); sound.setAmbience(LEVELS[0].key); }); return; }
  if (a === 'title') { transition(() => { S.state = 'title'; S.t = 0; S.game = null; sound.setMusic(LEVELS[0].music); sound.setAmbience(LEVELS[0].key); }); return; }
  if (a === 'next') { transition(() => startLevel(Math.min(LEVELS.length - 1, S.levelIdx + 1))); return; }
  if (a.startsWith('level:')) { const i = +a.split(':')[1]; transition(() => startLevel(i)); }
}

function handleInput() {
  // UI taps first
  for (const tap of input.taps) {
    const b = ui.hit(tap.x, tap.y);
    if (b) { input.consumeTap(tap); doAction(b.action); }
  }
  const k = (c) => input.pressed(c);
  if (k('KeyM')) sound.toggleMute();
  switch (S.state) {
    case 'title':
      if (input.flapPressed() || k('Enter')) { sound.click(); transition(() => { S.state = 'select'; }); }
      break;
    case 'select':
      if (k('ArrowLeft')) S.sel = (S.sel + LEVELS.length - 1) % LEVELS.length;
      if (k('ArrowRight')) S.sel = (S.sel + 1) % LEVELS.length;
      if (k('Enter') || k('Space')) doAction(`level:${S.sel}`);
      for (let i = 0; i < LEVELS.length; i++) if (k(`Digit${i + 1}`)) doAction(`level:${i}`);
      if (k('Escape')) doAction('title');
      break;
    case 'play':
      if (k('Escape') || k('KeyP')) S.state = 'pause';
      else if (k('KeyR')) doAction('retry');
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
    if (renderer && !document.hidden) {
      S.slow = S.fps < 45 ? (S.slow || 0) + 1 : 0;
      if (S.slow >= 6 && renderer.quality > 0) { renderer.quality--; S.slow = 0; console.info(`[mosswing] quality -> ${renderer.quality}`); }
    }
  }
  S.t += dt;

  if (S.state !== 'loading') handleInput();

  // simulation
  if (S.state === 'play' || S.state === 'result') {
    const g = S.game;
    S.acc += dt;
    let steps = 0;
    let pressed = S.state === 'play' && input.flapPressed();
    const holding = S.state === 'play' && input.holding();
    while (S.acc >= 1 / 60 && steps < 5) {
      g.step(S.state === 'play' ? { pressed, holding } : null);
      pressed = false; S.acc -= 1 / 60; steps++;
    }
    if (steps === 5) S.acc = 0;
    sound.update(dt, g.speedMult());
  } else {
    sound.update(dt, 1);
  }
  if (S.state === 'result') S.resultT += dt;

  // fade
  if (S.fadeDir > 0) {
    S.fade += dt * S.fadeDir;
    if (S.fade >= 1) { S.fade = 1; S.fadeDir = -S.fadeDir; const cb = S.fadeCb; S.fadeCb = null; if (cb) cb(); }
  } else if (S.fadeDir < 0) {
    S.fade += dt * S.fadeDir;
    if (S.fade <= 0) { S.fade = 0; S.fadeDir = 0; }
  }

  draw(dt);
  input.endFrame();
}

function draw(dt) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = '#060504'; ctx.fillRect(0, 0, canvas.width, canvas.height);
  const k = view.scale * view.dpr;
  ctx.setTransform(k, 0, 0, k, view.ox * view.dpr, view.oy * view.dpr);
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 0, VIEW_W, VIEW_H); ctx.clip();
  ui.beginFrame();
  if (S.state === 'loading') {
    ui.drawLoading(S.load);
  } else if (S.state === 'title' || S.state === 'select') {
    const L = LEVELS[0];
    S.panX += dt * 26;
    renderer.drawPanorama(L.key, L.palette, S.panX, S.t, dt, L.shafts);
    if (S.state === 'title') ui.drawTitle(S.t, L.palette, sound.muted);
    else ui.drawSelect(S.t, LEVELS, save, assets, S.sel, sound.muted);
  } else if (S.game) {
    renderer.drawGame(S.game, S.state === 'pause' ? 0 : dt);
    if (S.state === 'play') ui.drawHUD(S.game, sound.muted, DEBUG ? S.fps : null);
    else if (S.state === 'pause') ui.drawPause(S.game.level.palette, sound);
    else if (S.state === 'result') ui.drawResult(S.resultT, S.game.level, S.result, S.best, S.levelIdx === LEVELS.length - 1);
  }
  if (S.fade > 0) { const fe = S.fade * S.fade * (3 - 2 * S.fade); ctx.fillStyle = `rgba(6,5,4,${fe})`; ctx.fillRect(0, 0, VIEW_W, VIEW_H); }
  ctx.restore();
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden && S.state === 'play') S.state = 'pause';
  if (sound.ctx) { if (document.hidden) sound.ctx.suspend(); else sound.ctx.resume(); }
});

// debug / test hook
window.__mw = {
  get state() { return S.state; },
  get game() { return S.game; },
  get S() { return S; },
  levels: LEVELS,
  get renderer() { return renderer; },
  start(n) { startLevel(n - 1); },
  teleport(x, y) {
    const g = S.game; if (!g) return;
    const m = g.moss.find((mm) => mm.alive); if (!m) return;
    g.camX = Math.max(0, Math.min(g.level.length - VIEW_W, x - 640));
    window.Matter.Body.setPosition(m.body, { x, y }); window.Matter.Body.setVelocity(m.body, { x: 0, y: 0 });
  },
  toGate() { const g = S.game; this.teleport(g.gate.x - 40, g.gate.portalY); },
  action: doAction,
};

(async function boot() {
  requestAnimationFrame(frame);
  try { document.fonts && document.fonts.load('500 40px "Cormorant Garamond"'); document.fonts.load('400 30px Marcellus'); } catch (e) { /* ignore */ }
  await assets.load(PALETTES, (p) => { S.load = p; });
  renderer = new Renderer(ctx, assets);
  renderer.debug = DEBUG;
  sound.onEvent = (name) => {
    const key = S.game ? S.game.level.key : LEVELS[0].key;
    if (name === 'bird' && PALETTES[key].birds && Math.random() < 0.6) renderer.spawnBirds();
  };
  sound.setAmbience(LEVELS[0].key);
  if (params.get('q')) renderer.quality = +params.get('q');
  sound.setMusic(LEVELS[0].music);
  if (START_LEVEL >= 1 && START_LEVEL <= LEVELS.length) startLevel(START_LEVEL - 1);
  else { S.state = 'title'; S.t = 0; }
  if (assets.missing.length) console.info(`[mosswing] ${assets.missing.length} assets missing, using procedural fallbacks`);
})();
