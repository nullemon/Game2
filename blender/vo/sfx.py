"""Procedural sound design for the scare director + non-verbal Watcher/child sounds.

All synthesis is numpy/scipy; a few functions optionally take TTS material (raw takes)
to build textures from (granular whispers, scream layers).
"""
import numpy as np
from dsp import (SR, rng, db, pad, mix, fade, lp, hp, bp, peq, shelf, resonator, formants,
                 white, pink, brown, make_ir, convolve, reverb, reverse_swell, pitch_shift,
                 chorus, drive, whisperize, pan_static, pan_path, to_mono, to_stereo,
                 env_adsr, trim_silence)

T = lambda d: np.arange(int(d * SR)) / SR

HOUSE_IR = None


def house_ir():
    global HOUSE_IR
    if HOUSE_IR is None:
        HOUSE_IR = make_ir(rt60=1.3, predelay=0.012, damp=5000, seed=11)
    return HOUSE_IR


# ------------------------------------------------------------------ glottal source
def glottal(f0, n, jitter=0.01, shimmer=0.05, seed=0, breath=0.05):
    """Band-limited glottal-ish pulse train following f0 (array or scalar)."""
    g = rng(seed)
    f0 = np.broadcast_to(np.asarray(f0, float), (n,)).copy()
    # jitter: slow random wander of pitch
    f0 *= 1 + jitter * lp(g.standard_normal(n), 30, 2) * 8
    ph = np.cumsum(f0 / SR)
    y = np.zeros(n)
    nh = int(min(40, SR / 2 / f0.max()))
    for k in range(1, nh + 1):
        amp = 1.0 / k ** 1.3
        alias = np.clip((SR / 2 - k * f0) / 500, 0, 1)
        y += amp * alias * np.sin(2 * np.pi * k * ph)
    y *= 1 + shimmer * lp(g.standard_normal(n), 20, 2) * 6
    y += breath * hp(g.standard_normal(n), 1500, 2)
    return y


VOWELS = {  # (F, BW) for a small/child or female voice
    "a": [(850, 90), (1600, 110), (2900, 160), (3900, 250)],
    "i": [(330, 60), (2800, 120), (3400, 180), (4200, 260)],
    "e": [(550, 70), (2300, 110), (3000, 170), (4100, 250)],
    "u": [(370, 60), (950, 90), (2700, 170), (3800, 250)],
    "m": [(280, 50), (1300, 300), (2400, 400)],
    "h": [(700, 300), (1700, 400), (2800, 500)],
}


def vowel(src, v, gains=None):
    return formants(src, VOWELS[v], gains or [1, 0.6, 0.35, 0.2][: len(VOWELS[v])])


# ------------------------------------------------------------------ CHILD
def lullaby_hum(dur=5.2, seed=2):
    """A child humming a slow minor lullaby ('mmm'), vibrato, breath between phrases."""
    # A-minor-ish: A4 C5 B4 A4 E4 | A4 C5 D5 C5 B4 . held
    notes = [(69, .55), (72, .45), (71, .45), (69, .7), (64, .9), (69, .45), (72, .45), (74, .45), (72, .5), (71, 1.0)]
    n = int(dur * SR)
    f0 = np.zeros(n)
    amp = np.zeros(n)
    t = 0.12
    for i, (m, d) in enumerate(notes):
        a, b = int(t * SR), min(n, int((t + d) * SR))
        f0[a:b] = 440 * 2 ** ((m - 69) / 12)
        e = env_adsr(b - a, 0.06, 0.08, 0.85, 0.1)
        if i in (3, 4):  # little breath gap after phrase 1
            e *= np.linspace(1, 0.6, b - a)
        amp[a:b] = e
        t += d
    # glide between notes (portamento)
    f0[f0 == 0] = 440
    f0 = lp(f0, 12, 1)
    tt = np.arange(n) / SR
    vib = 1 + 0.012 * np.sin(2 * np.pi * 5.2 * tt) * np.clip(tt % 1.0, 0.2, 1)
    src = glottal(f0 * vib, n, jitter=0.004, shimmer=0.08, seed=seed, breath=0.02)
    hum = vowel(src, "m", [1.0, 0.25, 0.12])
    hum = lp(hum, 2500, 2)
    # level-flatten: notes near the nasal formant would otherwise jump out
    lvl = np.sqrt(lp(hum ** 2, 6, 1).clip(1e-10))
    hum = hum / lvl * amp
    hum += 0.02 * lp(white(n, seed + 1), 3000, 2) * amp  # nasal air
    return fade(hum / np.abs(hum).max() * 0.8, 0.05, 0.3)


def giggle(seed=4):
    """Child giggle 'hee-hee-hee-hi' with breathy inhale at the end."""
    g = rng(seed)
    parts = []
    t = 0.05
    for k in range(7):
        d = g.uniform(0.07, 0.11)
        n = int(d * SR)
        f0 = np.linspace(560 - k * 18, 470 - k * 22, n) * g.uniform(0.97, 1.04)
        src = glottal(f0, n, jitter=0.02, shimmer=0.2, seed=seed + k, breath=0.25)
        v = vowel(src, "i" if k % 3 else "e")
        v = v / (np.sqrt((v ** 2).mean()) + 1e-9) * 0.25
        h = vowel(white(int(0.04 * SR), seed + 30 + k), "h")  # aspirated onset
        h = h / (np.sqrt((h ** 2).mean()) + 1e-9) * 0.08
        syl = np.concatenate([h * env_adsr(len(h), .005, .01, .8, .02), v * env_adsr(n, .006, .03, .7, .04)])
        parts.append((syl, t, 1.0 - k * 0.07))
        t += d + g.uniform(0.06, 0.1)
    inh = vowel(white(int(0.3 * SR), seed + 99), "h")
    inh = inh / (np.sqrt((inh ** 2).mean()) + 1e-9) * 0.07 * env_adsr(int(0.3 * SR), .1, .1, .6, .1)
    parts.append((inh, t + 0.05, 1))
    y = mix(*parts, n=int(1.5 * SR))
    return fade(y / np.abs(y).max() * 0.8, 0.002, 0.08)


# ------------------------------------------------------------------ WATCHER
def ragged_breath(dur=4.0, seed=5):
    """Wet, ragged breathing: inhale/exhale formant noise, catches, wet clicks, low rasp."""
    g = rng(seed)
    n = int(dur * SR)
    out = np.zeros(n)
    t = 0.05
    k = 0
    while t < dur - 0.3:
        inhale = k % 2 == 0
        d = g.uniform(0.55, 0.9) if inhale else g.uniform(0.6, 1.0)
        m = int(d * SR)
        nz = white(m, seed + k * 7)
        # stuttering amplitude (ragged): a few catches inside the breath
        env = env_adsr(m, 0.12 if inhale else 0.05, 0.1, 0.8, 0.25)
        catches = 1 - 0.85 * (np.sin(2 * np.pi * g.uniform(5, 9) * np.arange(m) / SR) > 0.7) * (g.uniform() < 0.7)
        env *= lp(catches.astype(float), 60, 1)
        v = "h" if inhale else ("a" if k % 4 == 1 else "u")
        b = formants(nz, VOWELS[v], [1, .5, .3, .2][: len(VOWELS[v])])
        b = hp(b, 400 if inhale else 200, 2)
        if inhale:
            b = peq(b, 3200, 8, 2)  # throat hiss / whistle
        else:  # voiced rasp under the exhale
            f0 = np.linspace(95, 70, m)
            rasp = glottal(f0, m, jitter=0.08, shimmer=0.6, seed=seed + k, breath=0.1)
            b += 0.25 * vowel(rasp, "a") * np.abs(lp(white(m, seed + k + 50), 40, 1)) * 6
        seg = b * env
        a = int(t * SR)
        out[a:a + m] += seg[: n - a] * (0.8 if inhale else 1.0)
        # wet clicks / gurgle at turn-around
        for c in range(g.integers(3, 9)):
            ci = a + m + int(g.uniform(-0.1, 0.12) * SR)
            if 0 < ci < n - 400:
                cl = resonator(white(300, seed + c) * np.exp(-np.arange(300) / 40), g.uniform(900, 2500), 300)
                out[ci:ci + 300] += cl * g.uniform(0.2, 0.6)
        t += d + g.uniform(0.05, 0.25)
        k += 1
    out = out / np.abs(out).max() * 0.8
    # from one side, drifting slightly closer
    st = pan_path(out, [(0, -0.85), (0.6, -0.6), (1, -0.75)])
    st = reverb(st, house_ir(), wet=0.12)
    return fade(pad(st, n), 0.05, 0.3)


def granular_whisper(sources, dur=4.0, seed=6, density=22):
    """Nonsense whisper: grains chopped (some reversed) from whisperized TTS takes."""
    g = rng(seed)
    src = [whisperize(trim_silence(s), 1.0, seed=seed + i) for i, s in enumerate(sources)]
    n = int(dur * SR)
    out = np.zeros(n)
    t = 0.0
    while t < dur - 0.1:
        s = src[g.integers(len(src))]
        gl = int(g.uniform(0.09, 0.28) * SR)
        if len(s) <= gl + 10:
            continue
        i = g.integers(0, len(s) - gl)
        gr = s[i:i + gl] * np.hanning(gl)
        if g.uniform() < 0.4:
            gr = gr[::-1]
        a = int(t * SR)
        out[a:a + gl] += gr[: n - a] * g.uniform(0.5, 1.0)
        t += g.exponential(1 / density) + gl / SR * 0.55
    out = hp(out, 250, 2)
    out = peq(out, 5000, 4, 1)
    return out / (np.abs(out).max() + 1e-9) * 0.8


def walk_past(whisper, breath_close, dur=4.0):
    """Whisper texture that walks past: left-behind -> close right ear -> fades right/behind.
    Level and brightness rise to the close point (~55%), then fall; cold breath at the close point."""
    n = int(dur * SR)
    w = pad(whisper, n)
    tf = np.linspace(0, 1, n)
    prox = np.exp(-((tf - 0.55) / 0.22) ** 2)  # proximity curve
    near = w * (0.25 + 0.95 * prox)
    far = lp(w, 2500, 2) * (1 - prox) * 0.4
    st = pan_path(near + far, [(0, -0.9), (0.3, -0.5), (0.55, 0.15), (0.75, 0.75), (1, 0.95)])
    st = reverb(st, house_ir(), wet=0.18)[:n]
    b = pan_static(hp(breath_close, 500, 2), 0.35)
    st = mix((st, 0, 1.0), (b, 0.55 * dur - 0.15, 0.9), n=n)
    return fade(st, 0.3, 0.6)


def scream(tts_aah=None, dur=1.25, seed=8):
    """Layered jumpscare scream: formant-synth shriek + pitch-shifted TTS 'aaah' + noise + distortion."""
    g = rng(seed)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    env = env_adsr(n, 0.015, 0.15, 0.75, 0.45)
    f0 = (720 + 260 * np.clip(tt / 0.25, 0, 1) - 140 * np.clip((tt - 0.6) / 0.6, 0, 1))
    f0 = f0 * (1 + 0.03 * np.sin(2 * np.pi * 13 * tt) + 0.02 * lp(white(n, seed), 50, 1) * 10)
    src = glottal(f0, n, jitter=0.05, shimmer=0.4, seed=seed, breath=0.4)
    shriek = vowel(src, "a", [1, .8, .6, .4]) + 0.5 * vowel(glottal(f0 * 1.49, n, 0.05, 0.4, seed + 1, 0.3), "e")
    low = vowel(glottal(f0 * 0.25, n, 0.08, 0.5, seed + 2, 0.2), "a")
    noise = bp(white(n, seed + 3), 1500, 7000, 2) * env_adsr(n, 0.005, 0.2, 0.5, 0.5)
    layers = [(shriek / np.abs(shriek).max(), 0, 0.9), (low / np.abs(low).max(), 0, 0.5), (noise / np.abs(noise).max(), 0, 0.35)]
    if tts_aah is not None and len(tts_aah) > 0.3 * SR:
        a = trim_silence(tts_aah)
        a = a / (np.abs(a).max() + 1e-9)
        for st, gn in ((5, 0.6), (-7, 0.45), (12, 0.3)):
            layers.append((pad(pitch_shift(a, st), n), 0.0, gn))
    y = mix(*layers, n=n) * env
    y = drive(y, 3.5)
    y = chorus(y, voices=3, depth=0.003, rate=3.0, base=0.008, mix_=0.5, seed=seed)
    y = reverb(y, make_ir(0.9, seed=21), wet=0.25)[:n]
    return fade(y / np.abs(y).max() * 0.95, 0.002, 0.15)


# ------------------------------------------------------------------ SFX
def door_creak(dur=2.2, seed=10):
    """Stick-slip hinge: a train of friction impulses with wandering rate, through wood resonances."""
    g = rng(seed)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    rate = 35 + 90 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.45 * tt + 1)) + 25 * lp(g.standard_normal(n), 3, 1) * 20
    ph = np.cumsum(np.clip(rate, 10, 400) / SR)
    imp = np.diff(np.floor(ph), prepend=0) * g.uniform(0.6, 1.0, n)
    exc = imp + 0.03 * white(n, seed)
    body = formants(exc, [(480, 40), (1150, 70), (2300, 120), (3400, 200)], [1, .7, .4, .2])
    body = body * env_adsr(n, 0.15, 0.3, 0.8, 0.5) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.9 * tt) ** 2)
    y = reverb(body / np.abs(body).max(), house_ir(), wet=0.25)
    return fade(y[: int((dur + 0.8) * SR)] * 0.8, 0.02, 0.4)


def door_slam(seed=12):
    n = int(2.5 * SR)
    tt = np.arange(n) / SR
    thump = np.sin(2 * np.pi * (70 * tt - 15 * tt ** 2)) * np.exp(-tt / 0.12)
    crack = hp(white(n, seed), 800, 2) * np.exp(-tt / 0.02)
    wood = formants(white(n, seed + 1) * np.exp(-tt / 0.05), [(180, 40), (420, 60), (950, 120)], [1, .7, .4])
    rattle = bp(white(n, seed + 2), 2500, 6000, 2) * np.exp(-((tt - 0.12) / 0.06) ** 2) * 0.2
    y = thump * 1.0 + crack * 0.6 + wood / np.abs(wood).max() * 0.8 + rattle
    y = drive(y, 1.8)
    y = reverb(y, make_ir(1.8, damp=4000, seed=13), wet=0.45)
    return fade(y[:n] / np.abs(y).max() * 0.95, 0.0, 0.3)


def knock(seed=14, n_knocks=3, gap=0.38, inside_wall=True):
    parts = []
    g = rng(seed)
    for k in range(n_knocks):
        m = int(0.25 * SR)
        tt = np.arange(m) / SR
        exc = white(m, seed + k) * np.exp(-tt / 0.004) + np.sin(2 * np.pi * 110 * tt) * np.exp(-tt / 0.03)
        b = formants(exc, [(160, 30), (310, 50), (620, 90), (1300, 200)], [1, .8, .4, .15])
        parts.append((b / np.abs(b).max(), 0.05 + k * gap * g.uniform(0.9, 1.15), g.uniform(0.8, 1)))
    y = mix(*parts)
    if inside_wall:
        y = lp(y, 900, 2)
    y = reverb(y, house_ir(), wet=0.35)
    return fade(y / np.abs(y).max() * 0.9, 0, 0.3)


def footsteps_above(steps=7, seed=16):
    """Slow heavy steps on floorboards above: low thuds through a ceiling + a board creak."""
    g = rng(seed)
    parts = []
    t = 0.2
    for k in range(steps):
        m = int(0.4 * SR)
        tt = np.arange(m) / SR
        th = np.sin(2 * np.pi * (60 + g.uniform(-8, 8)) * tt) * np.exp(-tt / 0.07)
        th += 0.4 * lp(white(m, seed + k), 400, 2) * np.exp(-tt / 0.03)
        parts.append((th, t, (0.5 + 0.5 * np.sin(np.pi * k / (steps - 1))) * g.uniform(0.8, 1)))
        if k in (2, 5):
            parts.append((door_creak(0.5, seed + 40 + k)[: int(0.6 * SR)] * 0.25, t + 0.05, 1))
        t += g.uniform(0.62, 0.78)
    y = mix(*parts)
    y = lp(y, 700, 3)
    y = reverb(y, house_ir(), wet=0.3)
    return pan_path(fade(y / np.abs(y).max() * 0.9, 0, 0.4), [(0, -0.4), (1, 0.5)])


def crow_burst(seed=18):
    """Wing flaps (filtered noise bursts) + two harsh caws, close and sudden."""
    g = rng(seed)
    parts = []
    t = 0.0
    for k in range(9):
        m = int(0.09 * SR)
        tt = np.arange(m) / SR
        f = bp(white(m, seed + k), 300, 3000, 2) * np.sin(np.pi * tt / tt[-1]) ** 2
        f += 0.6 * np.sin(2 * np.pi * 90 * tt) * np.exp(-tt / 0.03)
        parts.append((f / np.abs(f).max(), t, 1.0 - k * 0.06))
        t += g.uniform(0.07, 0.1)
    for c, (t0, d) in enumerate(((0.05, 0.32), (0.55, 0.28))):
        m = int(d * SR)
        tt = np.arange(m) / SR
        f0 = 520 + 120 * np.sin(np.pi * tt / d) - 80 * tt / d
        src = glottal(f0, m, jitter=0.12, shimmer=0.8, seed=seed + 50 + c, breath=0.6)
        caw = formants(src, [(1100, 160), (1700, 200), (2600, 300)], [1, 0.8, 0.4])
        caw = drive(caw / np.abs(caw).max(), 4.0) * env_adsr(m, 0.01, 0.05, 0.8, 0.08)
        parts.append((caw, t0, 0.9 - 0.2 * c))
    y = mix(*parts)
    y = reverb(y, make_ir(1.5, seed=19, damp=7000), wet=0.15)  # outdoors, little reverb
    st = pan_path(y, [(0, 0.0), (0.4, 0.3), (1, 0.8)])
    return fade(st / np.abs(st).max() * 0.98, 0, 0.3)


def bell(f0=220, dur=3.0, seed=0):
    tt = np.arange(int(dur * SR)) / SR
    partials = [(0.5, 1.0, 2.2), (1.0, 0.8, 1.6), (1.19, 0.5, 1.2), (1.5, 0.4, 1.0), (2.0, 0.35, 0.8),
                (2.74, 0.2, 0.5), (3.76, 0.12, 0.35), (5.4, 0.08, 0.2)]
    y = sum(a * np.sin(2 * np.pi * f0 * r * tt * (1 + 0.0007 * k)) * np.exp(-tt / d)
            for k, (r, a, d) in enumerate(partials))
    strike = hp(white(len(tt), seed), 2000, 2) * np.exp(-tt / 0.004) * 0.3
    return y + strike


def clock_13(interval=1.45, seed=20):
    """Grandfather-clock strike, 13 times; the 13th is slightly flat and longer."""
    parts = []
    for k in range(13):
        f = 196 if k < 12 else 185
        b = bell(f, 3.2 if k == 12 else 2.0, seed + k)
        parts.append((b, 0.05 + k * interval, 1.0 if k < 12 else 1.15))
    y = mix(*parts)
    y = reverb(y, house_ir(), wet=0.3)
    return fade(to_stereo(y) / np.abs(y).max() * 0.9, 0, 0.8)


def lock_click(seed=22):
    m = int(0.5 * SR)
    tt = np.arange(m) / SR
    c1 = formants(white(m, seed) * np.exp(-tt / 0.002), [(2400, 100), (4200, 150), (6100, 300)], [1, .8, .5])
    c2 = np.roll(c1, int(0.06 * SR)) * 1.3
    clunk = np.sin(2 * np.pi * 380 * tt) * np.exp(-tt / 0.02)
    y = c1 + c2 + 0.5 * np.roll(clunk, int(0.06 * SR))
    y = reverb(y, make_ir(0.6, seed=23), wet=0.12)
    return fade(y / np.abs(y).max() * 0.9, 0, 0.1)


def lock_rattle(seed=24, dur=0.9):
    g = rng(seed)
    parts = []
    t = 0.0
    while t < dur - 0.05:
        m = int(0.12 * SR)
        tt = np.arange(m) / SR
        hit = formants(white(m, seed + int(t * 1000)) * np.exp(-tt / 0.003),
                       [(g.uniform(1800, 2600), 120), (g.uniform(3500, 4800), 200), (900, 120)], [1, .6, .4])
        parts.append((hit, t, g.uniform(0.5, 1)))
        t += g.uniform(0.025, 0.07)
    # shackle tug thunks
    for t0 in (0.0, 0.42):
        m = int(0.2 * SR)
        tt = np.arange(m) / SR
        parts.append((np.sin(2 * np.pi * 160 * tt) * np.exp(-tt / 0.03), t0, 0.8))
    y = mix(*parts)
    y = reverb(y, make_ir(0.6, seed=25), wet=0.12)
    return fade(y / np.abs(y).max() * 0.9, 0, 0.1)


def radio_static(dur=6.0, seed=26, loop=True):
    """Broadcast static: band-limited hiss with slow fading, crackles and a faint heterodyne whistle."""
    g = rng(seed)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    hiss = bp(white(n, seed), 300, 5000, 2)
    swell = 0.7 + 0.3 * np.sin(2 * np.pi * tt / dur * 2 + 0.3) * np.sin(2 * np.pi * tt / dur * 3)
    cr = np.zeros(n)
    idx = g.integers(0, n, int(dur * 60))
    cr[idx] = g.uniform(-1, 1, len(idx)) * 4
    cr = bp(cr, 800, 6000, 2)
    whistle = 0.05 * np.sin(2 * np.pi * (1800 + 300 * np.sin(2 * np.pi * tt / dur)) * tt)
    hum = 0.04 * np.sin(2 * np.pi * 50 * tt)
    y = hiss / np.abs(hiss).max() * swell + cr * 0.5 + whistle + hum
    y = drive(y, 1.5)
    y = y / np.abs(y).max() * 0.7
    return y


def radio_static_loop(dur=6.0, seed=26):
    y = radio_static(dur + 0.5, seed, loop=False)
    xf = int(0.5 * SR)
    r = np.linspace(0, 1, xf)
    body = y[:-xf].copy()
    tail = y[-xf:]
    body[:xf] = body[:xf] * r + tail * (1 - r)
    return body


def heartbeat(beats=8, bpm=72, seed=28):
    parts = []
    period = 60 / bpm
    for k in range(beats):
        for off, f, gn in ((0.0, 55, 1.0), (0.19, 48, 0.7)):  # lub-dub
            m = int(0.25 * SR)
            tt = np.arange(m) / SR
            th = np.sin(2 * np.pi * (f + 20 * np.exp(-tt / 0.02)) * tt) * np.exp(-tt / 0.06)
            th += 0.2 * lp(white(m, seed + k), 150, 2) * np.exp(-tt / 0.03)
            parts.append((th, 0.02 + k * period + off, gn))
    y = mix(*parts, n=int(beats * period * SR))
    y = lp(y, 180, 3)
    return y / np.abs(y).max() * 0.95


def phone_ring_inside(rings=3, seed=30):
    """Old-style double ring (two-tone), heard muffled through walls from inside the house."""
    parts = []
    for r in range(rings):
        for b in range(2):
            m = int(0.4 * SR)
            tt = np.arange(m) / SR
            am = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 20 * tt))  # bell clapper 20 Hz
            tone = (np.sin(2 * np.pi * 440 * tt) + np.sin(2 * np.pi * 480 * tt) + 0.4 * np.sin(2 * np.pi * 1320 * tt))
            parts.append((tone * lp(am, 200, 2) * env_adsr(m, 0.01, 0.05, 0.9, 0.05), r * 3.0 + b * 0.6, 1))
    y = mix(*parts, n=int(rings * 3.0 * SR))
    y = lp(y, 1100, 4)   # through door + walls
    y = peq(y, 300, 4, 1)
    y = reverb(y, house_ir(), wet=0.6, dry=0.5)
    return fade(y / np.abs(y).max() * 0.8, 0.01, 0.5)


def jumpscare_sting(seed=32):
    """Loud dissonant orchestral-ish hit: cluster of detuned saws + low boom + noise, distorted."""
    n = int(2.4 * SR)
    tt = np.arange(n) / SR
    g = rng(seed)
    cluster = np.zeros(n)
    for midi in (50, 51, 56, 57, 62, 63, 68, 74, 75):
        f = 440 * 2 ** ((midi - 69) / 12)
        for d in (-0.6, 0, 0.6):
            ph = g.uniform(0, 1)
            cluster += (2 * ((f * (1 + d / 100) * tt + ph) % 1) - 1)
    cluster = lp(cluster, 5000, 2) * np.exp(-tt / 0.8)
    boom = np.sin(2 * np.pi * (45 * tt + 25 * (1 - np.exp(-tt / 0.05)) * 0.05)) * np.exp(-tt / 0.6)
    hit = hp(white(n, seed), 1000, 2) * np.exp(-tt / 0.05)
    screech = np.sin(2 * np.pi * (2900 + 400 * np.sin(2 * np.pi * 7 * tt)) * tt) * np.exp(-tt / 0.4) * 0.3
    y = cluster / np.abs(cluster).max() * 0.8 + boom * 1.0 + hit * 0.7 + screech
    y = drive(y, 2.5)
    y = reverb(y, make_ir(2.0, damp=6000, seed=33), wet=0.4)[:n]
    st = chorus(y, voices=2, depth=0.002, rate=0.3, base=0.006, mix_=0.4, seed=seed)
    return fade(st / np.abs(st).max() * 0.99, 0.0, 0.6)


# ------------------------------------------------------------------ environment beds used by FX
def engine_bed(n, seed=40):
    tt = np.arange(n) / SR
    g = rng(seed)
    rpm = 1 + 0.03 * lp(g.standard_normal(n), 0.5, 1) * 30
    ph = np.cumsum(32 * rpm / SR)
    eng = sum(a * np.sin(2 * np.pi * k * ph) for k, a in ((1, 1), (2, 0.5), (3, 0.3), (4, 0.12)))
    road = lp(brown(n, seed + 1), 250, 2)
    rain = hp(pink(n, seed + 2), 1500, 2) * 0.25
    y = eng * 0.4 + road * 0.8 + rain
    return y / np.abs(y).max()


def rain_bed(n, seed=42):
    g = rng(seed)
    r = bp(pink(n, seed), 400, 9000, 2)
    drops = np.zeros(n)
    idx = g.integers(0, n, int(n / SR * 200))
    drops[idx] = g.uniform(0.2, 1, len(idx))
    drops = bp(drops, 2000, 8000, 2)
    y = r + drops * 2
    return y / np.abs(y).max()
