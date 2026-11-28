# Mosswing

## Game code

Plain HTML5 Canvas + ES modules, no build step. Physics: Matter.js 0.19 (`game/lib`).

- Run: `cd game && python3 -m http.server` then open `http://localhost:8000/`.
- URL options: `?level=1..3` jumps straight into a level, `&debug=1` shows collision outlines + FPS, `&q=0..2` forces render quality (auto-lowers if the device drops below ~45 fps).
- Controls: Space / Up / W / click / tap = flap (hold to keep flapping), Esc / P = pause, R = back to last lantern, M = mute.
- Code: `js/main.js` (loop, screens, save), `js/game.js` (simulation), `js/render.js` (drawing), `js/ui.js` (HUD/menus), `js/audio.js` (synthesized WebAudio), `js/levels.js` (level data), `js/assets.js` (loader + procedural fallbacks for missing art).
- Debug hook: `window.__mw` (`start(n)`, `teleport(x, y)`, `toGate()`, `game`, `state`).
