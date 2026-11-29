# v7 foley (SFX)

All files are in `game/assets/audio/sfx/` and listed in `index.json` (same format as before). They are mono 96 kbps mp3 at 44.1 kHz.
The one stereo file is `car_rain_roof_loop` (128 kbps). Sources and licences are in `blender/vo/CREDITS.md` (SFX v7 section).
The build is reproducible from the scratchpad scripts (`tools/build.py`, `lib.py`). Raw libraries are not in git.

**Levels.** One-shots are normalised so their loudest 50 ms RMS is about -14 dBFS, and no peak goes above -3 dBFS.
Quieter-by-design sounds sit at -16 to -18: bhootni steps and breath, cloth, pages, keys, hesitant knock. Loops sit at -20 to -26 dB RMS.
Suggested starting gains in `sfx()`/`sample()`: player footsteps 0.35-0.5, Dad 0.5, bhootni steps 0.4-0.7 (positional), thunder 0.8, loops 0.5-0.8.

**Variants.** Pick a random index each time and never repeat the previous one, e.g. `step_gravel_${1+rand(6)}`.
Add a little rate jitter (playbackRate 0.94-1.06) so repetition is not noticeable. The `sample(name,o,out,rate)` helper already takes `rate`.

**Loops.** Loops are crossfaded at the seam. MP3 encoder padding can still leave a gap of a few ms when looping with `AudioBufferSourceNode.loop`.
If that is audible, set `loopStart≈0.03` and `loopEnd=duration-0.03`.

**Replaced (same id, now real recordings):** `wall_knock`, `door_creak`, `lock_rattle`, `phone_ring_inside`.
`door_knock` is new and is picked up automatically by the existing ALIAS `knock→door_knock`.
The same goes for `key_pickup` (key), `chain_rattle` (chain), `padlock_unlock` (unlock), `gate_creak` (gate), `lock_wheel` (wheel) and `floor_creak` (creak, after `door_creak`).

| id | description | suggested trigger | loop? | variants | dur (s) |
|---|---|---|---|---|---|
| **FRONT DOOR** | | | | | |
| `door_knock` | 3 firm knuckle knocks on a heavy old wooden front door, the loose door/handle rattling in its frame (porch perspective) | Front door: player knocks (replaces procedural `knock`, alias already maps knock->door_knock) | no | 1 | 0.78 |
| `door_knock_hesitant` | Hesitant 2 soft knocks on the same front door, faint rattle | Front door: second/unsure knock after no answer | no | 1 | 0.81 |
| `door_knock_inside` | The Watcher's answering knock from INSIDE the front door: 3 slow, low, muffled knocks with a faint frame rattle | Front door: a beat after the player knocks and the house should not answer | no | 1 | 2.76 |
| `door_handle_rattle` | Old door handle jiggled/turned against a locked latch | Front door / back-room door: player tries a locked handle | no | 1 | 0.55 |
| **FOOTSTEPS** | | | | | |
| `step_road_1…5` | Shoe on wet asphalt road | Player footstep, surface=road (outdoor, dry mix for rain bed) | no | 5 | 0.10-0.11 |
| `step_gravel_1…6` | Shoe crunching on loose gravel | Player footstep, surface=gravel (driveway, gate path) | no | 6 | 0.31-0.46 |
| `step_grass_mud_1…5` | Squelchy step in wet grass and mud | Player footstep, surface=grass_mud (yard, verge in the rain) | no | 5 | 0.26-0.39 |
| `step_stone_1…5` | Hard shoe on stone slab path | Player footstep, surface=stone (garden path) | no | 5 | 0.25-0.30 |
| `step_wood_veranda_1…5` | Shoe on hollow wooden veranda boards (outdoor) | Player footstep, surface=wood_veranda | no | 5 | 0.18-0.19 |
| `step_wood_floor_1…6` | Shoe on old wooden floorboards inside the house | Player footstep, surface=wood_floor (indoor) | no | 6 | 0.41-0.57 |
| `step_tile_1…5` | Shoe on hard tiled floor (kitchen/bathroom) | Player footstep, surface=tile (indoor) | no | 5 | 0.59-0.68 |
| **CHARACTERS** | | | | | |
| `dad_step_1…5` | Dad's leather shoes on the wooden floor (heavier, slower) | Dad walking indoors (one per step, ~0.6 s apart) | no | 5 | 0.46-0.61 |
| **BHOOTNI** | | | | | |
| `bhootni_step_1…5` | Bare foot slapping softly on wooden floorboards | Bhootni (Watcher) roaming; play slowly (0.7-1.1 s apart) and positionally | no | 5 | 0.45-0.55 |
| `bhootni_breath` | One slow, wet, female breath cycle (long inhale, pause, low exhale) close to the ear | Bhootni nearby/hiding; can be re-triggered every ~6 s while she is close | no | 1 | 3.93 |
| `wall_knock` *(replaced)* | Three knuckle knocks from INSIDE the wall (muffled, woody) | Existing wallknock cue (replaces the procedural version, same id) | no | 1 | 1.51 |
| `bhootni_knock_wall_1…3` | Two slow muffled knuckle knocks inside the wall | Bhootni moving inside the walls | no | 3 | 1.19-2.05 |
| `floor_creak_1…5` | Old floorboard creaking under weight | Someone (bhootni/Dad) shifting weight nearby; random house settling | no | 5 | 0.84-1.08 |
| `cloth_rustle_1…4` | Soft cloth/sari rustle | Bhootni moving close by / brushing past | no | 4 | 0.50-0.78 |
| **CAR** | | | | | |
| `car_door_open` | Car door handle pulled and latch released | Getting out of the car | no | 1 | 0.72 |
| `car_door_close` | Car door shut, solid thunk | Closing the car door | no | 1 | 0.49 |
| `car_engine_stop` | Idling car engine switched off, dies down to silence | Dad turns the engine off on arrival | no | 1 | 3.40 |
| `car_wiper_loop` | Slow squeaky windscreen wipers, heard from inside the car (seamless loop) | Loop while in the car in rain | yes | 1 | 8.16 |
| `car_rain_roof_loop` | Rain drumming on the car roof, stereo bed (seamless loop) | Loop while inside the parked/driving car | yes | 1 | 13.90 |
| **GATE** | | | | | |
| `chain_rattle` | Heavy gate chain rattled and dropped against the iron gate | Gate: player shakes / pulls the chain | no | 1 | 1.70 |
| `padlock_unlock` | Old padlock: key in, stiff turn, shackle snaps open, chain slides | Gate: unlocking with the key (alias unlock->padlock_unlock) | no | 1 | 2.57 |
| `gate_creak` | Rusty iron gate swinging open on screeching hinges | Gate opens (alias gate->gate_creak) | no | 1 | 4.50 |
| **POST BOX** | | | | | |
| `postbox_lid_open` | Rusty metal post-box flap lifted (small squeak + tick) | Post box: opening the lid | no | 1 | 0.61 |
| `postbox_lid_close` | Metal post-box lid dropping shut with a tinny clank | Post box: lid falls shut | no | 1 | 0.43 |
| **OBJECTS** | | | | | |
| `key_pickup` | Bunch of keys scooped up, short jingle | Picking up a key (alias key->key_pickup) | no | 1 | 0.42 |
| `key_jingle` | Keys jingling in hand / pocket | Carrying or fumbling keys | no | 1 | 1.20 |
| `photo_pickup` | Framed photo lifted off a shelf: light wooden slide, faint glass tick | Photo frame picked up | no | 1 | 0.46 |
| `photo_setdown` | Framed photo set back down on wood, faint glass rattle | Photo frame put down | no | 1 | 0.48 |
| `radio_knob` | Old radio dial knob turned: a few gritty detent clicks | Turning the radio tuning knob | no | 1 | 0.91 |
| `radio_power_on` | Chunky power switch click (radio on) | Radio power on (play before radio_static_loop) | no | 1 | 0.33 |
| `radio_power_off` | Chunky power switch click (radio off) | Radio power off | no | 1 | 0.34 |
| `ledger_page_1…4` | Dry ledger page turned | Ledger: page turn (rotate variants) | no | 4 | 0.42-0.87 |
| `lock_wheel` | Wooden combination-lock wheel: one detent click | Lock puzzle: wheel turned one step (alias wheel->lock_wheel) | no | 1 | 0.33 |
| `lock_wheel_2` | Wooden lock wheel click, variant | Lock puzzle: alternate click | no | 1 | 0.34 |
| `lock_wheel_3` | Wooden lock wheel click, variant | Lock puzzle: alternate click | no | 1 | 0.33 |
| `lock_wheel_open` | Wooden lock gives: last click, then the hasp thunks open | Lock puzzle solved | no | 1 | 0.84 |
| `backroom_door_handle` | Old brass handle turned, latch clicks back | Back-room door: handle used | no | 1 | 1.09 |
| `backroom_door_creak` | Heavy wooden door creaking slowly open | Back-room door swings open | no | 1 | 2.09 |
| `door_creak` *(replaced)* | Old wooden door: latch, then a long low creak open | Existing door_creak cue (replaces procedural; also alias creak) | no | 1 | 4.62 |
| `mirror_cloth_pull` | Dust sheet whipped off the mirror: grab, fast swish, cloth settling | Cloth pulled from the mirror | no | 1 | 1.57 |
| `lock_rattle` *(replaced)* | Old padlock/latch rattled on a wooden door | Existing lockrattle cue (replaces procedural, same id) | no | 1 | 1.22 |
| **HOUSE** | | | | | |
| `window_rattle_1…2` | Loose window pane rattling in its wooden frame as a gust hits | House: wind gust against a window (pair with wind_gust_*) | no | 2 | 2.15-2.94 |
| `thunder_1…3` | Close thunder: sharp crack and rolling rumble | Weather: random thunder (rotate variants; muffle indoors) | no | 3 | 4.25-9.11 |
| `wind_gust_1…3` | Strong wind gust swelling and passing | Weather: gust (outdoors; LP-filter indoors) | no | 3 | 4.00-6.40 |
| **ALKA** | | | | | |
| `rocking_chair_loop` | Empty wooden rocking chair rocking: forward/back creaks + rocker taps, 1.7 s cycle (seamless loop) | Alka's room: chair rocking on its own; fade in/out | yes | 1 | 6.80 |
| `chai_cup_clink` | Steel/porcelain chai cup set down on its saucer | Alka trace: a cup put down somewhere in the house | no | 1 | 0.85 |
| `chai_spoon_stir` | Spoon stirring and tapping inside a cup | Alka trace: someone stirring chai | no | 1 | 2.42 |
| `chai_steam_hiss` | Soft steady steam hiss from a hot kettle/cup (seamless loop) | Alka trace: freshly made chai still steaming (loop quietly near the cup) | yes | 1 | 2.15 |
| `landline_ring` | Old bell landline: Indian double ring "trring-trring" x3 | Alka trace: the old landline rings in an empty room | no | 1 | 9.03 |
| `phone_ring_inside` *(replaced)* | The same bell phone ringing behind a closed door (muffled) | Existing ringinside cue (replaces procedural, same id) | no | 1 | 9.32 |

## Listening reel

The reel is `blender/out/previews/foley_v7.mp3` (about 91 s, mono). A double high beep marks a new group and a single low beep marks the next sound.
Long sounds are cut to about 0.85 s in the reel and footsteps to 0.32 s. Knock sounds play in full.

| t (s) | id |
|---|---|
| 0.21 | `door_knock` |
| 1.23 | `door_knock_hesitant` |
| 2.29 | `door_knock_inside` |
| 5.29 | `door_handle_rattle` |
| 6.17 | `step_road_1` |
| 6.51 | `step_road_2` |
| 6.86 | `step_road_3` |
| 7.21 | `step_road_4` |
| 7.56 | `step_road_5` |
| 7.92 | `step_gravel_1` |
| 8.49 | `step_gravel_2` |
| 9.05 | `step_gravel_3` |
| 9.61 | `step_gravel_4` |
| 10.18 | `step_gravel_5` |
| 10.74 | `step_gravel_6` |
| 11.31 | `step_grass_mud_1` |
| 11.87 | `step_grass_mud_2` |
| 12.38 | `step_grass_mud_3` |
| 12.88 | `step_grass_mud_4` |
| 13.45 | `step_grass_mud_5` |
| 14.01 | `step_stone_1` |
| 14.56 | `step_stone_2` |
| 15.05 | `step_stone_3` |
| 15.6 | `step_stone_4` |
| 16.14 | `step_stone_5` |
| 16.69 | `step_wood_veranda_1` |
| 17.12 | `step_wood_veranda_2` |
| 17.56 | `step_wood_veranda_3` |
| 17.99 | `step_wood_veranda_4` |
| 18.42 | `step_wood_veranda_5` |
| 18.86 | `step_wood_floor_1` |
| 19.43 | `step_wood_floor_2` |
| 19.99 | `step_wood_floor_3` |
| 20.56 | `step_wood_floor_4` |
| 21.12 | `step_wood_floor_5` |
| 21.69 | `step_wood_floor_6` |
| 22.25 | `step_tile_1` |
| 22.82 | `step_tile_2` |
| 23.38 | `step_tile_3` |
| 23.95 | `step_tile_4` |
| 24.51 | `step_tile_5` |
| 25.16 | `dad_step_1` |
| 25.73 | `dad_step_2` |
| 26.29 | `dad_step_3` |
| 26.86 | `dad_step_4` |
| 27.42 | `dad_step_5` |
| 28.07 | `bhootni_step_1` |
| 28.64 | `bhootni_step_2` |
| 29.2 | `bhootni_step_3` |
| 29.77 | `bhootni_step_4` |
| 30.33 | `bhootni_step_5` |
| 30.9 | `bhootni_breath` |
| 31.99 | `wall_knock` |
| 33.74 | `bhootni_knock_wall_1` |
| 35.18 | `bhootni_knock_wall_2` |
| 37.08 | `bhootni_knock_wall_3` |
| 39.37 | `floor_creak_1` |
| 40.47 | `floor_creak_2` |
| 41.55 | `floor_creak_3` |
| 42.63 | `floor_creak_4` |
| 43.73 | `floor_creak_5` |
| 44.82 | `cloth_rustle_1` |
| 45.85 | `cloth_rustle_2` |
| 46.68 | `cloth_rustle_3` |
| 47.56 | `cloth_rustle_4` |
| 48.39 | `car_door_open` |
| 49.36 | `car_door_close` |
| 50.09 | `car_engine_stop` |
| 51.19 | `car_wiper_loop` |
| 52.28 | `car_rain_roof_loop` |
| 53.46 | `chain_rattle` |
| 54.56 | `padlock_unlock` |
| 55.65 | `gate_creak` |
| 56.83 | `postbox_lid_open` |
| 57.69 | `postbox_lid_close` |
| 58.45 | `key_pickup` |
| 59.12 | `key_jingle` |
| 60.22 | `photo_pickup` |
| 60.93 | `photo_setdown` |
| 61.66 | `radio_knob` |
| 62.75 | `radio_power_on` |
| 63.33 | `radio_power_off` |
| 63.91 | `ledger_page_1` |
| 65.0 | `ledger_page_2` |
| 65.86 | `ledger_page_3` |
| 66.95 | `ledger_page_4` |
| 67.62 | `lock_wheel` |
| 68.19 | `lock_wheel_2` |
| 68.77 | `lock_wheel_3` |
| 69.35 | `lock_wheel_open` |
| 70.44 | `backroom_door_handle` |
| 71.53 | `backroom_door_creak` |
| 72.63 | `door_creak` |
| 73.72 | `mirror_cloth_pull` |
| 74.82 | `lock_rattle` |
| 76.0 | `window_rattle_1` |
| 77.09 | `window_rattle_2` |
| 78.19 | `thunder_1` |
| 79.28 | `thunder_2` |
| 80.38 | `thunder_3` |
| 81.47 | `wind_gust_1` |
| 82.57 | `wind_gust_2` |
| 83.66 | `wind_gust_3` |
| 84.84 | `rocking_chair_loop` |
| 85.94 | `chai_cup_clink` |
| 87.03 | `chai_spoon_stir` |
| 88.13 | `chai_steam_hiss` |
| 89.22 | `landline_ring` |
| 90.32 | `phone_ring_inside` |
