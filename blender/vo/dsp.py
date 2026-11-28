"""Small numpy/scipy DSP toolkit for the Chapter 1 voice + SFX pass.

Everything is float32/float64 numpy at SR (44.1 kHz, the Indic Parler-TTS / DAC rate).
Mono signals are 1-D arrays, stereo signals are (N, 2) arrays.
"""
import numpy as np
from scipy import signal
from scipy.linalg import solve_toeplitz

SR = 44100


# --------------------------------------------------------------------------- utils
def rng(seed):
    return np.random.default_rng(seed)


def db(x):
    return 10 ** (x / 20.0)


def to_stereo(x):
    return x if x.ndim == 2 else np.stack([x, x], 1)


def to_mono(x):
    return x if x.ndim == 1 else x.mean(1)


def pad(x, n):
    """Pad (or trim) along time axis to n samples."""
    if len(x) >= n:
        return x[:n]
    shape = (n - len(x),) + x.shape[1:]
    return np.concatenate([x, np.zeros(shape, x.dtype)])


def mix(*parts, n=None):
    """Mix list of (signal, offset_seconds, gain). Stereo if any part is stereo."""
    stereo = any(p[0].ndim == 2 for p in parts)
    end = max(int(o * SR) + len(s) for s, o, g in parts)
    n = n or end
    out = np.zeros((n, 2) if stereo else n)
    for s, o, g in parts:
        s = to_stereo(s) if stereo else s
        i = int(o * SR)
        if i >= n:
            continue
        seg = s[: n - i] * g
        out[i:i + len(seg)] += seg
    return out


def fade(x, fin=0.005, fout=0.02):
    x = x.copy()
    a, b = int(fin * SR), int(fout * SR)
    if a:
        r = np.linspace(0, 1, a)
        x[:a] *= r if x.ndim == 1 else r[:, None]
    if b:
        r = np.linspace(1, 0, b)
        x[-b:] *= r if x.ndim == 1 else r[:, None]
    return x


def env_adsr(n, a, d, s, r, sr=SR):
    a, d, r = int(a * sr), int(d * sr), int(r * sr)
    sus = max(0, n - a - d - r)
    e = np.concatenate([np.linspace(0, 1, a, endpoint=False), np.linspace(1, s, d, endpoint=False),
                        np.full(sus, s), np.linspace(s, 0, r)])
    return pad(e, n)


def trim_silence(x, thr_db=-45, keep=0.06):
    m = to_mono(x)
    fr = 512
    nfr = len(m) // fr
    if nfr < 2:
        return x
    e = np.sqrt((m[: nfr * fr].reshape(nfr, fr) ** 2).mean(1) + 1e-12)
    thr = e.max() * db(thr_db)
    idx = np.where(e > thr)[0]
    if not len(idx):
        return x
    a = max(0, idx[0] * fr - int(keep * SR))
    b = min(len(m), (idx[-1] + 1) * fr + int(keep * SR * 2))
    return x[a:b]


# --------------------------------------------------------------------------- filters
def _sos(kind, f, order=4):
    return signal.butter(order, f, btype=kind, fs=SR, output="sos")


def lp(x, f, order=4):
    return signal.sosfilt(_sos("lowpass", f, order), x, axis=0)


def hp(x, f, order=4):
    return signal.sosfilt(_sos("highpass", f, order), x, axis=0)


def bp(x, lo, hi, order=4):
    return signal.sosfilt(_sos("bandpass", [lo, hi], order), x, axis=0)


def peq(x, f0, gain_db, q=1.0):
    """RBJ peaking EQ biquad."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = [1 + al * A, -2 * np.cos(w), 1 - al * A]
    a = [1 + al / A, -2 * np.cos(w), 1 - al / A]
    return signal.lfilter(np.array(b) / a[0], np.array(a) / a[0], x, axis=0)


def shelf(x, f0, gain_db, high=True):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / 2 * np.sqrt(2)
    c = np.cos(w)
    sA = 2 * np.sqrt(A) * al
    if high:
        b = [A * ((A + 1) + (A - 1) * c + sA), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sA)]
        a = [(A + 1) - (A - 1) * c + sA, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sA]
    else:
        b = [A * ((A + 1) - (A - 1) * c + sA), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sA)]
        a = [(A + 1) + (A - 1) * c + sA, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sA]
    return signal.lfilter(np.array(b) / a[0], np.array(a) / a[0], x, axis=0)


def resonator(x, f0, bw):
    """2-pole resonant bandpass (formant)."""
    r = np.exp(-np.pi * bw / SR)
    th = 2 * np.pi * f0 / SR
    a = [1, -2 * r * np.cos(th), r * r]
    b = [1 - r]
    return signal.lfilter(b, a, x, axis=0)


def formants(x, fl, gains=None):
    gains = gains or [1.0] * len(fl)
    return sum(g * resonator(x, f, bw) for (f, bw), g in zip(fl, gains))


# --------------------------------------------------------------------------- noise
def white(n, seed=0):
    return rng(seed).standard_normal(n)


def pink(n, seed=0):
    # Voss-ish via filtering white noise (Paul Kellet's economy filter)
    w = white(n, seed)
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    y = signal.lfilter(b, a, w)
    return y / (np.abs(y).max() + 1e-9)


def brown(n, seed=0):
    y = np.cumsum(white(n, seed))
    y = hp(y, 15, 2)
    return y / (np.abs(y).max() + 1e-9)


# --------------------------------------------------------------------------- reverb
def make_ir(rt60=1.0, length=None, predelay=0.01, damp=6000, early=6, stereo=True, seed=1, bright_rt=None):
    """Synthetic room impulse response: early reflection taps + exponentially decaying,
    progressively darker noise tail. Returns (N,2) if stereo."""
    length = length or rt60 * 1.3
    n = int(length * SR)
    t = np.arange(n) / SR
    chans = []
    for ch in range(2 if stereo else 1):
        g = rng(seed + ch * 101)
        dark = lp(g.standard_normal(n), damp * 0.35, 2) * np.exp(-6.9 * t / rt60)
        br = g.standard_normal(n) * np.exp(-6.9 * t / (bright_rt or rt60 * 0.45))
        br = lp(br, damp, 2)
        tail = (dark * 1.6 + br) * np.clip(t / 0.03, 0, 1)  # soft onset of diffuse tail
        ir = np.zeros(n)
        for k in range(early):
            d = predelay + g.uniform(0.004, 0.045) * (k + 1) / early * 2
            i = int(d * SR)
            if i < n:
                ir[i] += g.uniform(0.25, 0.7) * (-1) ** g.integers(2) * (1 - k / (early + 2))
        ir += tail * 0.35
        ir[0] = 0
        chans.append(ir)
    ir = np.stack(chans, 1) if stereo else chans[0]
    return ir / np.sqrt((ir ** 2).sum() / (2 if stereo else 1))


def convolve(x, ir):
    """Convolve mono/stereo x with mono/stereo ir -> same channel count as ir if stereo."""
    if ir.ndim == 2:
        x = to_stereo(x)
        return np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1)
    if x.ndim == 2:
        return np.stack([signal.fftconvolve(x[:, c], ir) for c in range(2)], 1)
    return signal.fftconvolve(x, ir)


def reverb(x, ir, wet=0.3, dry=1.0):
    w = convolve(x, ir)
    d = to_stereo(x) if w.ndim == 2 else x
    d = pad(d, len(w))
    return d * dry + w * wet


def reverse_swell(x, ir, amount=0.6):
    """Reverse reverb: the tail of the reversed signal, flipped, so a swell rises *into* the voice."""
    r = convolve(x[::-1] if x.ndim == 1 else x[::-1], ir)[::-1]
    lead = len(r) - len(x)
    d = to_stereo(x) if r.ndim == 2 else x
    out = np.zeros_like(r)
    out[lead:] += d
    out += r * amount
    return out


# --------------------------------------------------------------------------- time/pitch
def resample(x, factor):
    """Change length by factor (>1 longer). Pitch moves the opposite way when played at SR."""
    n = max(1, int(round(len(x) * factor)))
    return signal.resample_poly(x, n, len(x), axis=0) if len(x) < 2_000_000 else signal.resample(x, n, axis=0)


def _resample_ratio(x, up, down):
    return signal.resample_poly(x, up, down, axis=0)


def time_stretch(x, factor, nfft=2048, hop=512):
    """Phase-vocoder time stretch (mono). factor>1 = longer."""
    f, t, Z = signal.stft(x, SR, nperseg=nfft, noverlap=nfft - hop)
    steps = np.arange(0, Z.shape[1] - 1, 1 / factor)
    phase = np.angle(Z[:, 0])
    omega = 2 * np.pi * hop * np.arange(Z.shape[0]) / nfft
    out = np.zeros((Z.shape[0], len(steps)), complex)
    for k, s in enumerate(steps):
        i = int(s)
        fr = s - i
        mag = (1 - fr) * np.abs(Z[:, i]) + fr * np.abs(Z[:, i + 1])
        out[:, k] = mag * np.exp(1j * phase)
        dp = np.angle(Z[:, i + 1]) - np.angle(Z[:, i]) - omega
        dp -= 2 * np.pi * np.round(dp / (2 * np.pi))
        phase += omega + dp
    _, y = signal.istft(out, SR, nperseg=nfft, noverlap=nfft - hop)
    return y


def pitch_shift(x, semitones, keep_length=True):
    """Pitch shift by resampling (+ phase-vocoder stretch to keep duration)."""
    if x.ndim == 2:
        return np.stack([pitch_shift(x[:, c], semitones, keep_length) for c in range(2)], 1)
    ratio = 2 ** (semitones / 12)
    if keep_length:
        y = time_stretch(x, ratio)
    else:
        y = x
    from fractions import Fraction
    fr = Fraction(1 / ratio).limit_denominator(200)
    y = _resample_ratio(y, fr.numerator, fr.denominator)
    return pad(y, int(len(x) * (1 if keep_length else 1 / ratio)))


def chorus(x, voices=3, depth=0.004, rate=0.6, base=0.012, mix_=0.5, seed=3, stereo=True):
    x = to_mono(x)
    n = len(x)
    t = np.arange(n) / SR
    g = rng(seed)
    outs = [np.zeros(n), np.zeros(n)]
    idx = np.arange(n)
    for v in range(voices):
        ph = g.uniform(0, 2 * np.pi)
        r = rate * g.uniform(0.7, 1.3)
        d = (base + depth * np.sin(2 * np.pi * r * t + ph)) * SR
        y = np.interp(idx - d, idx, x, left=0)
        pan = (v + 0.5) / voices
        outs[0] += y * np.cos(pan * np.pi / 2)
        outs[1] += y * np.sin(pan * np.pi / 2)
    wet = np.stack(outs, 1) / voices * 1.4
    return to_stereo(x) * (1 - mix_) + wet * mix_ if stereo else x * (1 - mix_) + to_mono(wet) * mix_


def drive(x, amount=2.0):
    """Soft tanh saturation, level-compensated."""
    pk = np.abs(x).max() + 1e-9
    y = np.tanh(x / pk * amount) / np.tanh(amount)
    return y * pk


# --------------------------------------------------------------------------- whisper / LPC
def lpc(frame, order):
    r = np.correlate(frame, frame, "full")[len(frame) - 1: len(frame) + order]
    if r[0] <= 1e-9:
        return np.r_[1, np.zeros(order)]
    r[0] *= 1.0001
    a = solve_toeplitz(r[:order], -r[1: order + 1])
    return np.r_[1, a]


def whisperize(x, amount=1.0, order=28, seed=7, breath_hp=300):
    """Replace the glottal excitation with noise (LPC vocoder) -> real whisper with the
    same words/formants. amount mixes whisper vs. original."""
    x = to_mono(x).astype(np.float64)
    fr, hop = 1024, 256
    win = np.hanning(fr)
    out = np.zeros(len(x) + fr)
    nz = white(len(x) + fr, seed)
    pre = signal.lfilter([1, -0.9], [1], x)
    for i in range(0, len(x) - fr, hop):
        seg = pre[i:i + fr] * win
        a = lpc(seg, order)
        res = signal.lfilter(a, [1], seg)
        g = np.sqrt((res ** 2).mean() + 1e-12)
        e = nz[i:i + fr] * g
        y = signal.lfilter([1], a, e) * win
        out[i:i + fr] += y
    out = signal.lfilter([1], [1, -0.9], out[: len(x)])
    out = hp(out, breath_hp, 2)
    # match RMS
    out *= np.sqrt((x ** 2).mean() / ((out ** 2).mean() + 1e-12))
    return x * (1 - amount) + out * amount


# --------------------------------------------------------------------------- space
def pan_static(x, p):
    """p in [-1, 1] (left..right), equal power."""
    x = to_mono(x)
    th = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], 1)


def pan_path(x, points):
    """points: list of (time_frac 0..1, pan -1..1). Equal-power with a small ITD (Haas) cue."""
    x = to_mono(x)
    n = len(x)
    tf = np.linspace(0, 1, n)
    p = np.interp(tf, [a for a, b in points], [b for a, b in points])
    th = (p + 1) * np.pi / 4
    L, R = x * np.cos(th), x * np.sin(th)
    # interaural delay up to 0.6 ms on the far ear
    itd = p * 0.0006 * SR
    idx = np.arange(n)
    L = np.interp(idx - np.clip(itd, 0, None), idx, L, left=0)
    R = np.interp(idx - np.clip(-itd, 0, None), idx, R, left=0)
    # far side slightly darker
    return np.stack([L, R], 1)


def behind(x, p=-0.6):
    """Cheap 'behind the head' cue: notch presence, dull highs, pan to a side."""
    y = peq(to_mono(x), 3500, -6, 1.2)
    y = shelf(y, 6000, -5, True)
    return pan_static(y, p)


# --------------------------------------------------------------------------- loudness
def _kweight(x):
    # ITU-R BS.1770 K-weighting (coefficients derived for 44.1 kHz via bilinear design)
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = np.tan(np.pi * f0 / SR)
    Vh, Vb = 10 ** (G / 20), 10 ** (G / 20) ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = np.tan(np.pi * f0 / SR)
    a2 = [1, 2 * (K * K - 1) / (1 + K / Q + K * K), (1 - K / Q + K * K) / (1 + K / Q + K * K)]
    b2 = [1, -2, 1]
    y = signal.lfilter(b1, a1, x, axis=0)
    return signal.lfilter(b2, a2, y, axis=0)


def lufs(x):
    """Integrated loudness (BS.1770-4 gating)."""
    y = _kweight(to_stereo(x) if x.ndim == 2 else x)
    if y.ndim == 1:
        y = y[:, None]
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    if len(y) < blk:
        y = pad(y, blk)
    ms = np.array([(y[i:i + blk] ** 2).mean(0).sum() for i in range(0, len(y) - blk + 1, hop)])
    l = -0.691 + 10 * np.log10(ms + 1e-12)
    g = ms[l > -70]
    if not len(g):
        return -70.0
    rel = -0.691 + 10 * np.log10(g.mean()) - 10
    g2 = ms[(l > -70) & (l > rel)]
    return float(-0.691 + 10 * np.log10(g2.mean() + 1e-12))


def normalize_lufs(x, target=-16.0, peak_db=-1.0):
    l = lufs(x)
    y = x * db(target - l)
    pk = np.abs(y).max()
    lim = db(peak_db)
    if pk > lim:  # soft-knee limiter instead of a hard gain drop
        y = soft_limit(y, lim)
    return y


def soft_limit(x, ceiling):
    """Smooth gain-reduction limiter (lookahead-free, fast attack, 80 ms release)."""
    a = np.abs(to_mono(x)) if x.ndim == 1 else np.abs(x).max(1)
    need = np.minimum(1.0, ceiling / (a + 1e-12))
    # release smoothing: running min with exponential recovery
    g = np.empty_like(need)
    rel = np.exp(-1 / (0.08 * SR))
    cur = 1.0
    for i in range(len(need)):  # vectorising this is not worth it for short clips
        cur = need[i] if need[i] < cur else cur * rel + (1 - rel) * need[i]
        g[i] = cur
    g = signal.filtfilt([0.02], [1, -0.98], g)  # smooth attack, zero-phase
    g = np.minimum(g, need)  # guarantee the ceiling
    return x * (g if x.ndim == 1 else g[:, None])
