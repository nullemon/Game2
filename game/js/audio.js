// Fully synthesized WebAudio: evolving pad, wind bed and soft one-shots.

const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);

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
  }

  // Must be called from a user gesture.
  unlock() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = this.ctx = new AC();
    this.master = ctx.createGain();
    this.master.gain.value = this.muted ? 0 : 0.9;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -18; comp.ratio.value = 3;
    this.master.connect(comp); comp.connect(ctx.destination);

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
    // wind bed
    const w = ctx.createBufferSource(); w.buffer = this.noise; w.loop = true;
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 420; bp.Q.value = 0.6;
    const lfo = ctx.createOscillator(); lfo.frequency.value = 0.07;
    const lfoG = ctx.createGain(); lfoG.gain.value = 180;
    lfo.connect(lfoG); lfoG.connect(bp.frequency); lfo.start();
    this.windGain = ctx.createGain(); this.windGain.gain.value = 0;
    w.connect(bp); bp.connect(this.windGain); this.windGain.connect(this.master);
    w.start();
    if (this.music) this.startChord();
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
    if (this.ctx) this.master.gain.setTargetAtTime(m ? 0 : 0.9, this.ctx.currentTime, 0.1);
  }
  toggleMute() { this.setMuted(!this.muted); }

  // music: { chords: [[midi...], ...], bright: 0..1 }
  setMusic(music) {
    if (this.music === music) return;
    this.music = music;
    this.chordIdx = 0;
    this.chordTimer = 0;
    if (this.ctx) { this.releaseVoices(2.5); this.startChord(); }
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
    if (this.music && this.chordTimer <= 0) this.startChord();
    const now = this.ctx.currentTime;
    this.windGain.gain.setTargetAtTime(this.windTarget * speedFactor, now, 0.8);
    this.musicFilter.frequency.setTargetAtTime(900 + 700 * Math.sin(now * 0.05) ** 2, now, 1);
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

  noiseHit(now, f0, f1, dur, vol, q = 1.2, type = 'bandpass') {
    const ctx = this.ctx;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = type; f.Q.value = q;
    f.frequency.setValueAtTime(f0, now); f.frequency.exponentialRampToValueAtTime(f1, now + dur);
    const g = ctx.createGain(); this.env(g, now, dur * 0.25, vol, dur * 0.75);
    s.connect(f); f.connect(g); g.connect(this.sfx);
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

  death() {
    if (!this.ctx) return;
    const ctx = this.ctx, now = ctx.currentTime;
    if (now - this.lastPop < 0.06) return;
    this.lastPop = now;
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(520 + Math.random() * 80, now);
    o.frequency.exponentialRampToValueAtTime(110, now + 0.18);
    const g = ctx.createGain(); this.env(g, now, 0.005, 0.22, 0.22);
    o.connect(g); g.connect(this.sfx); g.connect(this.sfxVerb);
    o.start(now); o.stop(now + 0.3);
    this.noiseHit(now, 2400, 500, 0.25, 0.12, 0.7, 'lowpass');
  }

  gate() {
    if (!this.ctx || !this.music) return;
    const ch = this.music.chords[0];
    ch.concat(ch.map((m) => m + 12)).forEach((m, i) => setTimeout(() => this.bell(mtof(m + 24), 0.06, 3), i * 90));
  }

  click() { if (this.ctx) this.bell(mtof(84), 0.04, 0.5); }
}
