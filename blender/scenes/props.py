import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
"""props: small interactive props for the horror redesign (STORY.md section 5).
Vertex-lit ('vc') + a few unlit image planes; no lightmap. Every prop is a dyn node.

Each prop is baked with the light of the place it lives in: the scene .glb files of that place are
imported as CONTEXT (a collection instanced by an empty, so it shadows/bounces light in Cycles but is
never exported), and the lights of each place reach only that place's props (Cycles light linking):
  gate   exterior.glb + landscape_road.glb, exterior lights (moon, street lamp, porch lamps)
  foyer  interior_foyer.glb, foyer lanterns + moon through the windows
  hall   interior_back.glb, hall lantern (+ back-room lights behind the closed door)

Nodes (game coordinates; see the report printed at the end, and props.json):
  postbox, postbox_flap (child)            left gate pillar, flap hinged at its top edge (rotate about X, negative = open)
  key                                      lying flat on the road at the gate
  crow                                     beak toward +Z, wings along X, at the post-box mouth
  gate_chain                               chain round both gate stiles above the latch + iron padlock
  combo_lock, combo_shackle (child), combo_wheel_0..3 (children)
  combo_hasp (strap, hinged on the jamb), combo_staple (on the door leaf, pivot = door_room pivot)
  radio_dial, radio_needle (child, slides along X), radio_knob (child, turns about Z)
  photo_alt                                unlit image plane over the foyer portrait

    QUICK=1 CTX=0 NOBAKE=1 python scenes/props.py     # fast geometry check
    SHOTS=lock,radio python scenes/props.py            # chosen previews + final bake
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hdkit as K
import textures as TX
import props_art as ART

PI = math.pi
SCENE = 'props'
PREV = os.path.join(bl.WORK, 'previews')
os.makedirs(PREV, exist_ok=True)
CTX = os.environ.get('CTX', '1') == '1'
SHOTS = os.environ.get('SHOTS')
BAKED = os.path.join(os.path.dirname(HERE), '..', 'game', 'assets', 'baked')

sc = bl.reset(threads=2)
bl.world((.022, .032, .046), 1.0)          # exterior night sky (interiors only see it through windows)


# ------------------------------------------------------------------ context scenes (bake + previews only)
def context(fn, tag):
    path = os.path.normpath(os.path.join(BAKED, fn))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    coll = bpy.data.collections.new('ctx_' + tag)
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
        # lamp glass / flames / emissive panes and lantern bodies were shadow-less in their own bakes
        if o.get('kind') == 'glow' or o.get('lm') == 'foyer_noshadow':
            o.visible_shadow = False
    E = bpy.data.objects.new('ctxE_' + tag, None)
    E.instance_type = 'COLLECTION'
    E.instance_collection = coll
    sc.collection.objects.link(E)
    print(f'[props] context {fn}: {len(new)} objects', flush=True)
    return E


ZONES = ('gate', 'foyer', 'hall')
RECV = {z: bpy.data.collections.new('recv_' + z) for z in ZONES}
if CTX:
    for fn, z in (('exterior_hd.glb', 'gate'), ('landscape_road_hd.glb', 'gate'),
                  ('interior_foyer_hd.glb', 'foyer'), ('interior_back_hd.glb', 'hall')):
        RECV[z].objects.link(context(fn, fn.split('_hd')[0]))

# ------------------------------------------------------------------ lights (copied from the owning scenes)
LIGHTS = {z: [] for z in ZONES}
LOG = []


def L(zone, ob, desc):
    LIGHTS[zone].append(ob)
    LOG.append((zone, ob.name, desc))
    return ob


# gate: exterior.py lights()
L('gate', bl.sun((-6, 12, 8), (.6, .7, .92), .09, angle=.35, name='moon_ext'), 'moon sun .09')
L('gate', bl.point((-1.07, 2.22, .62), (1, .6, .28), 55, .05, 'door_lamp'), 'porch lamp (-1.07,2.22,.62) 55W')
L('gate', bl.point((4.2, 2.33, .6), (1, .6, .28), 30, .05, 'side_lamp'), '(4.2,2.33,.6) 30W')
L('gate', bl.area((-3.29, 1.61, -.35), (1.2, 1.4), (-3.29, 1.4, 3), (1, .55, .25), 45, 'win_g'), 'lit window')
L('gate', bl.area((1.23, 4.6, -.4), (.8, 1.0), (1.23, 4.3, 3), (1, .55, .25), 25, 'win_u'), 'upper window')
L('gate', bl.point((-2.86, 3.24, 14.0), (1, .55, .25), 160, .1, 'street_lamp'), 'street lamp 160W at (-2.86,3.24,14) (exterior.py uses y 3.3; lowered 6 cm out of the lamp-globe mesh of landscape_road)')
# foyer: interior_foyer.py lights (lights ON)
L('foyer', bl.point((-1.37, 1.86, -3.25), (1.0, .60, .28), 70, .03, 'lantern_photo'), 'foyer lantern over the photo 70W')
L('foyer', bl.point((-3.38, 1.068 + .16 * .82 - .015, -4.48), (1.0, .55, .24), 16, .025, 'lantern_ledger'), 'ledger lantern 16W')
L('foyer', bl.point((2.30, 1.765, -5.045), (1.0, .58, .26), 24, .025, 'lantern_sofa'), 'sofa wall lantern 24W')
L('foyer', bl.point((-1.285, 2.06, -6.21), (1.0, .62, .32), 35, .05, 'hall_spill'), 'hall lantern spill 35W')
L('foyer', bl.point((-1.15, 2.1, .68), (1.0, .68, .38), 25, .05, 'porch_spill'), 'porch spill 25W')
L('foyer', bl.sun((.35, .75, 1.0), (.55, .66, .90), 1.3, angle=.05, name='moon_foyer'), 'moon through windows 1.3')
# hall: interior_back.py lights
L('hall', bl.point((-1.285, 2.06 - .045 * .72, -6.21), (1.0, .60, .30), 32, .04, 'hall_lamp'), 'hall lantern (-1.285,2.03,-6.21) 32W')
L('hall', bl.point((-1.80, 1.74 - .045 * .63, -9.46), (1.0, .54, .26), 40, .04, 'room_lamp'), 'back-room lantern 40W (behind the door)')
L('hall', bl.spot((-3.9, 3.6, -10.75), (1.6, .95, -10.75), (.55, .68, 1.0), 480, .5, .35, .03, 'window_moon'), 'back-room moon')
L('hall', bl.area((-2.62, 2.37, -10.6), (.5, .45), (1.0, 1.0, -10.6), (.5, .62, .9), 14, 'window_fill'), 'back-room window fill')
for z in ZONES:
    for ob in LIGHTS[z]:
        ob.light_linking.receiver_collection = RECV[z]

# ------------------------------------------------------------------ images + materials
TEXP = lambda n: os.path.join(bl.TEX_DIR, n)
for f in ('props_brass.jpg',):
    if os.path.exists(TEXP(f)):
        os.remove(TEXP(f))
TX.LIBRARY['props_brass'] = lambda: ART.brass(256)
WHEEL_ALB = ART.wheel_digits()
PHOTO_ALB = ART.portrait_alt()
SCALE_IMG = ART.radio_scale()
ART.save_png(WHEEL_ALB, TEXP('props_wheel_digits.png'))
ART.save_png(PHOTO_ALB, TEXP('props_photo_alt.png'))
ART.save_png(SCALE_IMG, TEXP('props_radio_scale.png'))

M = dict(
    red=bl.material('pr_postbox', pbr='rusty_iron', tint=(.80, .38, .32), meters=.45, kind='vc'),
    iron=bl.material('pr_iron', pbr='rusty_iron', tint=(.42, .37, .34), meters=.35, kind='vc'),
    keyi=bl.material('pr_key_iron', pbr='rusty_iron', tint=(.56, .49, .43), meters=.12, kind='vc'),
    wood=bl.material('pr_wood', pbr='mirror_frame_wood', tint=(.9, .78, .64), meters=.18, kind='vc'),
    brass=bl.material('pr_brass', tex='props_brass', meters=.09, kind='vc'),
    steel=bl.material('pr_steel', color=(.16, .16, .155), kind='vc'),
    dark=bl.material('pr_dark', color=(.008, .007, .006), kind='vc'),
    bakelite=bl.material('pr_bakelite', color=(.032, .02, .012), kind='vc'),
    ivory=bl.material('pr_ivory', color=(.72, .64, .48), kind='vc'),
    needle=bl.material('pr_needle', color=(.30, .025, .012), kind='vc'),
    feather=bl.material('pr_feather', color=(.02, .02, .026), kind='vc', double=True),
    crow=bl.material('pr_crow', color=(.024, .024, .03), kind='vc'),
    beak=bl.material('pr_beak', color=(.028, .027, .026), kind='vc'),
    eye=bl.material('pr_eye', color=(.004, .004, .004), kind='vc'),
    glint=bl.material('pr_eye_glint', emit=(1.0, .92, .8), strength=2.0),
    paper=bl.material('pr_paper', color=(.50, .45, .35), kind='vc', double=True),
    straw=bl.material('pr_straw', color=(.26, .19, .10), kind='vc'),
    jute=bl.material('pr_jute', color=(.34, .26, .15), kind='vc'),
    scale=bl.image_material('pr_radio_scale', TEXP('props_radio_scale.png'), unlit=True),
    digits=bl.image_material('pr_combo_digits', TEXP('props_wheel_digits.png'), unlit=True),
    photo=bl.image_material('pr_photo_alt', TEXP('props_photo_alt.png'), unlit=True),
    helper=bl.material('pr_helper', color=(.8, .8, .8), kind='vc'),
)
for k, r in (('brass', .35), ('steel', .4), ('bakelite', .3), ('eye', .1), ('beak', .5)):
    M[k].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = r


# ------------------------------------------------------------------ helpers
def B(name, mat, c, s, **kw):
    return bl.box(name, mat, c, s, **kw)


def subd(ob, lv=1):
    """simple subdivision: gives big vertex-lit faces vertices for the light to live on"""
    md = ob.modifiers.new('sub', 'SUBSURF')
    md.subdivision_type = 'SIMPLE'
    md.levels = md.render_levels = lv
    bl.apply_mods(ob)
    bl.world_uv(ob)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def node(name, parts):
    ob = bl.join(parts, name)
    ob['dyn'] = name
    ob['kind'] = 'vc'          # vertex-lit node (glow / unlit parts are flagged per material)
    return ob


def parent(child, par):
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()


def set_vertex_uvs(ob, uvs):
    uvl = ob.data.uv_layers['UVMap'].data
    for p in ob.data.polygons:
        for li in p.loop_indices:
            uvl[li].uv = uvs[ob.data.loops[li].vertex_index]


class Acc:
    """accumulates many small primitives into one mesh (chain links, feathers)"""
    def __init__(self):
        self.v, self.f = [], []

    def add(self, verts, faces):
        o = len(self.v)
        self.v += [tuple(v) for v in verts]
        self.f += [[i + o for i in f] for f in faces]

    def build(self, name, mat, smooth=True, recalc=True, **kw):
        ob = bl.mesh(name, mat, self.v, self.f, **kw)
        if recalc:
            K.recalc(ob)
        return K.smooth(ob, smooth)


def ring_geo(c, T, N, a, b, r, seg=10, tseg=4):
    """elliptical ring (chain link / key bow): centre line a along T, b along N, wire radius r"""
    c, T, N = Vector(c), Vector(T).normalized(), Vector(N).normalized()
    Bn = T.cross(N).normalized()
    verts, faces = [], []
    for i in range(seg):
        t = 2 * PI * i / seg
        p = c + T * (a * math.cos(t)) + N * (b * math.sin(t))
        rad = (T * (b * math.cos(t)) + N * (a * math.sin(t))).normalized()
        for j in range(tseg):
            ph = 2 * PI * j / tseg + PI / tseg
            verts.append(p + (rad * math.cos(ph) + Bn * math.sin(ph)) * r)
    for i in range(seg):
        for j in range(tseg):
            i2, j2 = (i + 1) % seg, (j + 1) % tseg
            faces.append([i * tseg + j, i * tseg + j2, i2 * tseg + j2, i2 * tseg + j])
    return verts, faces


def resample(pts, step):
    P = [Vector(p) for p in pts]
    seg = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]
    total = sum(seg)
    out, i, acc = [], 0, 0.0
    for k in range(int(total / step) + 1):
        s = k * step
        while i < len(seg) - 1 and acc + seg[i] < s:
            acc += seg[i]
            i += 1
        t = min(1.0, (s - acc) / max(seg[i], 1e-9))
        out.append((P[i].lerp(P[i + 1], t), (P[i + 1] - P[i]).normalized()))
    return out


def chain(acc, pts, pitch=.0205, a=.0128, b=.0074, r=.0033, seg=10, tseg=4):
    n = 0
    for k, (p, T) in enumerate(resample(pts, pitch)):
        ref = Vector((0, 1, 0)) if abs(T.y) < .8 else Vector((0, 0, 1))
        N = (ref - T * T.dot(ref)).normalized()
        if k % 2:
            N = T.cross(N).normalized()
        acc.add(*ring_geo(p, T, N, a, b, r, seg, tseg))
        n += 1
    return n


def feather(acc, base, d, length, w0, w1, droop=.006, lift=0.0, n=4):
    """flat tapered feather (quad strip with a raised rachis) from base along d"""
    base, T = Vector(base), Vector(d).normalized()
    Y = Vector((0, 1, 0))
    W = Y.cross(T)
    W = W.normalized() if W.length > 1e-6 else Vector((1, 0, 0))
    verts, faces = [], []
    for i in range(n + 1):
        t = i / n
        c = base + T * (length * t) - Y * (droop * t * t) + Y * lift
        hw = (w0 + (w1 - w0) * t) * (1 - .65 * t ** 4)
        verts += [c + W * hw, c + Y * .0012, c - W * hw]
    for i in range(n):
        a = i * 3
        faces += [[a, a + 3, a + 4, a + 1], [a + 1, a + 4, a + 5, a + 2]]
    acc.add(verts, faces)


def zone_of(ob):
    zs = [(ob.matrix_world @ Vector(c)).y * -1 for c in ob.bound_box]
    z = sum(zs) / len(zs)
    return 'gate' if z > 6 else ('foyer' if z > -5.3 else 'hall')


NODES = []      # (name, pivot, note) for the report


def note(name, pivot, text):
    NODES.append((name, tuple(round(v, 4) for v in pivot), text))


# ================================================================== GATE: post box on the left pillar
# Pillar render face measured in exterior_hd.glb: z = 8.433 (damp coat, y < ~1.05) / 8.430 above;
# the brass "16" plaque occupies x -1.57..-1.23, y 1.165..1.415 (front z 8.451), so the box hangs
# BELOW the plaque (body y .80..1.10), centred on the pillar (x -1.40).
X0 = -1.40
ZW = 8.428                      # back of the mounting plate (5 mm into the render)
ZF = 8.5535                     # front face of the box
PB_PV = (X0, .955, 8.4335)
D = dict(dyn='postbox', pivot=PB_PV)
pb = []
pb.append(subd(B('pb_plate', M['red'], (X0, .955, ZW + .0055), (.28, .37, .011), bevel=.003, **D)))
for sx in (-1, 1):
    pb.append(subd(B('pb_side', M['red'], (X0 + sx * .118, .951, 8.4965), (.004, .302, .115), bevel=.0012, **D)))
pb.append(B('pb_bottom', M['red'], (X0, .802, 8.4965), (.24, .004, .115), **D))
pb.append(B('pb_topin', M['red'], (X0, 1.098, 8.4965), (.24, .004, .115), **D))
pb.append(subd(B('pb_hood', M['red'], (X0, 1.112, 8.5025), (.262, .008, .13), rot=(.141, 0, 0), bevel=.002, **D)))
pb.append(B('pb_hood_lip', M['red'], (X0, 1.098, 8.5665), (.262, .014, .004), rot=(.141, 0, 0), bevel=.0012, **D))
for sx in (-1, 1):
    pb.append(B('pb_hood_side', M['red'], (X0 + sx * .1305, 1.103, 8.503), (.004, .014, .128), rot=(.141, 0, 0), **D))
# front: lower panel, top rail, stiles around the letter opening (x -1.49..-1.31, y .965..1.085)
pb.append(subd(B('pb_front', M['red'], (X0, .8825, ZF - .003), (.24, .165, .006), bevel=.0015, **D)))
pb.append(B('pb_rail', M['red'], (X0, 1.0925, ZF - .003), (.24, .015, .006), bevel=.001, **D))
for sx in (-1, 1):
    pb.append(B('pb_stile', M['red'], (X0 + sx * .105, 1.025, ZF - .003), (.03, .12, .006), bevel=.001, **D))
# raised door frame on the lower panel, with a little brass lock and turn button
for (cx, cy, w, h) in ((X0, .952, .2, .006), (X0, .813, .2, .006), (X0 - .097, .8825, .006, .145), (X0 + .097, .8825, .006, .145)):
    pb.append(B('pb_frame', M['red'], (cx, cy, ZF + .002), (w, h, .004), bevel=.0012, **D))
pb.append(B('pb_esc', M['brass'], (X0 + .07, .90, ZF + .0015), (.018, .03, .003), bevel=.001, **D))
pb.append(B('pb_keyhole', M['dark'], (X0 + .07, .897, ZF + .0032), (.004, .012, .001), **D))
pb.append(bl.cyl('pb_turn', M['iron'], (X0, .86, ZF + .006), .009, .012, seg=10, rot=(PI / 2, 0, 0), **D))
pb.append(B('pb_turn_bar', M['iron'], (X0, .86, ZF + .0125), (.022, .005, .004), bevel=.001, **D))
# rivets round the panel and on the plate, hex bolts through the plate
for cx in np.linspace(X0 - .1, X0 + .1, 5):
    for cy in (.822, .943):
        pb.append(bl.sphere('pb_rivet', M['red'], (cx, cy, ZF + .004), (.0034, .0034, .0022), seg=8, rings=4, **D))
for sx in (-1, 1):
    for cy in (.79, 1.12):
        pb.append(bl.cyl('pb_bolt', M['iron'], (X0 + sx * .131, cy, ZW + .0125), .0075, .006, seg=6, rot=(PI / 2, 0, 0), **D))
        pb.append(bl.cyl('pb_bolt_end', M['iron'], (X0 + sx * .131, cy, ZW + .0165), .0035, .004, seg=8, rot=(PI / 2, 0, 0), **D))
    # fixed hinge knuckles either side of the flap
    pb.append(bl.cyl('pb_knuckle', M['red'], (X0 + sx * .1125, 1.090, ZF + .006), .0055, .016, seg=10, rot=(0, 0, PI / 2), **D))
# inside: old letters, straw, a black feather (it is the crow's nest)
pb.append(B('pb_letter', M['paper'], (X0 - .02, .807, 8.49), (.16, .003, .09), rot=(0, .25, 0), **D))
pb.append(B('pb_letter', M['paper'], (X0 + .03, .811, 8.50), (.13, .003, .085), rot=(.05, -.4, 0), **D))
rs = np.random.default_rng(16)
for k in range(16):
    a = rs.uniform(0, PI)
    cx, cz = X0 + rs.uniform(-.08, .08), rs.uniform(8.46, 8.53)
    L_ = rs.uniform(.06, .12)
    pb.append(bl.rod('pb_straw', M['straw'], (cx - math.cos(a) * L_ / 2, .815 + rs.uniform(0, .01), cz - math.sin(a) * L_ / 2),
                     (cx + math.cos(a) * L_ / 2, .815 + rs.uniform(0, .02), cz + math.sin(a) * L_ / 2), .0015, seg=4, **D))
fa = Acc()
feather(fa, (X0 + .05, .822, 8.535), (-.5, .05, -1), .08, .007, .005)
pb.append(fa.build('pb_feather', M['feather'], recalc=False, **D))
postbox = node('postbox', pb)
note('postbox', PB_PV, 'rusty red iron letter box, flush on the LEFT pillar front (render z 8.433), below the "16" plaque; '
     'body x -1.52..-1.28, y .80..1.10, front z 8.5535. Pivot = back centre on the wall.')

# flap: hinged at its top edge, covers the opening
FL_PV = (X0, 1.090, ZF + .006)
D = dict(dyn='postbox_flap', pivot=FL_PV)
fl = [subd(B('fl_plate', M['red'], (X0, 1.0285, ZF + .006), (.214, .121, .005), bevel=.0015, **D)),
      bl.cyl('fl_knuckle', M['red'], FL_PV, .0055, .19, seg=10, rot=(0, 0, PI / 2), **D),
      B('fl_lip', M['red'], (X0, .9715, ZF + .012), (.12, .004, .014), rot=(-.45, 0, 0), bevel=.001, **D)]
for cx in (X0 - .085, X0 + .085):
    fl.append(bl.sphere('fl_rivet', M['red'], (cx, 1.074, ZF + .0095), (.0035, .0035, .002), seg=8, rings=4, **D))
for cy in (1.005, 1.022, 1.039):        # embossed ribs
    fl.append(B('fl_rib', M['red'], (X0, cy, ZF + .0095), (.15, .004, .002), bevel=.0008, **D))
flap = node('postbox_flap', fl)
parent(flap, postbox)
note('postbox_flap', FL_PV, 'child of postbox. Hinge axis = world X through the pivot. rotation.x < 0 swings the bottom '
     'edge OUT (+Z) and up: -1.9 rad = wide open. Opening behind it: x -1.49..-1.31, y .965..1.085.')

# ================================================================== GATE: key (lies flat on the road; road surface y = 0.000 there)
KP = (-1.35, .004, 8.75)
kx, ky, kz = KP
D = dict(dyn='key', pivot=KP)
ka = Acc()
ka.add(*ring_geo((kx - .031, ky, kz), (1, 0, 0), (0, 0, 1), .0128, .0112, .0029, seg=16, tseg=6))
ka.add(*ring_geo((kx - .031, ky, kz), (1, 0, 0), (0, 0, 1), .0062, .0052, .0016, seg=10, tseg=4))
kp = [ka.build('key_bow', M['keyi'], **D)]
for k in range(4):        # spokes between the outer and inner bow (a trefoil-ish old key bow)
    a = PI / 4 + k * PI / 2
    kp.append(bl.rod('key_spoke', M['keyi'], (kx - .031 + .0062 * math.cos(a), ky, kz + .0052 * math.sin(a)),
                     (kx - .031 + .0125 * math.cos(a), ky, kz + .011 * math.sin(a)), .0013, seg=5, **D))
kp.append(bl.rod('key_collar', M['keyi'], (kx - .0185, ky, kz), (kx - .012, ky, kz), .0047, seg=10, **D))
kp.append(bl.rod('key_shaft', M['keyi'], (kx - .012, ky, kz), (kx + .040, ky, kz), .0031, seg=10, **D))
kp.append(bl.rod('key_ring', M['keyi'], (kx + .019, ky, kz), (kx + .022, ky, kz), .0040, seg=10, **D))
for (x0_, x1_, z1_) in ((.027, .0315, .0185), (.0325, .0355, .0135), (.0365, .0400, .0175)):
    kp.append(B('key_bit', M['keyi'], (kx + (x0_ + x1_) / 2, ky, kz - (.003 + z1_) / 2), (x1_ - x0_, .0034, z1_ - .003), bevel=.0006, **D))
kp.append(bl.sphere('key_tip', M['keyi'], (kx + .0402, ky, kz), .0031, seg=8, rings=5, **D))
# jute string through the bow and a small wooden tag
ks = [(kx - .0425, ky + .0012, kz - .002), (kx - .05, ky + .0005, kz + .004), (kx - .06, ky, kz + .009), (kx - .067, ky, kz + .012)]
kp.append(K.tube('key_jute', M['jute'], ks, .0011, seg=4, **D))
kp.append(B('key_tag', M['wood'], (kx - .083, ky - .0012, kz + .016), (.032, .0028, .019), rot=(0, .3, 0), bevel=.0008, **D))
kp.append(bl.cyl('key_tag_hole', M['dark'], (kx - .0705, ky + .0003, kz + .0115), .0018, .0012, seg=6, **D))
key = node('key', kp)
note('key', KP, 'old iron key, 8.6 cm (bow -X, bit +X, bit teeth toward -Z), lying flat: underside at y 0.0006 '
     '(the road at x -1.35, z 8.75 is y 0.000, so spawn at y .004 not .03). Jute string + wooden tag on the bow side.')

# ================================================================== GATE: crow (beak +Z, wings along X), at the post-box mouth
CP = (-1.40, 1.045, 8.70)
WING_UP = .55          # wing dihedral, rad


def crow(C):
    cx, cy, cz = C
    P = lambda x, y, z: (cx + x, cy + y, cz + z)
    D = dict(dyn='crow', pivot=C)
    parts = []
    sv = [P(0, 0, -.088), P(0, .003, -.056), P(0, 0, -.012), P(0, .006, .034), P(0, .02, .07), P(0, .031, .103), P(0, .031, .128)]
    sr = [(.012, .008), (.03, .024), (.042, .034), (.039, .033), (.025, .023), (.025, .024), (.015, .014)]
    parts.append(bl.skin('crow_body', M['crow'], sv, [(i, i + 1) for i in range(6)], sr, subdiv=2, **D))
    parts.append(bl.rod('crow_beak', M['beak'], P(0, .033, .124), P(0, .023, .173), .0095, seg=8, r2=.0009, **D))
    parts.append(bl.rod('crow_beak_lo', M['beak'], P(0, .025, .124), P(0, .02, .163), .0068, seg=8, r2=.0008, **D))
    for s in (-1, 1):
        parts.append(bl.sphere('crow_eye', M['eye'], P(s * .0185, .037, .117), .0049, seg=8, rings=6, **D))
        parts.append(bl.sphere('crow_glint', M['glint'], P(s * .0225, .0385, .1195), .0013, seg=6, rings=4, **D))
        # tucked legs + toes
        parts.append(bl.rod('crow_leg', M['beak'], P(s * .012, -.026, -.004), P(s * .012, -.034, -.046), .0027, seg=5, **D))
        for t in (-.4, 0, .4):
            parts.append(bl.rod('crow_toe', M['beak'], P(s * .012, -.034, -.046), P(s * .012 + .012 * math.sin(t), -.036, -.06), .0013, seg=4, **D))
    fa = Acc()
    for s in (-1, 1):
        S, E, W, H = Vector(P(s * .028, .019, .03)), Vector(P(s * .075, .031, .006)), Vector(P(s * .125, .041, .024)), Vector(P(s * .16, .043, .012))
        T = [Vector(P(s * .03, .02, -.042)), Vector(P(s * .07, .03, -.05)), Vector(P(s * .112, .036, -.036)), Vector(P(s * .15, .040, -.012))]
        # raise the wing (dihedral) about the shoulder so it reads as a surface from the front
        Rw = Matrix.Rotation(s * WING_UP, 3, 'Z')
        piv = Vector(P(s * .02, .015, 0))
        rot = lambda p: piv + Rw @ (Vector(p) - piv)
        S, E, W, H = rot(S), rot(E), rot(W), rot(H)
        T = [rot(p) for p in T]
        LE = [S, E, W, H]
        verts, faces = [], []
        for i in range(4):
            m = (LE[i] + T[i]) / 2 + Vector((0, .0075, 0))
            verts += [LE[i], m, T[i]]
        for i in range(3):
            a = i * 3
            f1, f2 = [a, a + 3, a + 4, a + 1], [a + 1, a + 4, a + 5, a + 2]
            faces += [f1[::-1], f2[::-1]] if s > 0 else [f1, f2]
        fa.add(verts, faces)
        parts.append(K.tube('crow_wing_lead', M['crow'], [tuple(p) for p in LE], [.009, .0075, .006, .004], seg=6, **D))
        # primaries: fingered fan at the hand
        for k in range(6):
            t = k / 5
            base = H.lerp(W, t) + Vector((0, -.002 - .0012 * k, -.004))
            al = .25 - 1.0 * t
            d = Rw @ Vector((s * math.cos(al), -.04, math.sin(al)))
            feather(fa, base, d, (.075, .085, .088, .084, .076, .066)[k], .0125, .0085, droop=.008, lift=.0012 * (5 - k))
        # secondaries along the trailing edge
        for k in range(7):
            t = k / 6
            base = rot(P(s * (.118 - .085 * t), .036 - .014 * t, -.016 - .022 * t))
            feather(fa, base, Rw @ Vector((s * .22, -.03, -1)), .05 - .008 * t, .015, .012, droop=.004, lift=.0008 * (k % 2))
    for k in range(7):      # tail fan
        b_ = -.35 + .7 * k / 6
        feather(fa, P(0, .003 + .001 * (k % 2), -.074), (math.sin(b_), .05, -math.cos(b_)), .1 - .012 * abs(b_), .011, .013, droop=-.004)
    parts.append(fa.build('crow_feathers', M['feather'], recalc=False, **D))
    return node('crow', parts)


crow_ob = crow(CP)
crow_ob.visible_shadow = False        # hidden in the box at rest: must not shade the post box in the bake
crow_ob.visible_diffuse = False
note('crow', CP, 'black crow, 48 cm span (wings along X), beak toward +Z (three.js lookAt(camera) points it at you), '
     'body centre = pivot, resting just in front of the post-box opening. Eyes have tiny glow glints.')

# ================================================================== GATE: chain + padlock across both wing stiles
# measured: wing end stiles x -.065..-.015 / .015..065, z 8.095..8.145; brass drop latch in front
# (x -.15..+.01, y .965..1.035, z up to 8.205). The chain wraps both stiles twice above the latch.
def loop_pt(th, y):
    c, s = math.cos(th), math.sin(th)
    return (.079 * math.copysign(abs(c) ** .55, c), y, 8.12 + .037 * math.copysign(abs(s) ** .55, s))


th0, th1 = PI / 2 + .30, PI / 2 + .30 + 4 * PI - .60
helix = [loop_pt(th0 + (th1 - th0) * i / 240, 1.105 + .085 * i / 240) for i in range(241)]
hangL = [(-.006, 1.07, 8.236), (-.016, 1.078, 8.22), (-.03, 1.093, 8.188), helix[0]]
hangR = [helix[-1], (.034, 1.17, 8.182), (.024, 1.12, 8.212), (.006, 1.073, 8.236)]
GC_PV = (0, .99, 8.234)
D = dict(dyn='gate_chain', pivot=GC_PV)
ca = Acc()
nlinks = chain(ca, hangL + helix[1:-1] + hangR)
gc = [ca.build('gc_links', M['iron'], **D)]
# heavy old iron padlock
gc.append(subd(B('gc_body', M['iron'], (0, .99, 8.234), (.072, .062, .03), bevel=.011, **D)))
for cy in (.968, 1.012):
    gc.append(B('gc_band', M['iron'], (0, cy, 8.234), (.074, .006, .032), bevel=.002, **D))
sh = [(-.021, 1.0, 8.234), (-.021, 1.04, 8.234)] + [(-.021 * math.cos(a), 1.04 + .021 * math.sin(a), 8.234) for a in np.linspace(0, PI, 9)[1:-1]] + [(.021, 1.04, 8.234), (.021, 1.0, 8.234)]
gc.append(K.tube('gc_shackle', M['steel'], sh, .0062, seg=8, **D))
gc.append(B('gc_esc', M['brass'], (0, .985, 8.2505), (.02, .03, .003), bevel=.001, **D))
gc.append(bl.cyl('gc_keyhole', M['dark'], (0, .99, 8.2525), .0036, .0012, seg=8, rot=(PI / 2, 0, 0), **D))
gc.append(B('gc_keyslot', M['dark'], (0, .982, 8.2525), (.0028, .012, .0012), **D))
for sx in (-1, 1):
    for cy in (.97, 1.01):
        gc.append(bl.sphere('gc_rivet', M['brass'], (sx * .026, cy, 8.2495), (.0028, .0028, .0016), seg=8, rings=4, **D))
gate_chain = node('gate_chain', gc)
note('gate_chain', GC_PV, f'{nlinks} iron links wrapped twice round both gate-wing end stiles (y 1.105..1.19, above '
     'the brass latch), ends hanging to a heavy iron padlock in front of the latch (body centre = pivot). Hide on unlock.')

# ================================================================== HALL: hasp + 4-wheel brass combination padlock
# measured on interior_back_hd.glb: door leaf corridor face z -7.567 (right stile x .541..671),
# jamb front face z -7.460 (x .67..81). Existing latch/knob/ring/bolt occupy x .43..59, y .97..1.24,
# so the hasp and lock sit on the right stile at x .60.
ZD, ZJ = -7.567, -7.460
SX, SY = .60, 1.125                   # staple eye (shackle passes through it)
DOOR_PV = (-.671, .09, -7.62)
D = dict(dyn='combo_staple', pivot=DOOR_PV)
st = [B('st_plate', M['iron'], (SX, SY, ZD + .002), (.034, .078, .004), bevel=.001, **D)]
loop = [(SX, SY - .009, ZD + .004), (SX, SY - .009, ZD + .028)] + \
       [(SX, SY - .009 * math.cos(a), ZD + .028 + .009 * math.sin(a)) for a in np.linspace(0, PI, 7)[1:-1]] + \
       [(SX, SY + .009, ZD + .028), (SX, SY + .009, ZD + .004)]
st.append(K.tube('st_eye', M['iron'], loop, .0034, seg=6, **D))
for cy in (SY - .03, SY + .03):
    st.append(bl.cyl('st_screw', M['iron'], (SX, cy, ZD + .0045), .0042, .0018, seg=8, rot=(PI / 2, 0, 0), **D))
staple = node('combo_staple', st)
note('combo_staple', DOOR_PV, 'staple plate + eye screwed to the door leaf; its pivot IS the door_room pivot: give it the '
     'same rotation as door_room (or reparent it to door_room) so it swings with the door.')

HG_PV = (.78, SY, ZJ + .0056)
D = dict(dyn='combo_hasp', pivot=HG_PV)
hs = [B('hs_door', M['iron'], (.6165, SY, ZD + .0065), (.103, .044, .005), bevel=.0012, **D)]
hs[0] = subd(hs[0])
hs.append(B('hs_bend', M['iron'], (.6660, SY, (ZD + .004 + ZJ + .005) / 2), (.005, .044, (ZJ + .005) - (ZD + .004)), bevel=.001, **D))
hs.append(B('hs_jamb', M['iron'], (.7205, SY, ZJ + .0025), (.111, .044, .005), bevel=.0012, **D))
hs.append(bl.cyl('hs_knuckle', M['iron'], HG_PV, .0056, .044, seg=10, **D))
hs.append(bl.sphere('hs_end', M['iron'], (.567, SY, ZD + .0065), (.004, .022, .0028), seg=8, rings=4, **D))
hs.append(B('hs_slotrim', M['dark'], (SX, SY, ZD + .0092), (.016, .024, .0008), **D))
hasp = node('combo_hasp', hs)
note('combo_hasp', HG_PV, 'iron hasp strap, hinged on the jamb face, cranked round the jamb edge onto the door, its slot over '
     'the staple. Hinge axis = world Y through the pivot; rotation.y > 0 swings it open toward the corridor (~+1.6 rad '
     'clears the door). Swing it before opening the door.')
# fixed hinge leaf on the jamb (static)
B('hs_leaf', M['iron'], (.7955, SY, ZJ + .002), (.021, .07, .004), bevel=.001, lm='hall')
for cy in (SY - .0295, SY + .0295):
    bl.cyl('hs_fixknuckle', M['iron'], (.78, cy, ZJ + .0056), .0056, .015, seg=10, lm='hall')
    bl.cyl('hs_leafscrew', M['iron'], (.797, cy, ZJ + .0045), .0035, .0016, seg=8, rot=(PI / 2, 0, 0), lm='hall')

# the lock
LZ = ZD + .022                        # lock mid-plane = the shackle's plane through the staple eye
LBT = SY - .037                       # body top
LP = (SX, LBT - .033, LZ)             # body centre
BW, BH, BD = .095, .066, .032
ZFR = LZ + BD / 2                     # body front face
WY, WR, WHW = LP[1] - .004, .0125, .0067
WZ = ZFR - .0045                      # wheel axis (wheels stand .008 proud of the front)
D = dict(dyn='combo_lock', pivot=LP)
lk = [subd(B('lk_body', M['brass'], LP, (BW, BH, BD), bevel=.006, **D))]
for sy in (1, -1):          # window rails above / below the wheels
    lk.append(B('lk_rail', M['brass'], (SX, WY + sy * .011, ZFR + .004), (.08, .007, .010), bevel=.0015, **D))
for k in range(5):          # fins between and beside the wheels
    lk.append(B('lk_fin', M['brass'], (SX + (k - 2) * .018, WY, ZFR + .0005), (.0018, .022, .016), **D))
lk.append(B('lk_window', M['dark'], (SX, WY, ZFR - .0035), (.078, .019, .001), **D))
for sx in (-1, 1):
    lk.append(bl.cyl('lk_screw', M['brass'], (SX + sx * .036, LP[1] - .025, ZFR + .0005), .0026, .0012, seg=8, rot=(PI / 2, 0, 0), **D))
    lk.append(bl.cyl('lk_shackle_hole', M['dark'], (SX + sx * .024, LBT + .0003, LZ), .0052, .0008, seg=8, **D))
lk.append(B('lk_mark', M['needle'], (SX - .0395, WY, ZFR + .0012), (.0035, .0012, .0008), **D))     # red index mark at the reading line
lock = node('combo_lock', lk)
note('combo_lock', LP, f'brass 4-wheel combination padlock {BW * 100:.1f} x {BH * 100:.1f} x {BD * 100:.1f} cm, '
     f'front face toward +Z at z {ZFR:.4f}. Hangs by its shackle through the hasp staple.')

SH_PV = (SX - .024, LBT, LZ)
D = dict(dyn='combo_shackle', pivot=SH_PV)
shp = [(SX - .024, LBT - .012, LZ), (SX - .024, SY - .025, LZ)] + \
      [(SX - .024 * math.cos(a), SY - .025 + .024 * math.sin(a), LZ) for a in np.linspace(0, PI, 11)[1:-1]] + \
      [(SX + .024, SY - .025, LZ), (SX + .024, LBT - .012, LZ)]
shackle = K.tube('combo_shackle', M['steel'], shp, .0042, seg=8, **D)
shackle['dyn'] = 'combo_shackle'
parent(shackle, lock)
note('combo_shackle', SH_PV, 'child of combo_lock. Unlock: translate +Y ~.012, then rotate about Y (pivot on the left leg).')

for i in range(4):
    cx = SX + (i - 1.5) * .018
    PV = (cx, WY, WZ)
    seg = 40
    verts, uvs, faces = [], [], []
    for side in (0, 1):
        for k in range(seg + 1):
            ph = 2 * PI * k / seg
            verts.append((cx + (WHW if side else -WHW), WY + WR * math.sin(ph), WZ + WR * math.cos(ph)))
            uvs.append((.06 + .88 * side, k / seg + .05))
    for k in range(seg):
        faces.append([k, seg + 1 + k, seg + 1 + k + 1, k + 1])
    # knurled side rims (map onto the dark rim column of the digit texture)
    for side in (0, 1):
        o = len(verts)
        x = cx + (WHW if side else -WHW)
        xo = x + (.0011 if side else -.0011)
        for k in range(seg + 1):
            ph = 2 * PI * k / seg
            rr = WR + (.0007 if k % 2 else .0002)
            for xx in (x, xo):
                verts.append((xx, WY + rr * math.sin(ph), WZ + rr * math.cos(ph)))
                uvs.append((.02, k / seg + .05))
        for k in range(seg):
            a = o + 2 * k
            faces.append([a, a + 1, a + 3, a + 2] if side else [a, a + 2, a + 3, a + 1])
        c0 = len(verts)
        verts.append((xo, WY, WZ))
        uvs.append((.02, .5))
        for k in range(seg):
            a = o + 2 * k + 1
            faces.append([c0, a + 2, a] if side else [c0, a, a + 2])
    w = bl.mesh(f'combo_wheel_{i}', M['digits'], verts, faces, dyn=f'combo_wheel_{i}', pivot=PV)
    set_vertex_uvs(w, uvs)
    K.smooth(w)
    parent(w, lock)
    note(f'combo_wheel_{i}', PV, f'child of combo_lock, {"leftmost" if i == 0 else ("rightmost" if i == 3 else "")} '
         f'wheel (as seen from the corridor). Axis = local/world +X through the pivot.')

# ================================================================== FOYER: radio tuning scale, needle, knob
# measured: radio front face z -3.189 (body x 2.57..3.19, y .972..1.332); old painted dial x 2.94..3.15, y 1.142..1.282;
# knobs (r .022) at x 2.97 / 3.05 / 3.13, y 1.057, front z -3.159.
RZF = -3.189
RD_PV = (3.045, 1.212, RZF)
D = dict(dyn='radio_dial', pivot=RD_PV)
rd = []
sc_ob = bl.mesh('rd_scale', M['scale'], [(2.940, 1.142, RZF + .0012), (3.150, 1.142, RZF + .0012), (3.150, 1.282, RZF + .0012), (2.940, 1.282, RZF + .0012)],
                [(0, 1, 2, 3)], **D)
set_vertex_uvs(sc_ob, [(0, 0), (1, 0), (1, 1), (0, 1)])
rd.append(sc_ob)
for (cx, cy, w, h) in ((3.045, 1.1375, .226, .009), (3.045, 1.2865, .226, .009), (2.9355, 1.212, .009, .158), (3.1545, 1.212, .009, .158)):
    rd.append(B('rd_bezel', M['brass'], (cx, cy, RZF + .004), (w, h, .008), bevel=.0025, **D))
for (cx, cy) in ((2.9355, 1.1375), (3.1545, 1.1375), (2.9355, 1.2865), (3.1545, 1.2865)):
    rd.append(bl.cyl('rd_bezel_screw', M['brass'], (cx, cy, RZF + .0085), .0028, .0012, seg=8, rot=(PI / 2, 0, 0), **D))
dial = node('radio_dial', rd)
note('radio_dial', RD_PV, 'brass-bezelled, back-lit tuning scale (unlit image, warm amber) on the radio front over the old '
     'painted dial, x 2.940..3.150, y 1.142..1.282, z -3.1878. Stays put; holds radio_needle and radio_knob.')

ND_PV = (3.045, 1.212, RZF + .0026)
D = dict(dyn='radio_needle', pivot=ND_PV)
nd = [B('nd_wire', M['needle'], (3.045, 1.212, RZF + .0026), (.0017, .124, .0012), **D),
      B('nd_carriage', M['dark'], (3.045, 1.146, RZF + .0028), (.006, .008, .0016), **D),
      B('nd_carriage_t', M['dark'], (3.045, 1.278, RZF + .0028), (.006, .008, .0016), **D)]
needle = node('radio_needle', nd)
parent(needle, dial)
note('radio_needle', ND_PV, 'child of radio_dial. Slides along X only: world x 2.955 (left end, 550 kc/s) .. 3.135 '
     '(right end, 1600 kc/s), i.e. position.x offset -0.090..+0.090 from rest (rest = centre of the scale).')

KN_PV = (3.13, 1.057, RZF)
D = dict(dyn='radio_knob', pivot=KN_PV)
kseg = 28
kv, kf = [], []
prof = [(.0300, 0), (.0300, .0025), (.0272, .0030), (.0272, .028), (.0250, .033), (.0215, .035)]
for j, (r_, dz) in enumerate(prof):
    for k in range(kseg):
        a = 2 * PI * k / kseg
        rr = r_ - (.0012 if (2 <= j <= 3 and k % 2) else 0)       # knurled grip
        kv.append((3.13 + rr * math.cos(a), 1.057 + rr * math.sin(a), RZF + dz))
for j in range(len(prof) - 1):
    for k in range(kseg):
        a, b = j * kseg + k, j * kseg + (k + 1) % kseg
        kf.append([a, b, b + kseg, a + kseg])
kf.append(list(range((len(prof) - 1) * kseg, len(prof) * kseg)))
kn = [K.smooth(bl.mesh('kn_body', M['bakelite'], kv, kf, **D))]
K.recalc(kn[0])
kn.append(bl.cyl('kn_cap', M['brass'], (3.13, 1.057, RZF + .0355), .009, .0014, seg=14, rot=(PI / 2, 0, 0), **D))
kn.append(B('kn_pointer', M['ivory'], (3.13, 1.057 + .0145, RZF + .0352), (.0024, .011, .0008), **D))
knob = node('radio_knob', kn)
parent(knob, dial)
note('radio_knob', KN_PV, 'child of radio_dial: big knurled bakelite tuning knob over the old right-hand knob. Turns about '
     'world Z (axis out of the radio) through the pivot; ivory pointer line points +Y at rest.')

# ================================================================== FOYER: changed photograph (unlit plane over the portrait)
FX, FY, FZ, TILT = -1.10, 1.225, -3.30, -0.16
IW, IH, DZ = .33, .40, .0075


def tilted(dx, dy, dz):
    ct, st_ = math.cos(TILT), math.sin(TILT)
    return (FX + dx, FY + dy * ct - dz * st_, FZ + dy * st_ + dz * ct)


PH_PV = tilted(0, 0, DZ)
ph = bl.mesh('photo_alt', M['photo'], [tilted(-IW / 2, -IH / 2, DZ), tilted(IW / 2, -IH / 2, DZ), tilted(IW / 2, IH / 2, DZ), tilted(-IW / 2, IH / 2, DZ)],
             [(0, 1, 2, 3)], dyn='photo_alt', pivot=PH_PV, orient=(TILT, 0, 0))
set_vertex_uvs(ph, [(0, 0), (1, 0), (1, 1), (0, 1)])
note('photo_alt', PH_PV, f'unlit (material extras unlit_map) image plane, node rotation x = {TILT} (same tilt as the frame), '
     f'{IW} x {IH} m, 1.5 mm in front of the portrait print (exactly its outline). Hidden until the photo changes.')

# ================================================================== zones, pre-lit unlit images
meshes = [o for o in sc.objects if o.type == 'MESH']
for o in meshes:
    RECV[zone_of(o)].objects.link(o)


def bake_helpers(helpers):
    """vertex-colour bake of throw-away helper meshes -> raw irradiance per vertex"""
    for o in helpers:
        RECV[zone_of(o)].objects.link(o)
        ca = o.data.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
        o.data.color_attributes.active_color = ca
    bl._select(helpers)
    sc.render.bake.use_pass_direct = True
    sc.render.bake.use_pass_indirect = True
    sc.render.bake.use_pass_color = False
    sc.cycles.bake_type = 'DIFFUSE'
    bpy.ops.object.bake(type='DIFFUSE', target='VERTEX_COLORS', use_clear=True)
    out = []
    for o in helpers:
        me = o.data
        col = np.array([c for d in me.color_attributes['Col'].data for c in d.color], np.float32).reshape(-1, 4)[:, :3]
        vi = np.array([l.vertex_index for l in me.loops])
        per = np.zeros((len(me.vertices), 3), np.float32)
        cnt = np.zeros(len(me.vertices), np.float32)
        np.add.at(per, vi, col)
        np.add.at(cnt, vi, 1)
        out.append(per / np.maximum(cnt, 1)[:, None])
        bpy.data.objects.remove(o)
    return out


NX, NY = 16, 20
hv = [tilted(-IW / 2 + IW * i / NX, -IH / 2 + IH * j / NY, DZ + .0005) for j in range(NY + 1) for i in range(NX + 1)]
hf = [(j * (NX + 1) + i, j * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i + 1, (j + 1) * (NX + 1) + i) for j in range(NY) for i in range(NX)]
h_photo = bl.mesh('h_photo', M['helper'], hv, hf)
wz = WZ + WR + .0006
h_wheel = bl.mesh('h_wheel', M['helper'], [(SX - .03, WY - .004, wz), (SX + .03, WY - .004, wz), (SX + .03, WY + .004, wz), (SX - .03, WY + .004, wz)], [(0, 1, 2, 3)])
print('[props] pre-baking irradiance for the unlit images', flush=True)
irr_photo, irr_wheel = bake_helpers([h_photo, h_wheel])
g = irr_photo.reshape(NY + 1, NX + 1, 3)[::-1]          # rows top -> bottom
for _ in range(5):                                      # light denoise of the bake grid
    gp = np.pad(g, ((1, 1), (1, 1), (0, 0)), mode='edge')
    g = (gp[1:-1, 1:-1] * 4 + gp[:-2, 1:-1] + gp[2:, 1:-1] + gp[1:-1, :-2] + gp[1:-1, 2:]) / 8
from PIL import Image, ImageFilter
H_, W_ = PHOTO_ALB.shape[:2]
irr_img = np.stack([np.asarray(Image.fromarray(g[..., c]).resize((W_, H_), Image.BICUBIC)) for c in range(3)], -1)
irr_img = np.maximum(irr_img, 0)
ART.save_png(ART.prelight(PHOTO_ALB, irr_img), TEXP('props_photo_alt.png'))
wheel_irr = irr_wheel.mean(0)
ART.save_png(ART.prelight(WHEEL_ALB, wheel_irr), TEXP('props_wheel_digits.png'))
for k in ('photo', 'digits'):
    M[k].node_tree.nodes['BaseTex'].image.reload()
print(f'[props] photo irradiance mean {irr_img.mean((0, 1)).round(3)}, wheel irradiance {wheel_irr.round(3)}', flush=True)


# ================================================================== previews
def set_pose(pose):
    """pose: dict name -> (blender rotation euler or None, game location or None, hide)"""
    old = {}
    for n, (rot, loc, hide) in pose.items():
        o = bpy.data.objects[n]
        old[n] = (tuple(o.rotation_euler), tuple(o.location), o.hide_render)
        if rot is not None:
            o.rotation_euler = rot
        if loc is not None:
            o.location = bl.gv(*loc)
        o.hide_render = hide
    return old


def restore(old):
    for n, (rot, loc, hide) in old.items():
        o = bpy.data.objects[n]
        o.rotation_euler, o.location, o.hide_render = rot, loc, hide


DIG = lambda d: d * 2 * PI / 10         # wheel rotation.x for digit d (game +X == blender +X)
shots = [
    ('postbox', (-0.92, 1.38, 9.30), (-1.40, .97, 8.47), 38, (960, 720), {'crow': (None, None, True)}),
    ('postbox_open', (-0.78, 1.30, 9.85), (-1.37, .80, 8.55), 30, (960, 720),
     {'postbox_flap': ((-1.9, 0, 0), None, False), 'crow': ((0, 0, .5), (-1.30, 1.16, 9.05), False)}),
    ('gate', (.36, 1.42, 8.86), (0, 1.07, 8.16), 40, (960, 720), {'crow': (None, None, True)}),
    ('gate_wide', (0.1, 1.62, 11.3), (-.6, 1.0, 8.12), 24, (960, 720), {'crow': (None, None, True)}),
    ('crow', (-1.18, 1.16, 9.32), (-1.40, 1.045, 8.70), 45, (960, 720), {}),
    ('key', (-1.17, .30, 8.98), (-1.36, .0, 8.75), 50, (960, 720), {}),
    ('hasp', (.76, 1.22, -7.22), (.63, 1.10, -7.53), 40, (960, 720), {}),
    ('lock', (.36, 1.32, -7.02), (.62, 1.06, -7.54), 40, (960, 720), {}),
    ('lock_1938', (.60, 1.075, -7.33), (.60, 1.05, -7.53), 70, (960, 720),
     {f'combo_wheel_{i}': ((DIG(d), 0, 0), None, False) for i, d in enumerate((1, 9, 3, 8))}),
    ('radio', (2.82, 1.42, -2.58), (3.03, 1.16, -3.19), 40, (960, 720), {}),
    ('photo_orig', (-.86, 1.55, -2.58), (-1.10, 1.23, -3.29), 40, (720, 960), {'photo_alt': (None, None, True)}),
    ('photo_alt', (-.86, 1.55, -2.58), (-1.10, 1.23, -3.29), 40, (720, 960), {}),
]
def unlit_preview(on):
    """Cycles previews: show the unlit images as the game does (emission only, no extra diffuse light)"""
    for k in ('scale', 'digits', 'photo'):
        nt = M[k].node_tree
        p = nt.nodes['Principled BSDF']
        tex = nt.nodes['BaseTex']
        if on:
            for l in list(p.inputs['Base Color'].links):
                nt.links.remove(l)
            p.inputs['Base Color'].default_value = (0, 0, 0, 1)
        else:
            nt.links.new(tex.outputs['Color'], p.inputs['Base Color'])


EXPO = {'key': 2.5, 'gate': 1.0, 'hasp': 1.0}     # brighter previews of the darkest spots (noted in the report)
unlit_preview(True)
for name, eye, look, lens, res, pose in shots:
    if SHOTS and name not in SHOTS.split(','):
        continue
    old = set_pose(pose)
    sc.view_settings.exposure = EXPO.get(name, 0.0)
    bl.preview(os.path.join(PREV, f'props_{name}.png'), eye, look, lens=lens, res=res,
               samples=int(os.environ.get('PREVIEW_SPP', '0')) or None)
    restore(old)
    print(f'[props] preview {name}', flush=True)
unlit_preview(False)
sc.view_settings.exposure = 0.0


# ================================================================== stats + bake
def tris(objs):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)


meshes = [o for o in sc.objects if o.type == 'MESH']
print(f'[props] triangles: HD {tris(meshes)}  LIGHT {tris([o for o in meshes if not o.get("hd_only")])}', flush=True)
for o in meshes:
    if o.get('dyn'):
        print(f'   {o.name:16s} {tris([o]):6d} tris  zone {zone_of(o)}', flush=True)
for n, pv, t in NODES:
    print(f'NODE {n} pivot {pv}: {t}', flush=True)
for z, n, d in LOG:
    print(f'LIGHT {z}: {n} {d}', flush=True)
if os.environ.get('NOBAKE') == '1':
    sys.exit(0)
bl.bake_and_export(SCENE, samples=int(os.environ.get('BAKE_SPP', '160')), keep_blend=False)
import json
mp = os.path.join(bl.GAME_DIR, f'{SCENE}.json')
man = json.load(open(mp))
man['nodes'] = {n: {'pivot': list(pv), 'note': t} for n, pv, t in NODES}
man['combo_wheel_digits'] = ('combo_wheel_i.rotation.x = digit * PI / 5 (36 deg per digit, about +X). Digit 0 faces the '
                             'player (+Z) at rotation 0; +36 deg brings the next digit (0->1->...->9->0) to the front. '
                             'Wheel 0 is the leftmost seen from the corridor. Code 1938 = wheels (1, 9, 3, 8).')
man['lights'] = [{'zone': z, 'name': n, 'desc': d} for z, n, d in LOG]
json.dump(man, open(mp, 'w'), indent=1)
print('[props] done', flush=True)
