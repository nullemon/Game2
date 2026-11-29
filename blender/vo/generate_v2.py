#!/usr/bin/env python3
"""Chapter 1 voice-over, round 2 ("acted" voices). Re-runnable.

Why: the Indic Parler-TTS set (generate.py) was judged robotic. This pass keeps the same ids, FX chain,
loudness targets, index.json format and mp3 settings, but performs every line with Chatterbox
(ResembleAI, MIT) zero-shot cloning a fixed per-character reference clip, with per-line emotion
exaggeration / CFG pacing and hesitation punctuation, plus Chatterbox-Turbo (MIT) takes that use native
paralinguistic tags ([sigh], [gasp], [whispering], [fear] ...). Takes are auto-scored and the best is kept.

Stages (default: all):
  refs     build the per-character reference clips into blender/vo/refs/ (needs the v1 Parler take cache +
           Veena output; already-present refs are kept, so normally a no-op)
  tts      generate takes (cached; existing takes are skipped). --shard=i/n splits the work between processes.
  score    whisper-base.en WER + duration/truncation + speaker similarity + prosody -> choices_v2.json
  extras   nonverbal candidates (scream source, child hum/giggle) -> chosen in post if they pass checks
  post     FX chain (lighter than v1), loudness normalise, export game/assets/audio/vo/*.mp3 + index.json
  preview  ~60 s montage -> blender/out/previews/voice_preview_v2.mp3

Run with the v2 venv (torch + transformers 5 + chatterbox-tts installed --no-deps):
  $VENV/bin/python blender/vo/generate_v2.py tts score extras post preview
Env: VO2_CACHE (default ~/.cache/game2_vo2), VO_CACHE (v1 cache, for SFX wavs/refs), THREADS (default 1:
     on a shared 4-core box one thread per process is far faster than 4 oversubscribed threads).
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
import generate as G  # noqa: E402  (v1: FX chain, export, lines table)

CACHE = Path(os.environ.get("VO2_CACHE", Path.home() / ".cache" / "game2_vo2"))
V1_CACHE = Path(os.environ.get("VO_CACHE", Path.home() / ".cache" / "game2_vo"))
THREADS = int(os.environ.get("THREADS", "1"))
REFS = HERE / "refs"
PERF = json.loads((HERE / "perf_v2.json").read_text())
LINES = G.LINES
ROWS = {r["id"]: r for r in LINES}
PREVIEW = ROOT / "blender" / "out" / "previews" / "voice_preview_v2.mp3"
CB_SR = 24000

# One fixed reference clip per character -> the same voice on every line.
VOICE = {
    "DAD": REFS / "dad.wav",    # Parler "Raghav" takes (Indian English baritone), 11 s
    "MUM": REFS / "mum.wav",    # Veena "kavya" (maya-research/Veena, Indian English female), 8.7 s
    "YOU": REFS / "you.wav",    # Parler "Jatin" takes +2 semitones (younger), 11 s
    "ALKA": REFS / "alka.wav",  # Parler "Nisha" takes -1 semitone, 7.6 s
}
CB_TAKES = int(os.environ.get("CB_TAKES", "3"))
DIA_TAKES = int(os.environ.get("DIA_TAKES", "3"))
DIA_SR = 44100
# Dia voice prompts: (clip, transcript) built from the same per-character voices (v1 Parler takes / Veena).
# Two prompts per character with disjoint lines: a line never uses a prompt that already contains its own words.
DIA_REFS = {
    "DAD": {"A": ["park_dad", "foyer_dad"], "B": ["car_dad_1", "noanswer_dad"]},
    "YOU": {"A": ["window_you", "you_exit"], "B": ["room_you", "knock_you"]},
    "ALKA": {"A": ["note_alka", "gameover_alka"], "B": ["radio_whisper", "door_alka"]},
    "MUM": {"A": ["@veena_dad2", "@veena_ref"], "B": ["@veena_dad2", "@veena_mum1"]},
}
VEENA_CLIPS = {  # Veena 'kavya' renders made during the audition (same speaker as refs/mum.wav)
    "@veena_dad2": ("veena_kavya.wav", "She's old, she forgets her phone. Don't start, please."),
    "@veena_ref": ("veena_kavya_ref.wav", "She didn't answer my calls all week, you know. I'm worried about her, she lives all alone out there."),
    "@veena_mum1": ("car_mum_1__veena_kavya.wav", "Is this still the right road? We haven't passed a house in miles."),
}
PITCH = {"YOU": 2.0, "ALKA": -1.0}


def dia_ref_for(lid):
    sp = ROWS[lid]["speaker"]
    refs = DIA_REFS[sp]
    key = "B" if lid in refs["A"] or (sp == "MUM" and lid == "car_mum_2") else "A"
    return sp, key, REFS / f"dia_{sp.lower()}_{key}.wav"


def stage_diarefs():
    import librosa
    src = os.environ.get("VO2_REFSRC")
    v1 = json.loads((V1_CACHE / "choices.json").read_text()) if (V1_CACHE / "choices.json").exists() else {}
    meta = {}
    for sp, d in DIA_REFS.items():
        for key, ids in d.items():
            out = REFS / f"dia_{sp.lower()}_{key}.wav"
            texts, parts = [], []
            for i in ids:
                if i.startswith("@"):
                    f, t = VEENA_CLIPS[i]
                    f = REFS / "veena" / f
                else:
                    f, t = V1_CACHE / "takes" / f"{i}_t{v1.get(i, {}).get('take', 0)}.wav", ROWS[i]["tts_text"]
                texts.append(t.replace("…", "..."))
                if out.exists():
                    continue
                a, sr = sf.read(f)
                a = librosa.resample(a, orig_sr=sr, target_sr=DIA_SR) if sr != DIA_SR else a
                a = dsp.trim_silence(a, -42, keep=0.08)
                a = a / np.abs(a).max() * 0.8
                if PITCH.get(sp) and not i.startswith("@"):
                    a = dsp.resample(a, 2 ** (-PITCH[sp] / 12))
                parts += [a, np.zeros(int(0.3 * DIA_SR))]
            if parts:
                sf.write(out, np.concatenate(parts).astype(np.float32), DIA_SR, subtype="PCM_16")
            meta[out.name] = "[S1] " + " ".join(texts)
            print(f"[diarefs] {out.name}: {meta[out.name]}", flush=True)
    (REFS / "dia_refs.json").write_text(json.dumps(meta, indent=1))
TURBO_TAKES = int(os.environ.get("TURBO_TAKES", "2"))


def tts_ids():
    return [r["id"] for r in LINES if r["kind"] == "tts"]


# ============================================================== REFS
def stage_refs():
    REFS.mkdir(exist_ok=True)
    scratch = os.environ.get("VO2_REFSRC")  # where the audition built them
    src = {"dad.wav": "parler_DAD.wav", "mum.wav": "veena_MUM.wav", "you.wav": "parler_YOU.wav",
           "alka.wav": "parler_ALKA.wav"}
    for dst, s in src.items():
        if (REFS / dst).exists():
            continue
        if not scratch:
            raise SystemExit(f"missing {REFS / dst}; set VO2_REFSRC to the audition refs folder")
        y, sr = sf.read(Path(scratch) / s)
        sf.write(REFS / dst, y, sr, subtype="PCM_16")
        print(f"[refs] {dst} {len(y) / sr:.1f}s", flush=True)


# ============================================================== TTS
def jobs():
    out = []
    for lid in tts_ids():
        r, p = ROWS[lid], PERF[lid]
        if DIA_ONLY:
            sp, key, ref = dia_ref_for(lid)
            import zlib
            base = 300 + zlib.crc32(lid.encode()) % 1000  # distinct seeds even for identical texts
            for k in range(DIA_TAKES + DIA_RETRY.get(lid, 0)):
                out.append(dict(id=lid, take=f"dia{k}", model="dia", text="[S1] " + p["dia"], ref=str(ref), seed=base + k,
                                temp=1.8 if k < DIA_TAKES else 1.4))
            continue
        ref = str(VOICE[r["speaker"]])
        for k in range(CB_TAKES):
            out.append(dict(id=lid, take=f"cb{k}", model="cb", text=p["say"], ref=ref, exag=p["exag"],
                            cfg=p["cfg"], seed=100 + k))
        if p.get("turbo"):
            for k in range(TURBO_TAKES):
                out.append(dict(id=lid, take=f"tb{k}", model="turbo", text=p["turbo"], ref=ref, seed=200 + k))
    return out


_M = {}
RETRY_F = HERE / "dia_retry.json"  # {line_id: extra takes} for lines whose first Dia takes all failed the checks
DIA_RETRY = json.loads(RETRY_F.read_text()) if RETRY_F.exists() else {}
DIA_ONLY = os.environ.get("VO2_MODEL", "dia") == "dia"


def dia_synth(j):
    import torch
    import librosa
    if "dia" not in _M:
        torch.set_num_threads(THREADS)
        from transformers import AutoProcessor, DiaForConditionalGeneration
        R = "nari-labs/Dia-1.6B-0626"
        _M["dia"] = (AutoProcessor.from_pretrained(R),
                     DiaForConditionalGeneration.from_pretrained(R, dtype=torch.bfloat16).eval())
    proc, m = _M["dia"]
    meta = json.loads((REFS / "dia_refs.json").read_text())
    a, _ = librosa.load(j["ref"], sr=DIA_SR)
    inp = proc(text=[meta[Path(j["ref"]).name] + " " + j["text"]], audio=[a], padding=True, return_tensors="pt")
    plen = proc.get_audio_prompt_len(inp["decoder_attention_mask"])
    max_s = j.get("max_s") or G.expected_dur(ROWS[j["id"]]) * 1.7 + 1.8
    torch.manual_seed(j["seed"])
    with torch.inference_mode():
        out = m.generate(**inp, max_new_tokens=int(max_s * 86) + plen, guidance_scale=3.0, temperature=j.get("temp", 1.8),
                         top_p=0.90, top_k=45, do_sample=True)
    w = proc.batch_decode(out, audio_prompt_len=plen)[0].float().cpu().numpy().squeeze()
    return w


def model(kind):
    if kind not in _M:
        import torch
        torch.set_num_threads(THREADS)
        if kind == "turbo":
            from chatterbox.tts_turbo import ChatterboxTurboTTS as C
        else:
            from chatterbox.tts import ChatterboxTTS as C
        _M[kind] = C.from_pretrained(device="cpu")
    return _M[kind]


def synth(j, cond_key={}):
    import torch
    if j["model"] == "dia":
        return dia_synth(j)
    m = model(j["model"])
    key = (j["ref"], j.get("exag"))
    if cond_key.get(j["model"]) != key:
        if j["model"] == "turbo":
            m.prepare_conditionals(j["ref"], norm_loudness=False)
        else:
            m.prepare_conditionals(j["ref"], exaggeration=j["exag"])
        cond_key[j["model"]] = key
    torch.manual_seed(j["seed"])
    if j["model"] == "turbo":
        w = m.generate(j["text"], temperature=0.8)
    else:
        w = m.generate(j["text"], exaggeration=j["exag"], cfg_weight=j["cfg"], temperature=0.8)
    return w.squeeze().numpy()


def take_path(lid, take):
    return CACHE / "takes" / f"{lid}_{take}.wav"


def stage_tts(only=None, shard=(0, 1)):
    (CACHE / "takes").mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs() if (not only or j["id"] in only) and not take_path(j["id"], j["take"]).exists()]
    import zlib
    todo = [j for j in todo if zlib.crc32(f"{j['id']}_{j['take']}".encode()) % shard[1] == shard[0]]
    todo.sort(key=lambda j: (j["model"], j["ref"], j.get("exag", 0)))  # fewer re-conditionings
    if os.environ.get("VO2_REVERSE"):
        todo.reverse()  # a helper process working the same shard from the other end
    print(f"[tts] {len(todo)} takes to generate (shard {shard[0]}/{shard[1]})", flush=True)
    for j in todo:
        if take_path(j["id"], j["take"]).exists():
            continue
        t = time.time()
        w = synth(j)
        sr = DIA_SR if j["model"] == "dia" else CB_SR
        sf.write(take_path(j["id"], j["take"]), w.astype(np.float32), sr)
        take_path(j["id"], j["take"]).with_suffix(".json").write_text(json.dumps(j))
        print(f"[tts] {j['id']}_{j['take']} {len(w) / sr:.2f}s in {time.time() - t:.0f}s", flush=True)


# ============================================================== SCORE
EXTRA_NORM = {"mom": "mum", "mam": "mum", "ma'am": "mum", "tink": "think"}


def nw(s):
    return [EXTRA_NORM.get(w, w) for w in G.norm_words(s)]


_VE = {}


def spk_sim(y, ref, sr=CB_SR):
    """Cosine similarity of Chatterbox's voice-encoder embeddings (identity consistency)."""
    import librosa
    import torch
    if "ve" not in _VE:  # only the small voice encoder, not the whole TTS
        from chatterbox.models.voice_encoder import VoiceEncoder
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file
        ve = VoiceEncoder()
        ve.load_state_dict(load_file(hf_hub_download("ResembleAI/chatterbox", "ve.safetensors")))
        _VE["ve"] = ve.eval()
    ve = _VE["ve"]
    if ref not in _VE:
        r, sr = librosa.load(ref, sr=16000)
        _VE[ref] = ve.embeds_from_wavs([r], sample_rate=16000)[0]
    e = ve.embeds_from_wavs([librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=16000)], sample_rate=16000)[0]
    return float(np.dot(e, _VE[ref]) / (np.linalg.norm(e) * np.linalg.norm(_VE[ref])))


def prosody(y, sr, fmin, fmax):
    import librosa
    from scipy.ndimage import median_filter
    x = librosa.resample(y.astype(np.float32), orig_sr=sr, target_sr=16000)
    f0, _, _ = librosa.pyin(x, fmin=fmin, fmax=fmax, sr=16000, frame_length=1024, hop_length=160)
    ok = ~np.isnan(f0)
    if ok.sum() < 10:
        return dict(f0_med=0.0, f0_sd=0.0)
    st = 12 * np.log2(np.where(ok, f0, 1.0))
    med = median_filter(np.where(ok, st, np.median(st[ok])), 15)
    ok &= np.abs(st - med) < 6  # drop octave errors
    v = f0[ok]
    return dict(f0_med=float(np.median(v)), f0_sd=float(np.std(12 * np.log2(v / np.median(v)))))


MANUAL_F = HERE / "manual_v2.json"
MANUAL = {k: v for k, v in json.loads(MANUAL_F.read_text()).items() if not k.startswith("_")} if MANUAL_F.exists() else {}
DIA_MAX_WER = float(os.environ.get("DIA_MAX_WER", "0.12"))
DIA_MIN_SIM = {"DAD": 0.72, "MUM": 0.70, "YOU": 0.72, "ALKA": 0.65}
F0_RANGE = {"DAD": (60, 300), "YOU": (80, 450), "MUM": (120, 500), "ALKA": (70, 450)}
F0_MAX = {"DAD": 175, "YOU": 235, "MUM": 330, "ALKA": 300}  # median above this = off-character (shrill)


def stage_score(only=None):
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    import librosa
    torch.set_num_threads(THREADS)
    proc = WhisperProcessor.from_pretrained("openai/whisper-base.en")
    asr = WhisperForConditionalGeneration.from_pretrained("openai/whisper-base.en").eval()
    cf = CACHE / "choices_v2.json"
    choices = json.loads(cf.read_text()) if cf.exists() else {}
    rf = CACHE / "score_v2.json"
    report = json.loads(rf.read_text()) if rf.exists() else {}
    for lid in tts_ids():
        if only and lid not in only:
            continue
        r = ROWS[lid]
        cands = []
        for f in sorted((CACHE / "takes").glob(f"{lid}_*.wav")):
            take = f.stem[len(lid) + 1:]
            j = json.loads(f.with_suffix(".json").read_text())
            a, sr = sf.read(f)
            key = f"{lid}_{take}"
            if key not in report:
                x16 = librosa.resample(a.astype(np.float32), orig_sr=sr, target_sr=16000)
                with torch.inference_mode():
                    feats = proc(x16, sampling_rate=16000, return_tensors="pt").input_features
                    hyp = proc.batch_decode(asr.generate(feats), skip_special_tokens=True)[0].strip()
                ref = nw(r["text"])
                wer = G.edit_distance(ref, nw(hyp)) / max(1, len(ref))
                m = G.take_metrics(librosa.resample(a, orig_sr=sr, target_sr=SR), r)
                pr = prosody(a, sr, *F0_RANGE[r["speaker"]])
                report[key] = dict(take=take, model=j["model"], wer=round(wer, 3), asr=hyp, sim=round(spk_sim(a, str(VOICE[r["speaker"]]), sr), 3),
                                   **{q: round(v, 3) for q, v in m.items()}, **{q: round(v, 2) for q, v in pr.items()})
            d = report[key]
            exp = G.expected_dur(r)
            ratio = d["dur"] / exp
            score = (d["wer"] * 4.0
                     + max(0, 0.55 - ratio) * 3 + max(0, ratio - 1.8) * 1.5
                     + max(0, d["silence"] - 0.35) * 2 + max(0, d["tail"] - 0.3) * 2
                     + max(0, 0.80 - d["sim"]) * 6                                 # stay in character
                     + max(0, d["f0_med"] - F0_MAX[r["speaker"]]) / 40.0           # not shrill
                     - min(d["f0_sd"], 6.0) * 0.04)                                # mild bonus for a lively contour
            if d["dur"] > exp * 2.6 + 2:  # runaway / babble
                score += 5
            d["score"] = round(score, 3)
            cands.append(d)
        if cands:
            # Dia is the preferred performer; a Dia take must pass hard checks, else the best Chatterbox take is used.
            exp = G.expected_dur(r)
            def ok(d):
                return (d["wer"] <= DIA_MAX_WER and d["sim"] >= DIA_MIN_SIM.get(r["speaker"], 0.7)
                        and 0.45 <= d["dur"] / exp <= 2.2 and d["tail"] < 0.5
                        and d["f0_med"] <= F0_MAX[r["speaker"]] + (35 if r["speaker"] == "YOU" else 15))  # a panicked teen may rise
            dia = [d for d in cands if d["model"] == "dia" and ok(d)]
            pool = dia or [d for d in cands if d["model"] != "dia"] or cands
            best = min(pool, key=lambda d: d["score"])
            best["fallback"] = not dia
            if lid in MANUAL:  # reviewed by hand (see manual_v2.json for the reason)
                best = dict(next(d for d in cands if d["take"] == MANUAL[lid]["take"]), fallback=False, manual=True)
            choices[lid] = best
            print(f"[score] {lid:17s} {best['take']:4s}{'*' if best['fallback'] else ' '} s={best['score']:+.2f} wer {best['wer']:.2f} sim {best['sim']:.2f} "
                  f"f0 {best['f0_med']:.0f}±{best['f0_sd']:.1f}st dur {best['dur']:.1f}s | {best['asr']}", flush=True)
    cf.write_text(json.dumps(choices, indent=1))
    rf.write_text(json.dumps(report, indent=1))


# ============================================================== EXTRAS (nonverbals)
EXTRA_JOBS = [
    # scream source for the Watcher (layered into the procedural scream as before)
    dict(id="_x_scream", take="cb0", model="cb", ref="ALKA", text="Aaaaaaaaaaah!", exag=1.6, cfg=0.3, seed=7),
    dict(id="_x_scream", take="cb1", model="cb", ref="ALKA", text="Aaaaaaaaaaah!", exag=2.0, cfg=0.3, seed=8),
    dict(id="_x_scream", take="cb2", model="cb", ref="MUM", text="Aaaaaaaaaaah!", exag=1.8, cfg=0.3, seed=9),
    # whisper material for the walk-past granular texture
    dict(id="_x_whisper", take="tb0", model="turbo", ref="ALKA",
         text="[whispering] Come closer. I can see you. Stay with me, stay. Don't look at me. Beta, beta, it's so cold here.", seed=11),
    # child hum / giggle: soft female voice, pitched up afterwards
    dict(id="_x_hum", take="cb0", model="cb", ref="MUM", text="Mmm, mm-mm, mmm... mmm, mm-mm, mmmm...", exag=0.3, cfg=0.3, seed=12),
    dict(id="_x_giggle", take="tb0", model="turbo", ref="MUM", text="[laugh] Hee hee hee!", seed=13),
    dict(id="_x_giggle", take="tb1", model="turbo", ref="MUM", text="[chuckle] [laugh]", seed=14),
    # Dia nonverbals, voice-prompted with the same Alka / Mum prompts
    dict(id="_x_scream", take="dia0", model="dia", ref="dia:ALKA", text="[S1] (screams)", seed=21, max_s=2.5),
    dict(id="_x_scream", take="dia1", model="dia", ref="dia:ALKA", text="[S1] (screams) Aaaaaah!", seed=22, max_s=2.5),
    dict(id="_x_hum", take="dia0", model="dia", ref="dia:MUM", text="[S1] (humming) Mmm mm mmm, mmm mm mmm... (humming)", seed=23, max_s=6),
    dict(id="_x_giggle", take="dia0", model="dia", ref="dia:MUM", text="[S1] (laughs) Hee hee! (laughs)", seed=24, max_s=2.5),
    dict(id="_x_breath", take="dia0", model="dia", ref="dia:ALKA", text="[S1] (inhales) (exhales) (inhales) (exhales) (groans)", seed=25, max_s=4.5),
    # breathing
    dict(id="_x_breath", take="tb0", model="turbo", ref="ALKA", text="[gasp] ... [groan] ... [gasp] ... [sigh]", seed=15),
]


def stage_extras():
    (CACHE / "takes").mkdir(parents=True, exist_ok=True)
    for j in EXTRA_JOBS:
        f = take_path(j["id"], j["take"])
        if f.exists():
            continue
        if j["ref"].startswith("dia:"):
            if not DIA_ONLY and j["model"] == "dia":
                continue
            j = dict(j, ref=str(REFS / f"dia_{j['ref'][4:].lower()}_A.wav"))
        else:
            if DIA_ONLY:
                continue
            j = dict(j, ref=str(VOICE[j["ref"]]))
        t = time.time()
        w = synth(j)
        sr = DIA_SR if j["model"] == "dia" else CB_SR
        sf.write(f, w.astype(np.float32), sr)
        f.with_suffix(".json").write_text(json.dumps(j))
        print(f"[extras] {f.name} {len(w) / sr:.2f}s in {time.time() - t:.0f}s", flush=True)


# ============================================================== POST
def light_fx():
    """v2: lighter rooms/beds than v1 so the acting carries; whispers/ghost keep their eeriness."""
    _car, _out, _ghost, _radio = G.fx_car, G.fx_out, G.fx_ghost, G.fx_radio

    def fx_car(x, seed=0):
        y = dsp.hp(x, 100, 2)
        y = dsp.lp(y, 5200, 2)
        y = dsp.peq(y, 260, 2.0, 1.2)
        y = dsp.reverb(y, G.ir("cabin"), wet=0.14)
        n = len(y)
        bed = S.engine_bed(n, seed=40 + seed) * dsp.db(-32) * np.abs(y).max()
        return dsp.fade(y + bed * dsp.env_adsr(n, 0.15, 0, 1, 0.25), 0.01, 0.2)

    def fx_out(x, seed=0, distance=0.0):
        y = dsp.hp(x, 90, 2)
        if distance:
            y = dsp.lp(y, 7500 - 3000 * distance, 2)
        y = dsp.reverb(y, G.ir("rain"), wet=0.07 + 0.2 * distance)
        n = len(y)
        bed = S.rain_bed(n, seed=42 + seed) * dsp.db(-33) * np.abs(y).max()
        return dsp.fade(y + bed * dsp.env_adsr(n, 0.15, 0, 1, 0.3), 0.01, 0.25)

    def fx_ghost(x, semis=-2.0, seed=0, dist=1.3, swell=0.5, chorus_mix=0.35, path=((0, -0.25), (1, 0.25)), lead_s=0.5):
        return _ghost(x, semis=semis * 0.75, seed=seed, dist=1.0 + (dist - 1.0) * 0.5, swell=swell * 0.8,
                      chorus_mix=chorus_mix * 0.7, path=path, lead_s=lead_s)

    def fx_radio(x, seed=0, static=0.22, dropouts=True, drop_rate=1.2, drive_amt=2.6):
        return _radio(x, seed=seed, static=static * 0.8, dropouts=dropouts, drop_rate=drop_rate * 0.7,
                      drive_amt=min(drive_amt, 1.5))

    G.fx_car, G.fx_out, G.fx_ghost, G.fx_radio = fx_car, fx_out, fx_ghost, fx_radio


def pre(lid, a, sr):
    import librosa
    a = librosa.resample(a.astype(np.float64), orig_sr=sr, target_sr=SR) if sr != SR else a
    a = dsp.trim_silence(a, -42, keep=0.06)
    a = a / (np.abs(a).max() + 1e-9) * 0.9
    w = PERF.get(lid, {}).get("whisper", 0)
    if w:
        a = dsp.whisperize(a, w, seed=sum(map(ord, lid)) % 1000)
    return a


def synth_line_v2(r):
    s = r["synth"]
    if s == "scream":
        c = OVERRIDE.get("scream_src")
        if c:
            import librosa
            a, sr = sf.read(c)
            aah = librosa.resample(a, orig_sr=sr, target_sr=SR)
            y = S.scream(dsp.trim_silence(aah, -40, keep=0.02), 1.25)
            return dsp.pan_path(dsp.to_mono(y), [(0, -0.2), (1, 0.2)]) * 0.5 + y * 0.5
    if s == "pass":
        import librosa
        srcs = []
        for lid in ("_x_whisper", "radio_whisper", "note_alka", "door_alka", "late_behind"):
            c = CHOICES.get(lid)
            fs = [take_path(lid, c["take"])] if c else sorted((CACHE / "takes").glob(f"{lid}_*.wav"))
            for f in fs:
                if f.exists():
                    a, sr = sf.read(f)
                    srcs.append(dsp.whisperize(librosa.resample(a, orig_sr=sr, target_sr=SR), 0.8, seed=5))
        if srcs:
            w = S.granular_whisper([dsp.resample(s_, 2 ** (1.5 / 12)) for s_ in srcs], 4.0)
            br = S.ragged_breath(1.2, seed=9)[:, 0]
            return S.walk_past(w, br, 4.0)
    if s == "hum" and OVERRIDE.get("hum"):
        import librosa
        a, sr = sf.read(OVERRIDE["hum"])
        a = librosa.resample(a, orig_sr=sr, target_sr=SR)
        a = dsp.trim_silence(a, -40, keep=0.05)
        a = dsp.pitch_shift(a, 5.0)  # adult soft hum -> child register
        a = a[: int(5.2 * SR)]
        return G.fx_radio(dsp.fade(a / (np.abs(a).max() + 1e-9), 0.3, 0.8), seed=3, static=0.35)
    if s == "giggle" and OVERRIDE.get("giggle"):
        import librosa
        a, sr = sf.read(OVERRIDE["giggle"])
        a = librosa.resample(a, orig_sr=sr, target_sr=SR)
        a = dsp.pitch_shift(dsp.trim_silence(a, -40, keep=0.03), 6.0)[: int(1.6 * SR)]
        return G.fx_distant(dsp.fade(a, 0.01, 0.15))
    if s == "alka_hum":  # the radio-lullaby hum, voice-converted to Alka: same melody, her voice
        a = load_take("_x_hum_alka_vc")[: int(8.2 * SR)]
        a = dsp.fade(a / (np.abs(a).max() + 1e-9), 0.6, 2.2)  # long tail-off so a loop/stop is soft
        return fx_room(a)
    if s == "watcher_hum":  # 3 s of the same hum, breathy and right at the ear
        a = load_take("_x_hum_alka_vc")[int(5.0 * SR): int(8.1 * SR)]
        a = dsp.whisperize(dsp.resample(a, 2 ** (1.0 / 12)), 0.3, seed=31)  # a semitone lower, breathier
        st = G.fx_whisper(dsp.fade(a, 0.25, 0.6), path=((0, 0.85), (1, 0.7)))
        return dsp.behind(dsp.to_mono(st), 0.75) * 0.4 + st * 0.6
    if s == "watcher_laugh":  # Chatterbox-Turbo [laugh] in Alka's voice, slowed a touch and breathy
        a = load_take("_x_laugh_tb0")
        a = dsp.whisperize(dsp.resample(a, 2 ** (1.5 / 12)), 0.3, seed=33)
        a = np.concatenate([a, S.ragged_breath(0.6, seed=34)[:, 0] * 0.25 * np.abs(a).max()])
        st = G.fx_whisper(dsp.fade(a, 0.01, 0.3), path=((0, -0.6), (1, -0.3)))
        return dsp.behind(dsp.to_mono(st), -0.5) * 0.4 + st * 0.6
    return G.synth_line(r)  # procedural v1 version


def load_take(name):
    import librosa
    a, sr = sf.read(CACHE / "takes" / f"{name}.wav")
    return librosa.resample(a, orig_sr=sr, target_sr=SR) if sr != SR else a


def fx_letter(x):
    """Alka reading her letters: warm, close-ish, a faint ghostly bloom (no distortion)."""
    y = dsp.hp(x, 80, 2)
    y = dsp.lp(y, 7500, 2)
    y = dsp.chorus(y, voices=2, depth=0.0015, rate=0.2, base=0.009, mix_=0.12, seed=41, stereo=False)
    y = dsp.reverb(y, G.ir("house"), wet=0.24)
    return dsp.fade(G.trim_tail(y, -50), 0.01, 0.4)


def fx_room(x):
    """Behind a closed door, another room: muffled, roomy, mono."""
    y = dsp.lp(x, 1500, 4)
    y = dsp.hp(y, 140, 2)
    y = dsp.reverb(y, G.ir("house"), wet=0.55, dry=0.6)
    return dsp.fade(y, 0.05, 0.8)


def fx_far_wrong(x, seed=0):
    """Distant, upstairs, sweet - but slightly wrong: slow pitch wobble + a faint shadow an octave down."""
    n = len(x)
    t = np.arange(n) / SR
    wob = 1.0 + 0.006 * np.sin(2 * np.pi * 0.9 * t) + 0.003 * np.sin(2 * np.pi * 2.3 * t + 1.0)
    idx = np.clip(np.cumsum(wob) - wob[0], 0, n - 1)
    y = np.interp(idx, np.arange(n), x)
    shadow = dsp.resample(y, 2 ** (12 / 12))[:n]  # octave down (and slower), very quiet
    y = y + dsp.pad(shadow, n) * 0.06
    y = dsp.lp(y, 3600, 4)
    y = dsp.hp(y, 160, 2)
    y = dsp.reverb(y, G.ir("house"), wet=0.42, dry=0.7)
    return dsp.fade(G.trim_tail(y, -48), 0.02, 0.6)


V7_FX = {"letter": fx_letter, "room": fx_room, "far_wrong": fx_far_wrong}
V7_LOUD = {"letter": -16.5, "room": -24.0, "far_wrong": -21.0}


CHOICES = {}
OVERRIDE = {}  # extras that passed review: {"scream_src": path, "hum": path, "giggle": path}


def stage_post():
    global CHOICES, OVERRIDE
    CHOICES = json.loads((CACHE / "choices_v2.json").read_text())
    of = HERE / "extras_v2.json"
    OVERRIDE = {k: str(CACHE / "takes" / v) for k, v in json.loads(of.read_text()).items() if v} if of.exists() else {}
    G.CACHE = V1_CACHE  # procedural fallbacks read v1 source takes from there
    G.CHOICES = json.loads((V1_CACHE / "choices.json").read_text()) if (V1_CACHE / "choices.json").exists() else {}
    light_fx()
    index = {}
    (CACHE / "final").mkdir(parents=True, exist_ok=True)
    for r in LINES:
        if r["kind"] == "source":
            continue
        lid = r["id"]
        if r["kind"] == "tts":
            c = CHOICES[lid]
            a, sr = sf.read(take_path(lid, c["take"]))
            if lid == "ending_letters":  # end-card line: ghostly but it must read clearly
                y = G.fx_ghost(pre(lid, a, sr), semis=-1.0, dist=1.0, swell=0.4, chorus_mix=0.25, path=((0, -0.1), (1, 0.1)))
            elif r["fx"] in V7_FX:
                y = V7_FX[r["fx"]](pre(lid, a, sr))
            else:
                y = G.process_line(r, pre(lid, a, sr))
        else:
            y = synth_line_v2(r)
        stereo = r["fx"] in G.STEREO_FX
        target = V7_LOUD.get(r["fx"]) or G.LOUD[r["fx"]]
        if r["kind"] == "procedural":
            target = {"breath": -22.0, "pass": -21.0, "scream": -12.0, "hum": -19.0, "giggle": -23.0,
                      "alka_hum": -24.0, "watcher_hum": -22.0, "watcher_laugh": -21.0}[r["synth"]]
        if lid == "name_whisper":
            target = -21.0
        y = dsp.normalize_lufs(y, target, peak_db=-1.0)
        sf.write(CACHE / "final" / f"{lid}.wav", y.astype(np.float32), SR)
        dur = export(y, G.VO_OUT / f"{lid}.mp3", stereo, 128 if stereo else 96)
        index[lid] = dict(file=f"{lid}.mp3", speaker=r["speaker"], text=r["text"] if r["kind"] == "tts" else "",
                          duration=round(dur, 3), stereo=stereo)
        print(f"[post] {lid:18s} {dur:5.2f}s {'stereo' if stereo else 'mono  '} {dsp.lufs(y):6.1f} LUFS", flush=True)
    (G.VO_OUT / "index.json").write_text(json.dumps(index, indent=1, ensure_ascii=False))


def export(y, path, stereo, kbps):
    tmp = CACHE / "tmp.wav"
    y = dsp.to_stereo(y) if stereo else dsp.to_mono(y)
    sf.write(tmp, np.clip(y, -1, 1).astype(np.float32), SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-ac", "2" if stereo else "1",
                    "-ar", str(SR), "-codec:a", "libmp3lame", "-b:a", f"{kbps}k", str(path)], check=True)
    return len(y) / SR


# ============================================================== PREVIEW
def stage_vc():
    """alka_hum source: the Dia lullaby hum (_x_hum_dia0, Mum's prompt) voice-converted to Alka with
    ChatterboxVC (MIT). Keeps the radio-hum melody (F0 contour corr 0.87) in her register (~170 Hz)."""
    out = CACHE / "takes" / "_x_hum_alka_vc.wav"
    if out.exists():
        return
    import torch
    torch.set_num_threads(THREADS)
    from chatterbox.vc import ChatterboxVC
    vc = ChatterboxVC.from_pretrained("cpu")
    a, sr = sf.read(take_path("_x_hum", "dia0"))
    tmp = CACHE / "hum_src.wav"
    sf.write(tmp, a[: int(10.5 * sr)].astype(np.float32), sr)
    w = vc.generate(str(tmp), target_voice_path=str(VOICE["ALKA"])).squeeze().numpy()
    sf.write(out, w, vc.sr)
    print(f"[vc] {out.name} {len(w) / vc.sr:.1f}s", flush=True)


def stage_preview():
    # SFX wavs come from the v1 cache (unchanged); voice from the v2 finals.
    (CACHE / "sfx").mkdir(parents=True, exist_ok=True)
    for f in (V1_CACHE / "sfx").glob("*.wav"):
        dst = CACHE / "sfx" / f.name
        if not dst.exists():
            dst.write_bytes(f.read_bytes())
    G.CACHE, G.PREVIEW = CACHE, PREVIEW
    G.stage_preview()


REEL = ROOT / "blender" / "out" / "previews" / "voice_v2_preview.mp3"
REEL_SEQ = ["car_mum_1", "car_dad_2", "you_crow", "door_alka", "foyer_dad", "photo_you", "room_you", "radio_whisper",
            "gameover_alka"]


def stage_reel():
    """Short client reel: ~8 varied lines, all 4 characters, light rain bed, 0.7 s between lines."""
    parts, t = [], 0.4
    for lid in REEL_SEQ:
        y, _ = sf.read(CACHE / "final" / f"{lid}.wav")
        parts.append((dsp.to_stereo(y), t, 1.0))
        t += len(y) / SR + 0.7
    y = dsp.mix(*parts)
    y = y + dsp.to_stereo(dsp.lp(S.rain_bed(len(y), 78), 3000, 2) * dsp.db(-40))
    y = dsp.normalize_lufs(dsp.fade(y, 0.3, 1.0), -16, -1)
    d = export(y, REEL, True, 128)
    print(f"[reel] {REEL} {d:.1f}s", flush=True)


REEL7 = ROOT / "blender" / "out" / "previews" / "voice_v7.mp3"
REEL7_SEQ = ["letter_1", "you_chai", "you_shawl", "alka_hum", "alka_call_far", "you_who", "you_saw", "you_aunt",
             "you_nothing", "letter_2", "watcher_hum_close", "you_behind", "watcher_laugh_soft", "you_letters",
             "letter_3", "ending_letters"]


def stage_reel7():
    parts, t = [], 0.4
    for lid in REEL7_SEQ:
        f = CACHE / "final" / f"{lid}.wav"
        if not f.exists():
            continue
        y, _ = sf.read(f)
        parts.append((dsp.to_stereo(y), t, 1.0))
        t += len(y) / SR + 0.7
    y = dsp.mix(*parts)
    y = y + dsp.to_stereo(dsp.lp(S.rain_bed(len(y), 79), 3000, 2) * dsp.db(-42))
    y = dsp.normalize_lufs(dsp.fade(y, 0.3, 1.0), -16, -1)
    d = export(y, REEL7, True, 128)
    print(f"[reel7] {REEL7} {d:.1f}s", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:] or ["refs", "tts", "score", "extras", "post", "preview"]
    only, shard = set(), (0, 1)
    for a in args:
        if a.startswith("--only="):
            only |= set(a.split("=", 1)[1].split(","))
        if a.startswith("--shard="):
            i, n = a.split("=", 1)[1].split("/")
            shard = (int(i), int(n))
    only = only or None
    for st in [a for a in args if not a.startswith("--")]:
        t = time.time()
        {"refs": stage_refs, "diarefs": stage_diarefs, "tts": lambda: stage_tts(only, shard), "score": lambda: stage_score(only),
         "extras": stage_extras, "vc": stage_vc, "reel": stage_reel, "reel7": stage_reel7, "post": stage_post, "preview": stage_preview}[st]()
        print(f"== {st} done in {time.time() - t:.0f}s", flush=True)
