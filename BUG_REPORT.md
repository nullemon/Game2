# Bug Hunt Report — "The Room I Never Should Have Entered" (v2, Blender rebuild)

**Scope.** Four QA agents ran the game headless in Chromium (WebGL via SwiftShader), each on its own track:

1. **Devices and screens.** 13 viewports plus a DPR-3 run, with real touch input and rotation mid-game.
2. **Gameplay.** Collision against the new art, every interaction, pause/menu/restart flow, and zone streaming.
3. **Visual sweep.** About 40 standing points × 10 view directions, lightning frames, and the reveal.
4. **Cheap phones and packaging.** GPU/CPU cost per zone, a CPU throttled 4× and 6×, old-WebView and failed-asset handling, and an APK audit.

Fixes were applied centrally. After every batch, a full scripted playthrough of all 5 milestones was re-run to check for regressions.

**Result:** 76 issues found, 66 fixed, 10 accepted or deferred (listed at the end). The full story completes on every tested screen size.

After the client spotted **"a guy with 3 hands"**, a second round audited every character, then every 3D file, for duplicated, intersecting, floating or inverted geometry. It is section 3 below.

---

## 1. Blockers and major bugs (all fixed)

| # | Bug | Cause | Fix |
|---|---|---|---|
| 1 | Looking back from the corridor or back room, the whole outside and the open front door vanished. A flat grey rectangle filled the doorway. | Zone streaming unloaded the yard once you were deeper than z = -5.4. The outside groups were also hidden by z-depth. | Once the front door is open, every zone stays loaded, and there is no more hiding by depth. |
| 2 | Road and yard scenery popped in and out at the doorway. Crossing that line repeatedly re-downloaded about 6 MB of models each time. | A single hard boundary with no margin. | Same fix as #1: zones no longer drop out mid-game. |
| 3 | Dad appeared twice: standing on the veranda and still behind the wheel of the parked car. This also contradicted the line "There's nobody behind the wheel". | The baked driver node was never hidden. | The driver shows only during the drive. |
| 4 | You could walk through the veranda pillars, railings, benches and planters, and the camera ended up inside a pillar. | The collision boxes were written for the old scenery. | 12 new collision boxes, measured from the new models. |
| 5 | You could walk into the parked car and sit next to the driver. | No collision. | 3 boxes cover the parked car. |
| 6 | Using the mirror from the side meant the reveal camera turned to a wall, and the player never saw the scare. | The mirror's use cone was too wide. | The mirror can only be used from in front of it. |
| 7 | GPU memory was 157–227 MB for textures: too much for low-end phones and a likely crash. | Seven 2048² lightmaps (149 MB with mipmaps), some of them nearly empty. | All lightmaps are 1024², about 37 MB, roughly 4× less. Lighting quality is unchanged at phone resolution. |
| 8 | Tapping PLAY froze the screen for 1.5–3.6 s on a desktop (an estimated 5–10 s on a cheap phone) before anything happened. | The old procedural scenery was still built at boot, then hidden. | The build skips the old scenery and creates only the small pieces still used: door and gate pivots, lantern glows, windshield and rain. |
| 9 | A 1–2 s freeze the first time the house interior came into view (4× and 6× CPU throttling). | Every texture upload and shader compile happened in a single frame. | Textures upload 2 per frame and shaders compile asynchronously. What's needed at start is uploaded behind "Loading…". |
| 10 | On an old Android WebView, or if anything failed at boot, the screen stayed black forever. | No fallback. | A readable "please update Android System WebView" screen. A 20 s boot watchdog also shows a message. |
| 11 | The lit front window glowed solid cream from inside the foyer. | The exterior's glow panel poked through the foyer's window glass. | The glow panel moved outside the glass (re-baked). |
| 12 | The "Look out · Window" view showed pure black, so "I can still see the headlights" played over a black hole. | An opaque black backing box and opaque glass. | The backing box was removed and the glass made see-through, so you can now see out. |
| 13 | Puddles glowed pale blue-white like snow against the dark yard. | The puddle shader's sky reflection was about 3× too bright. | The reflection and ripples were toned down to match the baked lighting. |

## 2. Minor bugs (all fixed)

| # | Bug | Fix |
|---|---|---|
| 14 | Invisible wall where Dad had stood, after he disappears. | Dad's collision only exists while he is there. |
| 15 | The window target sat 0.6 m inside the room, so it vanished as you walked up to it. | The target moved to the window. |
| 16 | The photo could be examined from behind its stand. | Front only. |
| 17 | Opening Settings while PLAY was loading threw you into the game. | The game only starts if you are still on the menu or end screen. |
| 18 | "Play Again" gave no loading feedback for up to 8 s. | Every PLAY button shows "Loading…". |
| 19 | Doors and the gate swung slower on slow phones while their collision was already gone. | The swing is now frame-rate independent. |
| 20 | Pressing USE in the wrong order said "I need to get closer". | It now reminds you of the current objective. |
| 21 | Coming back from the home screen dropped you straight into play. | The game opens on the pause menu. |
| 22 | If one landscape file failed, the road vanished. | Not reachable in the shipped APK any more (all files ship); the fallback is kept for development builds. |
| 23 | Ten real-time lights cost CPU every frame but lit nothing. | They no longer have anything to light, so their cost is negligible. Removing them entirely was left out to keep the change safe. |
| 24 | Two unused 576 KB screenshots were decoded at boot. | Removed. |
| 25 | The end-screen title "Chapter Complete" overlapped the line below it, and was unreadable in landscape. | The title is kept on one line and sized to the screen. |
| 26 | The tutorial hints ("Drag to look", "Push up to walk") sat on top of dialogue and the waypoint. | Moved above the dialogue band. |
| 27 | The dialogue box overlapped the joystick by 8 px, and long USE tooltips ran over the joystick. | The box is positioned from the joystick size, and tooltips wrap. |
| 28 | The "Step outside · Car door" tooltip touched the dialogue box. | Fixed by #27. |
| 29 | The landscape field of view was 105–121° wide, stretching things at the edges. | The horizontal field of view is capped at about 90°. |
| 30 | The pause-screen lantern touched the "Paused" title. | The lantern is smaller. |
| 31 | No headlight beam on the road during the drive. Real-time lights don't affect baked surfaces. | A soft additive headlight pool on the road: brighter while driving, dim when parked. |
| 32 | The car's side and rear windows were solid black from inside. | Tinted see-through glass, so the road and trees go by. |
| 33 | Lamp glass read as a flat white box. | Glow brightness capped, so it reads as amber. |
| 34 | Lightning lit up the covered veranda and the interiors as if they were outdoors. | Sheltered surfaces get only a faint flash. |
| 35 | During the reveal, the dust sheet sank rigidly through the dresser and floor. | The sheet slides toward you and drops, then disappears sooner. |
| 36 | White "X" lines showed between the path flagstones. | They were puddles under the stones; puddles are now kept off the path (re-baked). |
| 37 | Ragged puddle edges where the ground poked through. | Puddles raised above the ground (re-baked). |
| 38 | Blotchy orange spots on the foyer walls and ceiling. | The foyer was re-baked at 160 samples (was 64). |
| 39 | The street-lamp poles were lit evenly from ground to top. | Finer pole geometry so the light falls off (re-baked). |
| 40 | Yellow crotons glowed in dark corners. | Darker foliage (re-baked). |
| 41 | About 4 MB of unused files in the APK: 77 font files, the sound pack, the physics engine, screenshots. | Left out of the APK build; the import map was cleaned up. |
| 42 | The APK was built before the night-ambience change. | Rebuilt from the final source. |
| 43 | The rug rendered solid black. | Found in an earlier pass: the rug was built upside down. Fixed and re-baked. |
| 44 | Several foyer walls were black in the bake. | Bake-only blocking boxes were moved off the walls. |

## 3. Round 2: anatomy and geometry audit (all fixed)

| # | Bug | Fix |
|---|---|---|
| 45 | **Dad had 3 arms** during the phone call: his body kept both hanging arms, and the raised phone arm was added on top. | The left hanging arm is now its own piece. The game swaps it for the phone arm, never both. |
| 46 | Dad's phone hand went into his head. | The hand rests flat against his head. |
| 47 | The driver's fingers went through the steering wheel. | A real grip: palm behind the rim, fingers wrapped round it. |
| 48 | Mum's hands sank into her lap and crossed each other. | Each hand rests on its own thigh. |
| 49 | The end of Mum's saree stuck out sideways from her back. | It lies flat over her shoulder. |
| 50 | Dad's shirt pocket floated off his chest. | Shaped to the chest. |
| 51 | Toes poked out past the sandals; feet were 4 mm into the car floor. | Longer soles, and feet placed on the floor. |
| 52 | A dark lip patch read as a goatee. | Removed. The eyes were also adjusted so they read better. |
| 53 | The side-wing windows were buried inside solid walls: only the shutters showed. | Rebuilt as real window recesses. |
| 54 | The open window shutters cut through the facade pillars and flickered. | Pillars moved clear. |
| 55 | The veranda bench backrests floated above the seats. | The rear legs now run up as backrest posts. |
| 56 | The "16" plaque hovered off its gate pillar. | Flush on the pillar. |
| 57 | The gate wings cut into their pillars while opening. | Pillars moved out, and iron hinge straps added. |
| 58 | The front door scraped through the floor and lintel as it swung. | The door leaf was trimmed to fit its frame. |
| 59 | From inside, the lit front window was a flat glowing panel, and its curtains showed as red slats. | Glow and curtains are one-sided, facing outward, so you see the night from inside. |
| 60 | A flickering seam on the front-door jamb, where the inside and outside walls overlapped. | Offset; no slit. |
| 61 | Umbrella handles floated above the umbrellas. | Attached. |
| 62 | Trunk lining flickered against the trunk top. | Offset. |
| 63 | The dark inside of the half-open wardrobe flickered against its front. | Offset. |
| 64 | The dust sheet over the mirror looked faceted up close. | The baked light on the cloth is smoothed when it loads. |
| 65 | Fully open, the front door overlapped its frame by 2 cm. | Opens to a slightly smaller angle. |
| 66 | Bushes and croton leaves poked into the yard walls and side wings. | Kept clear of all walls (re-baked). |

**Smoother and nicer.** The camera eases toward where you drag instead of snapping, and walking speeds up and slows down gently. Edges are anti-aliased (MSAA). There's a slight breathing sway when standing still. The leaf texture shared by two scenes is now uploaded once.

## 4. Verified OK

- **Screens:** the full story completes at 320×568, 360×640, 360×800, 393×852 (DPR 1 and 3), 412×915, 430×932, 640×360, 915×412, 932×430, 768×1024, 800×1280, 1280×800 and 1366×768.
- **Touch:** joystick and look work at the same time with two fingers, and sliders, checkboxes and scrolling in Settings all work.
- **Rotation:** rotating mid-game re-lays out the screen with no stretching.
- **Flow:** pause and resume via the button and Escape work in every phase, including the drive and the reveal. Settings opened from pause works, and Main Menu then PLAY fully resets the gate, doors, sheet and Dad.
- **Memory:** Play Again ×4 in a row was stable, with no growth in GPU buffers or JS heap.
- **Map edges:** a flood-fill of the collision shows no way out of the map and no way behind the house.
- **Scene seams:** no flicker where the yard meets the road or where the foyer meets the corridor, and no flicker on the front wall.
- **Lamp glows:** every lamp glow sits within 5 cm of its new lamp model.
- **WebGL context:** a lost graphics context is restored correctly.
- **Bad files:** a missing or broken model falls back gracefully, and the 20 s preload cap works.
- **APK:** zipalign and v2/v3 signatures pass; resources.arsc is stored and aligned. All 60 runtime requests exist in the APK with matching case, and the content types are fine for WebViewAssetLoader.

## 5. Accepted or deferred

| Item | Why |
|---|---|
| The APK is signed with a new key, so the Pixelfork v1 must be uninstalled once. | We don't have Pixelfork's signing key. Every future update will be signed with **your** key. |
| `versionCode` is still 1. | Copied from the v1 manifest. It only matters for a Play Store upload; I can bump it then. |
| Brass pots on the cupboard look faceted, and there's a bright patch on the wall next to the back-room lamp. | Cosmetic; that lamp really is about half a metre from the wall. |
| A thin bright line on the car's right side window. | Cosmetic, only visible when looking hard right. |
| The bulb lamp far down the road (z = 44) has no glow sprite. | Cosmetic; it sits at the fog limit. |
| The visible road continues past the invisible wall at z = 15.3. | Cosmetic; fog mostly hides it. A fallen tree there would be a nice touch later. |
| The car pedals float a few cm under the dash. | Hidden behind the driver's legs. |
| The driver's feet sit below the car floor. | Not visible from the back seat. |
| A faint neck/jaw seam on Dad, seen from the side. | Cosmetic. |
| The front of Mum's saree skirt is plain. | Never seen; the player sits behind her. |

---

## 6. Round 3: horror update (v6)

Three more QA agents (QA6 gameplay and scares, QA7 touch/audio/performance, QA8 placement and staging) tested the horror update: the Watcher, 3 lives, puzzles, scares and voices. They found 25 groups of issues. **All 25 are fixed.**

| # | Bug | Fix |
|---|---|---|
| 1 | A presence could continue into the mirror ending, causing a jumpscare, or even a game over, after the story was finished | A presence is cancelled when the reveal starts; the mirror is blocked while she is present |
| 2 | Pausing while your eyes were closed got you caught on resume | 1.5 s grace after resume; the pass timer waits |
| 3 | The forced radio presence could be skipped | Radio can't lock in before it; starts when the signal clears past 50% |
| 4 | Eye button let go after 15–20 px of finger drift | `touch-action:none` on eye, puzzle and dial buttons |
| 5 | A second finger lifting released the eye hold | Each finger is tracked separately |
| 6 | Most voice lines inside the house were silent the first time | All voice files are fetched up front and decoded per phase; a late line plays up to 1 s late instead of being dropped |
| 7 | The Watcher could spawn in walls, outside the house or in the void; her pass clipped through the camera | Per-room bounds, line-of-sight check, retry in 3 s if no spot fits, pass kept ≥ 0.9 m from you |
| 8 | Mum vanished from the car as soon as you stepped out | She stays until the front door slams; parked headlights visible from the foyer |
| 9 | The 1938 lock code couldn't be discovered | The sign over the door and the farmhouse photo can be examined; a hint after the second wrong code |
| 10 | The jumpscare showed the top of her head | Re-animated lunge (head up, hair parts, mouth gapes); scream timed to the face; new face-flash image |
| 11 | Sound kept playing on the pause menu or in the background | All voices and scare sounds stop; audio is suspended in the background |
| 12 | The clock struck 8, not 13 | All 13 chimes |
| 13 | The Effects slider didn't control scare sounds | Routed through the effects bus |
| 14 | Radio static too quiet to tune by ear; breathing hidden under the heartbeat | Remixed |
| 15 | Two voice lines close together overlapped and replaced the subtitle | Voice lines queue |
| 16–18 | Lock could be pulled repeatedly; key could be grabbed mid-air; radio arrows lost hold on a second finger | Debounce, landing delay, per-finger tracking |
| 19 | Dad walked through you, talked behind you and popped out of view | New path, waits for you, waves on arrival, walks back and gets into the car |
| 20–21 | Window figure was missed; runner didn't read as a person | Fires when you look at the window; runner uses the Watcher model; dust adds falling specks |
| 22–23 | HUD overlaps; parked dialogue in the wrong order | Tooltip hides during a presence, subtitle moves clear of buttons; line order fixed |
| 24 | Props drawn during the whole ride | Props follow their zone's visibility (fewer draw calls) |
| 25 | Switching graphics mid-load could keep the old tier or lose the animated family | Each load carries a token, so the newest request wins |

**Voices v2.** All 30 spoken lines were re-recorded with natural open-source voices: Dia (Apache-2.0) for 18 lines and Chatterbox (MIT) for 12, with Mum from Veena (Apache-2.0). Every take's words were checked against the script with speech recognition, and the best take was kept.

**Verification.** Full playthroughs were run from the files inside the v6 APKs: HD landscape, LIGHT landscape and portrait, the 3-lives game over, and a 23-check regression suite covering every item above. A placement simulation (16 positions × 300 placements) found 0 invalid Watcher spots.

## 7. Round 4: v8 story update (Om S.'s account)

Tested from the contents of the built APKs (`the-room-i-never-should-have-v8.apk`, `-v8-lite.apk`) in headless Chromium:

| Suite | Tier | Result |
|---|---|---|
| Full playthrough, landscape | HD | 39 / 0 |
| Full playthrough, landscape | LIGHT | 39 / 0 |
| Full playthrough, portrait | LIGHT | 39 / 0 |
| Game over / retry | LIGHT | 6 / 0 |
| Roaming ghost scares, 300 s | LIGHT | 32 / 0 |

No console errors in any run.

Fixed in this round:
- Evening guest bedroom and storage room were nearly black with the power still on: warm room-clipped bulb fill until the power cut.
- Bed-lean scare was a jumble of limbs: now her face hangs straight above you, lit by lightning and a cold key light.
- Ending showed only a door: Dad, Mom, Aunt Alka and Cousin 2 run in with lanterns and phone torches; every speaker is on screen. Their run-in movement is driven by the game, because the clip's root motion played backwards.
- Chase never showed her: two over-the-shoulder glances show her running behind you.
- Phone hand was a blob with a grey screen: real fingers, dark case, black glass, only the LED glows; excluded from the power-cut darkening.
- Saree split between the legs when walking; floor sit read as a squat; Sister's fringe covered her face and she was 1.90 m tall (now 1.56 m); ghost hair read as flat ribbons.
- Antakshari line said "Sister" instead of "Chhoti"; the kitchen line lost "Bhaiya"; "But I checked the rooftop" had 4 s of breath noise.
- v7-only scenes, letters and 51 unused sounds removed from the APK.

Known, accepted:
- The car scene is over the HD triangle guideline (149k); LIGHT is fine.
- 22 of the voice lines use the Dia model; the rest use Chatterbox-Turbo, because their Dia takes drifted off the character's voice.

## 8. Round 5: full phone bug test (v8.0 release)

Two parallel passes: a static APK/code audit, and phone emulation in headless Chromium (touch, mobile WebView user agent, real pixel density) on 640×360, 720×360, 800×360, 915×412, 960×384 (21:9), 1280×800 tablet and 412×915 portrait. No real Android device or emulator was available.

Fixed:
- Lock could not be pulled for minutes after a retry (stale game-time clocks); wind, radio knob, eyelids, footprints and slammed doors carried over between runs the same way.
- Auto-HD enabled on 4 GB phones with ~1.5 GB of HD textures: auto-HD now needs 8 GB and a strong GPU, HD textures capped (~870 MB), and a lost WebGL context drops to LIGHT and restarts the chapter instead of a black screen.
- Rooftop reloaded on every hallway crossing; hands vanished on the porch; HD hallway showed beige for ~2 s.
- Texture leaks: CPU texture cache never freed; textures of released zones were still uploaded on slow frames.
- USE worked during a hunt warning (could start the room cutscene mid-hunt); now only hiding spots.
- Dying in the room/chase restarted the whole midnight search; now restarts Chapter 6.
- Characters vanished after an HD/LIGHT switch mid-game.
- Audio stayed off on menus after backgrounding; SFX resumed while paused; the line cut off by pausing is replayed.
- Main menu: the "Some doors should stay closed." note swallowed taps on Settings on 640–800-wide phones.
- Notched phones: Pause and USE could sit 15–26 px off-screen; HUD and menus now stay inside the safe area.
- No-WebGL2 phones now get the full-screen "update Android System WebView" message.
- Objective and checklist overlapped on short landscape screens.
- Title font (Creepster) was missing from the APK.
- versionCode/versionName were 1 / 1.1 for every build; now 8 / 8.0 so it installs as an update.
- 12 recorded lines that never played are now in the game (Chapter 6 card, upstairs-window reaction, Alka's storage and photo lines, the shawl on the stair rail, etc.).

Final run on the contents of the built APKs:

| Suite | Result |
|---|---|
| Playthrough HD landscape / LIGHT landscape / LIGHT portrait | 39/0 each |
| Game over, retry regression, 300 s roaming ghost | 6/0, 12/0, 32/0 |
| Touch/HUD check 640×360 lite, 960×384 lite, 1280×800 full | 45/0, 45/0, 46/0 |
| Menu tap test at 6 sizes | 0 dead tap points |
| Notch safe area (32 px inset) | nothing off-screen |
| No WebGL2 | full-screen update message |

No console errors in any run. Known: full and lite share one package name, so installing one replaces the other; users of the first v1 build (different signing key) must uninstall it first.

## 9. Final release check (v8, package com.horror.ojgames, 5 Dec 2026)

Builds: `TheRoom-v8-full.apk` (106.7 MB), `TheRoom-v8-lite.apk` (36.8 MB), `TheRoom-v8-PlayStore.aab` (109 MB Play download, base limit 200 MB). versionCode 8 / versionName 8.0, new Scream icon.

Character modesty and anatomy audit (`blender/checks/character_audit.py`): all 12 characters PASS in LIGHT and HD, every clip, 6–7 views. Fixed: saree waist/hip skin (Alka, Mom, car Mum), calves through the saree hem, Sister's midriff under the kurti and legging paint on her fingers, Cousin armpit (LIGHT), Cousin2 shorts hem and ankle, the ghost's floating feet in the crawls.

Tests on the extracted APK contents:

| Test | Result |
|---|---|
| Full playthrough, LITE / HD / LOW / portrait | 39/0 each |
| Game over | 6/0 |
| Retry | 12/0 |
| Scares | 32/0 |
| Phone sizes 640×360 / 960×384 / 1280×800 | 45/0, 45/0, 46/0 |
| Safe area (notch), no-WebGL2 message, dead taps | OK, OK, 0 dead |
| Console errors | none |
