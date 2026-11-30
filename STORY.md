> **v8:** the game now follows `STORY_V8.md` (chapters 0–7, see its *Implementation* section). This file documents the v6/v7 design; the radio, lock, post-box, Hunt and encounter systems described here are reused there.

# Chapter 1 "The Farmhouse": horror redesign (design and contract)

Client direction: living NPCs (the family talks, walks and moves), psychological horror, unexpected sounds and
jumpscares (especially during puzzles), **3 lives then game over**, **simple puzzles**, and **voiced dialogue
with feeling** (Indian-accented English).

Threat: **The Watcher**. Voices: **Indian English**.

## 1. Flow (checkpoints marked ◆)

| # | Beat | What happens | Horror / scare |
|---|---|---|---|
| 1 | Drive ◆ | Car ride, ~14 s. Mum and Dad talk (voiced, heads turn, Dad steers). | ~7 s: the car radio switches itself on. Static, then a child humming. Dad switches it off: "Must be the storm." |
| 2 | Parked | "We're here…" Step out (USE). | Thunder. |
| 3 | **Puzzle 1: Gate key** | The gate is chained and padlocked. Dad: "Alka keeps a spare key in the post box." The post box is on the left gate pillar. USE it: a crow bursts out (jumpscare sound + wings), and the key drops. USE the gate to unlock it. | Crow jumpscare. Something pale in an upstairs window for 0.4 s. |
| 4 | Dad walks ◆ | Dad **walks** (animated) through the gate to the veranda and calls Alka. The phone rings… and the ringtone is heard **faintly from inside the house**. | "Can you hear that? It's ringing inside." |
| 5 | Knock | You knock three times. A pause, then the door opens by itself: "You're late." | Door creak. Dad's line. |
| 6 | Foyer ◆ | Dad: "I'll wait by the car, beta. Find her." He **walks back** to the car. Examine the photo (voiced thought). | The **front door slams shut** behind you when you reach the middle of the foyer. Footsteps on the floor above. |
| 7 | **Puzzle 2: Radio** | The radio hisses. Tune the dial (‹ › buttons or drag) until the signal locks: Dad's voice through static: "Alka? It's us. We're at the farmhouse." Then a woman's whisper: "…don't open the back room… it remembers the year we came…" | **Watcher presence #1 is forced mid-tuning.** |
| 8 | Ledger | Read the ledger (voiced): "16 May 2016. The back room is locked. The code is the year this house was born." The player saw "EST. 1938" on the sign. | Whisper of your name, panned behind you. |
| 9 | **Puzzle 3: Combination lock** | The back-room door now has a 4-wheel brass combination padlock. A lock UI with 4 wheels, ▲/▼. Correct code **1938**: the lock clicks open and the door opens. A wrong code makes the lock rattle, and the **third wrong try forces a Watcher presence**. | Presence; the photo changes (the child is gone, the frame is face-down) when you return to the foyer. |
| 10 | Back room ◆ | Covered mirror, as now. Mum's voice from inside the room: "Beta… come here…" (Mum is in the car.) | |
| 11 | Reveal | Lift the cloth: the existing apparition reveal, then "You're late." behind you. Chapter complete. | Final jumpscare (existing, louder sting). |

Optional examine targets stay: window ("Nobody is behind the wheel"). The car is now empty: Mum is gone too.

## 2. The Watcher (v7: she roams; lives only from a Hunt)

**She is always somewhere** (`game/src/roam.js`). Her position lives on a waypoint graph:
- foyer, hall and back room;
- upstairs (never walkable, only heard);
- outside: the garden and the tree line by the gate.

She walks node to node at 0.55 m/s and pauses 4–12 s at each. Unless an encounter brings her in, she keeps to rooms you are not in.
- Before the slam she is outside. When the front door slams she moves upstairs, and from then on she roams the inside and upstairs.
- **Audible at her real spot (3D panned):** bare-foot steps (`bhootni_step_N`, one every 0.78 m); floorboard creaks and knocks inside the walls (`floor_creak_N`, `bhootni_knock_wall_N`) every 8–22 s while she is still.
- When she is upstairs, each step comes through the ceiling (low-passed thump above her position).
- The model is drawn, and its skeleton animated, only while an encounter shows her.

**Encounters** (`game/src/encounters.js`):

| Type | What happens | Hurts? |
|---|---|---|
| Glimpse | She crosses a doorway or the end of the hall at 2.2 m/s, 13–55° off the centre of your view. Looking straight at her ends it. | No |
| Look-away | She appears in your room, out of view, 2.6–5.5 m away. Once seen she stands still (`watcher_stand`). Look away for 0.6 s: 40 % she is gone, otherwise she is 40 % closer. The **3rd approach escalates to a Hunt** from where she stands. | Only via the escalated Hunt |
| Behind you | Two bare steps and a breath ~1.25 m behind you. Turn: nothing; with Jumpscares on, 35 % her face for 2 frames plus a small sting. | No |
| Reflection | Her figure appears in the window glass, the photo's glass or the radio's dial face, as if standing behind you. It is the real model rendered once to a texture. It lasts until you turn away or 6 s pass. | No |
| Peek | Her head leans out from a doorframe (hall entrance, end of the hall, back-room door) for ~1.6 s, then pulls back. Holding your gaze on her pulls her back early. | No |
| Hunt | The existing close-your-eyes presence, but she **walks in** during the 2.6 s warning: from her real spot if it is in your room with line of sight, otherwise from the doorway nearest to where she was. | **Yes: the 3 lives** |
| Outside | A pale figure between the trees by the gate (from the gate until the knock, at most 2). In the drive: a figure at the roadside passing the car's side window, once. | No |

**AI director:**
- Tension runs 0–1. It rises 0.004/s inside, 0.012/s with a puzzle or a letter open, and +0.08–0.12 on puzzle progress. It drops 0.35 after an encounter, 0.6 after a Hunt and 0.08 after a fake-out.
- The next beat fires at random within 25–70 s; the window shrinks as tension rises and is ×0.55 while a puzzle is open.
- About **1 in 3 beats is a fake-out** with no ghost: creak, wall knock at her position, light flicker, the back-room door drifting, steps above, dust, giggle, name whisper, or the clock (once). Outside: wind gusts and a branch.
- The same encounter type never comes twice in a row.
- While a puzzle overlay is open only *behind you*, *hunt* and fake-outs fire (the card covers the view).
- No encounter starts while someone is speaking.
- YOU reactions follow ~45 % of encounters: `you_who`, `you_saw`, `you_aunt`, `you_behind`, `you_nothing`, plus `watcher_laugh_soft` after some look-aways.

**Hunts:**
- Scripted: once mid-radio (when the signal clears past 50 % or after 2.6 s of tuning; the radio cannot lock in before it) and on the third wrong code.
- Director hunts: weight 0.4 + 3·tension², at least 45 s apart, at most 4, and none for 60 s after you are caught.

**Unchanged from v6:**
- Room bounds and line of sight; nothing inside walls or furniture.
- She never passes closer than 0.9 m.
- A 1.5 s grace after pause or backgrounding.
- Events are cancelled when the reveal starts, and the mirror is blocked during one.
- The Jumpscares setting (off: no lunge, no face frames or flashes; glimpses stay).
- Warning cues: flicker, heartbeat, breathing, vignette, the eye button.
- Caught: lunge, scream at 0.35 s, black, "You're late."; then a life lost and a respawn at the ◆ checkpoint.
- 3 diya lives, and GAME OVER: "She found you."

## 3. Traces, letters, foley (v7 systems; data-driven)

Everything here is switched on per phase, state flag or zone from the tables in `game/src/systems.js` (`ENCOUNTERS`, `FAKES`, `TRACES`, `LETTERS`, `DIRECTOR`). Re-sequencing for the next story revision means editing those tables. The story beats below are the current v7 wiring and are expected to change.


**Traces** (`game/src/alka.js`; drawn by `props.js` from `alka_props.glb` nodes, with placeholders until it ships):
- **Chai** on the photo console, steaming; a quiet `chai_steam_hiss` loop when you are near. Examine: `you_chai`.
- **Shawl** on the chair. After the radio is tuned, the first time neither the chair nor the hall rail is in view, it moves to the rail. Examine: `you_shawl`.
- **Rocking chair** in the foyer corner: it rocks with the `rocking_chair_loop` creak and settles within ~0.7 s while you look at it.
- **Wet chappals** and a puddle inside the door (examine: subtitle).
- **A shadow behind the frosted upstairs glass** every 7–12 s while you wait at the door (ring, knock).
- **Humming** (`alka_hum`, sometimes `alka_call_far`) from a room you can't reach, every 70–110 s inside.
- **The landline** rings 8–16 s after the ledger and keeps ringing up to 24 s (`landline_ring`). Answer it: nobody; 1.6 s of silence, then breathing at your ear, then `you_nothing`.

**Letters:**
- There are 3 pages: the first by the post box (it falls out with the key), the second on the radio table, the third on the hall floor by the back-room door.
- Each opens an overlay (`assets/ui/letter_N.png`, or a paper card with the text) and Alka reads it (`letter_1..3`).
- The HUD shows ✉ x/3 from the first letter on. The third letter is followed by `you_letters`.
- **All 3 found:** the end card gets the hidden line `ending_letters`, voiced.

**Foley** (`assets/audio/sfx`, ids per `blender/vo/sfx_v7.md`, random variant, never the same twice, ±6 % pitch):
- **Front door:** 3 knocks, then the answering `door_knock_inside` from inside 1.7 s later, then "Three knocks…", then `door_alka`. The door opens with `door_creak`.
- **Footsteps by surface:** road, gravel (yard outside the wall), stone (the gate→veranda path), wet grass, veranda wood, foyer/hall tile, back-room wood floor.
- **Characters:** Dad's steps while he walks; his car door when he gets back in.
- **Car:** door open/close on stepping out; engine stop when parked; `car_rain_roof_loop` and `car_wiper_loop` in the car.
- **Puzzle and room objects:**
  - gate: key jingle, padlock, chain, then the gate creak;
  - post box: lid open and close;
  - photo: pick up and set down;
  - radio: power, then knob clicks while tuning;
  - ledger: pages;
  - lock: wheels, `lock_wheel_open`;
  - back-room door: handle and creak;
  - mirror: cloth pull.
- **Weather:** window rattle; thunder variants (muffled indoors); wind gusts outside.
- **Fallbacks:** every sound has a procedural fallback if its file is missing.

## 4. NPC animation contract (`characters_*.glb`, skinned)

Characters ship **skinned**: an armature from the MakeHuman rig, glTF skin plus animation clips. Baked vertex lighting is kept from the rest pose. Node and clip names are a contract:

- **`characters_dad`**
  - skinned mesh root `dad`
  - clips:
    - `dad_idle` (loop, breathing/weight shift)
    - `dad_walk` (loop, in place; the game moves the root along a path)
    - `dad_talk` (loop, gestures + head nods)
    - `dad_phone` (loop, phone to ear, pacing feel)
    - `dad_wave` (one-shot, "come here" beckon)
  - The `dad_arm` / `dad_arm_down` swap becomes part of the clips (the phone is a child of the hand bone, shown only in `dad_phone`).
- **`characters_car`**
  - skinned `mum`, clips `mum_idle` and `mum_talk` (head turns to the driver, hand gesture)
  - skinned `driver`, clips `driver_drive` (small steering, glances) and `driver_talk`
- **`watcher`** (new, `watcher.glb` + `watcher_hd.glb`)
  - skinned `watcher`
  - clips:
    - `watcher_idle` (unsettling slow sway, head tilt)
    - `watcher_walk` (slow creeping walk, in place)
    - `watcher_lunge` (1.0 s jumpscare lunge toward the camera, arms up)
  - Baked neutral cold lighting; hair alpha-cut.

**Talking:** while a voice line plays, the game layers procedural head/jaw motion driven by the audio amplitude on the head bone (name it `head`; a jaw bone named `jaw`, if present).

## 5. Props (`props.glb` + `props_hd.glb`, vertex-lit, small)

| Node (dyn) | What | Where (game coords) |
|---|---|---|
| `postbox` | Rusty iron post box on the LEFT gate pillar, front face +Z, flap hinged at the top | on pillar (-1.40, 1.25, 8.40) |
| `postbox_flap` | Its flap (pivot at the top edge) | same |
| `key` | Old iron key (glows faintly when dropped) | spawns at (-1.35, 0.03, 8.75) |
| `gate_chain` | Chain + padlock across the gate wings at the latch (visible until unlocked) | around (0, 1.0, 8.20) |
| `crow` | Crow (black, wings open), for a 0.8 s burst toward the camera | — |
| `combo_lock` | Brass 4-wheel combination padlock hanging on the back-room door hasp | (0.55, 1.05, -7.50), facing +Z |
| `combo_wheel_0`..`3` | Wheels (rotate about X by 36° per digit) | children of combo_lock |
| `radio_dial` | Radio tuning needle/knob, for the radio puzzle close-up | at the radio (2.82, ~1.2, -3.2) |
| `photo_alt` | Replacement photo face for the "child gone" version (unlit image) | same plane as the foyer photo |

## 6. Voice script (ids are a contract: `game/assets/audio/vo/<id>.mp3`)

> **v8:** the current voice script is the "VO v8" table at the end of `STORY_V8.md` (`blender/vo/lines_v8.json`). The table below is the v6/v7 script; its ids listed as obsolete there are no longer used by v8 (files kept for now).

**Voices (Indic Parler-TTS descriptions):**
- **DAD:** a middle-aged Indian man, warm baritone, Indian English accent; tired and trying to sound calm.
- **MUM:** an Indian woman in her forties, soft, worried, Indian English.
- **YOU:** the player, a 15-year-old Indian boy; quiet, close to the microphone, nervous inner voice.
- **ALKA:** an old Indian woman, raspy, slow, whispering, very close; distorted.
- **WATCHER:** whispers, breaths and a scream: ALKA processed darker plus layered SFX.
- **CHILD:** a young Indian child humming and giggling, distant.

**FX:**
- `car` (cabin low-pass + slight engine bed)
- `out` (rain room)
- `in` (old house reverb)
- `radio` (band-pass 400–3k, crackle, dropouts)
- `whisper` (breathy, close, stereo-panned)
- `ghost` (pitch −2 st, reverse-reverb swell, chorus, distortion)
- `distant` (heavy low-pass + room)
- `letter` (warm, light house reverb, faint chorus bloom; no distortion)
- `room` (another room: muffled low-pass + heavy room, mono)
- `far_wrong` (distant upstairs, slow pitch wobble + faint octave-down shadow)

| id | speaker | line | direction | fx |
|---|---|---|---|---|
| car_mum_1 | MUM | Is this still the right road? We haven't passed a house in miles. | uneasy, looking out of the window | car |
| car_dad_1 | DAD | One more bend. See that light? That's Alka's place. | reassuring, slightly forced | car |
| car_mum_2 | MUM | She didn't answer my calls all week, you know. | quiet, worried | car |
| car_dad_2 | DAD | She's old, she forgets her phone. Don't start, please. | tired, gentle | car |
| car_radio_hum | CHILD | (humming a lullaby, 5 s) | distant, eerie | radio |
| car_dad_3 | DAD | Must be the storm. | uneasy, switching it off | car |
| park_dad | DAD | We're here. Alka said to meet her at the door. Come with me. | calm | car |
| you_exit | YOU | The rain is warmer than the air in the car. | quiet inner voice | out |
| gate_dad | DAD | It's locked. Alka keeps a spare key in the post box, on the pillar. | calling from behind | out |
| you_crow | YOU | Bloody crow… my heart. | breathless | out |
| gate_open_dad | DAD | Good. Over here, beta. Stay under the roof. | relieved | out |
| call_dad | DAD | Come on, Alka. Pick up. | anxious, phone to ear | out |
| you_ring_inside | YOU | Can you hear that? It's ringing… inside. | whispered | out |
| noanswer_dad | DAD | No answer. Knock, will you? I'll try her again. | trying to stay calm | out |
| knock_you | YOU | Three knocks. Then something brushed against the other side. | whispered | out |
| door_alka | ALKA | You're late. | close, raspy, from inside | ghost |
| foyer_dad | DAD | I'll wait by the car, beta. Find her. And come straight back. | from the doorway, softer | out |
| slam_you | YOU | No, no, no… the door. | panicked whisper | in |
| photo_you | YOU | That's Aunt Alka. But the child beside her… is wearing what I'm wearing now. | slow realisation | in |
| radio_static_dad | DAD | Alka? It's us. We're at the farmhouse. | through heavy static | radio |
| radio_whisper | ALKA | Don't open the back room… it remembers the year we came. | whisper through static | radio |
| ledger_you | YOU | Sixteen May, twenty sixteen. "The back room is locked. The code is the year this house was born." | reading slowly | in |
| name_whisper | ALKA | Beta… | single breathy whisper, behind | whisper |
| lock_wrong | YOU | Wrong… think. Where did I see a year? | frustrated whisper | in |
| lock_open_you | YOU | It opened. | barely audible | in |
| mum_call | MUM | Beta… come here… | from inside the back room, too calm | ghost |
| room_you | YOU | Mum? …Mum's in the car. | terrified realisation | in |
| window_you | YOU | I can still see the headlights. There's nobody in the car. | shaking | in |
| note_alka | ALKA | If you come back after dark, don't let it see you in the glass. | — (the ledger's old line, kept for the optional read) | ghost |
| late_behind | ALKA | You're late. | right behind your ear, the final scare | ghost |
| watcher_breath | WATCHER | (wet, ragged breathing, 4 s) | — | whisper |
| watcher_pass | WATCHER | (whispering nonsense as she walks past, 4 s) | — | whisper |
| watcher_scream | WATCHER | (jumpscare scream, 1.2 s) | — | ghost |
| child_giggle | CHILD | (giggle, 1.5 s) | distant | distant |
| gameover_alka | ALKA | She found you. | flat, close | ghost |
| letter_1 | ALKA | Dear ones. Another year, another letter you will never answer. The house is quiet. She is not. | letter read aloud; warm but tired old woman | letter |
| letter_2 | ALKA | I keep her company, so she doesn't go looking. She likes the radio. She likes the children's songs. | letter read aloud; warm but tired | letter |
| letter_3 | ALKA | If you're reading this, I couldn't keep her waiting. Don't let her see you in the glass. | letter read aloud; warm, afraid underneath | letter |
| alka_hum | ALKA | (humming the radio lullaby from another room, ~9.5 s) | from a room you can't reach; the same melody as car_radio_hum | room |
| alka_call_far | ALKA | Beta? Is that you? | distant, upstairs, sweet; maybe not her (slightly wrong) | far_wrong |
| you_who | YOU | Who's there? | whispered, breathy | in |
| you_saw | YOU | Did something just… move? | whispered, breathy | in |
| you_aunt | YOU | Aunt Alka? | whispered, breathy | in |
| you_nothing | YOU | …Nothing. There's nothing there. | whispered, breathy, relieved and unsure | in |
| you_chai | YOU | Still warm. Someone was just here. | whispered, breathy | in |
| you_shawl | YOU | Wasn't that on the chair? | whispered, breathy | in |
| you_letters | YOU | Her handwriting. All of them… the same hand. | whispered, breathy | in |
| you_behind | YOU | Don't turn around. Don't turn around. | whispered, breathy, frozen | in |
| watcher_hum_close | WATCHER | (very close breathy hum, 3 s) | at your ear; Alka's hum, wrong | whisper |
| watcher_laugh_soft | WATCHER | (soft broken female laugh, 2 s) | close, behind-left | whisper |
| ending_letters | ALKA | You read them all. Then you know why I stayed. | end card, hidden line (all 3 letters found) | ghost |

Subtitles: the game shows `speaker + line` exactly as written above (sound-only lines show nothing).

## 7. Ownership (to avoid edit collisions)

| Area | Owner |
|---|---|
| `game/src/**` (gameplay, UI, director, Watcher logic, puzzles, audio playback, animation playback) | gameplay agent |
| `blender/scenes/characters_*.py`, `blender/mh.py`, new `blender/scenes/watcher.py` | animation agent |
| new `blender/scenes/props.py` | props agent |
| `blender/vo/**` (generator), `game/assets/audio/vo/**` | voice agent |
| integration, APK, QA | lead |
