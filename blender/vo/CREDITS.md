# Voice & sound credits (Chapter 1)

## Speech synthesis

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
