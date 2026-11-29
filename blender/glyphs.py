"""Blender-made lettering for every word in the game.

Each glyph is a real 3D letter (Rakkas outline, extruded, bevelled) with a carved
material, lit by a soft key light and a warm backlight rim, casting a soft shadow
onto an invisible shadow catcher. Glyphs are laid out in a grid and rendered into
an atlas per style; game/js/glyphtext.js spells strings from these atlases
(advance widths + kerning come from the font, measured with PIL).

Run:  /tmp/claude-0/bvenv/bin/python blender/glyphs.py [style ...]      (styles: cream gold)
then: python3 blender/glyphs.py --metrics                               (system python + PIL)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "game", "assets", "ui")
FONT = os.environ.get("GLYPH_FONT", "/tmp/claude-0/style/TitanOne.ttf")
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,:;!?'\"-()/&+%×…"
COLS = 12
PPU = 150            # atlas pixels per Blender unit (em)
CELL_W, CELL_H = 1.25, 1.65
BASE = 0.5           # baseline height inside a cell (units from the cell bottom)

STYLES = {
    # black silhouette letters (like the world), thin neutral backlight rim: for bright scenery
    "ink": dict(base="#070707", dark="#020202", rim="#f4f2ec", metal=0.0, rough=0.5, key=300, back=5200, bump=0.08),
    # neutral pale letters for black UI shapes (no cream / gold)
    "pale": dict(base="#eeede8", dark="#a9a8a3", rim="#ffffff", metal=0.0, rough=0.75, key=2300, back=900, bump=0.18),
    # small-size legibility: same letterform and grid, clean crisp edges (no chipping), a touch brighter
    "pale_small": dict(base="#f6f5f1", dark="#c4c3be", rim="#ffffff", metal=0.0, rough=0.8, key=2600, back=700, bump=0.0,
                       clean=True, extrude=0.03, bevel=0.005),
}


def metrics(src="glyphs_pale.png", dst="glyphs.json"):
    """Spacing metrics measured from the rendered Blender letters themselves (the 3D
    glyphs' proportions differ from the TTF's, so font-file metrics don't fit)."""
    from PIL import Image
    rgba = Image.open(os.path.join(OUT, src)).convert("RGBA")
    # the lit stone only: opaque AND not the dark baked shadow
    lum = rgba.convert("L").point(lambda v: 255 if v > 45 else 0)
    alpha = rgba.split()[3].point(lambda v: 255 if v > 200 else 0)
    from PIL import ImageChops
    atlas = ImageChops.multiply(lum, alpha)
    cw, ch = CELL_W * PPU, CELL_H * PPU
    ink = {}
    for i, c in enumerate(CHARS):
        col, row = i % COLS, i // COLS
        x0, y0 = round(col * cw), round(row * ch)
        bb = atlas.crop((x0, y0, round(x0 + cw), round(y0 + ch))).getbbox()
        if bb:
            ink[c] = (x0, y0, bb)
    E = (ink["H"][2][3] - ink["H"][2][1]) / 0.70          # atlas px per em: cap height = 0.70 em
    # baseline of each row: median bottom of letters that sit on the baseline
    sits = set("ABCDEFGHIKLMNPRSTUVWXYZabcdefhiklmnrstuvwxz0123456789")
    rows = {}
    for c, (x0, y0, bb) in ink.items():
        if c in sits:
            rows.setdefault(CHARS.index(c) // COLS, []).append(bb[3])
    rowbase = {r: sorted(v)[len(v) // 2] for r, v in rows.items()}
    SB = 0.03                                              # side bearing (em) each side
    adv, origin = {" ": 0.27}, {}
    for i, c in enumerate(CHARS):
        col, row = i % COLS, i // COLS
        x0, y0 = round(col * cw), round(row * ch)
        if c not in ink:
            continue
        bb = ink[c][2]
        w = (bb[2] - bb[0]) / E
        adv[c] = round(w + 2 * SB, 4)
        origin[c] = [round(x0 + bb[0] - SB * E, 1), round(y0 + rowbase.get(row, bb[3]), 1)]
    # digits: tabular (all as wide as the widest) so scores and timers don't jitter
    dw = max(adv[d] for d in "0123456789")
    for d in "0123456789":
        b = ink[d][2]
        extra = (dw - adv[d]) / 2
        adv[d] = dw
        origin[d][0] = round(origin[d][0] - extra * E, 1)
    kern = {"Te": -0.06, "To": -0.06, "Ta": -0.06, "Ty": -0.04, "Yo": -0.05, "Ve": -0.04, "Wo": -0.03, "LT": -0.05, "AV": -0.05, "AW": -0.03, "r.": -0.04, "y.": -0.04}
    data = dict(chars=CHARS, cols=COLS, ppu=PPU, cellW=CELL_W, cellH=CELL_H, em=round(E, 2), origin=origin, adv=adv, kern=kern)
    with open(os.path.join(OUT, dst), "w") as fh:
        json.dump(data, fh, separators=(",", ":"), ensure_ascii=False)
    print("metrics: em", round(E, 1), "px")


def render_style(name):
    import bpy
    sys.path.insert(0, HERE)
    from common import reset_scene, ortho_camera, add_light, new_mat, NB, hexcol, render
    cfg = STYLES[name]
    rows = math.ceil(len(CHARS) / COLS)
    W, H = round(COLS * CELL_W * PPU), round(rows * CELL_H * PPU)
    s = reset_scene(W, H, samples=int(os.environ.get("GS", 48)), transparent=True)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    font = bpy.data.fonts.load(FONT)

    mat = new_mat("glyph")
    nb = NB(mat)
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], sep.inputs[0])
    tex = nb.n("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 22.0
    tex.inputs["Detail"].default_value = 9.0
    tex.inputs["Roughness"].default_value = 0.62
    nb.l(geo.outputs["Position"], tex.inputs["Vector"])
    grain = nb.n("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 60.0
    nb.l(geo.outputs["Position"], grain.inputs["Vector"])
    # face is lighter, bevel walls darker (reads as carved), crevice moss in the noise lows
    facing = nb.math("MAXIMUM", nb.math("MULTIPLY", sep.outputs[1], -1.0), 0.0)
    col = nb.mix_rgb(facing, hexcol(cfg["dark"]), hexcol(cfg["base"]))
    col = nb.mix_rgb(nb.math("MULTIPLY", nb.math("SUBTRACT", 0.62, tex.outputs["Fac"]), 1.6, clamp=True), col, hexcol(cfg["dark"]))
    p = nb.n("ShaderNodeBsdfPrincipled")
    nb.l(col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = cfg["rough"]
    p.inputs["Metallic"].default_value = cfg["metal"]
    bump = nb.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = cfg.get("bump", 0.3)
    bump.inputs["Distance"].default_value = 0.02
    hmix = nb.math("ADD", nb.math("MULTIPLY", tex.outputs["Fac"], 0.7), nb.math("MULTIPLY", grain.outputs["Distance"], 0.3))
    nb.l(hmix, bump.inputs["Height"])
    nb.l(bump.outputs["Normal"], p.inputs["Normal"])
    nb.finish(p.outputs[0])

    chip_tex = bpy.data.textures.new("chip", "CLOUDS")
    chip_tex.noise_scale = 0.05
    chip_tex.noise_depth = 3
    for i, ch in enumerate(CHARS):
        cu = bpy.data.curves.new(f"g{i}", "FONT")
        cu.body = ch
        cu.font = font
        cu.size = 1.0
        cu.extrude = cfg.get("extrude", 0.04)
        cu.bevel_depth = cfg.get("bevel", 0.007)
        cu.bevel_resolution = 3
        cu.align_x = "LEFT"
        ob = bpy.data.objects.new(f"g{i}", cu)
        bpy.context.scene.collection.objects.link(ob)
        col_i, row_i = i % COLS, i // COLS
        # cell origin: left edge + small pad, baseline BASE above the cell bottom (rows go downwards)
        x = col_i * CELL_W + 0.12
        z = (rows - 1 - row_i) * CELL_H + BASE
        ob.location = (x, 0, z)
        ob.rotation_euler = (math.radians(90), 0, 0)
        # tiny hand-set wobble so repeated letters don't look stamped
        ob.rotation_euler.y = math.radians(((i * 37) % 7 - 3) * 0.5)
        cu.materials.append(mat)
        if cfg.get("clean"):
            ob.rotation_euler.y = 0.0     # small text: no hand-set wobble either
            continue
        # chipped, hand-carved edges: convert to mesh, voxel remesh + fine noise displacement
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.scene.objects:
            o.select_set(o == ob)
        bpy.ops.object.convert(target="MESH")
        ob = bpy.context.view_layer.objects.active
        rm = ob.modifiers.new("remesh", "REMESH")
        rm.mode = "VOXEL"
        rm.voxel_size = 0.0045
        dp = ob.modifiers.new("chip", "DISPLACE")
        dp.texture = chip_tex
        dp.strength = 0.009
        dp.mid_level = 0.5
        sm = ob.modifiers.new("soft", "SMOOTH")
        sm.factor = 0.25
        sm.iterations = 2

    # shadow catcher just behind the letters: soft drop shadow baked into the glyphs
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    me = bpy.data.meshes.new("catcher")
    bm.to_mesh(me)
    sc = bpy.data.objects.new("catcher", me)
    bpy.context.scene.collection.objects.link(sc)
    sc.scale = (COLS * CELL_W, rows * CELL_H, 1)
    sc.rotation_euler = (math.radians(90), 0, 0)
    sc.location = (COLS * CELL_W / 2, 0.06, rows * CELL_H / 2)
    sc.is_shadow_catcher = True

    cx, cz = COLS * CELL_W / 2, rows * CELL_H / 2
    add_light("AREA", (cx - 6, -9, cz + 9), rot=(math.radians(55), 0, math.radians(-30)), energy=cfg["key"], color=(1, 0.99, 0.97), size=16)
    add_light("AREA", (cx, 6, cz + 4), rot=(math.radians(-70), 0, 0), energy=cfg["back"], color=hexcol(cfg["rim"]), size=12)
    s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#3a3028")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    ortho_camera(cx, cz, COLS * CELL_W)
    render(os.path.join(OUT, f"glyphs_{name}.png"))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if "--metrics-small" in args:
        metrics("glyphs_pale_small.png", "glyphs_small.json")   # same schema as glyphs.json
    elif "--metrics" in args:
        metrics()
    else:
        for st in [a for a in args if a in STYLES] or list(STYLES):
            render_style(st)
