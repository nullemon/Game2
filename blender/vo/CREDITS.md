# Voice & sound credits (Chapter 1)

## Speech synthesis, v2 (current game files, `generate_v2.py`)

The v1 Indic Parler-TTS lines were judged robotic, so every line was re-performed. All weights are from the
official, ungated Hugging Face repos, and every licence allows commercial use:

- **Dia-1.6B-0626** by Nari Labs (`nari-labs/Dia-1.6B-0626`, rev `ef2795f`). **Licence: Apache-2.0.** This is
  the main performer. It runs through `transformers` `DiaForConditionalGeneration` and is voice-prompted with
  a fixed clip and transcript per character (`blender/vo/refs/dia_*.wav` + `dia_refs.json`). Sparse
  nonverbal cues are used: (sighs), (gasps), (groans), (inhales), (exhales).
  Its codec is the Descript Audio Codec (MIT).
- **Chatterbox** and **Chatterbox-Turbo** by Resemble AI (`ResembleAI/chatterbox` rev `5bb1f6e`,
  `ResembleAI/chatterbox-turbo` rev `749d1c1`). **Licence: MIT.** These are the fallback performers, used
  for any line where no Dia take passed the checks (wrong words, cut-off or runaway, or voice/accent drift).
  They do zero-shot cloning of the same per-character reference (`blender/vo/refs/{dad,mum,you,alka}.wav`)
  with per-line emotion `exaggeration`/CFG, and Turbo adds tags ([sigh], [gasp], [whispering], [fear]).
  The Chatterbox output carries Resemble's inaudible Perth watermark (resemble-perth, MIT).
- **Veena** by Maya Research (`maya-research/Veena`, rev `8b770f9`). **Licence: Apache-2.0.** Its Indian
  English speaker `kavya` is MUM's voice: the reference/prompt clips are in `blender/vo/refs/veena/`. Veena
  uses the SNAC 24 kHz codec (`hubertsiuzdak/snac_24khz`, MIT).
- The DAD, YOU and ALKA reference clips are the v1 Indic Parler-TTS takes (Apache-2.0, see below):
  Raghav, Jatin +2 semitones and Nisha -1 semitone. Their Indian-English timbre and accent carry over.
- **Take selection:** for each line, Dia takes (2–3) and Chatterbox takes (3 + 2 Turbo) were scored on:
  - `openai/whisper-base.en` (MIT) word error against the script
  - speaker similarity to the character reference (Chatterbox voice encoder)
  - an F0 ceiling per character
  - duration plausibility and truncation
  - pitch-contour liveliness

  A Dia take is preferred whenever it passes the hard checks.
- **Nonverbals:** the Watcher scream layers a Dia "(screams)" take into the procedural scream. The child's
  lullaby is a Dia "(humming)" take in Mum's voice, pitched up 5 semitones and put through the radio chain.
  The breathing, the walk-past whisper and the giggle remain procedural (`sfx.py`). The walk-past grains are
  now cut from v2 takes.

Auditioned, not used: Veena native voices for DAD/YOU. All 11 Veena speakers are female (median F0
200–270 Hz), so they could not voice those characters.

## Speech synthesis, v1 (superseded; backed up outside the repo)

- **Model:** Indic Parler-TTS (`ai4bharat/indic-parler-tts`) by AI4Bharat (IIT Madras) and Hugging Face.
  - **License:** Apache License 2.0 (https://huggingface.co/ai4bharat/indic-parler-tts).
  - The upstream repo is gated (click-through). The weights used here came from the ungated Apache-2.0 mirror
    `naklitechie/indic-parler-tts`. They are byte-identical: `model.safetensors` SHA256
    `c68daecb60f80c8f1faf0a6d2e6ddd6de8e224fb19750f3e9a33bca43c552c90`, the same LFS hash the official repo lists.
  - Components: the Parler-TTS architecture (Apache-2.0, https://github.com/huggingface/parler-tts), the
    `google/flan-t5-large` text encoder (Apache-2.0) and the `ylacombe/dac_44khz` codec (Descript Audio Codec, MIT).
- **Named speakers used (English set):**
  - DAD = Raghav
  - MUM = Meera
  - YOU = Jatin (+2 semitones after synthesis, so he sounds younger)
  - ALKA / WATCHER = Nisha (-1 semitone, whisperised, plus the ghost chain)
- **Take selection:** each take was transcribed by `openai/whisper-base.en` (MIT) and scored by word error, then by
  duration plausibility, silence ratio, truncation and spectral flatness.

Citation: *Indic Parler-TTS*, AI4Bharat & Hugging Face, 2024. Also *Natural language guidance of high-fidelity
text-to-speech with synthetic annotations*, Lyth & King, 2024.

## Sound design

All SFX, non-verbal Watcher sounds (breathing, walk-past whisper texture, scream layers), the child's hum and
giggle, the reverbs (synthetic impulse responses) and the FX chains are procedural. They are made by
`blender/vo/sfx.py` and `blender/vo/dsp.py` (numpy/scipy) and use no third-party samples. The walk-past
whisper and the scream also contain chopped, whisperised and pitch-shifted Indic Parler-TTS takes.
