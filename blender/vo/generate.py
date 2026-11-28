#!/usr/bin/env python3
"""Chapter 1 voice-over + SFX generator (re-runnable).

Stages (default: all):
  tts      generate N takes per TTS line with Indic Parler-TTS (cached; existing takes are skipped)
  score    ASR (whisper-base.en) + heuristics -> choose best take per line (choices.json, PNGs)
  post     FX chain per STORY.md fx tag, loudness normalise, export game/assets/audio/vo/*.mp3 + index.json
  sfx      procedural SFX -> game/assets/audio/sfx/*.mp3 + index.json
  preview  ~60 s client montage -> blender/out/previews/voice_preview.mp3

Line table: blender/vo/lines.json (mirrors STORY.md section 6 + TTS direction fields).
Run with the TTS venv python, e.g.
  $VENV/bin/python blender/vo/generate.py tts score post sfx preview
Env: VO_CACHE (raw takes, default ~/.cache/game2_vo), VO_TAKES (default 3), VO_THREADS (default 2),
     VO_MODEL (default ai4bharat/indic-parler-tts; set to an identical mirror if the repo is gated).
"""
import json, os, re, subprocess, sys, time
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import dsp  # noqa: E402
from dsp import SR  # noqa: E402
import sfx as S  # noqa: E402

CACHE = Path(os.environ.get("VO_CACHE", Path.home() / ".cache" / "game2_vo"))
TAKES = int(os.environ.get("VO_TAKES", "3"))
THREADS = int(os.environ.get("VO_THREADS", "2"))
MODEL = os.environ.get("VO_MODEL", "ai4bharat/indic-parler-tts")
BATCH = int(os.environ.get("VO_BATCH", "8"))
VO_OUT = ROOT / "game" / "assets" / "audio" / "vo"
SFX_OUT = ROOT / "game" / "assets" / "audio" / "sfx"
PREVIEW = ROOT / "blender" / "out" / "previews" / "voice_preview.mp3"
PNG_DIR = CACHE / "png"

LINES = json.loads((HERE / "lines.json").read_text())

# Named Indic Parler-TTS English speakers, one per character (keeps each voice consistent).
SPEAKERS = {
    "DAD":   dict(name="Raghav", voice="a deep, low-pitched, warm male voice", post_pitch=0.0),
    "MUM":   dict(name="Meera",  voice="a soft, gentle female voice with a moderate pitch", post_pitch=0.0),
    "YOU":   dict(name="Jatin",  voice="a young, quiet, slightly high-pitched male voice", post_pitch=2.0),
    "ALKA":  dict(name="Nisha",  voice="an old, hoarse, raspy, low-pitched female voice", post_pitch=-1.0),
}
SPEAKERS["WATCHER"] = SPEAKERS["ALKA"]

LOUD = {  # target integrated loudness per fx tag (dialogue ~ -16 LUFS, whispers quieter)
    "car": -16.0, "out": -16.0, "in": -16.5, "radio": -17.5, "whisper": -21.0, "ghost": -17.0, "distant": -23.0,
}
STEREO_FX = {"whisper", "ghost"}


def tts_rows():
    return [r for r in LINES if r["kind"] in ("tts", "source")]


def description(r):
    sp = SPEAKERS[r["speaker"]]
    close = "very clear audio, very close up, with almost no background noise"
    pace = {"very slow": "very slowly", "slow": "slowly", "slightly slow": "a little slowly",
            "moderate": "at a moderate pace", "fast": "quickly"}[r.get("pace", "moderate")]
    return (f"{sp['name']} speaks with {sp['voice']} and an Indian English accent, sounding {r['emotion']}. "
            f"{sp['name']} speaks {pace}, with expressive, emotional delivery. "
            f"The recording is of very high quality: {close}.")


def words(s):
    return re.findall(r"[a-z0-9']+", s.lower())


def expected_dur(r):
    n = len(words(r["tts_text"]))
    wps = {"very slow": 1.6, "slow": 2.0, "slightly slow": 2.3, "moderate": 2.6, "fast": 3.1}[r.get("pace", "moderate")]
    return max(0.7, n / wps)


# ============================================================== TTS
def stage_tts(only=None):
    import torch
    torch.set_num_threads(THREADS)
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    rows = [r for r in tts_rows() if not only or r["id"] in only]
    todo = []
    for r in rows:
        for k in range(TAKES):
            if not (CACHE / "takes" / f"{r['id']}_t{k}.wav").exists():
                todo.append((r, k))
    print(f"[tts] {len(todo)} takes to generate", flush=True)
    if not todo:
        return
    (CACHE / "takes").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL).eval()
    # AMX/AVX512-bf16 CPUs: bf16 decoder + text encoder is ~3x faster; keep the DAC codec in fp32.
    # (set VO_FP32=1 to skip on CPUs without bf16 support)
    if not os.environ.get("VO_FP32"):
        model = model.to(torch.bfloat16)
    model.audio_encoder.float()
    tok = AutoTokenizer.from_pretrained(MODEL)
    dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
    print(f"[tts] model loaded in {time.time() - t0:.0f}s", flush=True)

    todo.sort(key=lambda rk: expected_dur(rk[0]))  # similar lengths per batch -> less padding waste
    for b in range(0, len(todo), BATCH):
        chunk = todo[b:b + BATCH]
        desc = [description(r) for r, k in chunk]
        text = [r["tts_text"] for r, k in chunk]
        maxdur = max(expected_dur(r) * 1.9 + 1.5 for r, k in chunk)
        di = dtok(desc, return_tensors="pt", padding=True)
        pi = tok(text, return_tensors="pt", padding=True)
        torch.manual_seed(1000 + b)  # each row of the batch is an independent sample (different "seed")
        t = time.time()
        with torch.inference_mode():
            out = model.generate(input_ids=di.input_ids, attention_mask=di.attention_mask,
                                 prompt_input_ids=pi.input_ids, prompt_attention_mask=pi.attention_mask,
                                 do_sample=True, temperature=1.0, max_new_tokens=int(maxdur * 86) + 10,
                                 return_dict_in_generate=True)
        audio = out.sequences.float().cpu().numpy()
        lens = out.audios_length
        for i, (r, k) in enumerate(chunk):
            a = audio[i].squeeze()[: lens[i]]
            sf.write(CACHE / "takes" / f"{r['id']}_t{k}.wav", a.astype(np.float32), SR)
            (CACHE / "takes" / f"{r['id']}_t{k}.json").write_text(json.dumps(
                {"desc": desc[i], "text": text[i], "hit_max": bool(len(a) >= int(maxdur * SR) - SR // 10)}))
        print(f"[tts] batch {b // BATCH + 1}/{(len(todo) + BATCH - 1) // BATCH}: {len(chunk)} takes, "
              f"{time.time() - t:.0f}s ({', '.join(r['id'] for r, k in chunk)})", flush=True)


# ============================================================== SCORE
def edit_distance(a, b):
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
            prev = cur
    return d[len(b)]


NUM = {"sixteen": "16", "twenty": "20"}


CONTRACT = {"n't": " not", "'re": " are", "'m": " am", "'ll": " will", "'ve": " have", "'d": " would",
            "'s": ""}  # "'s" dropped: is/has/possessive are ambiguous


def norm_words(s):
    s = s.lower().replace("’", "'").replace("can't", "can not").replace("won't", "will not")
    for k, v in CONTRACT.items():
        s = s.replace(k, v)
    s = re.sub(r"\b(is|has)\b", "", s)
    w = words(s.replace("-", " "))
    return [NUM.get(x, x) for x in w if x not in ("uh", "um")]


def take_metrics(a, r):
    a = a.astype(np.float64)
    dur_raw = len(a) / SR
    tr = dsp.trim_silence(a, -40)
    dur = len(tr) / SR
    fr = 1024
    nfr = max(1, len(tr) // fr)
    e = np.sqrt((tr[: nfr * fr].reshape(nfr, fr) ** 2).mean(1) + 1e-12) if nfr > 1 else np.array([1.0])
    pk = e.max()
    silence = float((e < pk * dsp.db(-35)).mean())
    # truncation: generated audio still loud in its last 60 ms
    tail = np.sqrt((a[-int(0.06 * SR):] ** 2).mean() + 1e-12) / (pk + 1e-12)
    # noise-likeness: spectral flatness of the loud frames (garbled/noisy takes are flat)
    spec = np.abs(np.fft.rfft(tr[: nfr * fr].reshape(nfr, fr) * np.hanning(fr), axis=1)) + 1e-9
    loud = e > pk * dsp.db(-20)
    flat = float(np.mean(np.exp(np.log(spec[loud]).mean(1)) / spec[loud].mean(1))) if loud.any() else 1.0
    return dict(dur=dur, dur_raw=dur_raw, silence=silence, tail=float(tail), flat=flat)


def stage_score():
    import torch
    from scipy.signal import resample_poly
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    torch.set_num_threads(THREADS)
    proc = WhisperProcessor.from_pretrained("openai/whisper-base.en")
    asr = WhisperForConditionalGeneration.from_pretrained("openai/whisper-base.en").eval()
    choices = {}
    report = []
    for r in tts_rows():
        best = None
        for k in range(TAKES):
            f = CACHE / "takes" / f"{r['id']}_t{k}.wav"
            if not f.exists():
                continue
            a, _ = sf.read(f)
            meta = json.loads(f.with_suffix(".json").read_text())
            m = take_metrics(a, r)
            x16 = resample_poly(a, 160, 441)
            with torch.inference_mode():
                feats = proc(x16, sampling_rate=16000, return_tensors="pt").input_features
                hyp = proc.batch_decode(asr.generate(feats), skip_special_tokens=True)[0].strip()
            ref = norm_words(r["tts_text"])
            wer = edit_distance(ref, norm_words(hyp)) / max(1, len(ref))
            exp = expected_dur(r)
            ratio = m["dur"] / exp
            score = (wer * 3.0
                     + max(0, 0.6 - ratio) * 3 + max(0, ratio - 1.7) * 1.5
                     + max(0, m["silence"] - 0.25) * 2
                     + (1.0 if meta.get("hit_max") else 0) + max(0, m["tail"] - 0.3) * 2
                     + max(0, m["flat"] - 0.35) * 4)
            if r["kind"] == "source":  # scream/whisper material: words don't matter much
                score = max(0, 0.6 - ratio) * 3 + max(0, m["flat"] - 0.5) * 2 + (1.0 if meta.get("hit_max") else 0)
            row = dict(take=k, score=round(score, 3), wer=round(wer, 2), asr=hyp, **{q: round(v, 3) for q, v in m.items()})
            report.append(dict(id=r["id"], **row))
            if best is None or score < best["score"]:
                best = row
        if best:
            choices[r["id"]] = best
            print(f"[score] {r['id']:18s} take {best['take']} score {best['score']:.2f} wer {best['wer']:.2f} "
                  f"dur {best['dur']:.1f}s | {best['asr']}", flush=True)
    (CACHE / "choices.json").write_text(json.dumps(choices, indent=1))
    (CACHE / "score_report.json").write_text(json.dumps(report, indent=1))
    # listen-proxy PNGs of the chosen takes
    try:
        save_pngs(choices)
    except Exception as e:  # matplotlib optional
        print("[score] png skipped:", e)


def save_pngs(choices):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    for lid, c in choices.items():
        a, _ = sf.read(CACHE / "takes" / f"{lid}_t{c['take']}.wav")
        fig, ax = plt.subplots(2, 1, figsize=(8, 3.6), sharex=True)
        t = np.arange(len(a)) / SR
        ax[0].plot(t, a, lw=0.4)
        ax[0].set_title(f"{lid} take {c['take']}  wer {c['wer']}  '{c['asr'][:60]}'", fontsize=8)
        ax[1].specgram(a + 1e-9, NFFT=1024, Fs=SR, noverlap=768, cmap="magma")
        ax[1].set_ylim(0, 8000)
        fig.tight_layout()
        fig.savefig(PNG_DIR / f"{lid}.png", dpi=80)
        plt.close(fig)


# ============================================================== POST / FX
_IRS = {}


def ir(name):
    if name not in _IRS:
        _IRS[name] = {
            "cabin": lambda: dsp.make_ir(0.16, predelay=0.002, damp=4500, early=8, seed=51, stereo=False),
            "rain": lambda: dsp.make_ir(0.6, predelay=0.02, damp=5000, early=3, seed=52, stereo=False),
            "house": lambda: dsp.make_ir(1.25, predelay=0.012, damp=5000, early=6, seed=53, stereo=False),
            "house_st": lambda: dsp.make_ir(1.4, predelay=0.015, damp=4500, early=6, seed=54),
            "ghost_st": lambda: dsp.make_ir(2.2, predelay=0.03, damp=3500, early=4, seed=55),
            "small_st": lambda: dsp.make_ir(0.5, predelay=0.004, damp=6000, early=5, seed=56),
        }[name]()
    return _IRS[name]


def fx_car(x, seed=0):
    y = dsp.hp(x, 110, 2)
    y = dsp.lp(y, 4200, 2)
    y = dsp.peq(y, 260, 3.5, 1.2)  # boxy cabin
    y = dsp.reverb(y, ir("cabin"), wet=0.22)
    n = len(y)
    bed = S.engine_bed(n, seed=40 + seed) * dsp.db(-29) * np.abs(y).max()
    return dsp.fade(y + bed * dsp.env_adsr(n, 0.15, 0, 1, 0.25), 0.01, 0.2)


def fx_out(x, seed=0, distance=0.0):
    y = dsp.hp(x, 90, 2)
    if distance:
        y = dsp.lp(y, 6500 - 3000 * distance, 2)
    y = dsp.reverb(y, ir("rain"), wet=0.10 + 0.25 * distance)
    n = len(y)
    bed = S.rain_bed(n, seed=42 + seed) * dsp.db(-30) * np.abs(y).max()
    return dsp.fade(y + bed * dsp.env_adsr(n, 0.15, 0, 1, 0.3), 0.01, 0.25)


def fx_in(x, wet=0.2):
    y = dsp.hp(x, 80, 2)
    y = dsp.reverb(y, ir("house"), wet=wet)
    return dsp.fade(y, 0.005, 0.3)


def fx_radio(x, seed=0, static=0.22, dropouts=True, drop_rate=1.2, drive_amt=2.6):
    g = dsp.rng(seed + 60)
    y = dsp.bp(x, 400, 3000, 3)
    y = dsp.peq(y, 1500, 4, 1.0)
    y = dsp.drive(y / (np.abs(y).max() + 1e-9), drive_amt)
    n = len(y)
    if dropouts:  # signal fades / drops out a few times
        gate = np.ones(n)
        for _ in range(int(n / SR * drop_rate)):
            c = g.integers(0, n)
            w = int(g.uniform(0.04, 0.16) * SR)
            gate[c:c + w] *= g.uniform(0.0, 0.35)
        gate = dsp.lp(gate, 40, 1)
        wobble = 0.8 + 0.2 * np.sin(2 * np.pi * 0.7 * np.arange(n) / SR + g.uniform(0, 6))
        y = y * gate * wobble
    st = S.radio_static(n / SR + 0.1, seed=26 + seed)[:n]
    y = y + st * static
    return dsp.fade(dsp.lp(y, 4500, 2), 0.02, 0.1)


def fx_whisper(x, path=((0, -0.7), (1, -0.45))):
    y = dsp.hp(x, 180, 2)
    y = dsp.peq(y, 4500, 4, 1.0)  # breathy presence
    st = dsp.pan_path(y, list(path))
    st = dsp.reverb(st, ir("small_st"), wet=0.08)
    return dsp.fade(st, 0.01, 0.3)


def fx_ghost(x, semis=-2.0, seed=0, dist=1.3, swell=0.5, chorus_mix=0.35, path=((0, -0.25), (1, 0.25)), lead_s=0.5):
    y = dsp.resample(x, 2 ** (-semis / 12))  # resample-based pitch shift (also slows: creepier)
    y = dsp.hp(y, 70, 2)
    y = dsp.peq(y, 180, 3, 0.9)
    y = dsp.drive(y / (np.abs(y).max() + 1e-9), dist) * 0.9
    st = dsp.chorus(y, voices=3, depth=0.0035, rate=0.35, base=0.011, mix_=chorus_mix, seed=seed + 70)
    m = dsp.to_mono(st)
    sw = dsp.reverse_swell(m, ir("ghost_st"), amount=swell)  # reverse-reverb swell rises into the voice
    lead = len(sw) - len(m)
    sw[lead:] += st - dsp.to_stereo(m)  # keep the chorus width on the dry part
    keep = int(lead_s * SR)  # only a short swell before the words, so the line still lands on cue
    if lead > keep:
        sw = sw[lead - keep:]
        sw[:keep] *= np.linspace(0, 1, keep)[:, None] ** 2
    sw = dsp.reverb(sw, ir("house_st"), wet=0.18)
    # slow movement
    mono = dsp.to_mono(sw)
    moved = dsp.pan_path(mono, list(path)) * 0.6 + sw * 0.4
    return dsp.fade(trim_tail(moved, -50), 0.1, 0.4)


def trim_tail(x, thr_db=-50):
    """Cut trailing reverb below thr_db of the peak (keeps the head intact)."""
    m = np.abs(dsp.to_mono(x))
    above = np.where(m > m.max() * dsp.db(thr_db))[0]
    return x[: above[-1] + int(0.05 * SR)] if len(above) else x


def fx_distant(x):
    y = dsp.lp(x, 1400, 4)
    y = dsp.hp(y, 150, 2)
    y = dsp.reverb(y, ir("house"), wet=0.7, dry=0.45)
    return dsp.fade(y, 0.01, 0.4)


def speaker_pre(r, a):
    sp = SPEAKERS[r["speaker"]]
    a = dsp.trim_silence(a, -42, keep=0.05)
    a = a / (np.abs(a).max() + 1e-9) * 0.9
    if sp["post_pitch"]:
        a = dsp.resample(a, 2 ** (-sp["post_pitch"] / 12))
    if r.get("whisper"):
        a = dsp.whisperize(a, r["whisper"], seed=hash(r["id"]) % 1000)
    return a


def process_line(r, a):
    fx, lid = r["fx"], r["id"]
    seed = sum(map(ord, lid)) % 97
    if fx == "car":
        y = fx_car(a, seed)
    elif fx == "out":
        dist = {"gate_dad": 0.6, "foyer_dad": 0.45, "call_dad": 0.15, "noanswer_dad": 0.15, "gate_open_dad": 0.3}.get(lid, 0.0)
        y = fx_out(a, seed, dist)
    elif fx == "in":
        y = fx_in(a, 0.16 if r["speaker"] == "YOU" else 0.25)
    elif fx == "radio":
        y = fx_radio(a, seed, static=0.13 if lid == "radio_static_dad" else 0.1, drop_rate=0.6, drive_amt=1.8)
    elif fx == "whisper":
        y = fx_whisper(a, path=((0, -0.95), (0.5, -0.75), (1, -0.55)))  # behind-left, creeping round
        y = dsp.behind(dsp.to_mono(y), -0.7) * 0.5 + y * 0.5
    elif fx == "ghost":
        kw = dict(late_behind=dict(semis=-2.0, path=((0, 0.8), (1, 0.6)), swell=0.6, dist=1.4),
                  door_alka=dict(semis=-2.0, path=((0, -0.1), (1, 0.1))),
                  mum_call=dict(semis=-1.0, dist=1.1, chorus_mix=0.4, swell=0.5, path=((0, -0.35), (1, 0.35))),
                  gameover_alka=dict(semis=-2.5, dist=1.5, path=((0, 0), (1, 0))),
                  note_alka=dict(semis=-1.5, dist=1.4)).get(lid, {})
        y = fx_ghost(a, seed=seed, **kw)
    elif fx == "distant":
        y = fx_distant(a)
    else:
        y = a
    return y


def synth_line(r):
    s = r["synth"]
    if s == "hum":
        h = S.lullaby_hum(5.2)
        y = fx_radio(h, seed=3, static=0.35)
        return y
    if s == "breath":
        return S.ragged_breath(4.0)
    if s == "pass":
        srcs = []
        for lid in ("_src_whisper", "radio_whisper", "note_alka", "door_alka"):
            for k in range(TAKES):
                f = CACHE / "takes" / f"{lid}_t{k}.wav"
                if f.exists():
                    srcs.append(sf.read(f)[0])
        if not srcs:  # fallback: whisperised noise bursts
            srcs = [S.ragged_breath(2.0)[:, 0]]
        w = S.granular_whisper([dsp.resample(s_, 2 ** (1.5 / 12)) for s_ in srcs], 4.0)
        br = S.ragged_breath(1.2, seed=9)[:, 0]
        return S.walk_past(w, br, 4.0)
    if s == "scream":
        aah = None
        c = CHOICES.get("_src_aah")
        if c:
            aah = sf.read(CACHE / "takes" / f"_src_aah_t{c['take']}.wav")[0]
        y = S.scream(aah, 1.25)
        return dsp.pan_path(dsp.to_mono(y), [(0, -0.2), (1, 0.2)]) * 0.5 + y * 0.5
    if s == "giggle":
        return fx_distant(S.giggle())
    raise ValueError(s)


def export_mp3(y, path, stereo, kbps):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE / "tmp.wav"
    y = dsp.to_stereo(y) if stereo else dsp.to_mono(y)
    sf.write(tmp, np.clip(y, -1, 1).astype(np.float32), SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-ac", "2" if stereo else "1",
                    "-ar", str(SR), "-codec:a", "libmp3lame", "-b:a", f"{kbps}k", str(path)], check=True)
    return len(y) / SR


CHOICES = {}
PROCESSED = {}  # id -> final float signal (for preview)


def stage_post():
    global CHOICES
    CHOICES = json.loads((CACHE / "choices.json").read_text()) if (CACHE / "choices.json").exists() else {}
    index = {}
    (CACHE / "final").mkdir(parents=True, exist_ok=True)
    for r in LINES:
        if r["kind"] == "source":
            continue
        lid = r["id"]
        if r["kind"] == "tts":
            c = CHOICES.get(lid)
            if not c:
                print(f"[post] {lid}: no take chosen, skipped", flush=True)
                continue
            a = sf.read(CACHE / "takes" / f"{lid}_t{c['take']}.wav")[0]
            y = process_line(r, speaker_pre(r, a))
        else:
            y = synth_line(r)
        stereo = r["fx"] in STEREO_FX
        target = LOUD[r["fx"]]
        if r["kind"] == "procedural":
            target = {"breath": -22.0, "pass": -21.0, "scream": -12.0, "hum": -19.0, "giggle": -23.0}[r["synth"]]
        if lid == "name_whisper":
            target = -21.0
        y = dsp.normalize_lufs(y, target, peak_db=-1.0)
        PROCESSED[lid] = y
        sf.write(CACHE / "final" / f"{lid}.wav", y.astype(np.float32), SR)
        dur = export_mp3(y, VO_OUT / f"{lid}.mp3", stereo, 128 if stereo else 96)
        index[lid] = dict(file=f"{lid}.mp3", speaker=r["speaker"], text=r["text"] if r["kind"] == "tts" else "",
                          duration=round(dur, 3), stereo=stereo)
        print(f"[post] {lid:18s} {dur:5.2f}s {'stereo' if stereo else 'mono  '} {dsp.lufs(y):6.1f} LUFS", flush=True)
    (VO_OUT / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False))


SFX_LIST = {
    "door_slam": (lambda: S.door_slam(), -12.0),
    "door_creak": (lambda: S.door_creak(), -18.0),
    "wall_knock": (lambda: S.knock(), -17.0),
    "footsteps_above": (lambda: S.footsteps_above(), -20.0),
    "crow_burst": (lambda: S.crow_burst(), -12.0),
    "clock_13": (lambda: S.clock_13(), -20.0),
    "lock_rattle": (lambda: S.lock_rattle(), -16.0),
    "lock_click": (lambda: S.lock_click(), -16.0),
    "radio_static_loop": (lambda: S.radio_static_loop(6.0), -22.0),
    "heartbeat": (lambda: S.heartbeat(), -16.0),
    "phone_ring_inside": (lambda: S.phone_ring_inside(), -22.0),
    "jumpscare_sting": (lambda: S.jumpscare_sting(), -10.0),
}


def stage_sfx(only=None):
    index = {}
    for name, (fn, target) in SFX_LIST.items():
        if only and name not in only:
            continue
        y = fn()
        y = dsp.normalize_lufs(y, target, peak_db=-0.5)
        stereo = y.ndim == 2
        (CACHE / "sfx").mkdir(parents=True, exist_ok=True)
        sf.write(CACHE / "sfx" / f"{name}.wav", y.astype(np.float32), SR)
        dur = export_mp3(y, SFX_OUT / f"{name}.mp3", stereo, 128 if stereo else 96)
        index[name] = dict(file=f"{name}.mp3", duration=round(dur, 3), stereo=stereo,
                           loop=name.endswith("_loop"))
        print(f"[sfx] {name:18s} {dur:5.2f}s {'stereo' if stereo else 'mono'}", flush=True)
    old = json.loads((SFX_OUT / "index.json").read_text()) if (only and (SFX_OUT / "index.json").exists()) else {}
    old.update(index)
    (SFX_OUT / "index.json").write_text(json.dumps(old, indent=1))


# ============================================================== PREVIEW
PREVIEW_SEQ = [  # (id or sfx:name, gap before in seconds)
    ("car_mum_1", 0.3), ("car_dad_1", 0.25), ("car_radio_hum", 0.4), ("car_dad_3", 0.1),
    ("sfx:crow_burst", 0.8), ("you_crow", 0.1), ("you_ring_inside", 0.6),
    ("sfx:door_creak", 0.5), ("door_alka", -1.2), ("sfx:door_slam", 0.6), ("slam_you", 0.0),
    ("photo_you", 0.6), ("radio_static_dad", 0.6), ("radio_whisper", 0.3), ("name_whisper", 0.6),
    ("sfx:lock_rattle", 0.6), ("lock_wrong", 0.1), ("mum_call", 0.8), ("room_you", 0.3),
    ("watcher_breath", 0.6), ("watcher_pass", -0.5), ("late_behind", 0.6), ("watcher_scream", 0.3),
    ("gameover_alka", 0.8),
]


def load_final(key):
    if key.startswith("sfx:"):
        f = CACHE / "sfx" / f"{key[4:]}.wav"
    else:
        f = CACHE / "final" / f"{key}.wav"
    return sf.read(f)[0] if f.exists() else None


def stage_preview():
    parts, t = [], 0.5
    for key, gap in PREVIEW_SEQ:
        y = load_final(key)
        if y is None:
            continue
        if key == "sfx:door_slam":
            y = y[: int(1.3 * SR)]
        if key == "sfx:crow_burst":
            y = y * 0.7
        t = max(0, t + gap)
        parts.append((dsp.to_stereo(y), t, 1.0))
        t += len(y) / SR
    y = dsp.mix(*parts)
    n = len(y)
    amb = dsp.lp(S.rain_bed(n, 77), 3000, 2) * dsp.db(-38)
    y = y + dsp.to_stereo(amb)
    y = dsp.fade(y, 0.5, 1.5)
    y = dsp.normalize_lufs(y, -16, -1)
    d = export_mp3(y, PREVIEW, True, 128)
    print(f"[preview] {PREVIEW} {d:.1f}s", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:] or ["tts", "score", "post", "sfx", "preview"]
    only = set()
    for a in args:
        if a.startswith("--only="):
            only |= set(a.split("=", 1)[1].split(","))
    only = only or None
    stages = [a for a in args if not a.startswith("--")]
    for st in stages:
        t = time.time()
        {"tts": lambda: stage_tts(only), "score": stage_score, "post": stage_post,
         "sfx": lambda: stage_sfx(only), "preview": stage_preview}[st]()
        print(f"== {st} done in {time.time() - t:.0f}s", flush=True)
