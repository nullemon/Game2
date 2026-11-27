# Bug hunt brief (shared by all QA agents)

Game: `game/` (web game: three.js r186, runs inside an Android WebView APK). Entry `game/index.html`,
code in `game/src/` (main.js = flow/input/UI glue, world.js = rendering + zone streaming, baked.js = baked
scene loader, rules.js = story/collision/targets, ui.js, sound.js). Baked scenery: `game/assets/baked/*.glb`
(+ lightmaps), described in `blender/BRIEF.md`. The old procedural scenery (outdoors.js/indoors.js/
scenery.js) still exists only as fallback and is hidden when the baked scene loads.

## Test harness (headless Chromium + Playwright, WebGL via SwiftShader)
* `require('playwright')` works from any dir; `chromium.launch()` needs no options.
* Static server: serve `/tmp/claude-0/-home-user-Game2/4e99b9a6-ef58-518e-8758-26fadb8c9ccb/scratchpad/www`
  (it has `game -> /home/user/Game2/game` symlink and `h.html`, which embeds the game in an iframe).
  Start YOUR OWN server on your own port (agent 1: 8771, 2: 8772, 3: 8773, 4: 8774):
  `python3 -m http.server <port> --bind 127.0.0.1 --directory <www>` in the background.
* Debug hooks exist only when the game is inside an iframe (h.html): in the iframe frame,
  `__studio.state()` -> {page, phase, t, age, score, x, z, yaw, pitch, target, tooltip, paused, settings},
  `__studio.step(seconds, ['KeyW',...])` advances the simulation deterministically with keys held,
  `__studio.aim(yaw, pitch)`. Keys: WASD/arrows move, E/Space use, Q/R turn, Escape pause.
  Note the real-time loop keeps running between your calls too.
* Reference script: `/tmp/claude-0/-home-user-Game2/4e99b9a6-ef58-518e-8758-26fadb8c9ccb/scratchpad/play.js`
  (full automatic playthrough with auto-navigation `go(x,z)` and `act(x,z,target)`). Copy it into your own
  work dir under the scratchpad (`.../scratchpad/qa<N>/`) and adapt; change the port.
* Look at your screenshots (Read tool on the png) — visual problems only show up that way.
* SwiftShader is slow: fps numbers in headless are NOT phone numbers; use renderer stats/relative numbers.

## Rules
* Do NOT edit anything under `game/` or `blender/` — the lead applies fixes so parallel agents don't collide.
  Instead, for every bug give: title, severity (blocker/major/minor/cosmetic), exact repro, evidence
  (screenshot path / console text / numbers), root cause (file:line) and a concrete proposed fix
  (a precise code change). Verify a fix idea locally on a COPY if you like (copy game/ into your qa dir and
  point a symlink at it) and say whether you verified it.
* Don't commit or push. Keep screenshots in your qa dir; list the important ones in the report.
* Be concrete and skeptical: only report what you reproduced. Separate "confirmed" from "suspected".
