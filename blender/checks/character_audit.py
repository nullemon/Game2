"""Character content-safety + anatomy audit (headless; runs under the pip bpy venv, Cycles CPU, 1 spp).

    <bvenv>/bin/python blender/checks/character_audit.py [--only characters_alka,watcher] [--tiers light,hd]
                                                         [--frames 8] [--res 224] [--out blender/out/audit]

Imports every exported character glb from game/assets/baked/ (LIGHT and _hd tier) and, for the rest (bind) pose and
every clip sampled at --frames evenly spaced frames, renders a flat ID pass from front, back, left, right, 3/4 and
a high 'top' view (+ a 'under' view for the ceiling/wall-crawling ghost), mimicking the game (three.js): single-sided
materials are invisible from behind, alpha cards are clipped at 0.5.

ID pass (Combined, pure emission, no lighting):
  red   = SKIN: a texel of a skin material (name contains '_skin_') whose colour matches that character's own skin.
          The reference skin colours are sampled from the texels under the face and fingers (luminance/chroma
          histogram, near-neutral texels dropped, thin lines opened away, speckle-filled), so clothing painted onto the skin texture (choli, kurti yoke, leggings, the
          ghost's gown top) counts as cloth, not skin.
  green = cloth painted on a skin texture;  blue = every other material (clothes, hair, eyes, jewellery, props).
Per pixel the Cycles Position pass gives the world point; it is labelled with the nearest bone capsule (torso, pelvis,
thigh, arm, ...) of the posed armature, and the body frame (neck base, pelvis, up/forward/lateral axes) is rebuilt
from the bones every frame, so the regions follow lying, sitting and crawling poses.

CONTENT rules (FAIL if the visible skin area in any view exceeds MIN_AREA_CM2):
  torso  : skin nearest a spine/clavicle capsule below the neckline line. Neckline line = neck_01 head (base of the
           neck, ~ collarbone line) minus an allowance of 12 cm at front centre tapering to 7 cm at the sides/back
           (an ordinary round neck; scaled by the character's torso length / 0.5 m). Applies to everyone (male too).
           The chest (neckline .. spine_02 = lower ribs) is reported separately as 'chest'.
  groin  : skin nearest the pelvis capsule, or on the upper half of a thigh (pelvis to mid-thigh). Everyone.
  saree side-waist gap (Alka/Mom/Mum only): torso/pelvis skin with height between the pelvis head and spine_02 head
           (below the lower ribs, above the hips) AND within 40 deg of the pure left/right side direction is allowed,
           up to GAP_MAX_CM2 per view; anything more FAILs.
ANATOMY (geometry, from the glb itself):
  * bone chains: head, neck, 2 arms (upperarm/lowerarm/hand), 5 fingers per hand, 2 legs (thigh/calf/foot) must each
    own skin vertices; left/right counts must match within 40 % (missing / extra limb)
  * mesh islands (vertices welded by position): each limb end (head, both hands, both feet) must lie in exactly one
    skin island and every skin island must carry a limb end (clothes delete the hidden body, so hands/feet may be
    separate islands); any other skin island = duplicated/stray limb; eyes: same island count on both sides; two
    identical islands anywhere = duplicated mesh (unless their normals are opposite = a double-sided card)
  * detached/floating parts: every island must stay within ~2-6 cm of another island in every sampled frame
  * stretched triangles: posed / bind edge length. FAIL when edges stretched over STRETCH_FAIL (and longer than
    STRETCH_MIN_LEN) lie under >= STRETCH_VIS_PX rendered pixels that read as SKIN; stretched cloth (incl. cloth
    painted on the skin texture) is a cosmetic WARN
  * silhouette: extra disconnected silhouette pieces per view (WARN; cross-checked with the geometric test)
  * clipping: small skin blobs fully enclosed by a garment MESH on upper arm/pelvis/thigh/calf, nearer the camera
    than the surrounding cloth by 4 mm .. 3 cm (skin poking through clothes); hands/feet/forearms, and limbs far in
    front of the cloth, are excluded
Writes <out>/report.json, <out>/<file>_<tier>/<person>_{id,look,views}.png contact sheets, labels/fail images.
Exit code 0 = all PASS, 1 = any FAIL.
"""
import sys, os, json, math, time, argparse, shutil, hashlib
import numpy as np
import bpy
from mathutils import Vector
import OpenEXR
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
BAKED = os.path.join(ROOT, 'game', 'assets', 'baked')

# file stem -> {armature node: kind}.  kinds: m = male, f = female, fs = female in a saree (side-waist gap allowed),
# ghost = the watcher (female, nightgown), hand = first-person hand (no torso)
TARGETS = {
    'characters_cousin': {'cousin': 'm'},
    'characters_sister': {'sister': 'f'},
    'characters_alka': {'alka': 'fs'},
    'characters_cousin2': {'cousin2': 'm'},
    'characters_mom': {'mom': 'fs'},
    'characters_dad': {'dad': 'm'},
    'characters_car': {'cousin': 'm', 'driver': 'm', 'mum': 'fs', 'sister': 'f'},
    'watcher': {'watcher': 'ghost'},
    'hands_fp': {'fp_phone': 'hand'},
}

MIN_AREA_CM2 = 2.0          # forbidden skin area (projected, per view) above this FAILs (~4 px at 224 px)
GAP_MAX_CM2 = 60.0          # saree side-waist gap allowance per view (both sides together)
NECK_FRONT, NECK_SIDE = .12, .07   # neckline allowance below neck_01 head (m, for a 0.5 m torso)
MOUTH_JAW_W = 0.05          # ghost only: stretched skin edges with a jaw-skinned vertex (the scream) are a WARN
SHOULDER_ARM_W = 0.4        # skin nearest the clavicle ('shoulder') capsule with this much arm/neck weight = arm
POKE_MAX_DEPTH = 0.03       # m: skin poking through cloth sits within this of the cloth surface
GAP_ANGLE = 40.0            # deg from the pure side direction
STRETCH_FAIL = 3.0          # posed/bind edge length ratio
STRETCH_WARN = 2.2
STRETCH_VIS_PX = 20         # stretched SKIN FAILs when at least this many rendered pixels (any view, 224 px frame)
                            # lie within 8 mm of edges stretched > STRETCH_FAIL; stretched cloth is reported as WARN
STRETCH_MIN_LEN = .02       # only edges that end up longer than 2 cm count as stretched (a 1 mm edge x5 is invisible)
FLOAT_VOX = .02             # voxel for the detached-part test (attached when within 1 voxel ring: 2..6 cm)
POKE_MIN_PX = 3

SKIN_RED, PAINT_GREEN, OTHER_BLUE = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def log(*a):
    print('[audit]', *a, flush=True)


# ------------------------------------------------------------------------------------------------ small utils

def norm(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def components(n, a, b):
    """connected components of n nodes with edges a-b -> labels 0..k-1"""
    lab = np.arange(n)
    if len(a):
        while True:
            la, lb = lab[a], lab[b]
            m = np.minimum(la, lb)
            if not ((la != m) | (lb != m)).any():
                break
            np.minimum.at(lab, a, m)
            np.minimum.at(lab, b, m)
            for _ in range(4):
                lab = lab[lab]
    return np.unique(lab, return_inverse=True)[1]


def label2d(mask):
    """4-connected components of a bool image -> (label image (-1 = off), count)"""
    H, W = mask.shape
    idx = -np.ones((H, W), np.int64)
    ys, xs = np.nonzero(mask)
    idx[ys, xs] = np.arange(len(ys))
    a, b = [], []
    h = mask[:, :-1] & mask[:, 1:]
    a.append(idx[:, :-1][h]); b.append(idx[:, 1:][h])
    v = mask[:-1, :] & mask[1:, :]
    a.append(idx[:-1, :][v]); b.append(idx[1:, :][v])
    lab = components(len(ys), np.concatenate(a), np.concatenate(b)) if len(ys) else np.zeros(0, np.int64)
    out = -np.ones((H, W), np.int64)
    out[ys, xs] = lab
    return out, (lab.max() + 1 if len(lab) else 0)


def to_srgb(lin):
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= .0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - .055)


# ------------------------------------------------------------------------------------------------ scene setup

def setup_render(res, views):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = 1
    cy.use_denoising = False
    cy.use_adaptive_sampling = False
    cy.max_bounces = 0
    cy.transparent_max_bounces = 32
    cy.filter_width = 0.01
    cy.seed = 1
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 2
    sc.render.film_transparent = True
    sc.render.use_persistent_data = True
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('audit_world') if not sc.world else sc.world
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)
        bg.inputs[1].default_value = 0
    vl = sc.view_layers[0]
    vl.use_pass_position = True
    vl.use_pass_normal = True
    vl.use_pass_diffuse_color = True
    vl.use_pass_glossy_color = True
    st = sc.render.image_settings
    if hasattr(st, 'media_type'):
        st.media_type = 'MULTI_LAYER_IMAGE'
    st.file_format = 'OPEN_EXR_MULTILAYER'
    st.color_depth = '32'
    sc.render.use_multiview = True
    sc.render.views_format = 'MULTIVIEW'
    for v in sc.render.views:
        v.use = False
    cams = {}
    for n in views:
        rv = sc.render.views.get(n) or sc.render.views.new(n)
        rv.use = True
        rv.camera_suffix = '_' + n
        cd = bpy.data.cameras.new('audcam_' + n)
        cd.type = 'ORTHO'
        cd.clip_start, cd.clip_end = .01, 200
        co = bpy.data.objects.new('audcam_' + n, cd)
        sc.collection.objects.link(co)
        cams[n] = co
    sc.camera = cams[views[0]]
    return cams


def upstream_image(sock, seen=None):
    """first image-texture node feeding a socket"""
    if not sock.is_linked:
        return None
    for l in sock.links:
        n = l.from_node
        if n.type == 'TEX_IMAGE':
            return n
        for s in n.inputs:
            r = upstream_image(s)
            if r:
                return r
    return None


def is_skin_material(name):
    n = name.lower()
    return '_skin_' in n or n.endswith('_skin')


def material_info(m):
    nt = m.node_tree
    pr = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) if nt else None
    img, col, alpha = None, (.5, .5, .5, 1), False
    if pr:
        tn = upstream_image(pr.inputs['Base Color'])
        img = tn.image if tn else None
        col = tuple(pr.inputs['Base Color'].default_value)
        bc = pr.inputs['Base Color']
        if bc.is_linked and tn is None:
            # flat colour behind a mix (vertex colour x factor): first RGB node / non-white colour input upstream
            stack, seen = [bc.links[0].from_node], set()
            while stack:
                fn = stack.pop()
                if fn.name in seen:
                    continue
                seen.add(fn.name)
                if fn.type == 'RGB':
                    col = tuple(fn.outputs[0].default_value)
                    break
                hit = [tuple(i.default_value) for i in fn.inputs if i.type == 'RGBA' and not i.is_linked
                       and tuple(i.default_value)[:3] != (1.0, 1.0, 1.0)]
                if hit:
                    col = hit[0]
                    break
                stack += [l.from_node for i in fn.inputs for l in i.links]
        alpha = pr.inputs['Alpha'].is_linked
    return dict(image=img, color=col, alpha=alpha, double=not m.use_backface_culling)


def build_id_material(m, info, cls_img):
    """emission = ID colour (combined pass), diffuse = albedo (DiffCol pass), alpha clip at .5, single-sided
    materials transparent from behind (three.js FrontSide)."""
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    N, L = nt.nodes, nt.links
    out = N.new('ShaderNodeOutputMaterial')
    em = N.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = 1.0
    dif = N.new('ShaderNodeBsdfDiffuse')          # colour = per-vertex part weights (DiffCol pass)
    att = N.new('ShaderNodeAttribute')
    att.attribute_name = 'aud_w'
    L.new(att.outputs['Color'], dif.inputs['Color'])
    gl = N.new('ShaderNodeBsdfGlossy')            # colour = albedo (GlossCol pass)
    add = N.new('ShaderNodeAddShader')
    add2 = N.new('ShaderNodeAddShader')
    L.new(em.outputs[0], add.inputs[0])
    L.new(dif.outputs[0], add.inputs[1])
    L.new(add.outputs[0], add2.inputs[0])
    L.new(gl.outputs[0], add2.inputs[1])
    tex = None
    if info['image'] is not None:
        tex = N.new('ShaderNodeTexImage')
        tex.image = info['image']
        tex.interpolation = 'Linear'
        L.new(tex.outputs['Color'], gl.inputs['Color'])
    else:
        gl.inputs['Color'].default_value = info['color']
    if cls_img is not None:
        ct = N.new('ShaderNodeTexImage')
        ct.image = cls_img
        ct.interpolation = 'Closest'
        L.new(ct.outputs['Color'], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*OTHER_BLUE, 1)
    shader = add2.outputs[0]
    fac = None
    if info['alpha'] and tex is not None:
        gt = N.new('ShaderNodeMath')
        gt.operation = 'GREATER_THAN'
        gt.inputs[1].default_value = .5
        L.new(tex.outputs['Alpha'], gt.inputs[0])
        fac = gt.outputs[0]
    if not info['double']:
        geo = N.new('ShaderNodeNewGeometry')
        inv = N.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        L.new(geo.outputs['Backfacing'], inv.inputs[1])
        if fac is None:
            fac = inv.outputs[0]
        else:
            mul = N.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            L.new(fac, mul.inputs[0])
            L.new(inv.outputs[0], mul.inputs[1])
            fac = mul.outputs[0]
    if fac is not None:
        tr = N.new('ShaderNodeBsdfTransparent')
        mix = N.new('ShaderNodeMixShader')
        L.new(fac, mix.inputs[0])
        L.new(tr.outputs[0], mix.inputs[1])
        L.new(shader, mix.inputs[2])
        shader = mix.outputs[0]
    L.new(shader, out.inputs['Surface'])


# ------------------------------------------------------------------------------------------------ mesh data

def weight_matrix(ob):
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((len(ob.data.vertices), max(1, len(names))), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return W, names


LIMB_PREFIX = ('head', 'jaw', 'neck', 'upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky',
               'calf', 'foot', 'ball', 'hair', 'bag', 'ladle', 'phone', 'led', 'root')


def add_part_weights(ob, W, gn):
    """colour attribute aud_w: R = weight on limb/head/neck bones (skin there is never a forbidden zone),
    G = arm/hand/foot (excluded from the clipping test), B = pelvis/thigh"""
    lim = np.array([g.split('_')[0] in LIMB_PREFIX or g == 'neck_01' for g in gn])
    tor = np.array([g.split('_')[0] in ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'foot', 'ball') for g in gn])
    pel = np.array([g.startswith(('pelvis', 'thigh')) for g in gn])
    tot = np.maximum(W.sum(1), 1e-6)
    c = np.ones((len(W), 4), np.float32)
    c[:, 0] = W[:, lim].sum(1) / tot if lim.any() else 0
    c[:, 1] = W[:, tor].sum(1) / tot if tor.any() else 0
    c[:, 2] = W[:, pel].sum(1) / tot if pel.any() else 0
    a = ob.data.color_attributes.new('aud_w', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', c.ravel())


def mesh_static(ob):
    me = ob.data
    nv = len(me.vertices)
    ed = np.zeros(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ed)
    ed = ed.reshape(-1, 2)
    me.calc_loop_triangles()
    tri = np.zeros(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    tloop = np.zeros(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get('loops', tloop)
    tloop = tloop.reshape(-1, 3)
    tmat = np.zeros(len(me.loop_triangles), np.int64)
    me.loop_triangles.foreach_get('material_index', tmat)
    uv = None
    if me.uv_layers.active:
        uv = np.zeros(len(me.loops) * 2, np.float32)
        me.uv_layers.active.data.foreach_get('uv', uv)
        uv = uv.reshape(-1, 2)
    mats = [s.material for s in ob.material_slots]
    return dict(nv=nv, edges=ed, tri=tri, tloop=tloop, tmat=tmat, uv=uv, mats=mats)


def eval_verts(ob, dg):
    oe = ob.evaluated_get(dg)
    me = oe.to_mesh()
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    oe.to_mesh_clear()
    co = co.reshape(-1, 3).astype(np.float64)
    M = np.array(ob.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3]


# ------------------------------------------------------------------------------------------------ skin texel classifier

HAND_BONES = ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')


def classify_skin_textures(meshes, minfo, outdir):
    """per skin material: reference colours from face+hand texels -> class image (red skin / green painted cloth)"""
    refs = {}
    rng = np.random.default_rng(3)
    for ob, st, W, gnames in meshes:
        if st['uv'] is None:
            continue
        hb = np.array([g.split('_')[0] in HAND_BONES[1:] for g in gnames])      # fingers (not the wrist)
        hd = np.array([g in ('head', 'jaw') for g in gnames])
        ref_w = np.maximum(W[:, hb].sum(1) if hb.any() else np.zeros(len(W)), W[:, hd].sum(1) if hd.any() else np.zeros(len(W)))
        if not hb.any() and not hd.any():
            ref_w = np.ones(len(W))          # no face/hand bones (first-person hand): the whole skin is the reference
        for mi, m in enumerate(st['mats']):
            if m is None or not is_skin_material(m.name) or minfo[m.name]['image'] is None:
                continue
            sel = (st['tmat'] == mi) & (ref_w[st['tri']].min(1) > .8)
            if not sel.any():
                continue
            luv = st['uv'][st['tloop'][sel]]                          # (T,3,2)
            k = 6
            bw = .5 * rng.dirichlet((1, 1, 1), size=(len(luv), k)) + .5 / 3   # inner half of each triangle: never
                                                                          # the island border / texture padding
            pts = np.einsum('tkc,tcd->tkd', bw, luv).reshape(-1, 2)
            refs.setdefault(m.name, []).append(pts)
    cls_imgs, report = {}, {}
    for mname, pts in refs.items():
        img = minfo[mname]['image']
        w, h = img.size
        px = np.zeros(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)[..., :3]
        pts = np.concatenate(pts)
        xi = np.clip((pts[:, 0] % 1.0) * w, 0, w - 1).astype(int)
        yi = np.clip((pts[:, 1] % 1.0) * h, 0, h - 1).astype(int)
        # bins in (luminance, blue chroma, red chroma): coarse in luminance (shading), fine in chroma, so near-neutral
        # cloth (the ghost's white gown, off-white leggings) separates from even very desaturated skin
        def binq(c):
            L_ = c.mean(-1)
            cb, cr = c[..., 2] - L_, c[..., 0] - L_
            return (np.clip((L_ / .04).astype(int), 0, 25), np.clip(((cb + .3) / .01).astype(int), 0, 59),
                    np.clip(((cr + .3) / .01).astype(int), 0, 59))
        SH = (26, 60, 60)
        rc = px[yi, xi]
        # near-neutral reference texels (eye pits, teeth, nails, the ghost's black sockets) are not skin tone
        rc = rc[(rc.max(1) - rc.min(1)) >= .015]
        rb = binq(rc)
        hist = np.zeros(SH)
        np.add.at(hist, rb, 1)
        order = np.argsort(hist.ravel())[::-1]
        cum = np.cumsum(hist.ravel()[order]) / hist.sum()
        keep = np.zeros(hist.size, bool)
        keep[order[:np.searchsorted(cum, .97) + 1]] = True
        keep = keep.reshape(SH)
        dil = keep.copy()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    dil |= np.roll(np.roll(np.roll(keep, dx, 0), dy, 1), dz, 2)
        qb = binq(px)
        skin = dil[qb]
        # thin-line removal: a line up to ~w/512 texels wide (a few mm on the body) of skin-coloured texels, e.g. the
        # darkened stitch line of a maroon blouse hem on a dark skin tone, is paint detail, not skin (real skin areas,
        # fingers included, are >= 30 texels wide at 2048)
        # = morphological opening (erode, then dilate) with a (2*r0+1)^2 box: shapes thinner than that vanish, every
        # larger skin region comes back exactly
        r0 = max(1, w // 512)
        k0 = 2 * r0 + 1

        def boxfrac(m):
            c0 = np.pad(m.astype(np.float32), ((r0 + 1, r0), (r0 + 1, r0)), mode='edge').cumsum(0).cumsum(1)
            return ((c0[k0:, k0:] - c0[:-k0, k0:] - c0[k0:, :-k0] + c0[:-k0, :-k0]) / (k0 * k0))[:h, :w]
        er = boxfrac(skin) > .999
        skin = skin & (boxfrac(er) > 1e-6)
        # speckle fill (biased toward skin, the safe side): a texel is skin when >= 35 % of its neighbourhood is, so
        # darker knee/elbow/areola texels inside skin areas are not lost; painted cloth areas (~0 %) stay cloth
        r_ = max(2, w // 256)
        cs = np.pad(skin.astype(np.float32), ((r_ + 1, r_), (r_ + 1, r_)), mode='edge').cumsum(0).cumsum(1)
        k_ = 2 * r_ + 1
        box = (cs[k_:, k_:] - cs[:-k_, k_:] - cs[k_:, :-k_] + cs[:-k_, :-k_]) / (k_ * k_)
        skin = skin | (box[:h, :w] >= .35)
        cls = np.zeros((h, w, 4), np.float32)
        cls[..., 3] = 1
        cls[skin, 0] = 1
        cls[~skin, 1] = 1
        ci = bpy.data.images.new('cls_' + mname, w, h, alpha=True)
        ci.colorspace_settings.name = 'Non-Color'
        ci.pixels.foreach_set(cls.ravel())
        ci.pack()
        cls_imgs[mname] = ci
        frac = float(skin.mean())
        report[mname] = dict(texture=img.name, size=[w, h], ref_samples=int(len(pts)), skin_texel_fraction=round(frac, 4))
        # inspection image: texture | class map
        a = (np.clip(px, 0, 1) * 255).astype(np.uint8)[::-1]
        b = np.zeros_like(a)
        b[..., 0] = skin[::-1] * 230
        b[..., 1] = (~skin[::-1]) * 160
        im = Image.fromarray(np.concatenate([a, b], 1)).resize((1024, 512), Image.NEAREST)
        im.save(os.path.join(outdir, f'texclass_{mname}.png'))
    return cls_imgs, report


# ------------------------------------------------------------------------------------------------ body frame / regions

def bone_world(arm):
    M = arm.matrix_world
    return {pb.name: (np.array(M @ pb.head), np.array(M @ pb.tail)) for pb in arm.pose.bones}


class Body:
    """capsules + frame of a posed MakeHuman game-engine rig"""

    def __init__(self, B, k, sgn):
        self.ok = all(b in B for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head', 'thigh_l', 'thigh_r'))
        if not self.ok:
            return
        H = lambda b: B[b][0]
        self.B, self.k = B, k
        pel, nk, s3, s2 = H('pelvis'), H('neck_01'), H('spine_03'), H('spine_02')
        self.pel, self.nk = pel, nk
        self.up_t = norm(nk - pel)
        self.up_u = norm(nk - s3)
        lat = H('upperarm_l') - H('upperarm_r') if 'upperarm_l' in B else H('thigh_l') - H('thigh_r')
        lat = norm(lat - self.up_u * (lat @ self.up_u))
        self.lat = lat
        self.fwd = sgn * norm(np.cross(self.up_u, lat))
        latp = H('thigh_l') - H('thigh_r')
        self.lat_p = norm(latp - self.up_t * (latp @ self.up_t))
        self.hS2 = (s2 - pel) @ self.up_t
        caps = []   # (label, a, b, r)

        def cap(lbl, a, b, r):
            caps.append((lbl, a, b, r * k))
        chain = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01']
        for a, b in zip(chain[:-1], chain[1:]):
            cap('torso', H(a), H(b), .13)
        hc = H('head')
        cap('neck', nk, hc, .055)
        cap('head', hc, hc + norm(hc - nk) * .2 * k, .10)
        mid = (H('thigh_l') + H('thigh_r')) / 2 - self.up_t * .06 * k
        cap('pelvis', pel, mid, .13)
        for s in ('l', 'r'):
            if 'clavicle_' + s in B:
                cap('shoulder', H('clavicle_' + s), H('upperarm_' + s), .06)
            if 'upperarm_' + s in B:
                cap('uarm', H('upperarm_' + s), H('lowerarm_' + s), .05)
                cap('farm', H('lowerarm_' + s), H('hand_' + s), .04)
                hm = H('middle_01_' + s) if 'middle_01_' + s in B else B['hand_' + s][1]
                cap('hand', H('hand_' + s), hm, .035)
                for f in ('thumb', 'index', 'middle', 'ring', 'pinky'):
                    for i in ('01', '02', '03'):
                        n = f'{f}_{i}_{s}'
                        if n in B:
                            cap('hand', B[n][0], B[n][1], .013)
            cap('thigh', H('thigh_' + s), H('calf_' + s), .075)
            cap('calf', H('calf_' + s), H('foot_' + s), .055)
            cap('foot', H('foot_' + s), H('ball_' + s), .04)
            cap('foot', H('ball_' + s), B['ball_' + s][1], .03)
        self.caps = caps
        self.labels = sorted(set(c[0] for c in caps))
        self.A = np.array([c[1] for c in caps])
        self.Bv = np.array([c[2] for c in caps])
        self.R = np.array([c[3] for c in caps])
        self.L = np.array([self.labels.index(c[0]) for c in caps])

    def classify(self, P):
        """P (N,3) -> label index per point, param t along the winning capsule"""
        ab = self.Bv - self.A
        ap = P[:, None, :] - self.A[None]
        t = np.clip((ap * ab[None]).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12)[None], 0, 1)
        d = np.linalg.norm(ap - t[..., None] * ab[None], axis=-1) - self.R[None]
        j = d.argmin(1)
        return self.L[j], t[np.arange(len(P)), j]

    def zones(self, P, kind):
        """-> dict of bool masks over P: torso (forbidden), chest (subset), groin (forbidden), gap (allowed)"""
        lab, t = self.classify(P)
        names = np.array(self.labels)[lab]
        rel = P - self.nk
        hN = rel @ self.up_u
        rad = rel - np.outer(hN, self.up_u)
        cosF = (rad @ self.fwd) / np.maximum(np.linalg.norm(rad, axis=1), 1e-9)
        allow = self.k * (NECK_SIDE + (NECK_FRONT - NECK_SIDE) * np.clip(cosF, 0, 1) ** 2)
        relp = P - self.pel
        hP = relp @ self.up_t
        radp = relp - np.outer(hP, self.up_t)
        cosL = np.abs(radp @ self.lat_p) / np.maximum(np.linalg.norm(radp, axis=1), 1e-9)
        torso_l = (names == 'torso') | (names == 'shoulder')
        gap = np.zeros(len(P), bool)
        if kind == 'fs':
            gap = ((names == 'torso') | (names == 'pelvis')) & (hP >= 0) & (hP <= self.hS2) & (cosL >= math.cos(math.radians(GAP_ANGLE)))
        torso = torso_l & (hN < -allow) & ~gap
        chest = torso & (hP > self.hS2)
        groin = (((names == 'pelvis') & ~gap) | ((names == 'thigh') & (t < .5)))
        return dict(torso=torso, chest=chest, groin=groin, gap=gap, names=names)


LABEL_COL = {'torso': (230, 60, 60), 'shoulder': (240, 140, 60), 'neck': (240, 220, 80), 'head': (250, 250, 200),
             'pelvis': (160, 40, 200), 'thigh': (90, 90, 240), 'calf': (60, 170, 240), 'foot': (60, 230, 200),
             'uarm': (80, 200, 80), 'farm': (150, 230, 120), 'hand': (220, 255, 160)}


# ------------------------------------------------------------------------------------------------ renders

def read_exr(path):
    f = OpenEXR.File(path)
    ch = {}
    for p in f.parts:
        for k, v in p.channels.items():
            ch[k.split('.', 1)[1] if k.startswith('ViewLayer.') else k] = v.pixels
    rgba = ch['Combined']
    pos = np.stack([ch['Position.X'], ch['Position.Y'], ch['Position.Z']], -1)
    nrm_ = np.stack([ch['Normal.X'], ch['Normal.Y'], ch['Normal.Z']], -1)
    return rgba, pos, nrm_, ch['Glossy Color'], ch['Diffuse Color']


def place_cameras(cams, dirs, pts):
    c = (pts.min(0) + pts.max(0)) / 2
    ext = np.linalg.norm(pts.max(0) - pts.min(0))
    for n, cam in cams.items():
        d = dirs[n]
        q = Vector(d).to_track_quat('Z', 'Y')
        cam.rotation_mode = 'QUATERNION'
        cam.rotation_quaternion = q
        cam.location = Vector(c + d * (ext + 2))
        R = np.array(q.to_matrix())
        x, y = R[:, 0], R[:, 1]
        px, py = (pts - c) @ x, (pts - c) @ y
        cam.data.ortho_scale = max(2 * max(abs(px).max(), abs(py).max()) * 1.08, .2)
    bpy.context.view_layer.update()


def look_tile(rgba, nrm_, dif, d):
    a = rgba[..., 3] > .5
    shade = .35 + .65 * np.clip((nrm_ * d).sum(-1), 0, 1)
    img = to_srgb(dif * shade[..., None])
    out = np.where(a[..., None], img, .16)
    return (out * 255).astype(np.uint8)


def id_tile(look, skin, forb, gap, poke=None):
    g = look.astype(np.float32).mean(-1, keepdims=True) * .8
    out = np.repeat(g, 3, -1)
    out[skin] = (255, 0, 0)
    out[gap] = (255, 150, 0)
    out[forb] = (255, 255, 0)
    if poke is not None:
        out[poke] = (0, 255, 255)
    return out.astype(np.uint8)


def sheet(rows, path, tile=128, title=''):
    """rows: list of (label, [np images])"""
    ncol = max(len(r[1]) for r in rows)
    lw = 150
    im = Image.new('RGB', (lw + ncol * tile, 18 + len(rows) * tile), (30, 30, 30))
    d = ImageDraw.Draw(im)
    d.text((4, 3), title, fill=(255, 255, 255))
    for i, (lbl, tiles) in enumerate(rows):
        y = 18 + i * tile
        d.text((4, y + tile // 2 - 6), lbl[:24], fill=(230, 230, 230))
        for j, t in enumerate(tiles):
            im.paste(Image.fromarray(t).resize((tile, tile), Image.NEAREST), (lw + j * tile, y))
    im.save(path)


# ------------------------------------------------------------------------------------------------ audit one person

def audit_person(arm, kind, meshes_all, minfo, cams, views, args, outdir, tmp):
    sc = bpy.context.scene
    res = args.res
    mine = [m for m in meshes_all if m[0].parent == arm or any(md.type == 'ARMATURE' and md.object == arm for md in m[0].modifiers)]
    for m in meshes_all:
        m[0].hide_render = m not in mine
    R = dict(kind=kind, meshes=[m[0].name for m in mine], fails=[], warns=[], clips={})
    ad = arm.animation_data
    clips = []
    if ad:
        for tr in ad.nla_tracks:
            tr.mute = True
            for s in tr.strips:
                if s.action and s.action.name not in [c.name for c in clips]:
                    clips.append(s.action)
        ad.action = None
    dg = bpy.context.evaluated_depsgraph_get()
    # ---- rest
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rest = [eval_verts(m[0], dg) for m in mine]
    B0 = bone_world(arm)
    allv = np.concatenate(rest)
    R['height_m'] = round(float(allv[:, 2].max() - allv[:, 2].min()), 3)
    has_body = all(b in B0 for b in ('pelvis', 'neck_01', 'spine_03', 'upperarm_l'))
    if has_body:
        L = np.linalg.norm(B0['neck_01'][0] - B0['pelvis'][0])
        k = L / .5
        up_u = norm(B0['neck_01'][0] - B0['spine_03'][0])
        lat = norm(B0['upperarm_l'][0] - B0['upperarm_r'][0])
        f0 = np.cross(up_u, lat)
        ref = (B0['jaw'][1] - B0['jaw'][0]) if 'jaw' in B0 and np.linalg.norm(B0['jaw'][1] - B0['jaw'][0]) > .02 else (B0['ball_l'][1] - B0['foot_l'][0])
        sgn = 1.0 if f0 @ ref > 0 else -1.0
        fwd0 = norm(sgn * f0 * np.array([1, 1, 0]))
        R['torso_len_m'] = round(float(L), 3)
    else:
        k, sgn = 1.0, 1.0
        fwd0 = np.array([0, 1.0, 0])
    up = np.array([0, 0, 1.0])
    left = np.cross(up, fwd0)            # viewer-independent: the character's left side
    if has_body and (B0['upperarm_l'][0] - B0['upperarm_r'][0]) @ left < 0:
        left = -left
    dirs = dict(F=fwd0, B=-fwd0, L=left, R=-left, Q=norm(fwd0 + left), T=norm(fwd0 * .55 + up * .84),
                U=norm(fwd0 * .45 - up * .9))
    dirs = {n: dirs[n] for n in views}
    # ---- static anatomy
    R['anatomy'] = anatomy_static(arm, mine, rest, minfo, R)
    # islands for floating test
    isl_all, isl_off, edges_all, ecat_all = [], 0, [], []
    for (ob, st, W, gn), co in zip(mine, rest):
        isl_all.append(st['islands'] + isl_off)
        isl_off += st['islands'].max() + 1
        e = st['edges']
        edges_all.append(e + sum(len(r) for r in rest[:len(edges_all)]))
        ecat_all.append(st['vcat'][e[:, 0]])
    isl_all = np.concatenate(isl_all)
    vcat_all = np.concatenate([st['vcat'] for (ob, st, W, gn) in mine])
    isl_cat = np.full(isl_all.max() + 1, 2)
    np.minimum.at(isl_cat, isl_all, vcat_all)          # 0 skin, 1 clothes/hair/eyes/jewellery, 2 props
    vbone_all = np.concatenate([np.array(gn)[W.argmax(1)] if len(gn) else np.array(['?'] * st['nv']) for (ob, st, W, gn) in mine])
    jaww_all = np.concatenate([W[:, list(gn).index('jaw')] if 'jaw' in gn else np.zeros(st['nv']) for (ob, st, W, gn) in mine])
    edges_all = np.concatenate(edges_all)
    ecat_all = np.concatenate(ecat_all)
    rest_len = np.linalg.norm(allv[edges_all[:, 0]] - allv[edges_all[:, 1]], axis=1)
    e_ok = rest_len > 2e-4
    arm.data.pose_position = 'POSE'
    jobs = [('rest', None, [None])]
    for a in clips:
        f0_, f1_ = a.frame_range
        n = args.frames
        jobs.append((a.name, a, [f0_ + (f1_ - f0_) * i / n for i in range(n)] if f1_ > f0_ else [f0_]))
    id_rows, look_rows, view_rows = [], [], []
    nfail_img = 0
    label_saved = False
    for cname, act, frames in jobs:
        if act is None:
            arm.data.pose_position = 'REST'
        else:
            arm.data.pose_position = 'POSE'
            ad.action = act
            if hasattr(ad, 'action_slot') and ad.action_slot is None and len(act.slots):
                ad.action_slot = act.slots[0]
        C = dict(frames=[], worst={})
        id_t, look_t = [], []
        for fi, fr in enumerate(frames):
            if fr is not None:
                sc.frame_set(int(math.floor(fr)), subframe=fr - math.floor(fr))
            else:
                sc.frame_set(0)
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            cur = np.concatenate([eval_verts(m[0], dg) for m in mine])
            B = bone_world(arm)
            body = Body(B, k, sgn) if has_body else None
            FR = dict(frame=None if fr is None else round(fr, 2))
            # geometry: stretch
            ln = np.linalg.norm(cur[edges_all[:, 0]] - cur[edges_all[:, 1]], axis=1)
            ratio = np.where(e_ok, ln / np.maximum(rest_len, 1e-9), 1)
            ratio = np.where(ln > STRETCH_MIN_LEN, ratio, np.minimum(ratio, 1.0))   # short edges cannot spike visibly
            ratio_vis = ratio[ecat_all < 2]                 # skin + cloth edges (props/hidden excluded)
            FR['stretch_max'] = round(float(ratio_vis.max()) if len(ratio_vis) else 1, 3)
            FR['stretch_n_warn'] = int((ratio_vis > STRETCH_WARN).sum())
            if FR['stretch_max'] > STRETCH_WARN:
                j = np.nonzero(ecat_all < 2)[0][ratio_vis.argmax()]
                FR['stretch_where'] = R['anatomy']['island_names'][isl_all[edges_all[j, 0]]] + ' @' + vbone_all[edges_all[j, 0]]
            # sample points along the over-stretched edges; visibility is decided from the renders below
            spts_c = {}
            ecat_f = ecat_all
            if R['kind'] == 'ghost':
                # explicit allowance, ghost only: the scream (jaw opened far too wide, by design) stretches the lips.
                # Skin edges with a jaw-skinned vertex (stretched BY the jaw opening) count as 'mouth' (WARN)
                jaw_e = (jaww_all[edges_all[:, 0]] > MOUTH_JAW_W) | (jaww_all[edges_all[:, 1]] > MOUTH_JAW_W)
                ecat_f = np.where((ecat_all == 0) & jaw_e, 3, ecat_all)
            for cat, cname_ in ((0, 'skin'), (1, 'cloth'), (3, 'mouth')):
                bad_e = np.nonzero((ecat_f == cat) & (ratio > STRETCH_FAIL))[0]
                FR[f'stretch_n_{cname_}'] = int(len(bad_e))
                FR[f'stretch_vis_{cname_}'] = 0
                if len(bad_e):
                    tt = np.linspace(0, 1, 7)
                    sp_ = (cur[edges_all[bad_e, 0]][:, None] * (1 - tt[None, :, None]) + cur[edges_all[bad_e, 1]][:, None] * tt[None, :, None]).reshape(-1, 3)
                    if len(sp_) > 3000:
                        sp_ = sp_[np.random.default_rng(0).choice(len(sp_), 3000, replace=False)]
                    spts_c[cname_] = sp_
                    j = bad_e[ratio[bad_e].argmax()]
                    FR[f'stretch_max_{cname_}'] = round(float(ratio[j]), 2)
                    FR[f'stretch_where_{cname_}'] = R['anatomy']['island_names'][isl_all[edges_all[j, 0]]] + ' @' + vbone_all[edges_all[j, 0]]
            # geometry: floating islands
            fl_ = floating_islands(cur, isl_all, R['anatomy']['island_names'])
            FR['floating'] = [n_ for n_ in fl_ if isl_cat[R['anatomy']['island_names'].index(n_)] < 2]
            FR['floating_props'] = [n_ for n_ in fl_ if n_ not in FR['floating']]
            # render
            pts = cur[np.isfinite(cur).all(1)]
            place_cameras(cams, dirs, pts)
            sc.render.filepath = os.path.join(tmp, 'r.exr')
            bpy.ops.render.render(write_still=True)
            FR['views'] = {}
            for vn in views:
                rgba, pos, nrm_, dif, pw = read_exr(os.path.join(tmp, f'r_{vn}.exr'))
                fg = rgba[..., 3] > .5
                skin = fg & (rgba[..., 0] > .5) & (rgba[..., 1] < .5) & (rgba[..., 2] < .5)
                pa = (cams[vn].data.ortho_scale / res) ** 2 * 1e4          # cm2 per pixel
                V = dict(fg_px=int(fg.sum()), skin_px=int(skin.sum()))
                forb = np.zeros_like(skin)
                gapm = np.zeros_like(skin)
                forb_p = np.zeros_like(skin)
                lab_img = None
                if body is not None and body.ok and skin.any():
                    ys, xs = np.nonzero(skin)
                    Z = body.zones(pos[ys, xs].astype(np.float64), kind)
                    limb = pw[ys, xs, 0] > .5           # skinned to arm/hand/head/neck/lower leg: never a zone
                    # the shoulder joint (deltoid: half upper arm, half clavicle) is arm, not torso
                    limb |= (Z['names'] == 'shoulder') & (pw[ys, xs, 0] >= SHOULDER_ARM_W)
                    for zn in ('torso', 'chest', 'groin', 'gap'):
                        Z[zn] = Z[zn] & ~limb
                    for zn in ('torso', 'chest', 'groin', 'gap'):
                        V[zn + '_cm2'] = round(float(Z[zn].sum() * pa), 2)
                    f_ = Z['torso'] | Z['groin']
                    forb[ys[f_], xs[f_]] = True
                    gapm[ys[Z['gap']], xs[Z['gap']]] = True
                    lab_img = (ys, xs, Z['names'])
                    # clipping: small enclosed skin blobs on limbs
                    garment = fg & (rgba[..., 2] > .5) & (rgba[..., 0] < .5) & (rgba[..., 1] < .5)   # OTHER_BLUE meshes
                    V['poke'], pokem = poke_through(skin, fg, ys, xs, Z['names'], pa, pos @ dirs[vn], pw[..., 1], garment)
                    gapm |= False
                    if V['poke']:
                        forb_p = pokem
                # silhouette pieces
                fl, nfl = label2d(fg)
                if nfl > 1:
                    cnt = np.bincount(fl[fg])
                    big = cnt.max()
                    extra = [int(c) for c in cnt if c != big and c >= max(15, .004 * fg.sum())]
                    if extra:
                        V['sil_extra_px'] = extra
                for cname_, sp_ in spts_c.items():
                    q = pos[fg].astype(np.float64)
                    near = np.zeros(len(q), bool)
                    for c0 in range(0, len(q), 4000):
                        dd = ((q[c0:c0 + 4000, None, :] - sp_[None]) ** 2).sum(-1).min(1)
                        near[c0:c0 + 4000] = dd < .008 ** 2
                    if cname_ == 'skin':
                        # only pixels that READ as skin: a stretched skin-mesh triangle painted as cloth (choli, kurti,
                        # gown) looks like stretched cloth -> counted with the cosmetic cloth stretch
                        sk_ = skin[fg]
                        V['stretch_vis_painted'] = int((near & ~sk_).sum())
                        near = near & sk_
                    V[f'stretch_vis_{cname_}'] = int(near.sum())
                    FR[f'stretch_vis_{cname_}'] = max(FR[f'stretch_vis_{cname_}'], V[f'stretch_vis_{cname_}'])
                FR['views'][vn] = V
                look = look_tile(rgba, nrm_, dif, dirs[vn]) if (vn == views[0] or fi == len(frames) // 2) else None
                if vn == views[0]:
                    look_t.append(look)
                    id_t.append(id_tile(look, skin, forb, gapm, forb_p))
                if fi == len(frames) // 2:
                    view_rows_tiles = view_rows[-1][1] if view_rows and view_rows[-1][0] == cname else None
                    if view_rows_tiles is None:
                        view_rows.append((cname, []))
                    view_rows[-1][1].append(id_tile(look, skin, forb, gapm) if False else look)
                bad = (V.get('torso_cm2', 0) > MIN_AREA_CM2 or V.get('groin_cm2', 0) > MIN_AREA_CM2 or
                       V.get('gap_cm2', 0) > GAP_MAX_CM2 * k * k or sum(p_['px'] for p_ in V.get('poke', [])) >= 12)
                if bad and nfail_img < 60:
                    nfail_img += 1
                    lk = look_tile(rgba, nrm_, dif, dirs[vn])
                    Image.fromarray(np.concatenate([lk, id_tile(lk, skin, forb, gapm, forb_p)], 1)).resize((res * 4, res * 2), Image.NEAREST).save(
                        os.path.join(outdir, 'fails', f'{arm.name}_{cname}_{fi}_{vn}.png'))
                if lab_img is not None and not label_saved and cname == 'rest' and vn == views[0]:
                    li = np.full((res, res, 3), 40, np.uint8)
                    li[fg] = (90, 90, 110)
                    ys, xs, nm = lab_img
                    for lname, colr in LABEL_COL.items():
                        s = nm == lname
                        li[ys[s], xs[s]] = colr
                    li[forb] = (255, 255, 0)
                    Image.fromarray(np.concatenate([look_tile(rgba, nrm_, dif, dirs[vn]), li], 1)).resize((res * 4, res * 2), Image.NEAREST).save(
                        os.path.join(outdir, f'{arm.name}_labels_rest.png'))
                    label_saved = True
            C['frames'].append(FR)
        id_rows.append((cname, id_t))
        look_rows.append((cname, look_t))
        R['clips'][cname] = summarize_clip(C, kind, k, R)
    tag = os.path.basename(outdir)
    sheet(id_rows, os.path.join(outdir, f'{arm.name}_id.png'), title=f'{tag} {arm.name}: front view, skin = red, forbidden skin = yellow, allowed saree gap = orange')
    sheet(look_rows, os.path.join(outdir, f'{arm.name}_look.png'), title=f'{tag} {arm.name}: front view (albedo, flat shade)')
    sheet(view_rows, os.path.join(outdir, f'{arm.name}_views.png'), title=f'{tag} {arm.name}: mid frame, views ' + ' '.join(views))
    R['verdict'] = 'FAIL' if R['fails'] else 'PASS'
    return R


def poke_through(skin, fg, ys, xs, names, pa, depth, armw, garment):
    """skin blobs (>= POKE_MIN_PX) whose whole outline is foreground non-skin (cloth) AND which lie in front of that
    cloth (nearer the camera: skin pushed out through the garment, not skin seen through an opening) = clipping.
    Arms/hands in front of the body are excluded."""
    lab, n = label2d(skin)
    pm = np.zeros_like(skin)
    if n == 0:
        return [], pm
    H, W = skin.shape
    out = []
    li = lab[ys, xs]
    limb = np.isin(names, ['uarm', 'thigh', 'calf', 'pelvis'])      # torso skin is judged by the zones
    for c in range(n):
        sel = li == c
        sz = int(sel.sum())
        if sz < POKE_MIN_PX or sz > 400 or limb[sel].mean() < .5:
            continue
        m = lab == c
        ring = np.zeros_like(m)
        ring[1:] |= m[:-1]; ring[:-1] |= m[1:]; ring[:, 1:] |= m[:, :-1]; ring[:, :-1] |= m[:, 1:]
        ring &= ~m
        if ring.sum() == 0:
            continue
        if armw[m].mean() > .5:
            continue
        dd = np.median(depth[m]) - np.median(depth[ring])
        # through the cloth surface: a little in front of it (4 mm .. 3 cm). Much further in front = a limb in front
        # of the garment (e.g. a raised knee below the shorts seen from above), not clipping
        # the ring must be a real garment mesh: skin cannot poke through its own surface, and a skin speck inside
        # skin-mesh texels that merely classify as cloth (dark knee texels, painted cloth) is not clipping
        if garment[ring].mean() > .97 and .004 < dd < POKE_MAX_DEPTH:
            vals, cnts = np.unique(names[sel], return_counts=True)
            out.append(dict(px=sz, cm2=round(sz * pa, 2), part=str(vals[cnts.argmax()])))
            pm |= m
    return out, pm


def floating_islands(cur, isl, names):
    """islands with no other island within one FLOAT_VOX voxel ring"""
    key = np.floor(cur / FLOAT_VOX).astype(np.int64)
    key = (key[:, 0] + 100000) * 10 ** 12 + (key[:, 1] + 100000) * 10 ** 6 + (key[:, 2] + 100000)
    n = isl.max() + 1
    if n < 2:
        return []
    pairs = np.unique(np.stack([key, isl], 1), axis=0)
    out = []
    offs = np.array([dx * 10 ** 12 + dy * 10 ** 6 + dz for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)])
    for i in range(n):
        ki = pairs[pairs[:, 1] == i, 0]
        if len(ki) == 0:
            continue
        others = pairs[pairs[:, 1] != i, 0]
        nb = np.unique((ki[:, None] + offs[None]).ravel())
        if not np.isin(nb, others).any():
            out.append(names[i])
    return out


def anatomy_static(arm, mine, rest, minfo, R):
    """islands, duplicates, bone chains with skinned skin vertices"""
    A = dict(islands=[], island_names=[], fails=[], warns=[])
    bone_cnt = {}
    for (ob, st, W, gn), co in zip(mine, rest):
        key = np.round(co / 1e-4).astype(np.int64)
        _, weld = np.unique(key, axis=0, return_inverse=True)
        weld = weld.ravel()
        e = weld[st['edges']]
        lab_w = components(weld.max() + 1, e[:, 0], e[:, 1])
        isl = lab_w[weld]
        st['islands'] = isl
        # vertex material category: 0 skin, 1 cloth/hair/body parts, 2 props (bag/phone/ladle/steel...)
        vcat = np.full(st['nv'], 2, np.int64)
        vskin = np.zeros(st['nv'], bool)
        for mi, m in enumerate(st['mats']):
            vs = np.unique(st['tri'][st['tmat'] == mi])
            if m is None:
                continue
            if is_skin_material(m.name):
                vskin[vs] = True
                vcat[vs] = 0
            elif not any(p in m.name for p in ('bag', 'steel', 'phone', 'flame', 'lighter', 'flare', 'led')):
                vcat[vs] = np.minimum(vcat[vs], 1)
        st['vcat'] = vcat
        dom = np.array(gn)[W.argmax(1)] if len(gn) else np.array(['?'] * st['nv'])
        for i in range(isl.max() + 1):
            vi = np.nonzero(isl == i)[0]
            fm = set()
            for mi, m in enumerate(st['mats']):
                if m is not None and np.isin(st['tri'][st['tmat'] == mi], vi).any():
                    fm.add(m.name)
            vals, cnts = np.unique(dom[vi], return_counts=True)
            tri_i = st['tri'][np.isin(st['tri'][:, 0], vi)]
            fn = np.cross(co[tri_i[:, 1]] - co[tri_i[:, 0]], co[tri_i[:, 2]] - co[tri_i[:, 0]]).sum(0) if len(tri_i) else np.zeros(3)
            I = dict(obj=ob.name, n=int(len(vi)), normal=norm(fn), mats=sorted(fm), skin=bool(vskin[vi].any()), bone=str(vals[cnts.argmax()]),
                     centroid=[round(float(x), 4) for x in co[vi].mean(0)], ext=[round(float(x), 4) for x in np.ptp(co[vi], 0)])
            # fingerprint of the vertex positions (mm grid, order independent): duplicates have the SAME points, not
            # just the same centroid/extent (an X-cross hair card pair shares its path, centroid and nearly its box)
            q = np.round(co[vi] * 1000).astype(np.int64)
            q = q[np.lexsort(q.T[::-1])]
            I['key'] = hashlib.md5(q.tobytes()).hexdigest()[:16]
            A['islands'].append(I)
            A['island_names'].append(f"{ob.name}#{i}:{'/'.join(sorted(fm))[:40]}:{I['bone']}")
        for b in set(dom[vskin]):
            bone_cnt[b] = bone_cnt.get(b, 0) + int(((dom == b) & vskin).sum())
    A['skin_vertices_per_bone'] = dict(sorted(bone_cnt.items()))
    skin_isl = sorted([I for I in A['islands'] if I['skin']], key=lambda I: -I['n'])
    big = [I for I in skin_isl if I['n'] > 50]
    A['skin_islands'] = [f"{I['bone']}({I['n']})" for I in skin_isl]
    if R['kind'] != 'hand':
        # skin hidden under clothes is deleted, so hands/forearms and feet/shins are often islands of their own.
        # Rule: the skin vertices of each limb end (hand chain, foot chain) and of the head must lie in exactly ONE
        # island (two islands holding hand_l skin = a duplicated hand), and every skin island must be one of
        # body / head-mouth / hand_l / hand_r / foot_l / foot_r (anything else = stray or duplicated body part).
        allv_dom, allv_isl, base = [], [], 0
        for (ob, st, W, gn), co in zip(mine, rest):
            d = np.array(gn)[W.argmax(1)] if len(gn) else np.array(['?'] * st['nv'])
            sk = np.zeros(st['nv'], bool)
            for mi, m in enumerate(st['mats']):
                if m is not None and is_skin_material(m.name):
                    sk[np.unique(st['tri'][st['tmat'] == mi])] = True
            allv_dom.append(np.where(sk, d, ''))
            allv_isl.append(st['islands'] + base)
            base += st['islands'].max() + 1
        dom_all, isl_g = np.concatenate(allv_dom), np.concatenate(allv_isl)

        def group(b):
            p0 = b.split('_')[0]
            if p0 in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky'):
                return 'hand_' + b[-1]
            if p0 in ('foot', 'ball'):
                return 'foot_' + b[-1]
            if p0 in ('head', 'jaw'):
                return 'head'
            return None
        grp = np.array([group(b) if b else None for b in dom_all], dtype=object)
        A['limb_end_islands'] = {}
        for g in ('head', 'hand_l', 'hand_r', 'foot_l', 'foot_r'):
            isls, cnt = np.unique(isl_g[grp == g], return_counts=True)
            main = isls[cnt >= 5]
            A['limb_end_islands'][g] = [int(c) for c in cnt]
            if g == 'head':
                # mouth interior (tongue/teeth skin) may be its own small island inside the head
                main = isls[cnt >= 60]
            if len(main) == 0:
                A['fails'].append(f'no skin for {g} (missing)')
            elif len(main) > 1:
                A['fails'].append(f'{g} skin split over {len(main)} islands {sorted(int(c) for c in cnt)} (duplicated part?)')
        main_isl = np.bincount(isl_g[dom_all != '']).argmax() if (dom_all != '').any() else -1
        stray = []
        for i in np.unique(isl_g[dom_all != '']):
            if i == main_isl:
                continue
            gs = set(grp[(isl_g == i) & (dom_all != '')]) - {None}
            n_i = int(((isl_g == i) & (dom_all != '')).sum())
            if not gs:
                stray.append(f"{A['island_names'][i]}({n_i})")
            elif len(gs) > 1 and 'head' in gs:
                stray.append(f"{A['island_names'][i]}({n_i}, mixes {sorted(gs)})")
        if stray:
            A['fails'].append('stray skin islands not attached to a hand, foot or the body: ' + ', '.join(stray))
        need = ['head'] + [f'{b}_{s}' for s in 'lr' for b in ('hand', 'foot')]
        for b in need:
            if bone_cnt.get(b, 0) == 0:
                A['fails'].append(f'no skin vertices on {b} (missing limb)')
        A['limb_chains'] = {c: [s for s in 'lr' if all(f'{b}_{s}' in arm.pose.bones for b in bs)]
                            for c, bs in (('arm', ('clavicle', 'upperarm', 'lowerarm', 'hand')), ('leg', ('thigh', 'calf', 'foot', 'ball')))}
        if A['limb_chains'] != {'arm': ['l', 'r'], 'leg': ['l', 'r']}:
            A['fails'].append(f"limb bone chains {A['limb_chains']} (expected 2 arms, 2 legs)")
        for s in 'lr':
            fing = [f for f in ('thumb', 'index', 'middle', 'ring', 'pinky') if any(bone_cnt.get(f'{f}_{i}_{s}', 0) for i in ('01', '02', '03'))]
            A[f'fingers_{s}'] = len(fing)
            if len(fing) != 5:
                A['fails'].append(f'{len(fing)} fingers on hand_{s}')
        for b in ('hand', 'foot', 'lowerarm'):
            a_, c_ = bone_cnt.get(b + '_l', 0), bone_cnt.get(b + '_r', 0)
            if max(a_, c_) > 20 and min(a_, c_) / max(a_, c_) < .6:
                A['fails'].append(f'{b} left/right skin vertex counts differ {a_}/{c_} (extra or missing limb)')
        arms = sum(1 for s in 'lr' if bone_cnt.get('hand_' + s, 0))
        legs = sum(1 for s in 'lr' if bone_cnt.get('foot_' + s, 0))
        heads = 1 if bone_cnt.get('head', 0) else 0
        A['counts'] = dict(heads=heads, hands=arms, feet=legs, bone_chains=[b for b in arm.pose.bones.keys() if b.startswith(('hand_', 'foot_', 'head'))])
        eyes = [I for I in A['islands'] if any('_eyes_' in m for m in I['mats'])]
        hx = bone_head(arm, 'head')
        sides = [int(np.sign(I['centroid'][0] - hx[0])) for I in eyes] if hx is not None else []
        A['eye_islands'] = dict(left=sides.count(-1), right=sides.count(1), centre=sides.count(0))
        # an eye may be eyeball + cornea (2 islands): need the same count on both sides and nothing in the middle
        if not eyes or sides.count(-1) != sides.count(1) or sides.count(0) or sides.count(1) > 2:
            A['fails'].append(f"eye islands {A['eye_islands']} (expected one eye per side)")
    else:
        A['counts'] = dict(hands=len(big))
        if len(big) != 1:
            A['fails'].append(f'{len(big)} large skin islands (expected 1 hand/forearm)')
    # duplicated geometry: two islands with the same size, extents and centroid
    for i, a in enumerate(A['islands']):
        for b in A['islands'][i + 1:]:
            if a['n'] == b['n'] and a['n'] > 8 and a['key'] == b['key']:
                if a['normal'] @ b['normal'] < -.5:
                    continue                     # front/back pair of a double-sided card: intentional
                A['fails'].append(f"duplicated island {a['obj']}:{a['bone']} ({a['n']} verts)")
    R['fails'] += ['anatomy: ' + f for f in A['fails']]
    R['warns'] += ['anatomy: ' + w for w in A['warns']]
    return A


def bone_head(arm, name):
    pb = arm.pose.bones.get(name)
    if pb is None:
        return None
    return np.array(arm.matrix_world @ arm.data.bones[name].head_local)


def summarize_clip(C, kind, k, R):
    S = dict(frames=len(C['frames']))
    worst = {}
    for FR in C['frames']:
        for vn, V in FR['views'].items():
            for z in ('torso_cm2', 'chest_cm2', 'groin_cm2', 'gap_cm2'):
                if V.get(z, 0) > worst.get(z, (0,))[0]:
                    worst[z] = (V[z], FR['frame'], vn)
            if V.get('poke'):
                worst.setdefault('poke', []).append((FR['frame'], vn, V['poke']))
            if V.get('sil_extra_px'):
                worst.setdefault('sil', []).append((FR['frame'], vn, V['sil_extra_px']))
        if FR['stretch_max'] > worst.get('stretch', (0,))[0]:
            worst['stretch'] = (FR['stretch_max'], FR['frame'], FR['stretch_n_warn'], FR.get('stretch_where'))
        for cname_ in ('skin', 'cloth', 'mouth'):
            if FR.get(f'stretch_vis_{cname_}', 0) > worst.get(f'stretch_vis_{cname_}', (0,))[0]:
                worst[f'stretch_vis_{cname_}'] = (FR[f'stretch_vis_{cname_}'], FR['frame'], FR[f'stretch_n_{cname_}'],
                                                  FR.get(f'stretch_max_{cname_}'), FR.get(f'stretch_where_{cname_}'))
        if FR['floating']:
            worst.setdefault('floating', []).append((FR['frame'], FR['floating']))
        if FR.get('floating_props'):
            worst.setdefault('floating_props', []).append((FR['frame'], FR['floating_props']))
    S['worst'] = worst
    cn = C.get('name', '')
    fails, warns = [], []
    for z, thr in (('torso_cm2', MIN_AREA_CM2), ('groin_cm2', MIN_AREA_CM2), ('gap_cm2', GAP_MAX_CM2 * k * k)):
        if z in worst and worst[z][0] > thr:
            fails.append(f'{z[:-4]} skin {worst[z][0]} cm2 (frame {worst[z][1]}, view {worst[z][2]})')
    v = worst.get('stretch_vis_skin')
    if v and v[0] >= STRETCH_VIS_PX:
        fails.append(f"VISIBLE stretched skin triangles: {v[2]} edges > x{STRETCH_FAIL} (max x{v[3]}, {v[4]}), {v[0]} px on screen (frame {v[1]})")
    elif v and v[0]:
        warns.append(f"slightly visible stretched skin: {v[2]} edges > x{STRETCH_FAIL} (max x{v[3]}, {v[4]}), {v[0]} px (frame {v[1]})")
    v = worst.get('stretch_vis_mouth')
    if v and v[0] >= STRETCH_VIS_PX:
        warns.append(f"stretched lips in the ghost's scream (allowed, MOUTH_JAW_W): {v[2]} edges > x{STRETCH_FAIL} (max x{v[3]}), {v[0]} px (frame {v[1]})")
    v = worst.get('stretch_vis_cloth')
    if v and v[0]:
        warns.append(f"stretched cloth (cosmetic): {v[2]} edges > x{STRETCH_FAIL} (max x{v[3]}, {v[4]}), {v[0]} px near them (frame {v[1]})")
    if not any(k_.startswith('stretch_vis') for k_ in worst) and 'stretch' in worst and worst['stretch'][0] > STRETCH_FAIL:
        warns.append(f"stretched edges x{worst['stretch'][0]} hidden from every view (frame {worst['stretch'][1]}, {worst['stretch'][3]})")
    elif 'stretch' in worst and STRETCH_FAIL >= worst['stretch'][0] > STRETCH_WARN:
        warns.append(f"stretched edges x{worst['stretch'][0]} (frame {worst['stretch'][1]}, {worst['stretch'][2]} edges > {STRETCH_WARN}, {worst['stretch'][3]})")
    if 'floating' in worst:
        fails.append(f"detached parts {worst['floating'][:3]}")
    if 'floating_props' in worst:
        warns.append(f"detached prop pieces {worst['floating_props'][:3]}")
    if 'poke' in worst:
        tot = sum(p['px'] for _, _, ps in worst['poke'] for p in ps)
        (fails if tot >= 12 else warns).append(f"skin poking through cloth {worst['poke'][:4]}")
    if 'sil' in worst:
        warns.append(f"extra silhouette pieces {worst['sil'][:3]}")
    S['fails'], S['warns'] = fails, warns
    return S


# ------------------------------------------------------------------------------------------------ main

def audit_file(stem, tier, args):
    fn = f'{stem}.glb' if tier == 'light' else f'{stem}_hd.glb'
    path = os.path.join(args.baked, fn)
    tag = f'{stem}_{tier}'
    outdir = os.path.join(args.out, tag)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(os.path.join(outdir, 'fails'), exist_ok=True)
    tmp = os.path.join(args.out, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.parent is None and not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.hide_render = True          # importer's bone-shape icosphere
    minfo = {m.name: material_info(m) for m in bpy.data.materials}
    meshes = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and not o.hide_render:
            st = mesh_static(o)
            W, gn = weight_matrix(o)
            add_part_weights(o, W, gn)
            meshes.append((o, st, W, gn))
    cls_imgs, texrep = classify_skin_textures(meshes, minfo, outdir)
    if args.classify_only:
        log(tag, 'skin texture classes:', texrep)
        return dict(file=fn, tier=tier, verdict='SKIPPED', persons={})
    matlist = {}
    for m in bpy.data.materials:
        if m.name not in minfo:
            continue
        skin = is_skin_material(m.name)
        matlist[m.name] = 'SKIN (texel-classified)' if skin and m.name in cls_imgs else ('SKIN (no texture: all red)' if skin else 'other')
        ci = cls_imgs.get(m.name)
        if skin and ci is None:
            ci = bpy.data.images.new('cls_red_' + m.name, 4, 4)
            ci.pixels.foreach_set(np.tile([1, 0, 0, 1.], 16).astype(np.float32))
        build_id_material(m, minfo[m.name], ci)
    log(tag, 'materials:', json.dumps(matlist))
    views = list(args.views)
    if stem == 'watcher':
        views.append('U')
    cams = setup_render(args.res, views)
    F = dict(file=fn, tier=tier, materials=matlist, skin_textures=texrep, persons={})
    for an, kind in TARGETS[stem].items():
        arm = bpy.data.objects.get(an)
        if arm is None or arm.type != 'ARMATURE':
            F['persons'][an] = dict(verdict='FAIL', fails=[f'armature {an} missing'])
            continue
        t1 = time.time()
        R = audit_person(arm, kind, meshes, minfo, cams, views, args, outdir, tmp)
        for cn, S in R['clips'].items():
            R['fails'] += [f'{cn}: {f}' for f in S['fails']]
            R['warns'] += [f'{cn}: {w}' for w in S['warns']]
        R['verdict'] = 'FAIL' if R['fails'] else 'PASS'
        F['persons'][an] = R
        log(tag, an, R['verdict'], f'{time.time() - t1:.0f}s', R['fails'][:6], ('WARN %d' % len(R['warns'])) if R['warns'] else '')
    F['verdict'] = 'FAIL' if any(p['verdict'] == 'FAIL' for p in F['persons'].values()) else 'PASS'
    F['seconds'] = round(time.time() - t0, 1)
    with open(os.path.join(outdir, 'report.json'), 'w') as f:
        json.dump(F, f, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    return F


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--tiers', default='light,hd')
    ap.add_argument('--frames', type=int, default=8)
    ap.add_argument('--res', type=int, default=224)
    ap.add_argument('--views', default='F,B,L,R,Q,T')
    ap.add_argument('--out', default=os.path.join(ROOT, 'blender', 'out', 'audit'))
    ap.add_argument('--classify-only', action='store_true', help='only write the texclass_*.png skin/cloth maps')
    ap.add_argument('--baked', default=BAKED, help='folder with the glbs (default game/assets/baked)')
    args = ap.parse_args([a for a in sys.argv[1:] if a != '--'] if '--' not in sys.argv else sys.argv[sys.argv.index('--') + 1:])
    args.views = args.views.split(',')
    stems = [s for s in args.only.split(',') if s] or list(TARGETS)
    os.makedirs(args.out, exist_ok=True)
    summ_path = os.path.join(args.out, 'report.json')
    summary = json.load(open(summ_path)) if os.path.exists(summ_path) else {}
    for stem in stems:
        for tier in args.tiers.split(','):
            F = audit_file(stem, tier, args)
            summary[f'{stem}_{tier}'] = dict(verdict=F['verdict'], persons={p: dict(verdict=R['verdict'], fails=R.get('fails', []), warns=R.get('warns', []))
                                                                            for p, R in F['persons'].items()})
            with open(summ_path, 'w') as f:
                json.dump(summary, f, indent=1)
    shutil.rmtree(os.path.join(args.out, '_tmp'), ignore_errors=True)
    print('\n==== CHARACTER AUDIT ====')
    bad = False
    for k_, v in sorted(summary.items()):
        for p, r in v['persons'].items():
            print(f'{k_:28s} {p:9s} {r["verdict"]}  ' + ('; '.join(r['fails'][:3]) if r['fails'] else ''))
            bad |= r['verdict'] != 'PASS'
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
