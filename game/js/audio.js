// Fully synthesized WebAudio: evolving pad, wind bed and soft one-shots.

import { Music, MUSIC_TRACKS } from './music.js';

const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);
const clampPan = (p) => Math.max(-0.9, Math.min(0.9, p || 0));

export class Sound {
  constructor() {
    this.ctx = null;
    this.muted = false;
    try { this.muted = localStorage.getItem('mosswing.muted') === '1'; } catch (e) { /* ignore */ }
    this.music = null;
    this.chordIdx = 0;
    this.chordTimer = 0;
    this.voices = [];
    this.lastFlap = 0;
    this.lastPop = 0;
    this.windTarget = 0.05;
    this.volume = 0.9;
    try { const v = parseFloat(localStorage.getItem('mosswing.volume')); if (v > 0 && v <= 1) this.volume = v; } catch (e) { /* ignore */ }
    this.ambience = null;      // 'amber' | 'mire' | 'rose'
    this.ambTimer = 6;
    this.ambLast = '';
    this.beds = [];
    this.onEvent = null;       // callback(name) for visual sync (e.g. birds)
  }

  // Must be called from a user gesture.
  unlock() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = this.ctx = new AC();
    this.master = ctx.createGain();
    this.master.gain.value = this.muted ? 0 : this.volume;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -18; comp.ratio.value = 3;
    this.master.connect(comp); comp.connect(ctx.destination);
    // the score (retro, procedural) goes straight to master; mute/volume still apply
    // score bus with an optional "retro cartridge" crunch path (bit-quantiser + band-limit)
    this.scoreBus = ctx.createGain();
    this.scoreDry = ctx.createGain(); this.scoreDry.gain.value = 1;
    this.scoreWet = ctx.createGain(); this.scoreWet.gain.value = 0;
    const crush = ctx.createWaveShaper();
    { const n = 2048, c = new Float32Array(n), q = 7; for (let i = 0; i < n; i++) { const x = (i / (n - 1)) * 2 - 1; c[i] = Math.round(x * q) / q; } crush.curve = c; }
    const pre = ctx.createGain(); pre.gain.value = 2.2;
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 3800;
    const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 140;
    this.scoreBus.connect(this.scoreDry); this.scoreDry.connect(this.master);
    this.scoreBus.connect(pre); pre.connect(crush); crush.connect(hp); hp.connect(lp); lp.connect(this.scoreWet); this.scoreWet.connect(this.master);
    this.score = new Music(ctx, this.scoreBus);
    if (this.retro) this.setRetro(true);
    if (this.track) this.score.play(this.track, { fadeIn: 2 });

    this.reverb = ctx.createConvolver();
    this.reverb.buffer = this.impulse(3.2);
    this.revGain = ctx.createGain(); this.revGain.gain.value = 0.55;
    this.reverb.connect(this.revGain); this.revGain.connect(this.master);

    this.musicBus = ctx.createGain(); this.musicBus.gain.value = 0.22;
    this.musicFilter = ctx.createBiquadFilter();
    this.musicFilter.type = 'lowpass'; this.musicFilter.frequency.value = 1400;
    this.musicBus.connect(this.musicFilter);
    this.musicFilter.connect(this.master); this.musicFilter.connect(this.reverb);

    this.sfx = ctx.createGain(); this.sfx.gain.value = 0.6;
    this.sfx.connect(this.master);
    this.sfxVerb = ctx.createGain(); this.sfxVerb.gain.value = 0.35;
    this.sfxVerb.connect(this.reverb);

    this.noise = this.noiseBuffer(2);
    this.ambBus = ctx.createGain(); this.ambBus.gain.value = 0.8; this.ambBus.connect(this.master);
    this.ambVerb = ctx.createGain(); this.ambVerb.gain.value = 0.5; this.ambVerb.connect(this.reverb);
    // wind bed
    const w = ctx.createBufferSource(); w.buffer = this.noise; w.loop = true;
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 420; bp.Q.value = 0.6;
    const lfo = ctx.createOscillator(); lfo.frequency.value = 0.07;
    const lfoG = ctx.createGain(); lfoG.gain.value = 180;
    lfo.connect(lfoG); lfoG.connect(bp.frequency); lfo.start();
    this.windGain = ctx.createGain(); this.windGain.gain.value = 0;
    w.connect(bp); bp.connect(this.windGain); this.windGain.connect(this.master);
    w.start();
    if (this.ambience) this.startBeds();
  }

  impulse(sec) {
    const ctx = this.ctx, len = Math.floor(ctx.sampleRate * sec);
    const b = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = b.getChannelData(ch);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.6);
    }
    return b;
  }

  noiseBuffer(sec) {
    const ctx = this.ctx, len = Math.floor(ctx.sampleRate * sec);
    const b = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = b.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) { const w = Math.random() * 2 - 1; last = (last + 0.04 * w) / 1.04; d[i] = last * 3.2; }
    return b;
  }

  setMuted(m) {
    this.muted = m;
    try { localStorage.setItem('mosswing.muted', m ? '1' : '0'); } catch (e) { /* ignore */ }
    if (this.ctx) this.master.gain.setTargetAtTime(m ? 0 : this.volume, this.ctx.currentTime, 0.1);
  }
  toggleMute() { this.setMuted(!this.muted); }

  // crunchier, band-limited score for the retro easter egg
  setRetro(on) {
    this.retro = on;
    if (!this.ctx || !this.scoreDry) return;
    const t = this.ctx.currentTime;
    this.scoreDry.gain.setTargetAtTime(on ? 0.25 : 1, t, 0.2);
    this.scoreWet.gain.setTargetAtTime(on ? 0.55 : 0, t, 0.2);
  }

  secretChime() {
    if (!this.ctx) return;
    [88, 91, 95, 100].forEach((m, i) => setTimeout(() => this.ctx && this.bellTo(this.sfxVerbOut(), mtof(m), 0.05, 2.4), i * 120));
  }

  sfxVerbOut() { const g = this.ctx.createGain(); g.gain.value = 1; g.connect(this.sfx); g.connect(this.sfxVerb); return g; }

  // the leitmotif (degrees 1-6-5-3-2 in E minor) as a music-box arpeggio
  musicBox() {
    if (!this.ctx) return;
    if (this.score) this.score.duck(0.5, 3);
    [88, 96, 95, 91, 90].forEach((m, i) => setTimeout(() => this.ctx && this.bellTo(this.sfxVerbOut(), mtof(m), 0.06, 2.2), i * 260));
  }

  hoot() {
    if (!this.ctx) return;
    const out = this.panned(0), ctx = this.ctx, now = ctx.currentTime, f = 330;
    const hoot = (t, d) => { const o = this.tone(out, t, f * 1.03, f * 0.95, d, 0.07, 'sine', 0.06); const v = ctx.createOscillator(), vg = ctx.createGain(); v.frequency.value = 6; vg.gain.value = 4; v.connect(vg); vg.connect(o.frequency); v.start(t); v.stop(t + d); };
    hoot(now, 0.5); hoot(now + 0.7, 0.28); hoot(now + 1.02, 0.7);
  }

  cycleVolume() {
    const steps = [0.9, 0.55, 0.3];
    const i = steps.findIndex((v) => Math.abs(v - this.volume) < 0.01);
    this.volume = steps[(i + 1) % steps.length];
    try { localStorage.setItem('mosswing.volume', String(this.volume)); } catch (e) { /* ignore */ }
    if (this.muted) this.setMuted(false);
    else if (this.ctx) this.master.gain.setTargetAtTime(this.volume, this.ctx.currentTime, 0.1);
  }

  // ------------------------------------------------------------ ambience
  setAmbience(kind) {
    if (this.ambience === kind) return;
    this.ambience = kind;
    this.ambTimer = 4 + Math.random() * 6;
    if (this.ctx) this.startBeds();
  }

  startBeds() {
    const ctx = this.ctx, now = ctx.currentTime;
    for (const b of this.beds) { b.g.gain.setTargetAtTime(0, now, 1.2); b.nodes.forEach((n) => { try { n.stop(now + 5); } catch (e) { /* ignore */ } }); }
    this.beds = [];
    const k = this.ambience;
    if (!k) return;
    const bed = (vol) => { const g = ctx.createGain(); g.gain.value = 0; g.gain.setTargetAtTime(vol, now, 2); g.connect(this.ambBus); const b = { g, nodes: [] }; this.beds.push(b); return b; };
    const noiseSrc = (b) => { const n = ctx.createBufferSource(); n.buffer = this.noise; n.loop = true; n.start(now, Math.random() * 1.5); b.nodes.push(n); return n; };
    const lfo = (b, f, amt, target) => { const o = ctx.createOscillator(); o.frequency.value = f; const g = ctx.createGain(); g.gain.value = amt; o.connect(g); g.connect(target); o.start(now); b.nodes.push(o); };
    if (k === 'amber' || k === 'rose') {
      // leaves rustle: airy high band with slow swells
      const b = bed(k === 'amber' ? 0.05 : 0.03), n = noiseSrc(b);
      const hp = ctx.createBiquadFilter(); hp.type = 'bandpass'; hp.frequency.value = 3200; hp.Q.value = 0.5;
      const sw = ctx.createGain(); sw.gain.value = 0.6; lfo(b, 0.11, 0.4, sw.gain);
      n.connect(hp); hp.connect(sw); sw.connect(b.g);
    }
    if (k === 'mire') {
      // crickets: high tone gated by fast pulses, slowly breathing
      const b = bed(0.012);
      for (const [f, rate] of [[4300, 17], [4920, 21]]) {
        const o = ctx.createOscillator(); o.frequency.value = f; o.start(now); b.nodes.push(o);
        const gate = ctx.createGain(); gate.gain.value = 0;
        const sq = ctx.createOscillator(); sq.type = 'square'; sq.frequency.value = rate; sq.start(now); b.nodes.push(sq);
        const sqg = ctx.createGain(); sqg.gain.value = 0.5; sq.connect(sqg); sqg.connect(gate.gain);
        const slow = ctx.createGain(); slow.gain.value = 0.5; lfo(b, 0.23 + Math.random() * 0.2, 0.5, slow.gain);
        const pan = ctx.createStereoPanner(); pan.pan.value = f > 4500 ? 0.6 : -0.5;
        o.connect(gate); gate.connect(slow); slow.connect(pan); pan.connect(b.g);
      }
    }
    if (k === 'mire' || k === 'rose') {
      // water: low murmur
      const b = bed(k === 'mire' ? 0.05 : 0.035), n = noiseSrc(b);
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 420;
      lfo(b, 0.07, 160, lp.frequency);
      const sw = ctx.createGain(); sw.gain.value = 0.7; lfo(b, 0.17, 0.3, sw.gain);
      n.connect(lp); lp.connect(sw); sw.connect(b.g);
    }
  }

  panned(pan) {
    const p = this.ctx.createStereoPanner(); p.pan.value = pan; p.connect(this.ambBus); p.connect(this.ambVerb); return p;
  }

  tone(out, t, f0, f1, dur, vol, type = 'sine', att = 0.01) {
    const ctx = this.ctx, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + att); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(out); o.start(t); o.stop(t + dur + 0.05);
    return o;
  }

  ambientEvent() {
    const ctx = this.ctx, now = ctx.currentTime + 0.05, R = Math.random;
    const pools = {
      amber: ['bird', 'bird', 'leaves', 'creak'],
      mire: ['frog', 'frog', 'owl', 'drip', 'drip'],
      rose: ['trill', 'trill', 'chimes', 'lap'],
    };
    let pool = (pools[this.ambience] || []).filter((e) => e !== this.ambLast);
    if (!pool.length) return;
    const ev = pool[(R() * pool.length) | 0];
    this.ambLast = ev;
    const out = this.panned((R() * 2 - 1) * 0.8);
    switch (ev) {
      case 'bird': {
        const base = 2200 + R() * 1400, n = 2 + ((R() * 4) | 0);
        for (let i = 0; i < n; i++) {
          const t = now + i * (0.11 + R() * 0.08);
          this.tone(out, t, base * (1 + R() * 0.2), base * (0.65 + R() * 0.2), 0.09 + R() * 0.05, 0.035);
        }
        if (R() < 0.5) this.tone(out, now + n * 0.2 + 0.3, base * 0.9, base * 1.3, 0.18, 0.03);
        if (this.onEvent) this.onEvent('bird');
        break;
      }
      case 'trill': {
        const a = 2600 + R() * 900, b = a * (1.12 + R() * 0.1), n = 6 + ((R() * 8) | 0);
        for (let i = 0; i < n; i++) this.tone(out, now + i * 0.055, i % 2 ? a : b, (i % 2 ? a : b) * 1.04, 0.05, 0.022);
        this.tone(out, now + n * 0.055 + 0.08, b, a * 0.8, 0.22, 0.025);
        if (this.onEvent) this.onEvent('bird');
        break;
      }
      case 'leaves': this.noiseHit(now, 2400 + R() * 2000, 4500, 1.6 + R(), 0.05, 0.6, 'bandpass', out); break;
      case 'creak': {
        const o = ctx.createOscillator(), g = ctx.createGain(), bp = ctx.createBiquadFilter();
        o.type = 'sawtooth'; const f = 70 + R() * 40;
        o.frequency.setValueAtTime(f, now); o.frequency.linearRampToValueAtTime(f * 1.35, now + 0.5); o.frequency.linearRampToValueAtTime(f * 1.1, now + 0.9);
        bp.type = 'bandpass'; bp.frequency.value = 900; bp.Q.value = 6;
        g.gain.setValueAtTime(0.0001, now); g.gain.exponentialRampToValueAtTime(0.03, now + 0.15); g.gain.exponentialRampToValueAtTime(0.0001, now + 1);
        o.connect(bp); bp.connect(g); g.connect(out); o.start(now); o.stop(now + 1.1);
        break;
      }
      case 'frog': {
        const n = 2 + ((R() * 3) | 0), f = 95 + R() * 60;
        for (let i = 0; i < n; i++) {
          const t = now + i * (0.35 + R() * 0.15);
          const o = ctx.createOscillator(), am = ctx.createOscillator(), amg = ctx.createGain(), g = ctx.createGain(), lp = ctx.createBiquadFilter();
          o.type = 'square'; o.frequency.setValueAtTime(f, t); o.frequency.linearRampToValueAtTime(f * 0.85, t + 0.22);
          am.frequency.value = 28 + R() * 10; amg.gain.value = 0.5; am.connect(amg);
          const vca = ctx.createGain(); vca.gain.value = 0.5; amg.connect(vca.gain);
          lp.type = 'lowpass'; lp.frequency.value = 700;
          g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.05, t + 0.03); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);
          o.connect(vca); vca.connect(lp); lp.connect(g); g.connect(out);
          o.start(t); am.start(t); o.stop(t + 0.3); am.stop(t + 0.3);
        }
        break;
      }
      case 'owl': {
        const f = 360 + R() * 40;
        const hoot = (t, d) => { const o = this.tone(out, t, f * 1.03, f * 0.96, d, 0.04, 'sine', 0.06); const v = ctx.createOscillator(), vg = ctx.createGain(); v.frequency.value = 6; vg.gain.value = 4; v.connect(vg); vg.connect(o.frequency); v.start(t); v.stop(t + d); };
        hoot(now, 0.45); hoot(now + 0.65, 0.25); hoot(now + 0.95, 0.6);
        break;
      }
      case 'drip': {
        const n = 1 + ((R() * 3) | 0);
        for (let i = 0; i < n; i++) { const f = 500 + R() * 500; this.tone(out, now + i * (0.4 + R() * 0.6), f, f * 2.4, 0.08, 0.05); }
        break;
      }
      case 'chimes': {
        const scale = [0, 2, 4, 7, 9, 12, 14], root = 84 + ((R() * 3) | 0), n = 3 + ((R() * 4) | 0);
        for (let i = 0; i < n; i++) {
          const m = root + scale[(R() * scale.length) | 0];
          setTimeout(() => { if (this.ctx) this.bellTo(out, mtof(m), 0.02, 2.4); }, i * (120 + R() * 260));
        }
        break;
      }
      case 'lap': this.noiseHit(now, 300, 900, 1.4, 0.06, 0.8, 'lowpass', out); setTimeout(() => this.ctx && this.noiseHit(this.ctx.currentTime, 700, 250, 1.2, 0.04, 0.8, 'lowpass', out), 900); break;
      default: break;
    }
  }

  bellTo(out, freq, vol, dec) {
    const ctx = this.ctx, now = ctx.currentTime, g = ctx.createGain();
    this.env(g, now, 0.005, vol, dec);
    for (const [mul, v] of [[1, 1], [2.76, 0.3], [5.4, 0.1]]) {
      const o = ctx.createOscillator(); o.frequency.value = freq * mul;
      const og = ctx.createGain(); og.gain.value = v; o.connect(og); og.connect(g); o.start(now); o.stop(now + dec + 0.1);
    }
    g.connect(out);
  }

  // music: { chords: [[midi...], ...], bright: 0..1 }
  setMusic(music) {
    if (this.music === music) return;
    this.music = music;
    this.chordIdx = 0;
    this.chordTimer = 0;
  }

  setTrack(key) {
    // new levels borrow a related track until they get their own
    if (!MUSIC_TRACKS.includes(key)) key = { deep: 'mire', storm: 'amber' }[key] || 'title';
    if (this.track === key) return;
    this.track = key;
    if (this.score) this.score.play(key);
  }

  releaseVoices(t) {
    const now = this.ctx.currentTime;
    for (const v of this.voices) {
      v.g.gain.cancelScheduledValues(now);
      v.g.gain.setValueAtTime(v.g.gain.value, now);
      v.g.gain.linearRampToValueAtTime(0, now + t);
      for (const o of v.oscs) o.stop(now + t + 0.1);
    }
    this.voices = [];
  }

  startChord() {
    if (!this.ctx || !this.music) return;
    const ctx = this.ctx, now = ctx.currentTime;
    const chord = this.music.chords[this.chordIdx % this.music.chords.length];
    this.releaseVoices(4.5);
    chord.forEach((m, i) => {
      const g = ctx.createGain(); g.gain.value = 0;
      const vol = (i === 0 ? 0.16 : 0.1) / Math.sqrt(chord.length / 3);
      g.gain.linearRampToValueAtTime(vol, now + 3.5);
      const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
      const oscs = [];
      for (const det of [-6, 6]) {
        const o = ctx.createOscillator();
        o.type = i === 0 ? 'sine' : (this.music.wave || 'triangle');
        o.frequency.value = mtof(m); o.detune.value = det + (Math.random() - 0.5) * 4;
        o.connect(g); o.start(now); oscs.push(o);
      }
      if (pan) { pan.pan.value = (i / Math.max(1, chord.length - 1) - 0.5) * 0.8; g.connect(pan); pan.connect(this.musicBus); }
      else g.connect(this.musicBus);
      this.voices.push({ g, oscs });
    });
    // occasional high bell note from the chord
    const top = chord[chord.length - 1] + 12;
    setTimeout(() => this.bell(mtof(top + (Math.random() < 0.5 ? 0 : -5)), 0.05, 3.5, true), 1800);
    this.chordTimer = this.music.len || 9;
    this.chordIdx++;
  }

  update(dt, speedFactor = 1) {
    if (!this.ctx) return;
    this.chordTimer -= dt;
    const now = this.ctx.currentTime;
    this.windGain.gain.setTargetAtTime(this.windTarget * speedFactor, now, 0.8);
    this.musicFilter.frequency.setTargetAtTime(900 + 700 * Math.sin(now * 0.05) ** 2, now, 1);
    if (this.ambience && (this.ambTimer -= dt) <= 0) {
      this.ambTimer = 8 + Math.random() * 17;
      if (!this.muted) this.ambientEvent();
    }
  }

  env(g, now, a, peak, d) {
    g.gain.setValueAtTime(0.0001, now);
    g.gain.exponentialRampToValueAtTime(peak, now + a);
    g.gain.exponentialRampToValueAtTime(0.0001, now + a + d);
  }

  bell(freq, vol = 0.12, dec = 1.6, verbOnly = false) {
    if (!this.ctx) return;
    const ctx = this.ctx, now = ctx.currentTime;
    const g = ctx.createGain();
    this.env(g, now, 0.01, vol, dec);
    for (const [mul, v] of [[1, 1], [2.01, 0.25], [3.02, 0.1]]) {
      const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = freq * mul;
      const og = ctx.createGain(); og.gain.value = v;
      o.connect(og); og.connect(g); o.start(now); o.stop(now + dec + 0.1);
    }
    if (!verbOnly) g.connect(this.sfx);
    g.connect(this.sfxVerb);
    if (verbOnly) g.connect(this.musicBus);
  }

  noiseHit(now, f0, f1, dur, vol, q = 1.2, type = 'bandpass', out = null) {
    const ctx = this.ctx;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = type; f.Q.value = q;
    f.frequency.setValueAtTime(f0, now); f.frequency.exponentialRampToValueAtTime(f1, now + dur);
    const g = ctx.createGain(); this.env(g, now, dur * 0.25, vol, dur * 0.75);
    s.connect(f); f.connect(g); g.connect(out || this.sfx);
    s.start(now, Math.random()); s.stop(now + dur + 0.05);
  }

  flap(n = 1) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    if (now - this.lastFlap < 0.08) return;
    this.lastFlap = now;
    const v = Math.min(0.32, 0.2 + n * 0.01);
    this.noiseHit(now, 900 + Math.random() * 300, 260, 0.2, v, 0.9);
  }

  pickup(kind) {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[(this.chordIdx + 3) % this.music.chords.length];
    const base = ch[1] + 24;
    const steps = kind === 'shrink' ? [7, 4, 0] : kind === 'slow' ? [0, -5, -12] : [0, 4, 7, 12];
    steps.forEach((s, i) => setTimeout(() => this.bell(mtof(base + s), 0.09, 1.4), i * 70));
  }

  checkpoint() {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[0];
    this.bell(mtof(ch[0] + 24), 0.1, 2.5);
    setTimeout(() => this.bell(mtof(ch[0] + 31), 0.08, 2.5), 160);
  }

  /** The fuzzballs' little voices: 'eep' (bumped) and 'strain' (squeezed between stones).
   *  `voice` (≈0.86–1.2) gives every creature its own pitch, so a flock sounds like many. */
  squeak(kind = 'eep', sx = 640, voice = 1) {
    if (!this.ctx || this.muted) return;
    const ctx = this.ctx, now = ctx.currentTime;
    if (now - (this.lastSqueak || 0) < 0.05) return;
    this.lastSqueak = now;
    const out = this.panned(this.pan(sx));
    const o = ctx.createOscillator(); o.type = 'triangle';
    const form = ctx.createBiquadFilter(); form.type = 'peaking'; form.frequency.value = 2300; form.Q.value = 1.4; form.gain.value = 7;
    const g = ctx.createGain();
    const f0 = 980 * voice;
    if (kind === 'strain') {
      // a squeezed, wobbling "nnngh" that bends up
      const lfo = ctx.createOscillator(), ld = ctx.createGain();
      lfo.frequency.value = 17 + Math.random() * 5; ld.gain.value = 55 * voice;
      lfo.connect(ld); ld.connect(o.frequency);
      o.frequency.setValueAtTime(f0 * 1.25, now);
      o.frequency.linearRampToValueAtTime(f0 * 1.55, now + 0.2);
      this.env(g, now, 0.01, 0.09, 0.22);
      lfo.start(now); lfo.stop(now + 0.3);
    } else {
      // a tiny surprised "eep!"
      o.frequency.setValueAtTime(f0 * 0.95, now);
      o.frequency.exponentialRampToValueAtTime(f0 * 1.6, now + 0.05);
      o.frequency.exponentialRampToValueAtTime(f0 * 1.25, now + 0.13);
      this.env(g, now, 0.004, 0.1, 0.13);
    }
    o.connect(form); form.connect(g); g.connect(out); g.connect(this.sfxVerb);
    o.start(now); o.stop(now + 0.35);
  }

  death(voice = 1, sx = 640) {
    if (!this.ctx) return;
    if (this.score) this.score.duck(0.55, 1.8);
    const ctx = this.ctx, now = ctx.currentTime;
    if (now - this.lastPop < 0.06) return;
    this.lastPop = now;
    const out = this.panned(this.pan(sx));
    // a soft, sad little "awww…" falling away, with a gentle vibrato
    const v = ctx.createOscillator(); v.type = 'triangle';
    const lfo = ctx.createOscillator(), ld = ctx.createGain();
    lfo.frequency.value = 7; ld.gain.value = 22 * voice; lfo.connect(ld); ld.connect(v.frequency);
    const f0 = 1150 * voice;
    v.frequency.setValueAtTime(f0, now);
    v.frequency.exponentialRampToValueAtTime(f0 * 1.22, now + 0.07);
    v.frequency.exponentialRampToValueAtTime(f0 * 0.5, now + 0.55);
    const form = ctx.createBiquadFilter(); form.type = 'peaking'; form.frequency.value = 2000; form.Q.value = 1.2; form.gain.value = 6;
    const vg = ctx.createGain(); this.env(vg, now, 0.01, 0.11, 0.55);
    v.connect(form); form.connect(vg); vg.connect(out); vg.connect(this.sfxVerb);
    v.start(now); v.stop(now + 0.7); lfo.start(now); lfo.stop(now + 0.7);
    // then the soft fur puff
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(420 + Math.random() * 60, now + 0.12);
    o.frequency.exponentialRampToValueAtTime(110, now + 0.3);
    const g = ctx.createGain(); this.env(g, now + 0.12, 0.005, 0.12, 0.2);
    o.connect(g); g.connect(out); g.connect(this.sfxVerb);
    o.start(now + 0.12); o.stop(now + 0.45);
    this.noiseHit(now + 0.12, 2000, 400, 0.25, 0.08, 0.7, 'lowpass', out);
  }

  gate() {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[0];
    ch.concat(ch.map((m) => m + 12)).forEach((m, i) => setTimeout(() => this.bell(mtof(m + 24), 0.06, 3), i * 90));
  }

  pan(x) { return clampPan((x - 640) / 700); }

  thud(k, sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    if (now - (this.lastThud || 0) < 0.07) return;
    this.lastThud = now;
    const out = this.panned(this.pan(sx));
    this.tone(out, now, 150 + k * 40, 55, 0.18 + k * 0.1, 0.04 + k * 0.14, 'sine', 0.004);
    this.noiseHit(now, 900, 200, 0.16, 0.02 + k * 0.06, 0.8, 'lowpass', out);
  }

  wake() {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[(this.chordIdx + 1) % this.music.chords.length];
    [0, 1, 2].forEach((i) => setTimeout(() => this.bell(mtof(ch[i + 1] + 12), 0.07, 1.6), i * 110));
  }

  glimmer(n) {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[0];
    this.bell(mtof(ch[n % ch.length] + 36), 0.035, 0.9);
  }

  plop(sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, out = this.panned(this.pan(sx));
    this.tone(out, now, 380, 900, 0.1, 0.05);
    this.noiseHit(now, 700, 300, 0.25, 0.03, 0.8, 'lowpass', out);
  }

  /** Storm gust: a rising, then falling rush of air (k = strength 0..1). */
  gust(k = 1) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, v = 0.05 + 0.07 * Math.min(1, k);
    this.noiseHit(now, 220, 900, 0.7, v, 0.7, 'bandpass', this.panned(-0.3));
    this.noiseHit(now + 0.55, 900, 260, 1.1, v * 0.8, 0.6, 'bandpass', this.panned(0.3));
  }

  /** Distant thunder: a soft crack, then a long low roll panned toward the bolt. */
  thunder(sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, out = this.panned(this.pan(sx));
    this.noiseHit(now + 0.05, 2600, 700, 0.25, 0.05, 0.8, 'bandpass', out);
    this.noiseHit(now + 0.2, 220, 60, 2.6, 0.12, 0.7, 'lowpass', out);
    this.tone(out, now + 0.25, 44, 32, 2.2, 0.05, 'sine', 0.4);
  }

  rumble(sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, out = this.panned(this.pan(sx));
    this.noiseHit(now, 160, 90, 0.7, 0.09, 0.9, 'lowpass', out);
    this.tone(out, now, 48, 40, 0.7, 0.06, 'sine', 0.2);
  }

  arm(sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, out = this.panned(this.pan(sx));
    this.noiseHit(now, 4000, 2500, 0.3, 0.02, 3, 'bandpass', out);
  }

  // continuous spatial loops: thornwheel whirr and vent whoosh (0..1 levels)
  setLoops(whirr, whirrPan, vent, ventPan) {
    if (!this.ctx) return;
    const ctx = this.ctx, now = ctx.currentTime;
    if (!this.whirr) {
      const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = 62;
      const am = ctx.createOscillator(); am.frequency.value = 9; const amg = ctx.createGain(); amg.gain.value = 0.5; am.connect(amg);
      const vca = ctx.createGain(); vca.gain.value = 0.5; amg.connect(vca.gain);
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 520; bp.Q.value = 2.5;
      const g = ctx.createGain(); g.gain.value = 0; const p = ctx.createStereoPanner();
      o.connect(vca); vca.connect(bp); bp.connect(g); g.connect(p); p.connect(this.sfx);
      o.start(); am.start();
      this.whirr = { g, p };
      const n = ctx.createBufferSource(); n.buffer = this.noise; n.loop = true;
      const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 700; f.Q.value = 0.7;
      const vg = ctx.createGain(); vg.gain.value = 0; const vp = ctx.createStereoPanner();
      n.connect(f); f.connect(vg); vg.connect(vp); vp.connect(this.sfx); n.start();
      this.ventLoop = { g: vg, p: vp };
    }
    this.whirr.g.gain.setTargetAtTime(whirr * 0.05, now, 0.15);
    this.whirr.p.pan.setTargetAtTime(clampPan(whirrPan), now, 0.15);
    this.ventLoop.g.gain.setTargetAtTime(vent * 0.12, now, 0.25);
    this.ventLoop.p.pan.setTargetAtTime(clampPan(ventPan), now, 0.25);
  }

  // sparse rhythmic pulse fading in during hazard-dense stretches
  setTension(v) { this.tension = v; if (this.score) this.score.setIntensity(v * 0.8); }
  pulseTick(dt) {
    if (!this.ctx || !this.music) return;
    this.tensionLv = (this.tensionLv || 0) + ((this.tension || 0) - (this.tensionLv || 0)) * Math.min(1, dt * 0.6);
    if (this.tensionLv < 0.03) return;
    this.beatT = (this.beatT || 0) - dt;
    if (this.beatT > 0) return;
    this.beat = ((this.beat || 0) + 1) % 8;
    this.beatT = 0.42;
    const pattern = [1, 0, 0.5, 0, 0.8, 0, 0.4, 0.3];
    const v = pattern[this.beat] * this.tensionLv;
    if (v <= 0) return;
    const now = this.ctx.currentTime;
    const ch = this.music.chords[(this.chordIdx + 3) % this.music.chords.length];
    this.tone(this.musicBus, now, mtof(ch[0] - 12 + (this.beat === 4 ? 7 : 0)), mtof(ch[0] - 12) * 0.98, 0.35, 0.18 * v, 'sine', 0.005);
    if (this.beat % 2 === 0) this.noiseHit(now, 5200, 3000, 0.05, 0.012 * v, 1, 'highpass', this.musicBus);
  }

  snap(sx = 640) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime, out = this.panned(this.pan(sx));
    this.noiseHit(now, 3000, 900, 0.09, 0.08, 1.5, 'bandpass', out);
    this.tone(out, now, 260, 140, 0.12, 0.06, 'triangle', 0.003);
  }

  slam() {
    if (!this.ctx) return;
    const ctx = this.ctx, now = ctx.currentTime;
    this.tone(this.sfx, now, 90, 38, 0.35, 0.22, 'sine', 0.005);
    this.noiseHit(now, 600, 120, 0.4, 0.1, 0.7, 'lowpass');
  }

  click() { if (this.ctx) this.bell(mtof(84), 0.04, 0.5); }
}
