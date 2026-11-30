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

- **v7 additions** (letters, Alka's hum and far call, You's reactions, Watcher hum/laugh, end-card line) use the
  same pipeline, references and take checks. `alka_hum` and `watcher_hum_close` are the Dia lullaby hum
  voice-converted to Alka with **ChatterboxVC** (`ResembleAI/chatterbox`, MIT), which keeps the radio-hum melody.
  `watcher_laugh_soft` is a Chatterbox-Turbo `[laugh]` take in Alka's voice. It was chosen because Dia's earlier
  laugh and breath attempts (v2 extras) came out as noise or screams.

Auditioned, not used: Veena native voices for DAD/YOU. All 11 Veena speakers are female (median F0
200–270 Hz), so they could not voice those characters.

## Speech synthesis, v8 (`generate_v8.py`, script `lines_v8.json`)

Same models, licences and checks as v2; nothing new was downloaded.

- **New reference voices** (`refs/{cousin,sister,cousin2,alka_live,narrator}.wav` plus Dia prompts `refs/dia_<voice>_{A,B}.wav`) were made with
  **Indic Parler-TTS** (Apache-2.0, `naklitechie/indic-parler-tts` mirror; see v1 below) named Indian-English speakers by
  `mkrefs_v8.py` (`refs_v8.json`): COUSIN = Tarun +1 st, SISTER = Sneha +1.5 st, COUSIN 2 = Kabir, living AUNT ALKA = Nisha
  (the old ALKA speaker, without the -1 st shift or the ghost chain, and with a warm description), NARRATOR = Jatin +0.5 st
  (YOU is Jatin +2 st, so the narrator is the same man, older). Each reference sentence was whisper-checked (`refs/v8src/picked.json`).
- **Performers:** **Chatterbox-Turbo** (MIT) performed a take of every line, because during the v8 run the shared CPU made
  Dia about 150-300x slower than real time. **Dia-1.6B** (Apache-2.0) performed the key lines of the account (`DIA_PRIORITY` in
  `generate_v8.py`), and a Dia take is used whenever it passes the checks. Laughs use Turbo `[laugh]` in each character's voice.
- **Ghost sounds** (`g_*`): the whisper is cut from the v2 Alka ghost-line takes (`radio_whisper`, `note_alka`) into syllables,
  mostly reversed, shuffled, spaced with breath gaps and whisperised (`dsp.whisperize`), so no word survives. `g_laugh` is the v7 Turbo laugh, reprocessed. `g_hiss` is procedural.
  `g_scream_lunge` layers a new Dia "(screams)" take, the v2 scream takes, `watcher_scream.mp3` and the procedural scream.
- The water-tank laugh (`mid_child_tank`) is a laugh in the SISTER voice, pitched up 4 semitones and put through a steel-tank
  chain (low-pass, resonances, comb, short metallic reverb).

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
`blender/vo/sfx.py` and `blender/vo/dsp.py` (numpy/scipy) and use no third-party samples. (Since v7, `wall_knock`, `door_creak`, `lock_rattle` and `phone_ring_inside` are replaced by CC0 recordings; see "SFX v7" below.) The walk-past
whisper and the scream also contain chopped, whisperised and pitch-shifted Indic Parler-TTS takes.

## SFX v7: real foley (`game/assets/audio/sfx/`, built by the v7 foley pass)

Every file below comes from recordings under **CC0 1.0** (public domain dedication). CC0 allows commercial use and redistribution and needs no attribution.
Credit is given anyway. No CC-BY, CC-BY-NC or Sampling+ clips were used.
Processing was done with numpy/scipy and ffmpeg: trim, gate/denoise, EQ, synthetic room/porch reverb, varispeed, layering and loudness matching.

Sources:
- **FSD50K** (Fonseca et al., 2022, Freesound Datasets), fetched clip by clip from the Hugging Face mirror `Fhrozen/FSD50k` (`clips/dev`, `clips/eval`).
  Each clip was checked against the official per-clip metadata (`dev_clips_info_FSD50K.json` / `eval_clips_info_FSD50K.json`), which must read `license: http://creativecommons.org/publicdomain/zero/1.0/`.
  Original Freesound uploaders are named below. The FSD50K dataset licence (CC-BY 4.0) covers the compilation; each clip carries its own Freesound licence, and only CC0 clips were used.
- **Kenney** "Impact Sounds" (1.0) and "RPG Audio", www.kenney.nl. **CC0 1.0** (License.txt in each pack).
- **Tinysized SFX Library** by Jan Schupke / Vehicle Music (vehiclemusic.eu). **CC0 1.0** (readme in the pack).
- The Kenney and Tinysized packs were taken unmodified from a public GitHub mirror (`Assangejulian/unwritten-world-civbench`, `art-source/audio/*`, with the packs' own licence files).

| source (licence CC0 1.0 unless noted) | used in |
|---|---|
| FSD50K 144946 "Knock_3b" (Adam_N) + 164649 "Lock rattle 1" (Adam_N) | `door_knock` |
| FSD50K 144946 + 164649 (Adam_N) | `door_knock_hesitant` |
| FSD50K 144946 + 164649 (Adam_N), pitched/filtered | `door_knock_inside` |
| FSD50K 216881 "opening squeaky wooden door" (CastIronCarousel) | `door_handle_rattle` |
| Kenney Impact Sounds footstep_concrete_000-004 (+ FSD50K 398778 gravel grit, Anthousai) | `step_road_1`, `step_road_2`, `step_road_3`, `step_road_4`, `step_road_5` |
| FSD50K 398778 "footsteps - gravel 01" (Anthousai) | `step_gravel_1`, `step_gravel_2`, `step_gravel_3`, `step_gravel_4`, `step_gravel_5`, `step_gravel_6` |
| Tinysized SFX (Vehicle Music, CC0) mud-steps-01..05 + Kenney Impact Sounds footstep_grass_000-004 | `step_grass_mud_1`, `step_grass_mud_2`, `step_grass_mud_3`, `step_grass_mud_4`, `step_grass_mud_5` |
| FSD50K 431902 "Footsteps on concrete" (callumgrgbrrgbrvb) + Kenney footstep_concrete (body) | `step_stone_1`, `step_stone_2`, `step_stone_3`, `step_stone_4`, `step_stone_5` |
| Kenney Impact Sounds footstep_wood_000-004 | `step_wood_veranda_1`, `step_wood_veranda_2`, `step_wood_veranda_3`, `step_wood_veranda_4`, `step_wood_veranda_5` |
| FSD50K 405114 "WoodType_1_Footstep_Sneakers" (monte32) + Kenney RPG Audio footstep07/08 | `step_wood_floor_1`, `step_wood_floor_2`, `step_wood_floor_3`, `step_wood_floor_4`, `step_wood_floor_5`, `step_wood_floor_6` |
| FSD50K 138058 "walking_footsteps_tennis_shoes_tile_floor_4" (daboy291) | `step_tile_1`, `step_tile_2`, `step_tile_3`, `step_tile_4`, `step_tile_5` |
| FSD50K 405112 "WoodType_1_Footstep_LeatherBoot" (monte32) | `dad_step_1`, `dad_step_2`, `dad_step_3`, `dad_step_4`, `dad_step_5` |
| FSD50K 51145 "Footsteps Walking on Wooden Floor Bare Feet 2" (RutgerMuller) | `bhootni_step_1`, `bhootni_step_2`, `bhootni_step_3`, `bhootni_step_4`, `bhootni_step_5` |
| FSD50K 394732 "inhale" (inseedee) + 398944 "exhale" (carroll27), pitched down | `bhootni_breath` |
| FSD50K 349307 "Knocking_16" (Adam_N), filtered | `wall_knock` |
| FSD50K 349307 (Adam_N) | `bhootni_knock_wall_1`, `bhootni_knock_wall_2`, `bhootni_knock_wall_3` |
| FSD50K 164494 "Creak_floorboard 01" (Adam_N), Tinysized floor-creak-01, Kenney RPG creak1/2, FSD50K 264135 "creak10" (Reitanna) | `floor_creak_1`, `floor_creak_2`, `floor_creak_3`, `floor_creak_4`, `floor_creak_5` |
| Kenney RPG Audio cloth1-3, Tinysized cloth-pouch-shake-02 | `cloth_rustle_1`, `cloth_rustle_2`, `cloth_rustle_3`, `cloth_rustle_4` |
| FSD50K 50697 "Car Door Handle" (RutgerMuller) | `car_door_open` |
| FSD50K 173009 "car door close" (ninebilly) | `car_door_close` |
| FSD50K 425158 "Car engine start up running and turning off" (partykus2) | `car_engine_stop` |
| FSD50K 50903 "car windshield wipers seamless loop 2" (RutgerMuller) | `car_wiper_loop` |
| FSD50K 420469 "Rain.wav" (glitterglass) | `car_rain_roof_loop` |
| FSD50K 263619 "metal on concrete" (zaneclampett), 431156 "Rattling_chain_necklace_01" (_Stregone_), 386213 "Steel - Chain drop" (ldezem) | `chain_rattle` |
| Tinysized SFX keyhole-lockbox-insert/turn, handcuffs-metal-open; Kenney RPG metalLatch; FSD50K 263619 (zaneclampett) | `padlock_unlock` |
| FSD50K 394673 "Scary old rusty gate squeaking" (ihitokage) | `gate_creak` |
| FSD50K 398919 "squeaky door hinge" (bowlingballout) + Kenney impactMetal_light_001 | `postbox_lid_open` |
| FSD50K 398919 (bowlingballout) + Kenney impactTin_medium_002, impactMetal_light_001 | `postbox_lid_close` |
| FSD50K 411179 "Pick up Key" (SilverIllusionist) | `key_pickup` |
| FSD50K 412036 "keys.mp3" (Spooky72) | `key_jingle` |
| Kenney RPG handleSmallLeather, Impact impactWood_light_001, impactGlass_light_002 | `photo_pickup` |
| Kenney RPG bookPlace2 + Impact impactGlass_light_002 | `photo_setdown` |
| FSD50K 252015 "plastic ratchet sound" (elementals) | `radio_knob` |
| FSD50K 249931 "pressing a light toggle switch" (hintringer) | `radio_power_on` |
| FSD50K 249931 (hintringer) | `radio_power_off` |
| Kenney RPG Audio bookFlip1-3, Tinysized book-page-02 | `ledger_page_1`, `ledger_page_2`, `ledger_page_3`, `ledger_page_4` |
| FSD50K 103995 "Bassdrum_Shell_Ticks" (RutgerMuller) | `lock_wheel` |
| FSD50K 103995 (RutgerMuller) | `lock_wheel_2`, `lock_wheel_3` |
| FSD50K 103995 (RutgerMuller) + Tinysized drawer-open-01 | `lock_wheel_open` |
| FSD50K 216881 (CastIronCarousel) | `backroom_door_handle` |
| FSD50K 402464 "Door Open Close Heavy Wooden Medium Creak" (LampEight) | `backroom_door_creak` |
| FSD50K 376477 "Opening old door in Spain" (askeseverin) | `door_creak` |
| Kenney RPG cloth1/3/4 + FSD50K 280205 "flapping cloth" (memuse) | `mirror_cloth_pull` |
| Kenney Impact Sounds impactGlass_light/impactWood_light grains + FSD50K 182923 "living room window 11" (toiletrolltube) | `window_rattle_1`, `window_rattle_2` |
| FSD50K 394070 "thunder2" (sophoclesarvanitis) | `thunder_1` |
| FSD50K 240791 "thunder 3" (greenvwbeetle) | `thunder_2` |
| FSD50K 432163 "June Thunder 180601_1418 (2)" (toiletrolltube) | `thunder_3` |
| FSD50K 400992 "Winter Winds" (UrsaDaBear) | `wind_gust_1` |
| FSD50K 400992 (UrsaDaBear) | `wind_gust_2` |
| FSD50K 182923 "living room window 11" (toiletrolltube) | `wind_gust_3` |
| FSD50K 264154 "creak8", 264135 "creak10" (Reitanna), 159645 "CHAIR, WOODEN SQUEAKS2" (rightpurdy) + Kenney impactWood_light_003 | `rocking_chair_loop` |
| FSD50K 389432 "Tea Cup Clank" (RossBell) | `chai_cup_clink` |
| FSD50K 395745 "cuchara y tasa shoot" (Splushionsindasky) | `chai_spoon_stir` |
| FSD50K 390381 "Vapor.wav" (Josethehedgehog) | `chai_steam_hiss` |
| FSD50K 389604 "tele_Ring.wav" (KeeKee), re-cut to double-ring cadence | `landline_ring` |
| FSD50K 389604 (KeeKee), filtered | `phone_ring_inside` |
| FSD50K 164649 "Lock rattle 1" (Adam_N) | `lock_rattle` |

The front-door knocks, Watcher inside-knock, wall knocks and window rattles are composites (layered, pitched and filtered from the sources listed). They contain no third-party material beyond those sources.
