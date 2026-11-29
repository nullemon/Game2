// Mosswing soundtrack: procedural, sequenced WebAudio music (no samples, no libs).
//
//   const music = new Music(ctx, destination);
//   music.play('amber');          // 'title' | 'amber' | 'mire' | 'rose'
//   music.setIntensity(0.7);      // soft pulse/arp layer for hazard-dense parts
//   music.duck(0.6, 1.5); music.setVolume(0.8); music.stop();
//
// Sound: soft chip voices (pulse leads, stepped "4-bit" triangle bass, LFSR
// noise hats) -> worn-cassette chain (bit/sample-rate crush, low-pass, tape
// wow/flutter) with a procedural stereo reverb and a ping-pong delay.
// All four pieces share one leitmotif: scale degrees 1-6-5-3-2.
// Output peaks around -18 dBFS at volume 1, intended to sit under ambience.

const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);

function mulberry(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hashStr(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }

// ------------------------------------------------------------------ theory
const SCALES = {
  aeolian: [0, 2, 3, 5, 7, 8, 10],
  dorian: [0, 2, 3, 5, 7, 9, 10],
  major: [0, 2, 4, 5, 7, 9, 11],
  phrygian: [0, 1, 3, 5, 7, 8, 10],
};

// "0:1.5 5:.5 #4:1 r:2 | ..." -> bars of { beat, deg, alt, dur } (deg null = rest)
function parsePhrase(str) {
  return str.split('|').map((bar) => {
    const out = []; let beat = 0;
    for (const tok of bar.trim().split(/\s+/)) {
      if (!tok) continue;
      const m = /^([#b]?)(-?\d+|r):([\d.]+)$/.exec(tok);
      if (!m) throw new Error('bad phrase token ' + tok);
      const dur = parseFloat(m[3]);
      if (m[2] !== 'r') out.push({ beat, deg: parseInt(m[2], 10), alt: m[1] === '#' ? 1 : m[1] === 'b' ? -1 : 0, dur });
      beat += dur;
    }
    out.len = beat;
    return out;
  });
}

// ------------------------------------------------------------------ instruments
// type: pulse (sustained, optional vibrato) | pluck | box | bell | pad | bass | hat
const INST = {
  lead:  { type: 'pulse', wave: 'p25', osc: 2, det: 5, a: 0.07, s: 0.7, d: 0.6, r: 0.5, vib: 9, level: 0.55, lp: 2300, pan: 0.05, rev: 0.4, dly: 0.22 },
  echo:  { type: 'pulse', wave: 'p12', osc: 2, det: 6, a: 0.12, s: 0.6, d: 0.8, r: 0.9, vib: 8, level: 0.42, lp: 1700, pan: 0.18, rev: 0.85, dly: 0.5 },
  box:   { type: 'box', level: 0.5, lp: 4200, pan: -0.12, rev: 0.45, dly: 0.25, dec: 0.9 },
  bell:  { type: 'bell', level: 0.32, lp: 2400, pan: 0.25, rev: 0.7, dly: 0.55, dec: 1.1 },
  arp:   { type: 'pluck', wave: 'p50', osc: 1, a: 0.008, dec: 0.16, level: 0.28, lp: 2300, pan: -0.25, rev: 0.3, dly: 0.32, spread: 0 },
  shim:  { type: 'pluck', wave: 'p12', osc: 1, a: 0.004, dec: 0.12, level: 0.16, lp: 4200, pan: 0, rev: 0.45, dly: 0.45, spread: 0.6 },
  pad:   { type: 'pad', wave: 'p33', det: 8, a: 2.2, r: 1.6, level: 0.42, lp: 1000, pan: 0, rev: 0.55, dly: 0 },
  bass:  { type: 'bass', wave: 'tri4', a: 0.02, s: 0.8, d: 0.9, r: 0.18, level: 0.42, lp: 1100, pan: 0, rev: 0.06, dly: 0 },
  hat:   { type: 'hat', dec: 0.022, level: 0.09, hp: 6500, pan: 0.3, rev: 0.2, dly: 0.1 },
  // intensity layer (bus gain follows setIntensity)
  ibass: { type: 'pluck', wave: 'p25', osc: 1, a: 0.01, dec: 0.24, level: 0.95, lp: 560, pan: 0, rev: 0.05, dly: 0, int: true },
  ihat:  { type: 'hat', dec: 0.018, level: 0.11, hp: 7500, pan: -0.3, rev: 0.15, dly: 0.12, int: true },
  iarp:  { type: 'pluck', wave: 'p25', osc: 1, a: 0.006, dec: 0.12, level: 0.32, lp: 2100, pan: 0.3, rev: 0.25, dly: 0.35, spread: 0.4, int: true },
};

// ------------------------------------------------------------------ compositions
// chords: { name: [bassMidi, [voicing...]] }. Sections list per-bar chords.
// Phrase degrees are relative to `leadRoot` in `scale`.
const TRACKS = {
  // E minor, 3/4 waltz, music-box theme. The game's motif in its plainest form.
  title: {
    bpm: 70, meter: 3, scale: 'aeolian', leadRoot: 76, seed: 11, dly: 0.75, fb: 0.38, rev: 1.0,
    inst: { box: { level: 0.55 }, lead: { level: 0.4, lp: 1900 }, arp: { wave: 'tri4', level: 0.34, dec: 0.5, lp: 3000, pan: 0.2 } },
    chords: {
      Em9: [40, [55, 59, 62, 66]], Cmaj7: [36, [55, 59, 64, 67]], Gadd9: [43, [57, 59, 62, 67]], D6: [38, [54, 57, 62, 64]],
      Am9: [45, [55, 59, 60, 64]], EmB: [47, [55, 59, 64, 66]], B7sus: [47, [54, 57, 59, 64]], Bm7: [47, [54, 57, 62, 66]],
      DF: [42, [54, 57, 62, 64]], Gmaj7: [43, [54, 59, 62, 67]],
    },
    phrases: {
      A: '0:1.5 5:.5 4:1 | 2:1 1:2 | r:1 2:.5 4:.5 7:1 | 6:2 4:1 | 0:1.5 5:.5 4:1 | 2:1 1:1 2:1 | -1:1 0:2 | r:3',
      A2: '0:1.5 5:.5 4:1 | 2:1 1:2 | r:1 2:.5 4:.5 7:1 | 8:2 6:1 | 7:1.5 5:.5 4:1 | 2:1 4:1 5:1 | 4:1 1:1 0:1 | 0:3',
      B: '7:1 6:.5 7:.5 9:1 | 8:2 6:1 | 6:1 4:.5 6:.5 8:1 | 7:3 | 7:1 6:.5 7:.5 9:1 | 11:2 9:1 | 9:1 8:1 7:1 | 7:2 r:1',
      B2: '7:1 6:.5 7:.5 9:1 | 8:2 6:1 | 6:1 4:.5 6:.5 8:1 | 7:2 4:1 | 7:1 6:.5 7:.5 9:1 | 11:2 12:1 | 11:1 9:1 8:1 | 7:3',
      coda: '0:1.5 5:.5 4:1 | 2:1 1:2 | r:3 | 0:3',
    },
    arps: {
      a: { div: 2, seq: [0, 2, 4, 5, 4, 2], oct: 12, vel: 0.5, dur: 0.5 },
      b: { div: 2, seq: [1, 3, 5, 6, 5, 3], oct: 12, vel: 0.45, dur: 0.5 },
      c: { div: 2, seq: [0, null, 4, null, 6, null], oct: 12, vel: 0.4, dur: 0.5 },
    },
    bass: { hold: [[0, 3, 'r', 0.8]], waltz: [[0, 2, 'r', 0.9], [2, 1, '5', 0.45]] },
    sections: [
      { bars: 4, chords: 'Em9 Cmaj7 Gadd9 D6', arp: 'c', bass: null, pad: 0.8 },
      { bars: 8, chords: 'Em9 Cmaj7 Gadd9 D6 Am9 Cmaj7 EmB B7sus', lead: ['A', 'A2'], leadInst: 'box', arp: 'a', bass: 'hold' },
      { bars: 8, chords: 'Em9 Cmaj7 Gadd9 D6 Am9 Cmaj7 EmB B7sus', lead: ['A2', 'A'], leadInst: 'lead', leadOct: -12, dbl: 'box', arp: 'b', bass: 'waltz' },
      { bars: 8, chords: 'Cmaj7 D6 Bm7 Em9 Cmaj7 DF Gmaj7 B7sus', lead: ['B', 'B2'], leadInst: 'box', arp: 'a', bass: 'waltz', hats: 0.35 },
      { bars: 4, chords: 'Em9 Cmaj7 Am9 B7sus', bass: 'hold', pad: 0.9, sparkle: 0.5 },
      { bars: 8, chords: 'Em9 Cmaj7 Gadd9 D6 Am9 Cmaj7 EmB B7sus', lead: ['A', 'A2'], leadInst: 'box', arp: 'b', bass: 'waltz' },
      { bars: 8, chords: 'Cmaj7 D6 Bm7 Em9 Cmaj7 DF Gmaj7 B7sus', lead: ['B2', 'B'], leadInst: 'lead', leadOct: -12, dbl: 'box', arp: 'a', bass: 'waltz' },
      { bars: 4, chords: 'Cmaj7 Gadd9 Em9 Em9', lead: ['coda'], leadInst: 'box', arp: 'c', bass: 'hold', noDrop: true },
    ],
    int: {
      bass: [[0, 'r', 1], [0.5, 'r', 0.5], [1, 'o', 0.7], [1.5, 'r', 0.5], [2, '5', 0.7], [2.5, 'r', 0.5]],
      hat: [0, 0.5, 0.2, 0.9, 0.2, 0.7],
      arp: { div: 4, seq: [0, 2, 4, 6, 7, 6, 4, 2, 1, 3, 5, 3], oct: 12, vel: 0.5, dur: 0.25 },
    },
  },

  // D dorian, 78 bpm, golden-hour pastoral: pulse lead, triangle bass, rolling arps.
  amber: {
    bpm: 78, meter: 4, scale: 'dorian', leadRoot: 62, seed: 23, dly: 0.75, fb: 0.36, rev: 0.85,
    chords: {
      Dm9: [38, [53, 57, 60, 64]], Gadd9: [43, [57, 59, 62, 67]], Cadd9: [36, [55, 60, 62, 64]], Bbmaj7: [34, [53, 57, 62, 65]],
      Fmaj9: [41, [55, 57, 60, 64]], Asus: [45, [57, 59, 62, 64]], Em7: [40, [55, 59, 62, 64]],
    },
    phrases: {
      A: 'r:1 0:.5 5:1.5 4:.5 2:.5 | 1:2 r:.5 -1:.5 0:.5 1:.5 | 2:1.5 1:.5 0:1 4:1 | 1:3 r:1 | r:1 0:.5 b5:1.5 4:.5 2:.5 | 1:1 2:1 4:2 | 3:1.5 2:.5 1:1 0:1 | 1:3 r:1',
      A2: 'r:1 0:.5 5:1.5 4:.5 2:.5 | 1:2 r:.5 4:.5 5:.5 7:.5 | 9:1.5 8:.5 7:1 4:1 | 8:3 r:1 | r:1 7:.5 b12:1.5 11:.5 9:.5 | 8:1 9:1 11:2 | 10:1.5 9:.5 8:1 7:1 | 8:3 r:1',
      B: '7:1.5 6:.5 4:2 | 6:1 4:.5 3:.5 1:2 | 3:1.5 4:.5 5:1 7:1 | 7:3 r:1 | 7:1.5 6:.5 4:1 b5:1 | 4:2 2:1 4:1 | 5:2 4:1 3:1 | 4:3 r:1',
      B2: '7:1.5 6:.5 4:2 | 6:1 4:.5 3:.5 1:2 | 3:1.5 4:.5 5:1 7:1 | 9:2 8:1 7:1 | 7:1.5 6:.5 4:1 b5:1 | 4:1 2:1 1:1 2:1 | 4:2 3:1 1:1 | 0:3 r:1',
    },
    arps: {
      roll: { div: 2, seq: [0, 1, 2, 3, 5, 3, 2, 1], oct: 0, vel: 0.55, dur: 0.5 },
      lilt: { div: 2, seq: [0, null, 2, 3, null, 4, 3, null], oct: 12, vel: 0.45, dur: 0.5 },
      high: { div: 2, seq: [4, 3, 5, 2, 6, 3, 5, 1], oct: 0, vel: 0.4, dur: 0.5 },
    },
    bass: {
      hold: [[0, 4, 'r', 0.8]],
      walk: [[0, 1.5, 'r', 1], [1.5, 0.5, '5', 0.5], [2, 1.5, 'o', 0.55], [3.5, 0.5, '5', 0.4]],
      half: [[0, 2, 'r', 0.9], [2, 2, '5', 0.55]],
    },
    sections: [
      { bars: 4, chords: 'Dm9 Gadd9 Dm9 Cadd9', arp: 'roll', bass: 'hold', bassFrom: 2, pad: 0.8 },
      { bars: 8, chords: 'Dm9 Gadd9 Dm9 Cadd9 Bbmaj7 Fmaj9 Gadd9 Asus', lead: ['A', 'A2'], arp: 'roll', bass: 'walk' },
      { bars: 8, chords: 'Dm9 Gadd9 Dm9 Cadd9 Bbmaj7 Fmaj9 Gadd9 Asus', lead: ['A2', 'A'], arp: 'lilt', bass: 'walk', echoes: 0.3 },
      { bars: 8, chords: 'Fmaj9 Cadd9 Gadd9 Dm9 Bbmaj7 Fmaj9 Gadd9 Gadd9', lead: ['B', 'B2'], arp: 'high', bass: 'half', hats: 0.3 },
      { bars: 4, chords: 'Dm9 Gadd9 Bbmaj7 Asus', bass: 'hold', pad: 0.9, sparkle: 0.4 },
      { bars: 8, chords: 'Dm9 Gadd9 Dm9 Cadd9 Bbmaj7 Fmaj9 Gadd9 Asus', lead: ['A', 'A2'], leadInst: 'echo', arp: 'roll', bass: 'walk', echoes: 0.2 },
      { bars: 8, chords: 'Fmaj9 Cadd9 Gadd9 Dm9 Bbmaj7 Fmaj9 Gadd9 Gadd9', lead: ['B2', 'B'], arp: 'lilt', bass: 'half', hats: 0.25 },
      { bars: 4, chords: 'Dm9 Cadd9 Bbmaj7 Asus', arp: 'roll', bass: 'hold', pad: 0.85 },
    ],
    int: {
      bass: [[0, 'r', 1], [0.5, 'r', 0.45], [1, 'o', 0.7], [1.5, 'r', 0.45], [2, '5', 0.8], [2.5, 'r', 0.45], [3, 'o', 0.7], [3.5, '5', 0.5]],
      hat: [0.15, 0.6, 0.2, 0.9, 0.15, 0.6, 0.2, 0.9],
      arp: { div: 4, seq: [0, 2, 4, 2, 1, 3, 5, 3, 2, 4, 6, 4, 3, 5, 7, 5], oct: 12, vel: 0.5, dur: 0.25 },
    },
  },

  // A minor with a lydian lift (F#), 60 bpm, night: deep pad, square bells, distant lead.
  mire: {
    bpm: 60, meter: 4, scale: 'aeolian', leadRoot: 69, seed: 37, dly: 0.75, fb: 0.5, rev: 1.25,
    inst: { pad: { det: 13, lp: 800, level: 0.4 }, bass: { level: 0.4, lp: 700 }, arp: { wave: 'p12', dec: 0.3, level: 0.22, lp: 1800 } },
    chords: {
      Am9: [45, [48, 52, 55, 59]], F7s11: [41, [48, 52, 57, 59]], C7s11: [36, [52, 54, 55, 59]], G6: [43, [50, 52, 55, 59]],
      Em7: [40, [50, 55, 59, 62]], Esus: [40, [50, 52, 57, 59]], Dm9: [38, [48, 52, 53, 57]],
    },
    phrases: {
      A: 'r:2 0:1.5 5:.5 | 4:3 r:1 | 2:1.5 1:.5 4:2 | r:4 | r:1 #5:1 4:1 2:1 | 1:3 r:1 | r:2 6:1 4:1 | 1:2 r:2',
      A2: 'r:2 0:1.5 5:.5 | 4:2 2:1 4:1 | 7:3 r:1 | 6:1.5 4:.5 1:2 | r:1 #5:1 4:1 2:1 | 1:2 2:1 1:1 | 0:3 r:1 | r:4',
      B: '4:2 5:1 3:1 | 1:3 r:1 | 2:1 1:1 2:1 4:1 | #5:2 4:2 | 3:2 5:1 7:1 | 6:3 r:1 | 4:1.5 2:.5 1:2 | r:4',
    },
    arps: {
      drip: { div: 2, seq: [7, null, null, 5, null, 6, null, null], oct: 12, vel: 0.5, dur: 1 },
    },
    bass: { hold: [[0, 4, 'r', 0.9]], swell: [[0, 3, 'r', 0.9], [3, 1, '5', 0.35]] },
    sections: [
      { bars: 4, chords: 'Am9 Am9 F7s11 F7s11', bass: 'hold', bassFrom: 2, pad: 0.85, bells: 0.5 },
      { bars: 8, chords: 'Am9 Am9 F7s11 F7s11 C7s11 G6 Em7 Esus', lead: ['A', 'A2'], leadInst: 'echo', bass: 'hold', bells: 0.35 },
      { bars: 4, chords: 'Am9 F7s11 Am9 Esus', bass: 'hold', pad: 0.9, bells: 0.7 },
      { bars: 8, chords: 'Dm9 Am9 F7s11 C7s11 Dm9 Em7 F7s11 Esus', lead: ['B'], leadInst: 'echo', arp: 'drip', bass: 'swell', bells: 0.25 },
      { bars: 4, chords: 'F7s11 C7s11 Am9 Am9', bass: 'hold', pad: 0.85, bells: 0.6 },
      { bars: 8, chords: 'Am9 Am9 F7s11 F7s11 C7s11 G6 Em7 Esus', lead: ['A2', 'A'], leadInst: 'echo', dbl: 'bell', arp: 'drip', bass: 'swell', bells: 0.3 },
      { bars: 4, chords: 'F7s11 F7s11 Am9 Am9', bass: 'hold', pad: 0.8, bells: 0.55 },
    ],
    int: {
      bass: [[0, 'r', 1], [0.5, 'r', 0.4], [1, 'r', 0.7], [1.5, 'r', 0.4], [2, 'r', 0.9], [2.5, 'r', 0.4], [3, '5', 0.7], [3.5, 'r', 0.45]],
      bassOct: 0,
      hat: [0, 0.4, 0, 0.8, 0, 0.4, 0, 0.8],
      arp: { div: 4, seq: [4, 6, 8, 6, 5, 7, 9, 7, 4, 6, 8, 6, 3, 5, 7, 5], oct: 12, vel: 0.45, dur: 0.25 },
    },
  },

  // F major (lydian colour), 76 bpm, dawn: major-7 pads, shimmering 16th arps, soaring lead.
  rose: {
    bpm: 76, meter: 4, scale: 'major', leadRoot: 65, seed: 53, dly: 0.75, fb: 0.4, rev: 1.05,
    inst: { lead: { wave: 'p25', a: 0.11, vib: 11, lp: 2100, level: 0.5, rev: 0.5, dly: 0.3 } },
    chords: {
      Fmaj9: [41, [57, 60, 64, 67]], Dm9: [38, [53, 57, 60, 64]], Bbmaj9: [34, [57, 60, 62, 65]], Csus: [36, [55, 58, 60, 65]],
      C: [36, [55, 60, 64, 67]], Am7: [45, [57, 60, 64, 67]], Gm9: [43, [53, 57, 58, 62]], BbC: [36, [53, 58, 62, 65]],
    },
    phrases: {
      A: 'r:.5 0:.5 5:2 4:.5 2:.5 | 1:2 r:1 2:.5 4:.5 | 6:2 5:1 4:1 | 4:3 r:1 | r:.5 0:.5 5:2 4:.5 7:.5 | 6:2 4:1 2:1 | 3:1.5 2:.5 1:1 3:1 | 2:3 r:1',
      A2: 'r:.5 0:.5 5:2 4:.5 2:.5 | 1:2 r:1 2:.5 4:.5 | 6:2 5:1 4:1 | 4:3 r:1 | r:.5 7:.5 9:1.5 8:.5 7:1 | 6:1.5 7:.5 4:2 | 3:1 5:1 8:1.5 7:.5 | 5:3 r:1',
      B: '7:1.5 9:.5 8:2 | 6:1 7:1 4:2 | 6:1.5 7:.5 9:1 11:1 | 8:3 r:1 | 7:1.5 9:.5 8:1 7:1 | 6:2 5:1 4:1 | 2:2 1:1 0:1 | 0:3 r:1',
      B2: '7:1.5 9:.5 8:2 | 6:1 7:1 4:2 | 6:1.5 7:.5 9:1 11:1 | 12:3 r:1 | 11:1.5 9:.5 8:1 7:1 | 6:1 7:1 8:2 | 9:1 8:.5 7:.5 4:2 | 7:3 r:1',
    },
    arps: {
      shim: { inst: 'shim', div: 4, seq: [0, 2, 4, 6, 7, 5, 3, 1, 2, 4, 6, 7, 6, 4, 2, 1], oct: 12, vel: 0.55, dur: 0.25 },
      shimLite: { inst: 'shim', div: 4, seq: [0, null, 4, null, 7, null, 5, null, 2, null, 6, null, 7, null, 3, null], oct: 12, vel: 0.5, dur: 0.25 },
      rise: { inst: 'shim', div: 4, seq: [0, 1, 2, 3, 4, 5, 6, 7, 3, 4, 5, 6, 7, null, null, null], oct: 12, vel: 0.5, dur: 0.25 },
    },
    bass: {
      hold: [[0, 4, 'r', 0.8]],
      lift: [[0, 2, 'r', 0.95], [2, 1.5, '5', 0.55], [3.5, 0.5, 'o', 0.4]],
    },
    sections: [
      { bars: 4, chords: 'Fmaj9 Dm9 Bbmaj9 Csus', arp: 'shimLite', bass: 'hold', bassFrom: 2, pad: 0.85 },
      { bars: 8, chords: 'Fmaj9 Dm9 Bbmaj9 Csus Fmaj9 Am7 Gm9 BbC', lead: ['A', 'A2'], arp: 'shimLite', bass: 'lift' },
      { bars: 8, chords: 'Fmaj9 Dm9 Bbmaj9 Csus Fmaj9 Am7 Gm9 BbC', lead: ['A2', 'A'], arp: 'shim', bass: 'lift', echoes: 0.25 },
      { bars: 8, chords: 'Bbmaj9 C Am7 Dm9 Bbmaj9 C Fmaj9 Fmaj9', lead: ['B', 'B2'], arp: 'rise', bass: 'lift', hats: 0.3 },
      { bars: 4, chords: 'Fmaj9 Dm9 Bbmaj9 BbC', bass: 'hold', pad: 0.9, arp: 'shimLite', arpThin: 0.5 },
      { bars: 8, chords: 'Bbmaj9 C Am7 Dm9 Bbmaj9 C Fmaj9 Fmaj9', lead: ['B2', 'B'], dbl: 'box', arp: 'shim', bass: 'lift', hats: 0.25 },
      { bars: 8, chords: 'Fmaj9 Dm9 Bbmaj9 Csus Fmaj9 Am7 Gm9 BbC', lead: ['A', 'A2'], leadInst: 'echo', arp: 'shimLite', bass: 'lift', echoes: 0.2 },
    ],
    int: {
      bass: [[0, 'r', 1], [0.5, 'o', 0.5], [1, 'r', 0.7], [1.5, 'o', 0.5], [2, '5', 0.8], [2.5, 'o', 0.5], [3, 'r', 0.7], [3.5, '5', 0.5]],
      hat: [0.1, 0.55, 0.2, 0.85, 0.1, 0.55, 0.2, 0.85],
      arp: { div: 2, seq: [0, 2, 1, 3, 2, 4, 3, 5], oct: 0, vel: 0.6, dur: 0.5, inst: 'iarp' },
    },
  },
  // E phrygian, 60 bpm, a glowing cavern: sub pad, water-drop plucks, glassy bell lead, a lift to E major.
  deep: {
    bpm: 60, meter: 4, scale: 'phrygian', leadRoot: 76, seed: 71, dly: 0.75, fb: 0.52, rev: 1.5,
    inst: {
      bell: { level: 0.4, lp: 3400, dec: 1.5, rev: 0.85, dly: 0.45 },
      arp: { wave: 'p12', dec: 0.06, a: 0.002, level: 0.3, lp: 3600, pan: 0, spread: 0.7, rev: 0.75, dly: 0.55, chirp: 0.82 },
      pad: { det: 11, lp: 700, level: 0.46, a: 3 },
      bass: { level: 0.36, lp: 500 },
      box: { level: 0.4, rev: 0.8 },
    },
    chords: {
      Em11: [40, [50, 55, 57, 59]], Fmaj7: [41, [52, 57, 60, 64]], Cmaj9: [36, [55, 59, 62, 64]], Dadd9: [38, [54, 57, 62, 64]],
      Am9: [45, [55, 59, 60, 64]], Gmaj7: [43, [54, 59, 62, 66]], Eadd9: [40, [54, 56, 59, 64]],
    },
    phrases: {
      A: 'r:2 0:1.5 5:.5 | 4:3 r:1 | 2:1.5 1:.5 2:2 | r:4 | r:1 0:1 5:1 4:1 | 2:2 #1:2 | 0:3 r:1 | r:4',
      A2: 'r:2 0:1.5 5:.5 | 4:2 7:2 | 6:1.5 5:.5 4:2 | r:4 | r:1 7:1 9:1 7:1 | 7:2 #8:2 | 7:3 r:1 | r:4',
      B: '4:2 5:1 6:1 | #1:3 r:1 | 2:1.5 4:.5 6:2 | 4:4 | 3:2 2:1 0:1 | #1:2 4:2 | #2:4 | r:4',
    },
    arps: {
      drip: { div: 4, seq: [8, null, null, null, null, null, 11, null, null, 9, null, null, null, null, null, null], oct: 0, vel: 0.6, dur: 0.25 },
      drip2: { div: 4, seq: [null, null, 10, null, null, null, null, 8, null, null, null, null, 11, null, 9, null], oct: 0, vel: 0.55, dur: 0.25 },
    },
    bass: { hold: [[0, 4, 'r', 0.9]], swell: [[0, 3, 'r', 0.9], [3, 1, '5', 0.35]] },
    sections: [
      { bars: 4, chords: 'Em11 Em11 Fmaj7 Fmaj7', arp: 'drip', arpThin: 0.3, bass: 'hold', bassFrom: 2, pad: 0.85 },
      { bars: 8, chords: 'Em11 Em11 Fmaj7 Fmaj7 Cmaj9 Dadd9 Em11 Em11', lead: ['A', 'A2'], leadInst: 'bell', arp: 'drip', bass: 'hold' },
      { bars: 4, chords: 'Em11 Fmaj7 Am9 Em11', bass: 'hold', pad: 0.9, arp: 'drip2', arpThin: 0.5, sparkle: 0.4 },
      { bars: 8, chords: 'Cmaj9 Dadd9 Gmaj7 Cmaj9 Am9 Dadd9 Eadd9 Eadd9', lead: ['B'], leadInst: 'bell', dbl: 'box', arp: 'drip2', bass: 'swell' },
      { bars: 8, chords: 'Em11 Em11 Fmaj7 Fmaj7 Cmaj9 Dadd9 Em11 Em11', lead: ['A2', 'A'], leadInst: 'echo', arp: 'drip', bass: 'swell', echoes: 0.3 },
      { bars: 4, chords: 'Fmaj7 Cmaj9 Dadd9 Eadd9', bass: 'hold', pad: 0.9, bells: 0.35, arp: 'drip', arpThin: 0.5 },
      { bars: 8, chords: 'Cmaj9 Dadd9 Gmaj7 Cmaj9 Am9 Dadd9 Eadd9 Eadd9', lead: ['B'], leadInst: 'bell', arp: 'drip', bass: 'swell' },
      { bars: 4, chords: 'Em11 Em11 Fmaj7 Em11', bass: 'hold', pad: 0.8, arp: 'drip2', arpThin: 0.4, sparkle: 0.3 },
    ],
    int: {
      bass: [[0, 'r', 1], [0.5, 'r', 0.4], [1, 'r', 0.7], [1.5, 'r', 0.4], [2, 'r', 0.9], [2.5, 'r', 0.4], [3, '5', 0.7], [3.5, 'r', 0.45]],
      hat: [0, 0.35, 0, 0.7, 0, 0.35, 0, 0.7],
      arp: { div: 4, seq: [4, 6, 8, 6, 5, 7, 9, 7, 4, 6, 8, 6, 3, 5, 7, 5], oct: 12, vel: 0.42, dur: 0.25 },
    },
  },

  // G minor, 90 bpm, the storm finale: urgent pulse bass, building arps, brave B-section lead, G major lift.
  storm: {
    bpm: 90, meter: 4, scale: 'aeolian', leadRoot: 67, seed: 89, dly: 0.75, fb: 0.34, rev: 0.9,
    inst: {
      lead: { level: 0.5, lp: 2400, vib: 10 },
      bass: { level: 0.34, a: 0.008, s: 0.55, d: 0.25, r: 0.06, lp: 900 },
      arp: { wave: 'p25', level: 0.24, dec: 0.13, lp: 2400, spread: 0.45 },
      pad: { level: 0.38, lp: 1100 },
      ibass: { level: 1.1, dec: 0.2, lp: 300 },
    },
    chords: {
      Gm9: [43, [53, 57, 58, 62]], Ebmaj7: [39, [55, 58, 62, 67]], Bbadd9: [46, [53, 58, 60, 62]], Fsus: [41, [53, 58, 60, 65]],
      F: [41, [53, 57, 60, 65]], Cm9: [36, [55, 58, 62, 63]], D7sus: [38, [55, 57, 60, 62]], D: [38, [54, 57, 62, 66]],
      Gadd9: [43, [57, 59, 62, 67]], Cadd9: [36, [55, 60, 62, 64]], Em7: [40, [55, 59, 62, 64]], Dmaj: [38, [54, 57, 62, 64]],
    },
    phrases: {
      A: '0:1 5:1 4:.5 2:.5 1:1 | r:1 -1:.5 0:.5 1:1 2:1 | 4:1.5 2:.5 1:1 0:1 | 3:3 r:1 | 0:1 5:1 4:.5 2:.5 1:1 | r:1 2:.5 4:.5 7:1 6:1 | 5:1.5 4:.5 2:1 3:1 | 1:3 r:1',
      A2: '0:1 5:1 4:.5 2:.5 1:1 | r:1 -1:.5 0:.5 1:1 2:1 | 4:1.5 2:.5 1:1 0:1 | 3:3 r:1 | 7:1 12:1 11:.5 9:.5 8:1 | r:1 9:.5 11:.5 12:1 11:1 | 12:1.5 11:.5 9:1 10:1 | 8:3 r:1',
      B: '4:1.5 5:.5 6:2 | 7:3 4:1 | 5:1.5 6:.5 8:2 | 7:4 | 4:1.5 5:.5 6:2 | 7:2 9:2 | 8:1.5 7:.5 5:1 4:1 | #6:4',
      B2: '4:1.5 5:.5 6:2 | 7:3 9:1 | 10:1.5 9:.5 8:2 | 7:4 | 11:1.5 10:.5 9:2 | 7:2 9:2 | 10:1 9:1 8:1 7:1 | #6:4',
      L: '0:1 5:1 4:1 2:1 | 1:3 r:1 | 2:1.5 4:.5 7:2 | 6:2 5:1 4:1 | 7:1 12:1 11:1 9:1 | 8:3 4:1 | 5:1.5 6:.5 8:2 | 7:4',
      coda: '0:1 5:1 4:1 2:1 | 1:4 | r:4 | 0:4',
    },
    arps: {
      a8: { div: 2, seq: [0, 2, 4, 2, 1, 3, 5, 3], oct: 12, vel: 0.5, dur: 0.5 },
      a16: { div: 4, seq: [0, 2, 4, 6, 4, 2, 1, 3, 5, 7, 5, 3, 2, 4, 6, 8], oct: 12, vel: 0.5, dur: 0.25 },
      rise: { div: 4, seq: [0, 1, 2, 3, 4, 5, 6, 7, 4, 5, 6, 7, 8, 9, 10, 11], oct: 12, vel: 0.45, dur: 0.25 },
    },
    bass: {
      hold: [[0, 4, 'r', 0.8]],
      drive: [[0, 0.5, 'r', 1], [0.5, 0.5, 'r', 0.55], [1, 0.5, 'o', 0.7], [1.5, 0.5, 'r', 0.55], [2, 0.5, 'r', 0.9], [2.5, 0.5, 'r', 0.55], [3, 0.5, 'o', 0.7], [3.5, 0.5, '5', 0.6]],
      push: [[0, 1.5, 'r', 1], [1.5, 0.5, 'r', 0.6], [2, 1, '5', 0.75], [3, 0.5, 'o', 0.6], [3.5, 0.5, 'r', 0.6]],
    },
    sections: [
      { bars: 4, chords: 'Gm9 Ebmaj7 Gm9 Ebmaj7', arp: 'a8', bass: 'drive', bassFrom: 2, pad: 0.8 },
      { bars: 8, chords: 'Gm9 Ebmaj7 Bbadd9 Fsus Gm9 Ebmaj7 Cm9 D7sus', lead: ['A', 'A2'], arp: 'a8', bass: 'drive' },
      { bars: 8, chords: 'Gm9 Ebmaj7 Bbadd9 Fsus Gm9 Ebmaj7 Cm9 D7sus', lead: ['A2', 'A'], arp: 'a16', bass: 'drive', hats: 0.45 },
      { bars: 8, chords: 'Ebmaj7 Bbadd9 F Gm9 Ebmaj7 Bbadd9 Cm9 D', lead: ['B', 'B2'], dbl: 'box', arp: 'a16', bass: 'push', hats: 0.5 },
      { bars: 4, chords: 'Gm9 Ebmaj7 Cm9 D7sus', pad: 0.9, arp: 'a8', arpThin: 0.45, sparkle: 0.4 },
      { bars: 8, chords: 'Gm9 Ebmaj7 Bbadd9 Fsus Gm9 Ebmaj7 Cm9 D7sus', lead: ['A', 'A2'], leadInst: 'echo', arp: 'a16', bass: 'drive', hats: 0.35 },
      { bars: 8, chords: 'Ebmaj7 Bbadd9 F Gm9 Ebmaj7 Bbadd9 Cm9 D', lead: ['B2', 'B'], dbl: 'box', arp: 'rise', bass: 'push', hats: 0.55 },
      { bars: 8, chords: 'Gadd9 Cadd9 Em7 Dmaj Gadd9 Cadd9 Dmaj Gadd9', scale: 'major', lead: ['L'], dbl: 'box', arp: 'a16', bass: 'push', hats: 0.4, noDrop: true },
      { bars: 4, chords: 'Gadd9 Cadd9 Gadd9 Gadd9', scale: 'major', lead: ['coda'], leadInst: 'box', arp: 'a8', bass: 'hold', pad: 0.85, noDrop: true },
    ],
    int: { // heartbeat: lub-dub twice a bar
      bass: [[0, 'r', 1], [0.33, 'r', 0.6], [2, 'r', 1], [2.33, 'r', 0.6]],
      bassOct: -12,
      hat: [0.2, 0.6, 0.25, 0.9, 0.2, 0.6, 0.25, 0.9],
      arp: { div: 4, seq: [0, 2, 4, 2, 1, 3, 5, 3, 2, 4, 6, 4, 3, 5, 7, 5], oct: 24, vel: 0.4, dur: 0.25 },
    },
  },
};
export const MUSIC_TRACKS = Object.keys(TRACKS);

// pre-parse
for (const def of Object.values(TRACKS)) {
  def.parsed = {};
  for (const [k, s] of Object.entries(def.phrases)) {
    const bars = parsePhrase(s);
    bars.forEach((b, i) => { if (Math.abs(b.len - def.meter) > 1e-6) throw new Error(`phrase ${k} bar ${i + 1} has ${b.len} beats`); });
    def.parsed[k] = bars;
  }
  // flatten arrangement
  def.arr = [];
  def.sections.forEach((sec, si) => {
    const names = sec.chords.split(/\s+/);
    for (let i = 0; i < sec.bars; i++) {
      const c = names[i % names.length];
      if (!def.chords[c]) throw new Error('unknown chord ' + c);
      def.arr.push({ sec, si, bis: i, secStart: def.arr.length - i, chord: c });
    }
  });
  def.arr.forEach((cell, i) => {
    const prev = def.arr[i - 1];
    cell.chordStart = !prev || prev.chord !== cell.chord || prev.si !== cell.si;
    let run = 1; while (def.arr[i + run] && def.arr[i + run].chord === cell.chord && def.arr[i + run].si === cell.si) run++;
    cell.run = run;
  });
  def.instCfg = {};
  for (const [k, v] of Object.entries(INST)) def.instCfg[k] = Object.assign({}, v, (def.inst || {})[k]);
}

// ------------------------------------------------------------------ shared resources
const RES = new WeakMap();
function resources(ctx) {
  let r = RES.get(ctx); if (r) return r;
  r = {};
  const pulse = (duty, N = 40, soft = 18) => {
    const re = new Float32Array(N + 1), im = new Float32Array(N + 1);
    for (let n = 1; n <= N; n++) re[n] = (2 / (n * Math.PI)) * Math.sin(n * Math.PI * duty) / (1 + (n / soft) * (n / soft));
    return ctx.createPeriodicWave(re, im);
  };
  r.p50 = pulse(0.5); r.p33 = pulse(0.33, 32, 10); r.p25 = pulse(0.25); r.p12 = pulse(0.125);
  // 4-bit stepped triangle (32 steps), Fourier series computed numerically
  {
    const N = 36, M = 2048, re = new Float32Array(N + 1), im = new Float32Array(N + 1);
    const steps = []; for (let i = 0; i < 32; i++) steps.push(i < 16 ? 15 - i : i - 16);
    for (let n = 1; n <= N; n++) {
      let c = 0, s = 0;
      for (let k = 0; k < M; k++) { const v = steps[Math.floor((k * 32) / M)] / 7.5 - 1; const ph = (2 * Math.PI * n * k) / M; c += v * Math.cos(ph); s += v * Math.sin(ph); }
      const roll = 1 / (1 + (n / 14) * (n / 14));
      re[n] = (2 * c / M) * roll; im[n] = (2 * s / M) * roll;
    }
    r.tri4 = ctx.createPeriodicWave(re, im);
  }
  // LFSR noise (NES style), each step held 2 samples
  {
    const len = Math.floor(ctx.sampleRate * 1), b = ctx.createBuffer(1, len, ctx.sampleRate), d = b.getChannelData(0);
    let reg = 1, v = 0;
    for (let i = 0; i < len; i++) { if (i % 2 === 0) { const bit = (reg ^ (reg >> 1)) & 1; reg = (reg >> 1) | (bit << 14); v = (reg & 1) ? 0.8 : -0.8; } d[i] = v; }
    r.noise = b;
  }
  // procedural stereo hall: pre-delay, sparse early reflections, darkening tail
  {
    const sr = ctx.sampleRate, sec = 3.8, len = Math.floor(sr * sec), b = ctx.createBuffer(2, len, sr);
    const rnd = mulberry(1234);
    for (let ch = 0; ch < 2; ch++) {
      const d = b.getChannelData(ch); let lp = 0;
      const pre = Math.floor(sr * (0.018 + ch * 0.007));
      for (let i = pre; i < len; i++) {
        const x = (i - pre) / (len - pre);
        const cut = 0.5 * Math.pow(1 - x, 1.6) + 0.03;       // one-pole coefficient: gets darker
        lp += cut * ((rnd() * 2 - 1) - lp);
        d[i] = lp * Math.pow(1 - x, 2.2) * Math.min(1, (i - pre) / (sr * 0.03)) * 0.9;
      }
      for (let k = 0; k < 9; k++) { const at = pre + Math.floor(sr * (0.01 + rnd() * 0.07)); d[at] += (rnd() - 0.5) * 0.6; }
    }
    r.impulse = b;
  }
  RES.set(ctx, r);
  return r;
}

const CRUSH_SRC = `
class MosswingCrush extends AudioWorkletProcessor {
  static get parameterDescriptors() { return [{ name: 'bits', defaultValue: 9 }, { name: 'hold', defaultValue: 2 }]; }
  constructor() { super(); this.ph = 0; this.l = 0; this.r = 0; }
  process(inputs, outputs, p) {
    const i = inputs[0], o = outputs[0];
    if (!i || !i.length) { for (const ch of o) ch.fill(0); return true; }
    const q = Math.pow(2, p.bits[0] - 1), hold = p.hold[0], L = i[0], R = i[1] || i[0];
    for (let k = 0; k < o[0].length; k++) {
      if (this.ph <= 0) { this.ph += hold; this.l = Math.round(L[k] * q) / q; this.r = Math.round(R[k] * q) / q; }
      this.ph -= 1; o[0][k] = this.l; if (o[1]) o[1][k] = this.r;
    }
    return true;
  }
}
registerProcessor('mosswing-crush', MosswingCrush);`;

const TIMER_SRC = 'let id=null;onmessage=e=>{if(e.data==="start"){if(id===null)id=setInterval(()=>postMessage(0),25);}else{clearInterval(id);id=null;}};';

// ------------------------------------------------------------------ engine
export class Music {
  constructor(ctx, destination) {
    this.ctx = ctx;
    this.offline = typeof OfflineAudioContext !== 'undefined' && ctx instanceof OfflineAudioContext;
    this.res = resources(ctx);
    this.songs = [];
    this.volume = 1;
    this.level = 0.18;          // calibrated so peaks sit near -18 dBFS
    this.intensity = 0;
    this.lookahead = 0.15;
    this.lastTick = 0;
    this.voices = 0;
    this._buildChain(destination);
    this.ready = this._initCrusher();
  }

  _buildChain(destination) {
    const ctx = this.ctx, G = (v) => { const g = ctx.createGain(); g.gain.value = v; return g; };
    this.out = G(this.level * this.volume); this.out.connect(destination);
    // gentle "tape saturation" glue: tames transient peaks so the mix stays soft
    this.glue = ctx.createDynamicsCompressor();
    this.glue.threshold.value = -22; this.glue.knee.value = 12; this.glue.ratio.value = 2.5;
    this.glue.attack.value = 0.015; this.glue.release.value = 0.35;
    this.glue.connect(this.out);
    this.duckG = G(1); this.duckG.connect(this.glue);
    // tape wow + flutter via a modulated short delay (about +-7 cents)
    this.wob = ctx.createDelay(0.1); this.wob.delayTime.value = 0.014; this.wob.connect(this.duckG);
    const lfo = (f, depth) => { const o = ctx.createOscillator(); o.frequency.value = f; const g = G(depth); o.connect(g); g.connect(this.wob.delayTime); o.start(); return o; };
    this.lfos = [lfo(0.37, 0.0016), lfo(0.11, 0.002), lfo(5.9, 0.00003)];
    // worn cassette tone
    this.hp = ctx.createBiquadFilter(); this.hp.type = 'highpass'; this.hp.frequency.value = 38; this.hp.Q.value = 0.5;
    this.shelf = ctx.createBiquadFilter(); this.shelf.type = 'highshelf'; this.shelf.frequency.value = 3200; this.shelf.gain.value = -3.5;
    this.tape = ctx.createBiquadFilter(); this.tape.type = 'lowpass'; this.tape.frequency.value = 7000; this.tape.Q.value = 0.45;
    this.tape.connect(this.shelf); this.shelf.connect(this.hp); this.hp.connect(this.wob);
    this.mix = G(1); this.mix.connect(this.tape);
    this.crushIn = G(2.5); this.crushWet = G(0); this.mix.connect(this.crushIn); this.crushWet.connect(this.tape);
    // reverb
    this.revIn = G(1); const revHp = ctx.createBiquadFilter(); revHp.type = 'highpass'; revHp.frequency.value = 220;
    this.verb = ctx.createConvolver(); this.verb.buffer = this.res.impulse;
    this.revOut = G(0.9);
    this.revIn.connect(revHp); revHp.connect(this.verb); this.verb.connect(this.revOut); this.revOut.connect(this.mix);
    // ping-pong delay
    this.dlyIn = G(1);
    const dHp = ctx.createBiquadFilter(); dHp.type = 'highpass'; dHp.frequency.value = 320;
    const dLp = ctx.createBiquadFilter(); dLp.type = 'lowpass'; dLp.frequency.value = 2600;
    this.dL = ctx.createDelay(3); this.dR = ctx.createDelay(3); this.fb = G(0.38);
    const merge = ctx.createChannelMerger(2); this.dlyOut = G(0.75);
    this.dlyIn.connect(dHp); dHp.connect(dLp); dLp.connect(this.dL);
    this.dL.connect(this.dR); this.dR.connect(this.fb); this.fb.connect(this.dL);
    this.dL.connect(merge, 0, 0); this.dR.connect(merge, 0, 1);
    merge.connect(this.dlyOut); this.dlyOut.connect(this.mix);
    const dToRev = G(0.35); this.dlyOut.connect(dToRev); dToRev.connect(this.revIn);
  }

  async _initCrusher() {
    const ctx = this.ctx;
    let node = null;
    try {
      if (ctx.audioWorklet && typeof AudioWorkletNode !== 'undefined') {
        if (!ctx.__mosswingCrush) {
          const url = URL.createObjectURL(new Blob([CRUSH_SRC], { type: 'application/javascript' }));
          ctx.__mosswingCrush = ctx.audioWorklet.addModule(url);
        }
        await ctx.__mosswingCrush;
        node = new AudioWorkletNode(ctx, 'mosswing-crush', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2] });
        node.parameters.get('bits').value = 8;
        node.parameters.get('hold').value = ctx.sampleRate / 15000;
      }
    } catch (e) { node = null; }
    if (!node) { // fallback: bit-depth quantiser only
      node = ctx.createWaveShaper();
      const n = 4096, c = new Float32Array(n), q = 128;
      for (let i = 0; i < n; i++) { const x = (i / (n - 1)) * 2 - 1; c[i] = Math.round(x * q) / q; }
      node.curve = c;
    }
    this.crusher = node;
    this.crushIn.connect(node); node.connect(this.crushWet);
    // parallel: dry stays, a little crushed signal mixed in (compensated)
    const t = ctx.currentTime;
    this.crushWet.gain.setValueAtTime(0, t);
    this.crushWet.gain.linearRampToValueAtTime(0.3 / 2.5, t + 0.5);
    return true;
  }

  // ---------------------------------------------------------------- public API
  play(trackKey, { fadeIn = 3 } = {}) {
    const def = TRACKS[trackKey];
    if (!def) return;
    const cur = this.songs.find((s) => !s.stopping);
    if (cur && cur.key === trackKey) return;
    if (cur) cur.fadeOut(Math.max(1.5, fadeIn * 0.9));
    const s = new Song(this, trackKey, def, fadeIn);
    this.songs.push(s);
    // per-track delay times (tempo-synced) and feedback
    const t = this.ctx.currentTime, beat = 60 / def.bpm;
    this.dL.delayTime.setTargetAtTime(beat * def.dly, t, 0.4);
    this.dR.delayTime.setTargetAtTime(beat * def.dly, t, 0.4);
    this.fb.gain.setTargetAtTime(def.fb, t, 0.5);
    this.revOut.gain.setTargetAtTime(0.9 * def.rev, t, 1);
    if (!this.offline) this._startTimer();
  }

  stop({ fadeOut = 2 } = {}) {
    for (const s of this.songs) if (!s.stopping) s.fadeOut(fadeOut);
  }

  get current() { const s = this.songs.find((x) => !x.stopping); return s ? s.key : null; }

  setIntensity(x, at) {
    x = Math.max(0, Math.min(1, +x || 0));
    const t = at != null ? at : this.ctx.currentTime;
    if (at == null && Math.abs(x - this.intensity) < 0.01) return;
    this.intensity = x;
    for (const s of this.songs) s.setIntensity(x, t);
  }

  setVolume(v) {
    this.volume = Math.max(0, Math.min(1, +v || 0));
    this.out.gain.setTargetAtTime(this.level * this.volume, this.ctx.currentTime, 0.08);
  }

  duck(amount = 0.6, seconds = 1.5) {
    const g = this.duckG.gain, t = this.ctx.currentTime;
    g.cancelScheduledValues(t);
    g.setValueAtTime(g.value, t);
    g.setTargetAtTime(Math.max(0, 1 - amount), t, 0.06);
    g.setTargetAtTime(1, t + seconds, 0.7);
  }

  // Disconnects everything (e.g. when the AudioContext is torn down).
  dispose() {
    this._stopTimer();
    for (const s of this.songs) s.destroy();
    this.songs = [];
    for (const o of this.lfos) { try { o.stop(); } catch (e) { /* ignore */ } }
    try { this.out.disconnect(); } catch (e) { /* ignore */ }
  }

  // ---------------------------------------------------------------- scheduler
  _startTimer() {
    if (this.timer || this.worker) return;
    const tick = () => this._tick();
    try {
      const url = URL.createObjectURL(new Blob([TIMER_SRC], { type: 'application/javascript' }));
      this.worker = new Worker(url);
      this.worker.onmessage = tick;
      this.worker.postMessage('start');
    } catch (e) {
      this.worker = null;
      this.timer = setInterval(tick, 25);
    }
    this._tick();
  }

  _stopTimer() {
    if (this.worker) { this.worker.postMessage('stop'); this.worker.terminate(); this.worker = null; }
    if (this.timer) { clearInterval(this.timer); this.timer = null; }
  }

  _tick() {
    const ctx = this.ctx;
    const wall = (typeof performance !== 'undefined' ? performance.now() : Date.now()) / 1000;
    // adapt lookahead when timers get throttled (background tab), relax back after
    const gap = this.lastTick ? wall - this.lastTick : 0.025;
    this.lastTick = wall;
    if (gap * 1.6 > this.lookahead) this.lookahead = Math.min(2, gap * 1.6 + 0.05);
    else this.lookahead = Math.max(0.15, this.lookahead * 0.98);
    if (ctx.state !== 'running') return;
    const now = ctx.currentTime;
    for (const s of this.songs) s.pump(now + this.lookahead, now);
    this.songs = this.songs.filter((s) => { if (s.dead(now)) { s.destroy(); return false; } return true; });
    if (!this.songs.length) this._stopTimer();
  }

  // ---------------------------------------------------------------- offline render
  // Renders `seconds` of a track. intensity: [[time, value], ...]
  static async render(trackKey, seconds, { sampleRate = 44100, intensity = [], fadeIn = 1.5 } = {}) {
    const ctx = new OfflineAudioContext(2, Math.ceil(sampleRate * seconds), sampleRate);
    const m = new Music(ctx, ctx.destination);
    await m.ready;
    m.play(trackKey, { fadeIn });
    for (const [t, v] of intensity) m.setIntensity(v, t);
    const s = m.songs[0];
    s.pump(seconds + 1, 0);
    const buf = await ctx.startRendering();
    return { buffer: buf, song: { bars: s.bar, barDur: s.barDur, loopBars: TRACKS[trackKey].arr.length } };
  }
}

// ------------------------------------------------------------------ one playing piece
class Song {
  constructor(music, key, def, fadeIn) {
    this.m = music; this.ctx = music.ctx; this.key = key; this.def = def;
    const ctx = this.ctx, t = ctx.currentTime;
    this.seed = hashStr(key) ^ def.seed;
    this.barDur = (60 / def.bpm) * def.meter;
    this.bar = 0;
    this.nextBarTime = t + 0.12;
    this.queue = [];
    this.stopping = false;
    this.endAt = Infinity;
    this.intLine = [[t, music.intensity]];
    const G = (v) => { const g = ctx.createGain(); g.gain.value = v; return g; };
    this.dry = G(0); this.rev = G(0); this.dly = G(0);
    this.dry.connect(music.mix); this.rev.connect(music.revIn); this.dly.connect(music.dlyIn);
    for (const g of [this.dry, this.rev, this.dly]) { g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + Math.max(0.05, fadeIn)); }
    this.vib = ctx.createOscillator(); this.vib.frequency.value = 5.1; this.vib.start(t);
    this.buses = {};
    for (const [name, c] of Object.entries(def.instCfg)) {
      const inp = G(c.int ? c.level * music.intensity : c.level);
      const f = ctx.createBiquadFilter();
      if (c.hp) { f.type = 'highpass'; f.frequency.value = c.hp; } else { f.type = 'lowpass'; f.frequency.value = c.lp || 4000; f.Q.value = c.q || 0.4; }
      const pan = ctx.createStereoPanner(); pan.pan.value = c.pan || 0;
      inp.connect(f); f.connect(pan); pan.connect(this.dry);
      const nodes = [inp, f, pan];
      if (c.rev) { const s = G(c.rev); pan.connect(s); s.connect(this.rev); nodes.push(s); }
      if (c.dly) { const s = G(c.dly); pan.connect(s); s.connect(this.dly); nodes.push(s); }
      this.buses[name] = { in: inp, filter: f, cfg: c, nodes };
    }
    // the pad filter breathes slowly
    const plfo = ctx.createOscillator(); plfo.frequency.value = 0.045; const plg = G(def.instCfg.pad.lp * 0.35);
    plfo.connect(plg); plg.connect(this.buses.pad.filter.frequency); plfo.start(t);
    this.padLfo = plfo;
  }

  setIntensity(x, t) {
    this.intLine.push([t, x]);
    if (!this.m.offline && this.intLine.length > 8) this.intLine.splice(0, this.intLine.length - 8);
    for (const b of Object.values(this.buses)) if (b.cfg.int) b.in.gain.setTargetAtTime(b.cfg.level * x, t, 1.1);
    // a touch more air on the lead/arps when things get busy
    const lead = this.buses.lead.filter.frequency;
    lead.setTargetAtTime(this.def.instCfg.lead.lp * (1 + 0.25 * x), t, 1.5);
  }

  intAllowed(t) {
    let cur = null;
    for (const e of this.intLine) if (e[0] <= t + 1e-6) cur = e;
    if (!cur) return false;
    if (cur[1] > 0.004) return true;
    return t < cur[0] + 4.5; // let the fade-out tail finish
  }

  fadeOut(sec) {
    if (this.stopping) return;
    this.stopping = true;
    const t = this.ctx.currentTime;
    for (const g of [this.dry, this.rev, this.dly]) {
      g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0, t + Math.max(0.05, sec));
    }
    this.queue = this.queue.filter((e) => e.t < t + 0.05);
    this.endAt = t + sec + 0.2;
  }

  dead(now) { return now > this.endAt + 5; }

  destroy() {
    try { this.vib.stop(); this.padLfo.stop(); } catch (e) { /* ignore */ }
    for (const b of Object.values(this.buses)) for (const n of b.nodes) n.disconnect();
    for (const g of [this.dry, this.rev, this.dly]) g.disconnect();
    this.queue = [];
  }

  pump(horizon, now) {
    if (!this.stopping) {
      if (!this.m.offline && this.nextBarTime < now - 0.25) { // we stalled: skip ahead on the bar grid
        const skip = Math.ceil((now - this.nextBarTime) / this.barDur);
        this.nextBarTime += skip * this.barDur; this.bar += skip;
        this.queue = this.queue.filter((e) => e.t > now - 0.05 || (e.inst === 'pad' && e.t > now - 1.5));
      }
      while (this.nextBarTime < horizon + 0.6) { this.genBar(this.bar); this.bar++; this.nextBarTime += this.barDur; }
    }
    if (!this.queue.length) return;
    const keep = [];
    for (const e of this.queue) {
      if (e.t >= horizon) { keep.push(e); continue; }
      if (e.t < now - 0.06 && e.inst !== 'pad') continue; // too late: drop rather than smear
      this.voice(e, Math.max(e.t, now));
    }
    this.queue = keep;
  }

  // ---------------------------------------------------------------- composition -> events
  genBar(b) {
    const def = this.def, A = def.arr, ai = b % A.length, loop = Math.floor(b / A.length), cell = A[ai], sec = cell.sec;
    const R = mulberry((this.seed + loop * 7919 + ai * 104729) >>> 0);
    const spb = 60 / def.bpm, bpb = def.meter, t0 = this.nextBarTime;
    const [bassNote, voicing] = def.chords[cell.chord];
    const ev = (inst, beat, midi, durBeats, vel, o) => {
      const jit = (o && o.tight) ? 0 : (R() - 0.5) * 0.012;
      this.queue.push({ t: t0 + beat * spb + jit, inst, midi, dur: durBeats * spb, vel: vel * (0.9 + R() * 0.2), o });
    };
    const scale = SCALES[sec.scale || def.scale];
    const deg = (d, alt = 0, root = def.leadRoot) => root + scale[((d % 7) + 7) % 7] + 12 * Math.floor(d / 7) + alt;
    const pool = [...voicing, ...voicing.map((n) => n + 12), ...voicing.map((n) => n + 24)];

    // pad: one event per chord run
    if (cell.chordStart) ev('pad', 0, voicing, cell.run * bpb + 0.25, sec.pad || 0.75, { tight: true });

    // bass
    const bp = sec.bass && def.bass[sec.bass];
    if (bp && cell.bis >= (sec.bassFrom || 0)) {
      for (const [beat, dur, which, v] of bp) {
        const n = bassNote + (which === '5' ? 7 : which === 'o' ? 12 : 0);
        ev('bass', beat, n, dur * 0.95, v);
      }
    }

    // arpeggio
    const ap = sec.arp && def.arps[sec.arp];
    if (ap && !(loop > 0 && R() < 0.08)) {
      const steps = bpb * ap.div;
      for (let i = 0; i < steps; i++) {
        const idx = ap.seq[i % ap.seq.length];
        if (idx == null || (sec.arpThin && R() < sec.arpThin)) continue;
        const accent = i % ap.div === 0 ? 1 : 0.75;
        ev(ap.inst || 'arp', i / ap.div, pool[idx] + (ap.oct || 0), ap.dur, ap.vel * accent, { pan: i % 2 ? 1 : -1 });
      }
    }

    // lead melody (with seeded variation on later loops)
    if (sec.lead) {
      const VR = mulberry((this.seed ^ (loop * 31 + cell.secStart * 977)) >>> 0);
      const vi = loop === 0 ? 0 : Math.floor(VR() * sec.lead.length);
      const phrase = def.parsed[sec.lead[vi]];
      const chunk = Math.floor(cell.bis / 2);
      const DR = mulberry((this.seed ^ (loop * 131 + cell.secStart * 17 + chunk * 7)) >>> 0);
      const dropped = loop > 0 && !sec.noDrop && DR() < 0.12;
      const notes = phrase[cell.bis % phrase.length];
      if (!dropped && notes) {
        const inst = sec.leadInst || 'lead', oct = sec.leadOct || 0;
        notes.forEach((n, k) => {
          const midi = deg(n.deg, n.alt) + oct;
          const v = 0.8 + (n.beat === 0 ? 0.1 : 0) + (n.dur >= 2 ? 0.05 : 0);
          if (n.dur >= 1 && R() < (loop > 0 ? 0.2 : 0.1)) { // grace note from above
            ev(inst, n.beat - 0.16, deg(n.deg + 1) + oct, 0.14, v * 0.55);
          }
          const prev = notes[k - 1], legato = prev && Math.abs(prev.beat + prev.dur - n.beat) < 1e-6;
          ev(inst, n.beat, midi, n.dur * 0.96, v, { glide: legato && inst !== 'box' ? deg(prev.deg, prev.alt) + oct : null });
          if (sec.dbl) ev(sec.dbl, n.beat + 0.02, midi + (oct < 0 ? 24 : 12) - (sec.dbl === 'bell' ? 12 : 0), n.dur, 0.32);
          if (n.dur >= 2 && R() < (sec.echoes || 0.12)) ev('box', n.beat + 1, midi + 12, 1, 0.3);
        });
      }
    }

    // sparse noise hats in the brighter sections
    if (sec.hats) for (let i = 0; i < bpb * 2; i++) if (i % 2 === 1 && R() < sec.hats) ev('hat', i / 2, 0, 0.1, 0.5 + R() * 0.4);

    // mire: lonely square bells drifting over the chord (lydian #11 now and then)
    if (sec.bells) {
      const n = (R() < sec.bells ? 1 : 0) + (R() < sec.bells * 0.6 ? 1 : 0);
      for (let i = 0; i < n; i++) {
        let note = voicing[Math.floor(R() * voicing.length)] + 24;
        if (R() < 0.15) note = def.leadRoot + 12 + 6 + 12 * (R() < 0.5 ? 0 : -1); // D# (#11 of A)
        ev('bell', Math.floor(R() * bpb * 2) / 2, note, 2, 0.45 + R() * 0.3);
      }
    }
    // gentle music-box sparkles in drop-outs
    if (sec.sparkle && R() < sec.sparkle) ev('box', Math.floor(R() * bpb * 2) / 2, voicing[Math.floor(R() * voicing.length)] + 24, 1.5, 0.35);

    // ---- intensity layer (always generated; gated + faded at the bus)
    const I = def.int;
    if (I) {
      for (const [beat, which, v] of I.bass) {
        if (beat >= bpb) continue;
        const n = bassNote + (I.bassOct || 0) + (which === '5' ? 7 : which === 'o' ? 12 : 0);
        ev('ibass', beat, n, 0.42, v, { int: true });
      }
      I.hat.forEach((v, i) => { if (i / 2 < bpb && v > 0 && R() < 0.92) ev('ihat', i / 2, 0, 0.1, v, { int: true }); });
      const p = I.arp, steps = bpb * p.div;
      for (let i = 0; i < steps; i++) {
        const idx = p.seq[i % p.seq.length];
        if (idx == null) continue;
        ev(p.inst || 'iarp', i / p.div, pool[idx % pool.length] + (p.oct || 0), p.dur, p.vel * (i % p.div === 0 ? 1 : 0.7), { int: true, pan: i % 2 ? 1 : -1 });
      }
    }
  }

  // ---------------------------------------------------------------- synthesis
  voice(e, t) {
    const bus = this.buses[e.inst];
    if (!bus) return;
    if (e.o && e.o.int && !this.intAllowed(t)) return;
    const ctx = this.ctx, c = bus.cfg, R = this.m.res, nodes = [];
    const osc = (type, f, det = 0) => {
      const o = ctx.createOscillator();
      if (R[type]) o.setPeriodicWave(R[type]); else o.type = type;
      o.frequency.value = f; o.detune.value = det; nodes.push(o); return o;
    };
    const gain = (v = 0) => { const g = ctx.createGain(); g.gain.value = v; nodes.push(g); return g; };
    let stopAt = t + 1, out = bus.in;
    // per-note stereo spread for arps
    if (c.spread && e.o && e.o.pan) {
      const p = ctx.createStereoPanner(); p.pan.value = c.spread * e.o.pan; p.connect(bus.in); nodes.push(p); out = p;
    }
    const f0 = typeof e.midi === 'number' ? mtof(e.midi) : 0;
    const vel = e.vel;
    switch (c.type) {
      case 'pulse': {
        const g = gain(); g.connect(out);
        const peak = 0.2 * vel, end = t + Math.max(0.05, e.dur);
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(peak, t + c.a);
        g.gain.setTargetAtTime(peak * c.s, t + c.a, c.d);
        g.gain.setTargetAtTime(0, end, c.r / 5);
        stopAt = end + c.r * 1.7;
        let vg = null;
        if (c.vib && e.dur > 0.45) {
          vg = gain(); vg.gain.setValueAtTime(0, t); vg.gain.setValueAtTime(0, t + 0.3); vg.gain.linearRampToValueAtTime(c.vib, t + 0.9);
          this.vib.connect(vg);
        }
        for (let i = 0; i < c.osc; i++) {
          const o = osc(c.wave, f0, (i ? 1 : -1) * c.det + (Math.random() - 0.5) * 2);
          if (e.o && e.o.glide != null && e.o.glide !== e.midi) {
            o.frequency.setValueAtTime(mtof(e.o.glide), t);
            o.frequency.setTargetAtTime(f0, t, 0.025);
          }
          if (vg) vg.connect(o.detune);
          o.connect(g); o.start(t); o.stop(stopAt);
        }
        break;
      }
      case 'pluck': {
        const g = gain(); g.connect(out);
        const peak = 0.2 * vel, dec = Math.min(c.dec, e.dur * 0.8 + 0.02);
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(peak, t + c.a);
        g.gain.setTargetAtTime(0, t + c.a, dec);
        stopAt = t + c.a + dec * 8;
        const o = osc(c.wave, f0, (Math.random() - 0.5) * 6); o.connect(g); o.start(t); o.stop(stopAt);
        if (c.chirp) { o.frequency.setValueAtTime(f0 * c.chirp, t); o.frequency.setTargetAtTime(f0, t, 0.012); } // water-drop blip
        break;
      }
      case 'box': { // triangle body + glassy tine partial
        const g = gain(), g2 = gain(); g.connect(out); g2.connect(out);
        const peak = 0.22 * vel, dec = c.dec * (e.dur > 1 ? 1.4 : 1);
        g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + 0.005); g.gain.setTargetAtTime(0, t + 0.005, dec);
        g2.gain.setValueAtTime(0, t); g2.gain.linearRampToValueAtTime(peak * 0.22, t + 0.003); g2.gain.setTargetAtTime(0, t + 0.003, dec * 0.18);
        stopAt = t + dec * 7;
        const o = osc('triangle', f0); o.connect(g); o.start(t); o.stop(stopAt);
        const o2 = osc('sine', f0 * 4.01); o2.connect(g2); o2.start(t); o2.stop(t + dec * 2);
        break;
      }
      case 'bell': { // soft square + inharmonic shimmer
        const g = gain(), g2 = gain(); g.connect(out); g2.connect(out);
        const peak = 0.2 * vel, dec = c.dec;
        g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + 0.006); g.gain.setTargetAtTime(0, t + 0.006, dec);
        g2.gain.setValueAtTime(0, t); g2.gain.linearRampToValueAtTime(peak * 0.5, t + 0.004); g2.gain.setTargetAtTime(0, t + 0.004, dec * 0.35);
        stopAt = t + dec * 7;
        const o = osc('p50', f0, (Math.random() - 0.5) * 8); o.connect(g); o.start(t); o.stop(stopAt);
        const o2 = osc('sine', f0 * 2.76); o2.connect(g2); o2.start(t); o2.stop(t + dec * 3);
        break;
      }
      case 'pad': {
        const notes = e.midi, end = t + e.dur;
        const peak = (0.13 * vel) / Math.sqrt(notes.length);
        stopAt = end + c.r * 6;
        notes.forEach((m, i) => {
          const g = gain(); g.connect(out);
          const a = c.a * (0.8 + 0.4 * Math.random());
          g.gain.setValueAtTime(0, t);
          g.gain.linearRampToValueAtTime(peak * (i === 0 ? 1.1 : 1), t + a);
          g.gain.setTargetAtTime(0, end, c.r);
          for (const s of [-1, 1]) {
            const o = osc(c.wave, mtof(m), s * c.det + (Math.random() - 0.5) * 4);
            o.connect(g); o.start(t); o.stop(stopAt);
          }
        });
        break;
      }
      case 'bass': {
        const g = gain(); g.connect(out);
        const peak = 0.3 * vel, end = t + e.dur;
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(peak, t + c.a);
        g.gain.setTargetAtTime(peak * c.s, t + c.a, c.d);
        g.gain.setTargetAtTime(0, end, c.r / 4);
        stopAt = end + c.r * 2;
        const o = osc(c.wave, f0); o.connect(g); o.start(t); o.stop(stopAt);
        break;
      }
      case 'hat': {
        const g = gain(); g.connect(out);
        const peak = 0.25 * vel;
        g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + 0.002); g.gain.setTargetAtTime(0, t + 0.002, c.dec);
        stopAt = t + c.dec * 9;
        const s = ctx.createBufferSource(); s.buffer = R.noise; s.playbackRate.value = 0.9 + Math.random() * 0.25;
        nodes.push(s); s.connect(g); s.start(t, Math.random() * 0.8); s.stop(stopAt);
        break;
      }
      default: return;
    }
    // cleanup: disconnect the whole voice once its last source ends
    this.m.voices++;
    const srcs = nodes.filter((n) => n.stop);
    let live = srcs.length;
    const done = () => { if (--live > 0) return; this.m.voices--; for (const n of nodes) { try { n.disconnect(); } catch (err) { /* ignore */ } } };
    for (const n of srcs) n.onended = done;
  }
}

export default Music;
