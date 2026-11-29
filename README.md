# Mosswing

## Game code

Plain HTML5 Canvas + ES modules, no build step. Physics: Matter.js 0.19 (`game/lib`).

- Run: `cd game && python3 -m http.server` then open `http://localhost:8000/`.
- URL options: `?level=1..3` jumps into a level, `&debug=1` shows collision outlines + FPS, `&q=0..2` forces render quality (otherwise auto, also settable in the pause menu).
- Controls: Space / Up / W / click / tap = flap (hold to keep flapping), Esc / P = pause, R = back to last lantern, M = mute, F = fullscreen.
- Code: `js/main.js` (loop, screens, settings, save), `js/game.js` (simulation), `js/render.js` (drawing, terrain chunk cache), `js/ui.js` (HUD/menus), `js/audio.js` (synthesized WebAudio), `js/levels.js` (level data + terrain builders), `js/assets.js` (loader, procedural fallbacks, depth-of-field pre-blur).
- Debug hook: `window.__mw` (`start(n)`, `teleport(x, y)`, `toGate()`, `game`, `state`, `renderer`).

## Cheat codes

Type a code on the title, level-select or pause screen. On a phone, tap the small `~` in the
bottom-right corner of the level-select screen and type it into the box. Entering a code again turns it off; `clear` turns everything off.
Runs finished with gameplay cheats show their results but never overwrite your best scores.

| Code | Effect |
|---|---|
| `glassheart` | hazards and crushers can't hurt the flock |
| `bloom` | every level (and every lantern restart) begins with a flock of ten |
| `featherfall` | gentle low gravity |
| `slowdream` | the whole game runs at half speed |
| `colossus` | the flock stays permanently large and heavy |
| `pebble` | the flock stays permanently tiny |
| `wayfinder` | press **N** (or tap just below the top-right buttons) to jump to the next lantern |
| `pixels` | retro pixel-art mode |
| `golden` | wear the golden jelly skin |
| `mossmap` | hidden secrets glow with a soft beacon |
| `clear` | release all cheats |

## Foldables

- **Cover screen (very wide):** the world widens to fill the screen (up to 1840 logical px wide).
- **Inner screen (near-square):** the world stays sharp at full width; the HUD rises into the black band above it.
- **Flex / tabletop (half-folded):** the game plays on the top half and the lower half becomes a control
  deck (fly pad, flock, power-up timers, level thread, pause and mute). The Android app reads the hinge
  through Jetpack WindowManager; browsers with the Viewport Segments API are detected too.

## Android release builds

The app in `android/` is a WebView shell that serves `game/` offline from the APK's assets.

- Debug build: `cd android && gradle assembleDebug`
- Signed release APK + Play Store bundle: `cd android && gradle assembleRelease bundleRelease`
  (outputs in `android/app/build/outputs/{apk,bundle}/release/`; copies of each release go in `releases/`).
- Release signing reads `android/keystore.properties` and `android/keystore/mosswing-release.jks`.
  **Both are git-ignored on purpose. Keep a safe backup of them:** every future update of the app
  must be signed with the same key, or Android will refuse to install it over the old version.
- A release build is signed with a different key than the debug previews, so uninstall a preview
  build once before installing the release build.

## Levels

1. Amber Hollow · 2. Lantern Mire · 3. Rosefall · 4. Glowroot Deep (darkness: your light reveals the cave)
· 5. Stormreach (wind gusts, lightning, falling rocks; the finale).
`node tools/sim.mjs <level> [runs]` runs the headless bot through a level and prints a death heatmap.
