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

## 2. The Watcher (lives)

- **Presence events:** scripted ones (radio, third wrong code, one random after the photo in the foyer or corridor), plus a random one every 45–80 s while inside after the front door slams (at most 4 per run). None during dialogue lock-in or the reveal.
- **Warning (2.6 s), what the player senses:**
  - lanterns flicker and dim;
  - heartbeat thuds start;
  - her wet, ragged breathing comes from one side (stereo);
  - the screen vignette pulses;
  - a soft pulsing **"CLOSE YOUR EYES"** icon (an eye glyph) appears and pulses above USE.
- **Survive:** **hold** the eye button (or hold `C` / Space on desktop) before the warning ends, and keep holding for ~3.5 s.
  - The screen goes black and you hear her walk past, whispering, with a cold breath at the close point.
  - Let go early and she is still there: you have 0.5 s to close again.
- **Caught:**
  - **jumpscare:** a full-screen lunge of her face (model close-up), a scream sting and a camera shake;
  - then the screen cuts to black, the "You're late." whisper plays, and you **lose a life**.
- **Lives:** shown as **3 brass diya (oil lamp) icons** in the HUD next to the milestone ticks; a lost life snuffs one out.
  - Losing a life respawns you at the last ◆ checkpoint with puzzle state kept.
  - **0 lives = GAME OVER** screen: "She found you." Options: *Try again* (restart chapter) or *Main menu*.
- **Visual:** a pale, too-thin woman in a grey-white wet saree with long black wet hair over her face. She stands in a doorway, at the end of the corridor, or behind the player during the warning. During close-eyes she walks past and is gone. Only visible during events.

## 3. Scare director (unexpected but fair)

The director is a small timeline that fires **unexpected sounds and micro-events**, not tied to the player's input:

- door creaks;
- a knock from inside a wall;
- the front door slam;
- footsteps above;
- a whisper of your name panned 120–180° behind you;
- a child giggle;
- the clock chiming 13 times;
- a ceiling-dust puff;
- the lantern guttering;
- something running past the end of the corridor (a 0.3 s silhouette);
- the photo change.

**Rules:**
- Cooldown of at least 12 s between scares.
- Never during voiced dialogue.
- Puzzle UIs raise the scare chance: the jumpscare budget is spent mostly **while solving puzzles** (radio, lock), as the client asked.
- Every scare is skippable by accessibility: Settings gets a **"Jumpscares"** on/off toggle; off still plays the sounds but without full-screen flashes.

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

Subtitles: the game shows `speaker + line` exactly as written above (sound-only lines show nothing).

## 7. Ownership (to avoid edit collisions)

| Area | Owner |
|---|---|
| `game/src/**` (gameplay, UI, director, Watcher logic, puzzles, audio playback, animation playback) | gameplay agent |
| `blender/scenes/characters_*.py`, `blender/mh.py`, new `blender/scenes/watcher.py` | animation agent |
| new `blender/scenes/props.py` | props agent |
| `blender/vo/**` (generator), `game/assets/audio/vo/**` | voice agent |
| integration, APK, QA | lead |
