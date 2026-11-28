# Mosswing

## Game code

Plain HTML5 Canvas + ES modules, no build step. Physics: Matter.js 0.19 (`game/lib`).

- Run: `cd game && python3 -m http.server` then open `http://localhost:8000/`.
- URL options: `?level=1..3` jumps into a level, `&debug=1` shows collision outlines + FPS, `&q=0..2` forces render quality (otherwise auto, also settable in the pause menu).
- Controls: Space / Up / W / click / tap = flap (hold to keep flapping), Esc / P = pause, R = back to last lantern, M = mute, F = fullscreen.
- Code: `js/main.js` (loop, screens, settings, save), `js/game.js` (simulation), `js/render.js` (drawing, terrain chunk cache), `js/ui.js` (HUD/menus), `js/audio.js` (synthesized WebAudio), `js/levels.js` (level data + terrain builders), `js/assets.js` (loader, procedural fallbacks, depth-of-field pre-blur).
- Debug hook: `window.__mw` (`start(n)`, `teleport(x, y)`, `toGate()`, `game`, `state`, `renderer`).
