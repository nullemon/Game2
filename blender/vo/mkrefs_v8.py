#!/usr/bin/env python3
"""v8 reference voices for the new characters (COUSIN, SISTER, COUSIN2, ALKA_LIVE, NARRATOR).

Built like the v2 refs: Indic Parler-TTS (Apache-2.0; ungated mirror naklitechie/indic-parler-tts) named
Indian-English speakers, so the accent carries over into Dia / Chatterbox cloning. Several takes per
sentence; the take whisper-checked best is kept (score step lives in generate_v8.py `refs`).
Run with the Parler venv:  $TTSENV/bin/python blender/vo/mkrefs_v8.py
Output: blender/vo/refs/v8src/<VOICE>_<k>_t<n>.wav (44.1 kHz) + v8src/takes.json
"""
import json, sys, time
from pathlib import Path
import numpy as np, soundfile as sf, torch

HERE = Path(__file__).resolve().parent
OUT = HERE / "refs" / "v8src"
REF = json.loads((HERE / "refs_v8.json").read_text())
TAKES = 3
torch.set_num_threads(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
M = "naklitechie/indic-parler-tts"
model = ParlerTTSForConditionalGeneration.from_pretrained(M).eval().to(torch.bfloat16)
model.audio_encoder.float()
tok = AutoTokenizer.from_pretrained(M)
dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
SR = model.config.sampling_rate
OUT.mkdir(parents=True, exist_ok=True)
jobs = []
for v, d in REF.items():
    if v.startswith("_"):
        continue
    for k, s in enumerate(d["sentences"]):
        for t in range(TAKES):
            f = OUT / f"{v}_{k}_t{t}.wav"
            if not f.exists():
                jobs.append((v, k, t, d["desc"], s, f))
print(len(jobs), "takes", flush=True)
for b in range(0, len(jobs), 6):
    ch = jobs[b:b + 6]
    di = dtok([j[3] for j in ch], return_tensors="pt", padding=True)
    pi = tok([j[4] for j in ch], return_tensors="pt", padding=True)
    torch.manual_seed(500 + b)
    t0 = time.time()
    with torch.inference_mode():
        o = model.generate(input_ids=di.input_ids, attention_mask=di.attention_mask, prompt_input_ids=pi.input_ids,
                           prompt_attention_mask=pi.attention_mask, do_sample=True, temperature=1.0,
                           max_new_tokens=86 * 9, return_dict_in_generate=True)
    a = o.sequences.float().cpu().numpy()
    for i, j in enumerate(ch):
        sf.write(j[5], a[i].squeeze()[: o.audios_length[i]].astype(np.float32), SR)
    print(f"batch {b // 6}: {time.time() - t0:.0f}s", flush=True)
