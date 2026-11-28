# Mosswing — Art Spec (binding for every asset script)

Mosswing is an original side-scrolling physics flyer in the *genre* of Badland: gameplay happens on a
near-black silhouette foreground (terrain, hazards, the creature), while behind it scroll rich, painterly,
atmospheric parallax backgrounds. The backgrounds must look like **fantasy concept-art / matte painting**,
NOT like procedural "AI" filler or primitive low-poly shapes.

## Visual target (what the user showed as references)
1. A fantasy castle on a cliff-island rising out of a misty green lake; colossal rock spires fading into haze
   behind; ancient mossy trees framing the left/right edges; warm diffuse light through clouds.
2. A colossal ancient tree with a flaring, root-buttressed trunk and a huge dense crown, with **volumetric god
   rays** pouring through the leaves; a tiny cloaked figure for scale; dark leafy framing in the corners; bright
   pale sky behind the trunk.
3. Night: an overgrown ruined stone tower with one warm lit window, a ruined ornate arch, a crescent moon in
   a cloudy starry sky, ivy/vines everywhere, a stone balustrade foreground, deep greens and blue-greys.
4. A deep forest with green light shafts slanting through mist onto a mossy mound (sword in stone), glowing
   motes, dark tree trunks framing the sides, lush ground plants in the foreground.

Common qualities to reproduce: **strong value structure** (dark framing near layer → luminous, hazy mid/far),
**one clear focal landmark per screen-region**, **volumetric light shafts + mist with depth**, **lush moss/ivy
greens**, a single dominant warm or cool light, organic detail at silhouette edges (leaves, vines, ivy, grass),
rich but restrained colour, crisp detailed silhouettes in front, soft and atmospheric behind.

**Exposure: moody and a bit dark, never bright.** Low overall exposure, deep shadows, dark mid-values;
light is concentrated in the shafts, sky glow, rims and small emissive accents — not a bright wash.

**Be unique, not a Badland clone.** The hero is a smooth round glowing seed-pod creature (teal skin, warm
amber inner glow, big round amber-iris eyes) with a spinning maple-seed propeller on top, not a black fuzzball
with wings. The foreground terrain is dark textured mossy stone, not flat black.

## Avoid
- Primitive-looking shapes (plain cones/spheres/blobs), uniform repeating copies, evenly spaced trees.
- Flat emission-only shading, muddy mid-greys, everything at the same value, over-saturated rainbow colours.
- Busy high-contrast detail behind the gameplay band (y ≈ 25%–75% of screen height on the *near* layer):
  gameplay creature and black terrain must remain readable. Near layer = framing (bottom ground cover + tall
  trunks at intervals + overhanging canopy/vines at the top), with breathing room.

## Toolchain
- Blender 5.3 as Python module: `/tmp/claude-0/bvenv/bin/python your_script.py` (`import bpy` works).
  **Cycles CPU only** (EEVEE crashes headless: no EGL). 4 CPU cores shared by several agents — render
  previews at 50% resolution / low samples, finals at full size. Denoising on (OpenImageDenoise works).
- Colour management: `view_transform = "AgX"`, look e.g. `"AgX - Medium High Contrast"` (or Punchy), not
  Standard.
- Proven volumetric recipe (~60 s for 2560x1080 at 32 samples): a big cube around the scene with a
  `ShaderNodeVolumePrincipled` (density 0.01–0.05, anisotropy 0.5–0.7) wired to the Material Output
  "Volume" socket; a SUN light angled so it passes through gaps in canopy/architecture → visible shafts;
  `cycles.volume_bounces = 0`. Works with film_transparent (haze becomes semi-transparent alpha).
- Useful shared helpers (read-only — copy into your own module if you need changes):
  `blender/common.py` (scene reset, ortho camera, node builder `NB`, `hexcol`, `periodic_profile`),
  `blender/flora.py` (tube sweeps with bark noise, branching trees `broadleaf_tree/pine_tree/dead_tree/
  mangrove`, `canopy`, leaf cards, grass blades, ferns, gilled mushrooms, `lumpy_blob`, rocks, hanging moss,
  floating isles). Improve on them freely in your own files: bigger/denser/more varied, ivy, vines,
  architecture (towers with windows, arches, broken walls, balustrades, stairs), cliffs/spires with
  noise displacement, moss on up-facing surfaces (Geometry normal Z mask), bump-mapped stone/bark,
  water planes with reflections (tilt the camera a few degrees down so a water plane is visible).
- Materials: proper PBR (Principled BSDF) with procedural colour variation (noise/voronoi), bump, moss
  masks, translucency on leaves; real lights. Emission only for windows/lanterns/motes/moon.

## Layer contract (the game engine depends on this exactly)
Per level key `<lvl>` ∈ {amber, mire, rose}. All heights 1080 px. Game draws them at 720 px tall (×2/3).
| file | size | notes |
|---|---|---|
| `game/assets/bg/<lvl>_sky.webp` | 1920x1080 opaque | static backdrop: sky, clouds, sun/moon, very distant silhouettes |
| `game/assets/bg/<lvl>_far.webp` | 3840x1080 RGBA | parallax 0.12 — distant landforms/landmarks in haze |
| `game/assets/bg/<lvl>_mid.webp` | 6400x1080 RGBA | parallax 0.30 — main landmarks, forest, shafts |
| `game/assets/bg/<lvl>_near.webp` | 10240x1080 RGBA | parallax 0.55 — dark framing trunks, canopy, ground cover |
| `game/assets/fg/<lvl>_front.webp` | 2560x420 RGBA | parallax 1.3, drawn over gameplay at bottom: near-black ferns/grass/leaves, slight rim |
- Far/mid/near are long **non-repeating panoramas** (the game scrolls across each once per level), but they must
  also **wrap seamlessly** right-edge→left-edge (the game tiles them if a level runs long): make geometry that
  crosses the seam periodic (duplicate it at ±strip width).
- Use an orthographic camera at exactly 100 px per Blender unit (ortho_scale = width_px/100, frame height
  10.8 units). Render long strips in 2560-px-wide chunks by moving the camera in X (ortho chunks align
  exactly); stitch with PIL, cross-fading a 32–64 px overlap if denoising causes visible seams.
- Composition along a strip: place 2–3 landmark moments with quieter stretches between; vary density.
- Mid/far must not be hidden by the near layer; near layer's lowest ~22% may be solid ground cover.
- Export lossy WebP (PIL, quality ~88, method 6, alpha kept). Keep intermediates out of the repo
  (use `/tmp/claude-0/...`). Delete any old `<lvl>_*.png` in `game/assets/bg` and `game/assets/fg` you replace.
- Composite preview for review: stack sky (cover-fit) + far + mid + near (+ front at bottom) at a few
  x-offsets with the parallax factors, save JPEGs to `/tmp/claude-0/review/<lvl>_*.jpg`. Look at them
  critically and iterate until it's genuinely beautiful.
