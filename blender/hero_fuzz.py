"""Fur-ball hero: an original round creature of dense black fur with two big white
eyes, rendered with real particle hair in Cycles.

Variants:  A  plain fuzz + eyes
           B  + a tiny curled moss sprout on top
           C  + brighter backlit shimmer on the fur tips (reads on black terrain)

Run:  /tmp/claude-0/bvenv/bin/python blender/hero_fuzz.py <variant> <what> [outdir]
      what = big | frames | dead | all          (default outdir /tmp/claude-0/fuzz/<variant>)

Sprite contract (same as the current hero): 192x192, body centred at (96,96),
body radius 56 px; frame 0 rest; frames 1..7 a seamless puff loop; hero_dead.png.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
import bmesh
from mathutils import Vector, Matrix

VAR = sys.argv[1] if len(sys.argv) > 1 else "A"
WHAT = sys.argv[2] if len(sys.argv) > 2 else "all"
OUTD = sys.argv[3] if len(sys.argv) > 3 else f"/tmp/claude-0/fuzz/{VAR}"
SAMPLES = int(os.environ.get("FS", 40))

R_BODY = 0.78      # solid core radius (units)
FUR = 0.4         # fur length
# 56 px body radius <-> 1.0 unit (core + ~half the fur), 192 px frame
ORTHO = 192 / 56


def scene(px):
    s = reset_scene(px, px, samples=SAMPLES, transparent=True)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    ortho_camera(0, 0, ORTHO)
    s.world.node_tree.nodes["Background"].inputs[0].default_value = hexcol("#1b1e22")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    return s


def fur_material(name, tip_shimmer):
    mat = new_mat(name)
    nb = NB(mat)
    h = nb.n("ShaderNodeBsdfHairPrincipled")
    h.parametrization = "MELANIN"
    h.inputs["Melanin"].default_value = 1.0
    h.inputs["Melanin Redness"].default_value = 0.0
    h.inputs["Roughness"].default_value = 0.35 if tip_shimmer else 0.45
    h.inputs["Radial Roughness"].default_value = 0.6
    h.inputs["Coat"].default_value = 0.15 if tip_shimmer else 0.0
    nb.finish(h.outputs[0])
    return mat


def solid(name, hexc, rough=0.5, emit=None, strength=0.0, coat=0.0):
    mat = new_mat(name)
    nb = NB(mat)
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = hexcol(hexc)
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    if emit:
        p.inputs["Emission Color"].default_value = hexcol(emit)
        p.inputs["Emission Strength"].default_value = strength
    nb.finish(p.outputs[0])
    return mat


def sphere(name, loc, scale, mat, segs=48):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2, radius=1.0)
    ob = mesh_object(name, bm)
    shade_smooth(ob)
    ob.location = loc
    ob.scale = scale
    ob.data.materials.append(mat)
    return ob


# eye layout (front faces -Y toward the camera; looking forward-right)
EYES = [
    dict(c=Vector((-0.08, -0.96, 0.10)), s=(0.34, 0.18, 0.41), pupil=Vector((0.06, -1.12, 0.04))),
    dict(c=Vector((0.55, -0.88, 0.13)), s=(0.31, 0.17, 0.38), pupil=Vector((0.68, -1.03, 0.07))),
]


def build(variant, fluff=0.0, squash=0.0, blink=1.0, fur_mult=1.0):
    """fluff 0..1 puffs the fur out; squash ±; blink 1 = open .. 0.08 = shut."""
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    root.scale = (1 + squash, 1 + squash * 0.3, 1 - squash)

    body_mat = solid("core", "#050505", 0.8)
    body = sphere("body", (0, 0, 0), (R_BODY,) * 3, body_mat, segs=64)
    body.parent = root
    # no fur where the eyes sit, so they peek out of the fuzz
    vg = body.vertex_groups.new(name="fur")
    for v in body.data.vertices:
        p = v.co.normalized()
        w = 1.0
        for e in EYES:
            d = (p * R_BODY - e["c"] * 0.84).length
            w = min(w, max(0.0, min(1.0, (d - 0.25) / 0.22)))
        vg.add([v.index], w, "REPLACE")
    body.modifiers.new("fur", "PARTICLE_SYSTEM")
    ps = body.particle_systems[0].settings
    ps.type = "HAIR"
    ps.count = 1100
    ps.hair_length = FUR * fur_mult * (1 + 0.22 * fluff)
    ps.use_advanced_hair = True
    ps.child_type = "INTERPOLATED"
    ps.rendered_child_count = 70
    ps.display_percentage = 100
    ps.child_length = 1.0
    ps.child_length_threshold = 0.2         # many children shorter -> uneven, wispy edge
    ps.length_random = 0.6
    ps.roughness_1 = 0.05 + 0.03 * fluff
    ps.roughness_1_size = 1.0
    ps.roughness_2 = 0.04
    ps.roughness_2_size = 1.0
    ps.roughness_endpoint = 0.05 + 0.05 * fluff
    ps.roughness_end_shape = 1.2
    # children gather into pointed tufts: the spiky soot-ball outline
    ps.clump_factor = 0.95
    ps.clump_shape = -0.8
    ps.root_radius = 1.0
    ps.tip_radius = 0.0
    ps.radius_scale = 0.014
    ps.use_close_tip = True
    ps.hair_step = 6
    ps.render_step = 4
    ps.material_slot = "core"
    body.particle_systems[0].seed = 7
    body.particle_systems[0].vertex_group_density = "fur"
    body.data.materials.append(fur_material("fur", variant == "C"))
    ps.material = 2

    eye_mat = solid("eyewhite", "#f4f4f1", 0.3, emit="#f2f2ee", strength=0.55, coat=0.6)
    pupil_mat = solid("pupil", "#030303", 0.2, coat=1.0)
    glint = solid("glint", "#ffffff", 0.2, emit="#ffffff", strength=6.0)
    for i, e in enumerate(EYES):
        ey = sphere(f"eye{i}", e["c"], (e["s"][0], e["s"][1], e["s"][2] * blink), eye_mat)
        ey.parent = root
        if blink > 0.3:
            pu = sphere(f"pupil{i}", e["pupil"], (0.1, 0.05, 0.12 * min(1, blink * 1.2)), pupil_mat)
            pu.parent = root
            g = sphere(f"glint{i}", e["pupil"] + Vector((-0.03, -0.04, 0.05)), (0.025, 0.02, 0.025), glint, segs=16)
            g.parent = root
        else:
            # closed: a dark lid line across the eye
            lid = sphere(f"lid{i}", e["c"] + Vector((0, -0.04, 0)), (e["s"][0] * 1.02, 0.04, 0.02), pupil_mat)
            lid.parent = root

    if variant == "B":
        # a tiny curled moss sprout on top
        sprout = solid("sprout", "#2f4a1c", 0.6)
        bm = bmesh.new()
        import flora
        pts = [Vector((0.05 + 0.04 * math.sin(t * 2.2), -0.05, R_BODY + FUR * 0.6 + t * 0.22)) for t in [k / 7 for k in range(8)]]
        flora.tube(bm, pts, [0.03 - 0.02 * k / 7 for k in range(8)], ring=6, bark=0.0)
        for side, ang in ((-1, -0.7), (1, 0.6)):
            flora.leaf_card(bm, pts[-1] + Vector((0.02 * side, -0.02, -0.01)), Vector((0, -1, 0)),
                            Vector((math.sin(ang), 0, math.cos(ang))).normalized(), 0.17, "oval")
        sp = mesh_object("sprout", bm)
        shade_smooth(sp)
        sp.data.materials.append(sprout)
        sp.parent = root
    return root


def lights(variant):
    rim = 1.0 if variant != "C" else 2.2
    # soft cool-neutral key from the front-left: shows the fur texture without lifting the black
    add_light("AREA", (-2.5, -6, 3), rot=(math.radians(60), 0, math.radians(-20)), energy=60, color=(0.92, 0.95, 1.0), size=5)
    # rim lights behind: they give the fuzzy outline its thin light edge
    add_light("AREA", (-2.2, 3.5, 1.8), rot=(math.radians(-70), 0, math.radians(-35)), energy=380 * rim, color=(0.95, 0.97, 1.0), size=2.5)
    add_light("AREA", (2.4, 3.5, 1.2), rot=(math.radians(-70), 0, math.radians(40)), energy=320 * rim, color=(1.0, 0.98, 0.95), size=2.5)
    add_light("AREA", (0, 3.0, 3.5), rot=(math.radians(-35), 0, 0), energy=220 * rim, color=(0.95, 0.97, 1.0), size=3)


def render_still(path, px, **kw):
    scene(px)
    build(VAR, **kw)
    lights(VAR)
    render(path)


def render_dead(path, px):
    scene(px)
    lights(VAR)
    rnd = random.Random(5)
    mat_core = solid("core", "#050505", 0.8)
    for i in range(16):
        ang = rnd.uniform(0, math.tau)
        d = rnd.uniform(0.35, 1.25)
        c = Vector((math.cos(ang) * d, -0.2, math.sin(ang) * d * 0.9))
        r = rnd.uniform(0.07, 0.16)
        tuft = sphere(f"tuft{i}", c, (r, r, r), mat_core, segs=20)
        tuft.modifiers.new("fur", "PARTICLE_SYSTEM")
        ps = tuft.particle_systems[0].settings
        ps.type = "HAIR"
        ps.count = 160
        ps.hair_length = r * 1.6
        ps.child_type = "INTERPOLATED"
        ps.rendered_child_count = 12
        ps.roughness_1 = 0.03
        ps.roughness_endpoint = 0.05
        ps.root_radius, ps.tip_radius, ps.radius_scale = 1.0, 0.0, 0.01
        tuft.data.materials.append(fur_material(f"fur{i}", VAR == "C"))
        ps.material = 2
    mote = solid("mote", "#0a0a0a", 0.7)
    for i in range(30):
        ang = rnd.uniform(0, math.tau)
        d = rnd.uniform(0.2, 1.45)
        r = rnd.uniform(0.012, 0.035)
        sphere(f"m{i}", (math.cos(ang) * d, -0.3, math.sin(ang) * d), (r, r, r), mote, segs=10)
    render(path)


def frames():
    os.makedirs(OUTD, exist_ok=True)
    render_still(os.path.join(OUTD, "hero_0.png"), 192)
    for f in range(1, 8):
        t = f / 8
        fluff = 0.5 - 0.5 * math.cos(math.tau * t)
        squash = 0.06 * math.sin(math.tau * t)
        blink = {4: 0.08, 5: 0.45}.get(f, 1.0)
        render_still(os.path.join(OUTD, f"hero_{f}.png"), 192, fluff=fluff, squash=squash, blink=blink)


if __name__ == "__main__":
    os.makedirs(OUTD, exist_ok=True)
    if WHAT in ("big", "all"):
        render_still(os.path.join(OUTD, "big.png"), 768)
    if WHAT in ("frames", "all"):
        frames()
    if WHAT in ("dead", "all"):
        render_dead(os.path.join(OUTD, "hero_dead.png"), 192)
