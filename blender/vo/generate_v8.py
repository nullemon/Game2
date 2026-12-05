#!/usr/bin/env python3
"""v8 voice-over (STORY_V8.md, chapters 0-7). Re-runnable, cached.

Same pipeline as generate_v2.py: Dia-1.6B (Apache-2.0) is the main performer, voice-prompted with a fixed
clip + transcript per character; Chatterbox / Chatterbox-Turbo (MIT) is the fallback and does the laughs;
every take is whisper-checked (word error), voice-encoder similarity and F0 are checked per character;
the DSP chain is blender/vo/dsp.py; loudness-normalised; exported to game/assets/audio/vo/*.mp3 and merged
into index.json ({id: {file, speaker, text, duration, stereo}}). The script is blender/vo/lines_v8.json.

New voices (refs built by `refs` from mkrefs_v8.py Parler takes, see refs_v8.json):
  COUSIN = Parler Tarun +2.5 st, SISTER = Sneha +1.5 st, COUSIN2 = Kabir, ALKA_LIVE = Nisha (no -1 st, warm
  description, no ghost chain), NARRATOR = Jatin +0.5 st (YOU is Jatin +2 st: same man, older and calmer).

Stages:  refs  tts [--shard=i/n]  nonverbal  score  fallback  post  reel
Env: VO8_CACHE (takes, default ~/.cache/game2_vo8), VO2_CACHE (v2 takes: nonverbal sources), THREADS.
"""
import json, os, sys, time, zlib
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import dsp  # noqa: E402
from dsp import SR  # noqa: E402
import sfx as S  # noqa: E402
import generate as G  # noqa: E402
import generate_v2 as V2  # noqa: E402

CACHE = Path(os.environ.get("VO8_CACHE", Path.home() / ".cache" / "game2_vo8"))
V2C = Path(os.environ.get("VO2_CACHE", Path.home() / ".cache" / "game2_vo2"))
V2.CACHE = CACHE  # export() tmp file
REFS = HERE / "refs"
SCRIPT = json.loads((HERE / "lines_v8.json").read_text())
LINES = SCRIPT["lines"]
ROWS = {r["id"]: r for r in LINES}
REFCFG = {k: v for k, v in json.loads((HERE / "refs_v8.json").read_text()).items() if not k.startswith("_")}
DIA_SR = 44100
TAKES = int(os.environ.get("DIA_TAKES", "2"))
RETRY_F = HERE / "dia_retry_v8.json"  # {id: 1} lines whose first takes failed -> one more take (temp 1.4)
RETRY = json.loads(RETRY_F.read_text()) if RETRY_F.exists() else {}
MANUAL_F = HERE / "manual_v8.json"
MANUAL = {k: v for k, v in json.loads(MANUAL_F.read_text()).items() if not k.startswith("_")} if MANUAL_F.exists() else {}

VOICE = {  # identity reference (Chatterbox cloning + similarity check)
    "DAD": REFS / "dad.wav", "MUM": REFS / "mum.wav", "YOU": REFS / "you.wav", "ALKA": REFS / "alka.wav",
    "COUSIN": REFS / "cousin.wav", "SISTER": REFS / "sister.wav", "COUSIN2": REFS / "cousin2.wav",
    "ALKA_LIVE": REFS / "alka_live.wav", "NARRATOR": REFS / "narrator.wav",
}
F0_RANGE = {"DAD": (60, 300), "YOU": (80, 450), "MUM": (120, 500), "ALKA": (70, 450), "COUSIN": (80, 450),
            "SISTER": (130, 550), "COUSIN2": (60, 320), "ALKA_LIVE": (100, 480), "NARRATOR": (60, 350)}
F0_MAX = {"DAD": 175, "YOU": 235, "MUM": 330, "ALKA": 300, "COUSIN": 230, "SISTER": 360, "COUSIN2": 185,
          "ALKA_LIVE": 300, "NARRATOR": 200}
MIN_SIM = {"DAD": 0.72, "MUM": 0.70, "YOU": 0.72, "ALKA": 0.65, "COUSIN": 0.72, "SISTER": 0.72, "COUSIN2": 0.72,
           "ALKA_LIVE": 0.72, "NARRATOR": 0.74}
MAX_WER = float(os.environ.get("DIA_MAX_WER", "0.12"))


def dia_prompt(voice, key):
    return REFS / f"dia_{voice.lower()}_{key}.wav"


def expected_dur(r):
    n = len(G.words(r["text"]))
    wps = {"very slow": 1.6, "slow": 2.0, "slightly slow": 2.3, "moderate": 2.6, "fast": 3.1}[r.get("pace", "moderate")]
    return max(0.7, n / wps)


def take_path(lid, take):
    return CACHE / "takes" / f"{lid}_{take}.wav"


# ============================================================== REFS
def stage_refs():
    """Pick the best Parler take per reference sentence (whisper WER, then F0 steadiness), assemble
    refs/<voice>.wav (identity ref, all 4 sentences) and Dia prompts dia_<voice>_A (sentences 0-1) / _B (2-3)."""
    import torch, librosa
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    proc = WhisperProcessor.from_pretrained("openai/whisper-base.en")
    asr = WhisperForConditionalGeneration.from_pretrained("openai/whisper-base.en").eval()
    src = REFS / "v8src"
    meta = json.loads((REFS / "dia_refs.json").read_text())
    pick = {}
    for v, cfg in REFCFG.items():
        clips = []
        for k, s in enumerate(cfg["sentences"]):
            best = None
            for f in sorted(src.glob(f"{v}_{k}_t*.wav")):
                a, sr = sf.read(f)
                x16 = librosa.resample(a.astype(np.float32), orig_sr=sr, target_sr=16000)
                with torch.inference_mode():
                    hyp = proc.batch_decode(asr.generate(proc(x16, sampling_rate=16000, return_tensors="pt").input_features),
                                            skip_special_tokens=True)[0].strip()
                ref = G.norm_words(s)
                wer = G.edit_distance(ref, G.norm_words(hyp)) / len(ref)
                m = G.take_metrics(a, dict(tts_text=s))
                sc = wer * 4 + max(0, m["silence"] - 0.3) + max(0, m["tail"] - 0.3) * 2 + max(0, m["flat"] - 0.35) * 4
                if best is None or sc < best[0]:
                    best = (sc, f, wer, hyp)
            pick[f"{v}_{k}"] = dict(file=best[1].name, wer=round(best[2], 3), asr=best[3])
            print(f"[refs] {v}_{k}: {best[1].name} wer {best[2]:.2f} | {best[3]}", flush=True)
            a, sr = sf.read(best[1])
            a = dsp.trim_silence(a, -42, keep=0.08)
            a = a / np.abs(a).max() * 0.8
            if cfg["semis"]:
                a = dsp.resample(a, 2 ** (-cfg["semis"] / 12))
            clips.append(a)
        gap = np.zeros(int(0.3 * DIA_SR))
        sf.write(VOICE[v], np.concatenate([np.concatenate([c, gap]) for c in clips]).astype(np.float32), DIA_SR, subtype="PCM_16")
        for key, ks in (("A", (0, 1)), ("B", (2, 3))):
            sf.write(dia_prompt(v, key), np.concatenate([np.concatenate([clips[k], gap]) for k in ks]).astype(np.float32),
                     DIA_SR, subtype="PCM_16")
            meta[dia_prompt(v, key).name] = "[S1] " + " ".join(cfg["sentences"][k] for k in ks)
        y, sr = sf.read(VOICE[v])
        pr = V2.prosody(y, sr, *F0_RANGE[v])
        print(f"[refs] {VOICE[v].name}: {len(y) / sr:.1f}s f0 {pr['f0_med']:.0f} Hz ±{pr['f0_sd']:.1f} st", flush=True)
    (REFS / "dia_refs.json").write_text(json.dumps(meta, indent=1))
    (src / "picked.json").write_text(json.dumps(pick, indent=1))


# ============================================================== TTS (Dia)
NONVERBAL_JOBS = [  # (id, take, model, voice, text, max_s, seed)
    ("room_you_scream", "dia0", "dia", "YOU:A", "[S1] (screams) Aaaaaah!", 2.6, 31),
    ("room_you_scream", "dia1", "dia", "YOU:B", "[S1] (screams) Aaaaaaah! (screams)", 3.0, 32),
    ("room_you_breath", "tb0", "turbo", "YOU", "[gasp] ... [sigh] ... [gasp] ... [sigh]", 0, 34),
    ("mid_child_tank", "dia0", "dia", "SISTER:A", "[S1] (laughs) Hee hee hee! (laughs)", 2.6, 35),
    ("mid_child_tank", "tb0", "turbo", "SISTER", "[laugh] Hee hee! [laugh]", 0, 36),
    ("g_whisper_src", "dia0", "dia", "ALKA:A", "[S1] Ithe ye... ithe ye na... mala ekta sodu naka... ye, ye ikde...", 6.0, 37),
    ("g_scream_src", "dia0", "dia", "ALKA:A", "[S1] (screams) Aaaaaaaaah!", 2.8, 39),
    ("g_laugh_src", "tb0", "turbo", "ALKA", "[laugh] [chuckle] [laugh]", 0, 40),
]
LAUGH_VOICES = {"din_laugh": ["COUSIN", "SISTER", "YOU"], "r_laugh": ["COUSIN2", "SISTER", "YOU", "COUSIN"]}


# Dia is ~300x slower than real time on the shared box during the v8 run (load ~18 on 4 cores), so Dia performs
# the account's key lines (priority order) and Chatterbox-Turbo (~35x) performs a take of every line; score
# prefers a Dia take whenever it passes the checks.
DIA_PRIORITY = ["car_snack_cousin", "arr_cousin_joke", "arr_sister_reply", "arr_alka_come", "end_dad_where", "end_dad_roof",
                "end_you_checked", "end_you_looking", "car_flash_dad", "r_c2_power", "r_cousin_perfect", "r_c2_start",
                "din_sister_nonsense", "arr_dad_call1", "car_shayari_cousin", "mid_mom_radio", "mid_sister_kitchen",
                "room_you_scream", "mid_child_tank", "car_snack_sister", "car_shayari_sister", "r_cars_2", "r_cars_3",
                "mid_you_hey", "mid_you_mom", "mid_sister_awake", "din_cousin_joke", "r_prank_got", "g_scream_src"]
DIA_PRIORITY += [x for x in os.environ.get("DIA_MORE", "").split(",") if x]
# v8 upgrade pass (idle box): every spoken line gets 2 Dia takes, in this order: narrator, arrival, power cut and stories,
# midnight YOU, the room, the ending, then evening/dinner/room-talk/car. Turbo stays the fallback.
_SC = json.loads((HERE / "lines_v8.json").read_text())["lines"]
_GROUPS = [lambda i: i.startswith("n_"), lambda i: i.startswith("arr_"),
           lambda i: i in ("r_c2_power", "r_cousin_story", "r_c2_story", "r_you_story_a", "r_you_story_b", "r_you_story_c"),
           lambda i: i.startswith("mid_you_") or i == "mid_sister_kitchen", lambda i: i in ("room_you_whimper", "room_you_help"), lambda i: i.startswith("end_"),
           lambda i: i.startswith(("eve_", "din_")), lambda i: i.startswith("car_"), lambda i: True]
DIA_ALL = []
for _g in _GROUPS:
    DIA_ALL += [r["id"] for r in _SC if r["kind"] == "tts" and _g(r["id"]) and r["id"] not in DIA_ALL]
DIA_ALL += [x for x in DIA_PRIORITY if x not in DIA_ALL]  # nonverbal Dia jobs
DIA_PRIORITY = DIA_ALL if os.environ.get("DIA_ALL", "1") == "1" else DIA_PRIORITY
TB_RETRY_F = HERE / "turbo_retry_v8.json"  # {id: n} extra Turbo takes for lines whose takes failed
TB_RETRY = json.loads(TB_RETRY_F.read_text()) if TB_RETRY_F.exists() else {}


def jobs():
    out = []
    for r in LINES:
        if r["kind"] != "tts":
            continue
        lid, v = r["id"], r["voice"]
        base = 300 + zlib.crc32(lid.encode()) % 1000
        mx = expected_dur(r) * 1.7 + 1.8
        if lid in DIA_PRIORITY:
            for k in range(2 + RETRY.get(lid, 0)):
                out.append(dict(id=lid, take=f"dia{k}", model="dia", text="[S1] " + r["dia"], ref=str(dia_prompt(v, "AB"[k % 2])),
                                seed=base + k, temp=1.8 if k < 2 else 1.4, max_s=mx))
        for k in range(1 + TB_RETRY.get(lid, 0)):
            out.append(dict(id=lid, take=f"tb{k}", model="turbo", text=r.get("turbo") or r["text"].replace("…", "..."),
                            ref=str(VOICE[v]), seed=base + 50 + k))
    for lid, take, model, voice, text, mx, seed in NONVERBAL_JOBS:
        if model == "dia":
            if lid not in DIA_PRIORITY:
                continue
            v, key = voice.split(":")
            out.append(dict(id=lid, take=take, model="dia", text=text, ref=str(dia_prompt(v, key)), seed=seed, temp=1.6, max_s=mx))
        else:
            out.append(dict(id=lid, take=take, model="turbo", text=text, ref=str(VOICE[voice]), seed=seed))
    for lid, vs in LAUGH_VOICES.items():
        for i, v in enumerate(vs):
            out.append(dict(id=f"{lid}_{v.lower()}", take="tb0", model="turbo", text="[laugh] Ha ha ha! [laugh]",
                            ref=str(VOICE[v]), seed=60 + 7 * i))
    return out


def stage_tts(only=None, shard=(0, 1), models=("dia", "turbo", "cb")):
    (CACHE / "takes").mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs() + fallback_jobs() if (not only or j["id"] in only) and j["model"] in models
            and not take_path(j["id"], j["take"]).exists()]
    todo = [j for j in todo if zlib.crc32(f"{j['id']}_{j['take']}".encode()) % shard[1] == shard[0]]
    order = {r["id"]: i for i, r in enumerate(LINES)}
    pri = {x: i for i, x in enumerate(DIA_PRIORITY)}
    todo.sort(key=lambda j: (j["model"] != "dia", pri.get(j["id"], 999) if j["model"] == "dia" else order.get(j["id"], 999), j["take"]))
    if os.environ.get("VO8_REVERSE"):
        todo.reverse()  # a second process working the same list from the other end
    print(f"[tts] {len(todo)} takes (shard {shard[0]}/{shard[1]})", flush=True)
    for j in todo:
        if take_path(j["id"], j["take"]).exists():
            continue
        t = time.time()
        w = V2.synth(j)
        sr = DIA_SR if j["model"] == "dia" else V2.CB_SR
        sf.write(take_path(j["id"], j["take"]), w.astype(np.float32), sr)
        take_path(j["id"], j["take"]).with_suffix(".json").write_text(json.dumps(j))
        print(f"[tts] {j['id']}_{j['take']} {len(w) / sr:.2f}s in {time.time() - t:.0f}s", flush=True)


# ============================================================== SCORE
NUMS = {"4": "four", "10": "ten", "11": "eleven", "5": "five", "3": "three", "2": "two", "1998": "nineteen ninety eight",
        "2016": "twenty sixteen", "8": "eight", "30": "thirty", "ok": "okay", "kilometer": "kilometre", "gta": "gta",
        "v": "five", "9": "nine", "1": "one"}


def nwords(s):
    import re
    s = re.sub(r"\b(buy|bye|by|bai|bhai)[ ,-]*(a|ya|yeah|yah)\b", "bhaiya", s, flags=re.I)
    s = re.sub(r"\b(bayah|baya|bya|bhaiyya|bhaiyaa|bayya|baia|bhaia)\b", "bhaiya", s, flags=re.I)  # whisper-base.en on Hinglish words
    s = re.sub(r"\b(beda|bada|beida|beeta|baita|beta)\b", "beta", s, flags=re.I)
    s = s.replace("…", " ").replace("%", " percent").replace("-", " ")
    s = re.sub(r"(\d+)[.:](\d+)", r"\1 \2", s)
    s = re.sub(r"\bMay 2016\b", "May twenty sixteen", s)
    out = []
    for w in V2.nw(s):
        out += NUMS.get(w, w).split()
    return out


def stage_score(only=None):
    import torch, librosa
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    torch.set_num_threads(V2.THREADS)
    proc = WhisperProcessor.from_pretrained("openai/whisper-base.en")
    asr = WhisperForConditionalGeneration.from_pretrained("openai/whisper-base.en").eval()
    cf, rf = CACHE / "choices_v8.json", CACHE / "score_v8.json"
    choices = json.loads(cf.read_text()) if cf.exists() else {}
    report = json.loads(rf.read_text()) if rf.exists() else {}
    for r in LINES:
        lid = r["id"]
        if r["kind"] != "tts" or (only and lid not in only):
            continue
        v = r["voice"]
        cands = []
        for f in sorted((CACHE / "takes").glob(f"{lid}_*.wav")):
            take = f.stem[len(lid) + 1:]
            if not take[:2] in ("di", "cb", "tb") or not take[-1].isdigit() or "_" in take:
                continue
            key = f"{lid}_{take}"
            a, sr = sf.read(f)
            if key not in report:
                x16 = librosa.resample(a.astype(np.float32), orig_sr=sr, target_sr=16000)
                with torch.inference_mode():
                    hyp = proc.batch_decode(asr.generate(proc(x16, sampling_rate=16000, return_tensors="pt").input_features),
                                            skip_special_tokens=True)[0].strip()
                ref = nwords(r["text"])
                wer = G.edit_distance(ref, nwords(hyp)) / max(1, len(ref))
                m = G.take_metrics(librosa.resample(a, orig_sr=sr, target_sr=SR), dict(tts_text=r["text"]))
                pr = V2.prosody(a, sr, *F0_RANGE[v])
                report[key] = dict(take=take, model={"di": "dia", "cb": "cb", "tb": "turbo"}[take[:2]], wer=round(wer, 3), asr=hyp,
                                   sim=round(V2.spk_sim(a, str(VOICE[v]), sr), 3),
                                   **{q: round(x, 3) for q, x in m.items()}, **{q: round(x, 2) for q, x in pr.items()})
            d = dict(report[key])
            d["wer"] = report[key]["wer"] = round(G.edit_distance(nwords(r["text"]), nwords(d["asr"])) / max(1, len(nwords(r["text"]))), 3)
            exp = expected_dur(r)
            ratio = d["dur"] / exp
            d["score"] = round(d["wer"] * 4.0 + max(0, 0.55 - ratio) * 3 + max(0, ratio - 1.8) * 1.5
                               + max(0, d["silence"] - 0.35) * 2 + max(0, d["tail"] - 0.3) * 2
                               + max(0, 0.80 - d["sim"]) * 6 + max(0, d["f0_med"] - F0_MAX[v]) / 40.0
                               - min(d["f0_sd"], 6.0) * 0.04 + (5 if d["dur"] > exp * 2.6 + 2 else 0), 3)
            mw = r.get("max_wer", MAX_WER)
            rw, hw = nwords(r["text"]), nwords(d["asr"])
            d["end_ok"] = bool(not rw or rw[-1] in hw[-3:])  # last word present: not cut off at the end
            d["ok"] = bool(d["end_ok"] and d["wer"] <= mw and d["sim"] >= MIN_SIM[v] and 0.45 <= ratio <= 2.2 and d["tail"] < 0.5
                           and d["f0_med"] <= F0_MAX[v] + (35 if v == "YOU" else 15))
            cands.append(d)
        if not cands:
            continue
        good = [d for d in cands if d["ok"]]
        dia_ok = [d for d in good if d["model"] == "dia"]
        pool = dia_ok or good or cands
        best = dict(min(pool, key=lambda d: d["score"]))
        best["fallback"] = not dia_ok
        if lid in MANUAL:
            best = dict(next(d for d in cands if d["take"] == MANUAL[lid]["take"]), manual=True, fallback=False)
        choices[lid] = best
        print(f"[score] {lid:20s} {best['take']:5s}{'!' if not best['ok'] else ' '} wer {best['wer']:.2f} sim {best['sim']:.2f} "
              f"f0 {best['f0_med']:.0f} dur {best['dur']:.1f}/{expected_dur(r):.1f} | {best['asr']}", flush=True)
    cf.write_text(json.dumps(choices, indent=1))
    rf.write_text(json.dumps(report, indent=1))


def failing():
    cf = CACHE / "choices_v8.json"
    ch = json.loads(cf.read_text()) if cf.exists() else {}
    return [lid for lid, c in ch.items() if not c.get("ok") and lid not in MANUAL]


def fallback_jobs():
    """Chatterbox takes, only for lines with no passing take after the Dia retry (listed in fallback_v8.json)."""
    f = HERE / "fallback_v8.json"
    out = []
    for lid in (json.loads(f.read_text()) if f.exists() else []):
        r = ROWS[lid]
        exag = 0.45 if r["processing"] in ("narrator", "whisper") else 0.65
        for k in range(2):
            out.append(dict(id=lid, take=f"cb{k}", model="cb", text=r["text"].replace("…", "..."), ref=str(VOICE[r["voice"]]),
                            exag=exag, cfg=0.5 if r["processing"] == "narrator" else 0.4, seed=100 + k))
    return out


# ============================================================== POST
def ld(path, sr_to=SR):
    import librosa
    a, sr = sf.read(path)
    a = dsp.to_mono(a) if a.ndim == 2 else a
    return librosa.resample(a.astype(np.float64), orig_sr=sr, target_sr=sr_to) if sr != sr_to else a.astype(np.float64)


def norm(a):
    return a / (np.abs(a).max() + 1e-9) * 0.9


def squeeze_pauses(a, max_pause, thr_db=-38):
    """Shorten internal pauses longer than max_pause seconds (keeps max_pause of each, with short crossfades)."""
    fr = int(0.01 * SR)
    n = len(a) // fr
    e = np.sqrt((a[: n * fr].reshape(n, fr) ** 2).mean(1) + 1e-12)
    quiet = e < e.max() * dsp.db(thr_db)
    keep = np.ones(len(a), bool)
    i = 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if i > 0 and j < n and (j - i) * fr > max_pause * SR:
                half = int(max_pause * SR / 2)
                keep[i * fr + half: j * fr - half] = False
            i = j
        else:
            i += 1
    return a[keep]


def pre(r, a):
    a = norm(dsp.trim_silence(a, -42, keep=0.06))
    if r.get("max_pause"):
        a = squeeze_pauses(a, r["max_pause"])
    if r.get("whisper"):
        a = dsp.whisperize(a, r["whisper"], seed=sum(map(ord, r["id"])) % 1000)
    return a


_IR = {}


def ir(name):
    if name not in _IR:
        _IR[name] = {"booth": lambda: dsp.make_ir(0.25, predelay=0.003, damp=7000, early=6, seed=81, stereo=False),
                     "bedroom": lambda: dsp.make_ir(0.55, predelay=0.006, damp=5500, early=6, seed=82, stereo=False),
                     "tank": lambda: dsp.make_ir(0.9, predelay=0.004, damp=2200, early=10, seed=83, stereo=False),
                     "room_st": lambda: dsp.make_ir(1.1, predelay=0.012, damp=4000, early=6, seed=84)}[name]()
    return _IR[name]


def fx_narrator(x):
    """Clean close mic: tidy lows, a touch of warmth and presence, very small booth, gentle peak control."""
    y = dsp.hp(x, 75, 2)
    y = dsp.peq(y, 220, 1.0, 0.9)
    y = dsp.peq(y, 450, -1.5, 1.0)
    y = dsp.peq(y, 3200, 1.5, 0.8)
    y = dsp.reverb(y, ir("booth"), wet=0.035)
    y = dsp.soft_limit(norm(y), 0.8)
    return dsp.fade(G.trim_tail(y, -55), 0.005, 0.25)


def fx_whisper_you(x):
    """YOU whispering at midnight: close, mono, a little of the dark bedroom/hallway."""
    y = dsp.hp(x, 110, 2)
    y = dsp.peq(y, 4200, 2.5, 1.0)
    y = dsp.reverb(y, G.ir("house"), wet=0.10)
    return dsp.fade(y, 0.005, 0.25)


def fx_in8(r, x):
    wet = 0.14 if r["voice"] == "YOU" else 0.2
    if r["chapter"] == 4:  # Cousin 2's bedroom: smaller
        y = dsp.reverb(dsp.hp(x, 80, 2), ir("bedroom"), wet=0.16)
        return dsp.fade(y, 0.005, 0.3)
    return G.fx_in(x, wet)


def fx_tank(x):
    """Inside a steel water tank on the roof: muffled, hollow, metallic, wet."""
    y = dsp.lp(x, 1300, 4)
    y = dsp.hp(y, 160, 2)
    for f, g in ((420, 6), (980, 5), (1650, 3)):
        y = dsp.peq(y, f, g, 6.0)
    d = int(0.011 * SR)
    comb = y.copy()
    for k in range(1, 6):
        comb[k * d:] += y[: len(y) - k * d] * (0.55 ** k)
    y = dsp.reverb(norm(comb), ir("tank"), wet=0.6, dry=0.7)
    return dsp.fade(G.trim_tail(y, -50), 0.01, 0.4)


def wrong_cadence(a):
    """Slightly wrong: the end of the phrase is stretched, a tiny pitch sag, a hitch near the middle."""
    n = len(a)
    cut = int(n * 0.62)
    head, tail = a[:cut], a[cut:]
    tail = dsp.time_stretch(tail, 1.22)
    hitch = int(0.09 * SR)
    mid = int(cut * 0.5)
    head = np.concatenate([head[:mid], np.zeros(hitch), head[mid:]])
    y = np.concatenate([head, tail])
    t = np.arange(len(y)) / SR
    wob = 1.0 + 0.004 * np.sin(2 * np.pi * 0.7 * t)
    idx = np.clip(np.cumsum(wob) - wob[0], 0, len(y) - 1)
    return np.interp(idx, np.arange(len(y)), y)


def process(r, a):
    p = r["processing"]
    seed = sum(map(ord, r["id"])) % 97
    if p == "narrator":
        return fx_narrator(a), -16.0
    if p == "car":
        return G.fx_car(a, seed), -16.0
    if p == "out":
        return G.fx_out(a, seed, r.get("out_dist", 0.0)), -16.0
    if p == "in":
        return fx_in8(r, a), -16.5
    if p == "whisper":
        return fx_whisper_you(a), -19.5
    if p == "radio":
        if r.get("wrong_cadence"):
            a = wrong_cadence(a)
        return G.fx_radio(a, seed, static=0.08, drop_rate=0.6, drive_amt=1.6), -18.0
    if p == "far_wrong":
        return V2.fx_far_wrong(a, seed), -21.0
    raise ValueError(p)


# ---------------------------------------------- nonverbals
def best_of(lid, prefer):
    for t in prefer:
        f = take_path(lid, t)
        if f.exists():
            return ld(f)
    raise FileNotFoundError(lid)


def nv_laugh(lid):
    parts, t = [], 0.0
    for i, v in enumerate(LAUGH_VOICES[lid]):
        a = norm(dsp.trim_silence(best_of(f"{lid}_{v.lower()}", [NV_PICK.get(f"{lid}_{v.lower()}", "tb0"), "tb1"]), -40, keep=0.03))
        a = a[: int(2.4 * SR)]
        a = dsp.fade(a, 0.01, 0.4)
        pan = [-0.45, 0.4, 0.0, 0.2][i]
        st = dsp.pan_static(dsp.reverb(a, ir("bedroom") if lid == "r_laugh" else G.ir("house"), wet=0.15), pan)
        parts.append((st, t, [1.0, 0.8, 0.55, 0.7][i]))
        t += [0.15, 0.25, 0.2, 0.1][i]
    return dsp.fade(dsp.mix(*parts), 0.01, 0.4), -18.0, True


def nv_child_tank():
    a = dsp.trim_silence(best_of("mid_child_tank", [NV_PICK.get("mid_child_tank", "dia0"), "tb0"]), -40, keep=0.03)
    a = dsp.pitch_shift(norm(a), 4.0)[: int(1.8 * SR)]
    return fx_tank(dsp.fade(a, 0.01, 0.2)), -24.0, False


def nv_you_breath():
    a = dsp.trim_silence(best_of("room_you_breath", [NV_PICK.get("room_you_breath", "tb0")]), -45, keep=0.05)
    a = dsp.whisperize(norm(a), 0.35, seed=5)[: int(4.5 * SR)]
    return fx_whisper_you(dsp.fade(a, 0.05, 0.5)), -24.0, False


def nv_you_scream():
    a = dsp.trim_silence(best_of("room_you_scream", [NV_PICK.get("room_you_scream", "dia0"), "dia1"]), -40, keep=0.02)
    a = dsp.fade(norm(a)[: int(2.4 * SR)], 0.005, 0.3)
    y = dsp.reverb(dsp.hp(a, 90, 2), G.ir("house"), wet=0.22)
    return dsp.soft_limit(norm(y), 0.85), -13.0, False


def ghost_whisper_bed(seed, dur):
    srcs = [ld(f) for f in sorted((CACHE / "takes").glob("g_whisper_src_dia*.wav"))]
    if not srcs:  # fallback: the v2 Alka ghost takes
        ch2 = json.loads((V2C / "choices_v2.json").read_text())
        srcs = [ld(V2C / "takes" / f"{x}_{ch2[x]['take']}.wav") for x in ("radio_whisper", "note_alka") if x in ch2]
    g = dsp.rng(seed)
    out = []
    for s in srcs[:2]:  # reversed syllables: chop at ~0.18-0.35 s, reverse most, shuffle a little
        s = dsp.whisperize(norm(dsp.trim_silence(s, -40)), 1.0, seed=seed)
        i = 0
        while i < len(s) - int(0.1 * SR):
            gl = int(g.uniform(0.18, 0.35) * SR)
            gr = s[i:i + gl]
            if g.uniform() < 0.75:
                gr = gr[::-1]
            out.append(gr * np.hanning(len(gr)) ** 0.5)
            if g.uniform() < 0.45:  # breath gaps between "words"
                out.append(np.zeros(int(g.uniform(0.06, 0.22) * SR)))
            i += gl
    order = g.permutation(len(out))
    y = np.concatenate([out[k] for k in order])[: int(dur * SR)]
    y = dsp.resample(y, 2 ** (1.0 / 12))  # a semitone lower, a little slower
    y = dsp.hp(y, 250, 2)
    return dsp.peq(norm(y), 4800, 4, 1.0)


def nv_g_whisper(close):
    w = ghost_whisper_bed(71 if not close else 72, 3.2)
    br = S.ragged_breath(1.0, seed=9 + close)[:, 0] * 0.18
    w = dsp.mix((w, 0, 1.0), (br, len(w) / SR - 0.4, 1.0))
    if close:  # right at the ear, behind-right, almost dry
        st = G.fx_whisper(dsp.fade(w, 0.15, 0.5), path=((0, 0.6), (1, 0.85)))
        return dsp.behind(dsp.to_mono(st), 0.8) * 0.4 + st * 0.6, -19.0, True
    st = dsp.pan_path(dsp.lp(dsp.fade(w, 0.4, 0.6), 5000, 2), [(0, -0.5), (1, -0.2)])
    return dsp.reverb(st, ir("room_st"), wet=0.35), -24.0, True


def nv_g_laugh():
    src = V2C / "takes" / "_x_laugh_tb0.wav"  # the v7 Turbo [laugh]; the v8 tb take has a tonal artefact
    a = norm(dsp.trim_silence(ld(src) if src.exists() else ld(take_path("g_laugh_src", "tb0")), -40, keep=0.03))
    a = dsp.lp(a, 7000, 4)
    a = dsp.whisperize(dsp.resample(a, 2 ** (2.0 / 12)), 0.55, seed=41)[: int(2.6 * SR)]
    st = G.fx_whisper(dsp.fade(a, 0.01, 0.4), path=((0, 0.3), (1, 0.6)))
    return dsp.behind(dsp.to_mono(st), 0.5) * 0.35 + st * 0.65, -20.0, True


def nv_g_hiss():
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    env = np.clip(t / 0.25, 0, 1) ** 1.5 * np.exp(-np.clip(t - 1.0, 0, None) / 0.25)
    hs = dsp.formants(dsp.white(n, 91), [(2700, 600), (5200, 1400), (7600, 1600)], [0.6, 1.0, 0.5]) * env
    breathy = dsp.whisperize(norm(ghost_whisper_bed(73, 1.6))[:n], 1.0, seed=7)
    rasp = np.sin(2 * np.pi * 38 * t) * 0.5 + 0.5
    y = norm(hs) + 0.35 * dsp.pad(breathy, n) * rasp * env
    st = G.fx_whisper(dsp.fade(norm(y), 0.02, 0.3), path=((0, -0.2), (1, 0.4)))
    return st, -20.0, True


def nv_g_scream():
    import librosa
    layers = []
    for f in (take_path("g_scream_src", "dia0"), V2C / "takes" / "_x_scream_dia0.wav", V2C / "takes" / "_x_scream_dia1.wav"):
        if f.exists():
            layers.append(norm(dsp.trim_silence(ld(f), -40, keep=0.01))[: int(2.2 * SR)])
    proc = S.scream(layers[0] if layers else None, 1.9, seed=12)
    ws, sr = librosa.load(str(G.VO_OUT / "watcher_scream.mp3"), sr=SR, mono=False)
    ws = ws.T if ws.ndim == 2 else dsp.to_stereo(ws)
    n = int(2.1 * SR)
    parts = [(dsp.to_stereo(proc), 0.0, 0.8), (ws, 0.0, 0.7)]
    for i, l in enumerate(layers):
        parts.append((dsp.to_stereo(dsp.pitch_shift(l, [-3, 0, -5][i % 3])), 0.02 * i, 0.45))
    sub = dsp.lp(dsp.white(n, 5), 120, 4) * dsp.env_adsr(n, 0.01, 0.4, 0.3, 1.0) * 6
    parts.append((dsp.to_stereo(norm(sub)), 0.0, 0.35))
    y = dsp.mix(*parts, n=n)
    y = dsp.drive(y / (np.abs(y).max() + 1e-9), 1.6)
    y = dsp.reverb(y, ir("room_st"), wet=0.25)[:n]
    return dsp.fade(norm(y), 0.001, 0.35), -11.0, True


NV_FN = {"din_laugh": lambda: nv_laugh("din_laugh"), "r_laugh": lambda: nv_laugh("r_laugh"),
         "mid_child_tank": nv_child_tank, "room_you_breath": nv_you_breath, "room_you_scream": nv_you_scream,
         "g_whisper_1": lambda: nv_g_whisper(0), "g_whisper_2": lambda: nv_g_whisper(1), "g_laugh": nv_g_laugh,
         "g_hiss": nv_g_hiss, "g_scream_lunge": nv_g_scream}
NV_PICK_F = HERE / "nonverbal_v8.json"  # hand/metric picks of nonverbal source takes
NV_PICK = {k: v for k, v in json.loads(NV_PICK_F.read_text()).items() if not k.startswith("_")} if NV_PICK_F.exists() else {}


def stage_post(only=None):
    V2.light_fx()
    choices = json.loads((CACHE / "choices_v8.json").read_text())
    idx_f = G.VO_OUT / "index.json"
    index = json.loads(idx_f.read_text())
    (CACHE / "final").mkdir(parents=True, exist_ok=True)
    for r in LINES:
        lid = r["id"]
        if r["kind"] == "reuse" or (only and lid not in only):
            continue
        if r["kind"] == "tts":
            c = choices.get(lid)
            if not c:
                print(f"[post] {lid}: no take", flush=True)
                continue
            y, target = process(r, pre(r, ld(take_path(lid, c["take"]))))
            y = dsp.fade(G.trim_tail(y, -44), 0.0, 0.12)  # no long dead reverb tails on dialogue
            stereo = False
        else:
            try:
                y, target, stereo = NV_FN[lid]()
            except FileNotFoundError as e:
                print(f"[post] {lid}: source take missing ({e})", flush=True)
                continue
        y = dsp.normalize_lufs(y, target, peak_db=-1.0)
        sf.write(CACHE / "final" / f"{lid}.wav", y.astype(np.float32), SR)
        dur = V2.export(y, G.VO_OUT / f"{lid}.mp3", stereo, 128 if stereo else 96)
        index[lid] = dict(file=f"{lid}.mp3", speaker=r["speaker"], text=r["text"], duration=round(dur, 3), stereo=stereo)
        print(f"[post] {lid:20s} {dur:5.2f}s {'st' if stereo else 'mo'} {dsp.lufs(y):6.1f} LUFS", flush=True)
    idx_f.write_text(json.dumps(index, indent=1, ensure_ascii=False))


# ============================================================== REEL
REEL = ROOT / "blender" / "out" / "previews" / "voice_v8.mp3"
REEL_SEQ = ["car_snack_cousin", "car_snack_sister", "car_shayari_cousin", "car_shayari_sister", "arr_dad_call1", "arr_cousin_joke",
            "arr_sister_reply", "arr_alka_come", "din_sister_nonsense", "r_cars_2", "r_c2_power", "n_sleep", "mid_you_hey",
            "mid_mom_radio", "mid_sister_kitchen", "mid_you_notsister", "g_whisper_2", "room_you_scream", "g_scream_lunge",
            "end_dad_where", "end_dad_roof", "end_you_checked", "n_end_1"]


def stage_reel():
    parts, t = [], 0.4
    for lid in REEL_SEQ:
        f = CACHE / "final" / f"{lid}.wav"
        if not f.exists():
            continue
        y, _ = sf.read(f)
        parts.append((dsp.to_stereo(y), t, 1.0))
        t += len(y) / SR + 0.45
    y = dsp.mix(*parts)
    y = y + dsp.to_stereo(dsp.lp(S.rain_bed(len(y), 80), 3000, 2) * dsp.db(-44))
    y = dsp.normalize_lufs(dsp.fade(y, 0.3, 1.0), -16, -1)
    REEL.parent.mkdir(parents=True, exist_ok=True)
    d = V2.export(y, REEL, True, 128)
    print(f"[reel] {REEL} {d:.1f}s", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    only, shard, models = set(), (0, 1), ("dia", "turbo", "cb")
    for a in args:
        if a.startswith("--only="):
            only |= set(a.split("=", 1)[1].split(","))
        if a.startswith("--shard="):
            i, n = a.split("=", 1)[1].split("/")
            shard = (int(i), int(n))
        if a.startswith("--models="):
            models = tuple(a.split("=", 1)[1].split(","))
    only = only or None
    for st in [a for a in args if not a.startswith("--")]:
        t = time.time()
        {"refs": stage_refs, "tts": lambda: stage_tts(only, shard, models), "score": lambda: stage_score(only),
         "post": lambda: stage_post(only), "reel": stage_reel,
         "failing": lambda: print(json.dumps(failing()))}[st]()
        print(f"== {st} done in {time.time() - t:.0f}s", flush=True)
