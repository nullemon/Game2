# blender/checks

## character_audit.py: content-safety and anatomy check for every character

This script checks every exported character glb in `game/assets/baked/`, in both tiers (LIGHT and `_hd`):

- the six home characters
- `characters_car`, which has four seated people
- `watcher`, the ghost
- `hands_fp`

For each glb it renders the rest pose and 8 frames of every clip from six views: front, back, left, right, 3/4 and top. The watcher also gets a view from below. It uses Cycles on the CPU at 1 sample, with no GPU needed, and renders a flat ID pass where skin is red.

The check FAILs on any of these:
- visible torso or chest skin below the neckline, for anyone
- visible groin or buttock skin
- a missing, extra or duplicated head, arm, hand, finger or leg
- a floating part
- a skin island that should not be there
- stretched skin triangles
- skin poking through clothes

Only the saree characters (Alka, Mom and the car's Mum) are allowed a small side-waist gap, which is capped per view.

Run it from the repo root, using the pip-bpy venv. Run only one Blender process at a time.

```sh
BV=<path to bvenv>/bin/python
$BV blender/checks/character_audit.py                                  # everything, both tiers (~1-2 h on 2 threads)
$BV blender/checks/character_audit.py --only characters_alka --tiers light   # one file / one tier
$BV blender/checks/character_audit.py --only watcher --frames 4 --res 160    # quicker spot check
```

Options:
- `--only <stems>`: comma-separated file stems.
- `--tiers light,hd`
- `--frames N`: frames per clip.
- `--res PX`: render size per view.
- `--views F,B,L,R,Q,T`
- `--baked DIR`: audit another folder of glbs, for example older ones, for a before/after comparison.
- `--out DIR`: default `blender/out/audit`.
- `--classify-only`: only writes the skin/cloth texture classification (`texclass_*.png`) and the material list.

The exit code is 0 when everything PASSes and 1 when anything FAILs, so you can use it as a build gate.

### Output

All output goes under `blender/out/audit/`:

- `report.json`: summary per file, tier and person, with `status` PASS/FAIL, `fails`, `warns` and the material classification.
- `<file>_<tier>/report.json`: per-clip details, such as areas in cm², views, frames, island counts and stretch ratios.
- `<file>_<tier>/<person>_look.png`: contact sheet of the normal look (albedo), front view, rest pose plus every clip. **Review these by eye.**
- `<file>_<tier>/<person>_id.png`: the same layout as an ID pass. The colours are:
  - red: skin
  - green: cloth painted on the skin texture
  - blue: other materials
  - yellow: forbidden skin
  - orange: allowed saree gap
  - cyan: poke-through
- `<file>_<tier>/<person>_views.png`: the worst frame of each clip from every view.
- `<file>_<tier>/fails/*.png`: one image per failing clip, view and frame.
- `<file>_<tier>/texclass_*.png`: how each skin texture was split into skin and cloth.

### Adding a character

Add the glb stem and its armature node to `TARGETS` at the top of the script. Set its kind to one of:
- `m`: male
- `f`: female
- `fs`: female in a saree, which allows the side-waist gap
- `ghost`
- `hand`

The material whose name contains `_skin_` is treated as skin. Everything else is treated as cloth or props.

### Explicit allowances (all in the constants at the top of the script)

- `GAP_MAX_CM2` / `GAP_ANGLE`: the side-waist saree gap, for kind `fs` only. Since the choli fix there is no bare midriff left, so this allowance is now unused and only a safety margin.
- `MOUTH_JAW_W`: for the ghost only. Stretched skin edges that have a jaw-skinned vertex, i.e. the lips in its deliberately over-wide scream (`watcher_face_close`) are reported as a WARN.
- `SHOULDER_ARM_W`: skin at the shoulder joint, skinned at least 40% to the upper arm, counts as arm. This is the deltoid seen inside a raised short sleeve. The chest is labelled from the spine capsules and is not affected.
- `NECK_FRONT` / `NECK_SIDE`: a normal round neckline (12 cm at the front, 7 cm at the sides and back, below the base of the neck).

### Limits

- The skin/cloth split is based on colour, using the character's own face and finger texels. Cloth painted in a skin-like colour on the skin texture would read as skin, and a skin tone outside the reference range would read as cloth. Check `texclass_*.png` whenever a skin texture changes.
- Skin areas thinner than about w/512 texels in the texture, a few mm on the body, are treated as paint detail (morphological opening). A gap that thin cannot be seen at game distances.
- Poke-through only counts skin surrounded by a separate garment mesh. Skin showing through a gap in cloth painted on the skin texture is caught by the torso and groin zones instead.
- Stretched cloth is only a WARN, because sitting and cross-legged poses stretch cloth a lot without showing anything.
- The metrics are not the final word. Always look through the `*_look.png` sheets too.
