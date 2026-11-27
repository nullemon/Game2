# Blender rebuild — shared brief for every scene

Game: "The Room I Never Should Have Entered", a short first-person horror game on a
monsoon night at an old Indian farmhouse ("KARANJ WADI, EST. 1938", gate plaque "16").
It ships as an Android APK (WebView + three.js r186), so **it must run on cheap phones**.
The current scenery is procedural code in `game/src/outdoors.js`, `indoors.js`,
`world.js` (car), `scenery.js` (people). Read those for layout, but treat their look
as a rough doodle: we are making the **final, polished version**.

## Art direction
Grounded, moody, realistic-stylised (think a quality indie horror game, not low-poly toy).
Monsoon night: wet, dark blue-grey moonlight, warm amber oil/electric lamps, damp lime
plaster, Mangalore clay roof tiles, teak wood, wrought iron, laterite stone, Athangudi
cement floor tiles inside, old furniture. Detail comes from real geometry (bevelled
edges, door panels, mouldings, frames, trims, props, clutter) and baked light
(soft shadows, bounce light, ambient occlusion). Every surface should look worn and lived in.

## Tooling (must use)
* Python with the pip `bpy` module: `/tmp/claude-0/-home-user-Game2/4e99b9a6-ef58-518e-8758-26fadb8c9ccb/scratchpad/bvenv/bin/python`
  (has bpy 5.3, numpy, pillow). Run scripts from `/home/user/Game2/blender`.
* Toolkit: `blender/bl.py` (read it fully first) and `blender/textures.py` (tileable numpy
  textures; add new texture functions + LIBRARY entries if you need them — add, never
  change existing entries, other people use them).
* Your scene script goes in `blender/scenes/<scene>.py`, starts with
  `import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl`,
  calls `bl.reset(threads=2)`, builds, calls `bl.preview(...)` for photos, then `bl.bake_and_export('<scene>', ...)`.
* Iterate with `QUICK=1` (fast, low-res); do the final bake once without it.
  The machine has 4 CPU cores shared by several people: always `threads=2`, keep final samples ≤ 160.

## Coordinates & conventions
* All bl helpers take GAME coordinates: metres, +Y up, house front wall at z≈0 facing +Z,
  gate at z=8.12, road toward +Z. Positions in the .glb == positions in the game code.
* Collision boxes live in `game/src/rules.js` (`walls`). Keep walls/furniture where those
  boxes are (you may refine shapes within ~5 cm). Targets the player interacts with are in
  `rules.js` `targets` — keep those objects at those spots.
* kind='lm' big static surfaces (lightmap atlas, one atlas per `lm=` group);
  kind='vc' small/organic/thin things (vertex colours — subdivide big vc faces so lighting
  has vertices to live on); emissive materials are 'glow'.
* Moving parts: pass `dyn='<name>'` and `pivot=(x,y,z)` (and `orient=` if the node itself
  is rotated). Names listed per scene below are a contract with the game code — use exactly them.

## Performance budget per .glb (cheap phones!)
* ≤ 60k triangles, ≤ 8 tileable textures (512px; 256 for small stuff), lightmaps:
  one 2048 atlas or two 1024s, file ≤ 4 MB. No per-frame lights: all lighting is baked.
* Prefer real geometry for silhouettes and big shapes; use textures for fine detail.
* Thin things (rails, bars, wires, leaves) → kind='vc'. Leaves/grass may use alpha cut-out
  textures (RGBA png via `material(..., alpha_tex=path)`).

## Outputs
* `game/assets/baked/<scene>.glb` + `<scene>_lm_*.webp` + `<scene>.json` (written by bake_and_export).
* Progress photos: `blender/out/previews/<scene>_<n>.png` (540x960 portrait from the player's
  eye height ~1.62 m, plus any wide shot). Make at least 2 good ones; these are shown to the client.
* Do NOT edit files in `game/src/` — the lead integrates. Do not commit/push. Report back:
  files produced, triangle count, node names (dyn objects + pivots), lights you baked
  (positions/colours, so the runtime can match glows/flicker), and anything the game
  code must change (e.g. a moved collision box).

## HD pass (two tiers: LIGHT + HD) — read this for the HD rebuild
* Every `bl.bake_and_export` now writes BOTH tiers: `<scene>_hd.glb` (+ `_hd` lightmaps at the full bake
  size) and `<scene>.glb` (LIGHT: normal/roughness maps and normals stripped, textures ≤512, lightmaps ≤1024),
  via `blender/glbtool.py`. The game picks one per device. Bake lightmaps at **2048** for HD (lm_size 2048) —
  the LIGHT copy is downsized automatically. Samples 128–160, threads=2.
* Use photo-scanned CC0 materials: `bl.material(name, pbr='<key>', tint=..., meters=...)` with keys from
  `blender/pbr.py` (library in blender/assets_pbr, contact sheet blender/out/previews/pbr_library.png).
  Albedo+normal+roughness are wired into the Blender material (they also improve the bake) and exported as
  1k maps in the HD glb. Tint to match the art direction (night, damp, Indian farmhouse). Keep the old
  numpy textures only where no photo material fits (signs, decals, painted art).
* HD budget per scene: ≤ 120k tris, ≤ 12 PBR materials (1k maps), lightmaps 2048 (one or two atlases),
  HD glb ≤ 12 MB. LIGHT budget is derived automatically, but keep LIGHT tris ≤ 60k: put purely decorative
  extra-detail meshes (extra mouldings, bolts, small clutter) in objects with `hd_only=True` custom prop
  (`ob['hd_only']=True`) — the game hides them in LIGHT.
* More geometric detail where the camera gets close: bevels everywhere, real mouldings/cornices, door and
  window joinery, carved brackets, roof tile rows with real thickness at the eaves, cracked/chipped plaster
  edges, worn steps, puddle rims, furniture with proper turned legs and handles, clutter that tells the story.
