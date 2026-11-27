"""Shared Blender toolkit for "The Room I Never Should Have" scene rebuild.

Run a scene script headless with the pip `bpy` module:
    python blender/scenes/exterior.py            # full quality bake
    QUICK=1 python blender/scenes/exterior.py    # fast low-res bake for iteration

COORDINATES: every helper takes GAME coordinates (three.js, metres, +Y up, the
house front faces +Z, the road runs toward +Z). They are converted to Blender's
Z-up internally, and the glTF exporter converts back, so positions in the .glb
equal positions in the game code.

PIPELINE (why it is cheap on phones): Cycles bakes all lighting (lamps, moon,
bounce light, soft shadows, ambient occlusion) into
  * a lightmap atlas (UV1) for big static surfaces   -> kind='lm'
  * vertex colours for small/organic geometry       -> kind='vc'
The game draws everything with MeshBasicMaterial: texture x baked light, no
real-time lights at all. Emissive things (lamp glass, lit windows) are kind='glow'.

Objects that move in the game (gate wings, doors, people) are made with
dyn='name'; they stay separate nodes with their origin at the pivot.
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import textures as TX

QUICK = os.environ.get('QUICK') == '1'
GAME_DIR = os.path.join(os.path.dirname(HERE), 'game', 'assets', 'baked')
WORK = os.path.join(HERE, 'out')
TEX_DIR = os.path.join(WORK, 'tex')
LM_SCALE = 1.5      # lightmap texel = irradiance / LM_SCALE (sRGB encoded; night scenes are dark, keep precision)
VC_SCALE = 3.0      # vertex colour  = irradiance / VC_SCALE (linear)
LIGHT_LM = 1024     # LIGHT tier lightmap size (HD keeps the full bake size, e.g. 2048)
LIGHT_TEX = 512     # LIGHT tier max texture size (HD keeps 1k PBR maps)

C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))   # game -> blender basis


def gv(x, y, z):
    return Vector((x, -z, y))


def grot(rx=0, ry=0, rz=0):
    """three.js Euler (XYZ order) in game space -> 3x3 matrix in blender space."""
    m = Euler((rx, ry, rz), 'XYZ').to_matrix()
    return C @ m @ C.inverted()


# ------------------------------------------------------------------ scene

def reset(threads=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 16 if QUICK else 160
    sc.cycles.use_denoising = False
    sc.render.threads_mode = 'FIXED' if threads else 'AUTO'
    if threads:
        sc.render.threads = threads
    sc.view_settings.view_transform = 'AgX'
    _mats.clear()
    _images.clear()
    return sc


def world(color=(0.03, 0.045, 0.06), strength=1.0):
    w = bpy.data.worlds.new('World')
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    bpy.context.scene.world = w
    return w


# ------------------------------------------------------------------ materials

_mats = {}
_images = {}


def _tex_image(tex, tint):
    key = (tex, tint)
    if key in _images:
        return _images[key]
    name = tex if tint is None else f"{tex}_{'%02x%02x%02x' % tuple(int(c * 255) for c in tint)}"
    path = os.path.join(TEX_DIR, name + '.jpg')
    if not os.path.exists(path):
        img = TX.LIBRARY[tex]() if tex in TX.LIBRARY else None
        if img is None:
            raise KeyError(f'unknown texture {tex}; add it to textures.LIBRARY')
        if tint is not None:
            img = np.clip(img * np.array(tint, np.float32)[None, None], 0, 1)
        TX.save(img, path)
    im = bpy.data.images.load(path, check_existing=True)
    _images[key] = im
    return im


def _pbr_maps(key, tint):
    """1k photo-scanned PBR maps from blender/assets_pbr (see pbr.py / fetch_pbr.py)."""
    import pbr as PBR
    info = PBR.PBR[key]
    maps = PBR.paths(key, '1k')
    t = tint or info.get('tint')
    if t is not None and maps.get('albedo'):
        out = os.path.join(TEX_DIR, f"pbr_{key}_{'%02x%02x%02x' % tuple(int(c * 255) for c in t)}.jpg")
        if not os.path.exists(out):
            from PIL import Image
            a = np.asarray(Image.open(maps['albedo']).convert('RGB')).astype(np.float32) / 255
            TX.save(np.clip(a * np.array(t, np.float32)[None, None], 0, 1), out)
        maps = dict(maps, albedo=out)
    return maps, info.get('meters', 2.0)


def material(name, tex=None, color=(0.8, 0.8, 0.8), meters=None, kind='lm',
             emit=None, strength=4.0, tint=None, double=False, alpha_tex=None, pbr=None, normal_strength=1.0):
    """name: unique material name.
    tex: key of textures.LIBRARY (tileable image), or None for flat colour.
    meters: how many metres one texture tile covers (world-scale UVs).
    kind: 'lm' (lightmapped), 'vc' (vertex-lit), 'glow' (emissive, unlit).
    emit/strength: emission colour for glow materials (also lights the bake).
    tint: multiply texture by this RGB (0..1) before saving.
    alpha_tex: path to an RGBA png used as cut-out (leaves); kind should be 'vc'.
    pbr: key of pbr.PBR (photo-scanned albedo+normal+roughness, CC0). meters defaults to the
         asset's real size. The HD export keeps normal/roughness maps; the LIGHT export drops them."""
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = 0.85
    if pbr:
        maps, m_default = _pbr_maps(pbr, tint)
        meters = meters or m_default
        uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
        def img(path, srgb):
            n = nt.nodes.new('ShaderNodeTexImage')
            n.image = bpy.data.images.load(path, check_existing=True)
            if not srgb:
                n.image.colorspace_settings.name = 'Non-Color'
            nt.links.new(uv.outputs['UV'], n.inputs['Vector'])
            return n
        a = img(maps['albedo'], True); a.name = 'BaseTex'
        nt.links.new(a.outputs['Color'], p.inputs['Base Color'])
        if maps.get('rough'):
            nt.links.new(img(maps['rough'], False).outputs['Color'], p.inputs['Roughness'])
        if maps.get('normal'):
            nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal_strength
            nt.links.new(img(maps['normal'], False).outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    elif tex or alpha_tex:
        it = nt.nodes.new('ShaderNodeTexImage')
        it.name = 'BaseTex'
        if alpha_tex:
            it.image = bpy.data.images.load(alpha_tex, check_existing=True)
            nt.links.new(it.outputs['Alpha'], p.inputs['Alpha'])
            m.blend_method = 'CLIP' if hasattr(m, 'blend_method') else None
        else:
            it.image = _tex_image(tex, tint)
        uv = nt.nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'UVMap'
        nt.links.new(uv.outputs['UV'], it.inputs['Vector'])
        nt.links.new(it.outputs['Color'], p.inputs['Base Color'])
    else:
        p.inputs['Base Color'].default_value = (*color, 1)
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = strength
        p.inputs['Base Color'].default_value = (0, 0, 0, 1)
        kind = 'glow'
    m.use_backface_culling = not double
    m['kind'] = kind
    m['meters'] = meters or 2.0
    m['double'] = bool(double)
    _mats[name] = m
    return m


# ------------------------------------------------------------------ geometry

def _obj(name, bm, mat, kind=None, dyn=None, pivot=None, lm='main', uv=True, orient=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    k = kind or (mat['kind'] if mat is not None else 'lm')
    ob['kind'] = k
    ob['lm'] = lm
    if dyn:
        ob['dyn'] = dyn
    if pivot is not None:
        pv = gv(*pivot)
        me.transform(Matrix.Translation(-pv))
        ob.location = pv
        if orient is not None:
            # geometry was built already rotated; store that rotation on the node instead
            R = grot(*orient)
            me.transform(R.inverted().to_4x4())
            ob.rotation_euler = R.to_euler()
    if uv:
        ob.data.update()
        bpy.context.view_layer.update()
        world_uv(ob)
    for f in me.polygons:
        f.use_smooth = False
    return ob


def world_uv(ob, meters=None):
    """Triplanar world-space UVs (UVMap, channel 0) scaled by the material's 'meters'."""
    me = ob.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uvl = me.uv_layers['UVMap'].data
    mw = ob.matrix_world
    nmat = mw.to_3x3().inverted().transposed()
    for poly in me.polygons:
        mat = me.materials[poly.material_index] if me.materials else None
        s = meters or (mat.get('meters', 2.0) if mat else 2.0)
        n = (nmat @ poly.normal)
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                u, v = co.y * (1 if n.x > 0 else -1), co.z
            elif ax == 1:
                u, v = co.x * (-1 if n.y > 0 else 1), co.z
            else:
                u, v = co.x, co.y
            uvl[li].uv = (u / s, v / s)


def _place(bm, center, rot):
    m = Matrix.Translation(gv(*center)) @ (grot(*rot).to_4x4() if rot else Matrix())
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)


def box(name, mat, center, size, rot=None, bevel=0.0, **kw):
    """Axis box in game space. size=(w along x, h along y-up, d along z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    w, h, d = size
    bmesh.ops.scale(bm, vec=Vector((w, d, h)), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts)[:0], offset=min(bevel, min(size) * .45),
                        segments=2 if bevel > .015 else 1, profile=.6, affect='EDGES')
    _place(bm, center, rot)
    return _obj(name, bm, mat, **kw)


def cyl(name, mat, center, radius, height, seg=16, rot=None, r2=None, cap=True, **kw):
    """Vertical cylinder (game Y up). r2: top radius for a taper/cone."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=radius,
                          radius2=radius if r2 is None else r2, depth=height)
    _place(bm, center, rot)
    return _obj(name, bm, mat, **kw)


def rod(name, mat, a, b, radius, seg=10, r2=None, **kw):
    """Cylinder from game point a to game point b."""
    A, B = gv(*a), gv(*b)
    d = B - A
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=radius,
                          radius2=radius if r2 is None else r2, depth=d.length)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    m = Matrix.Translation((A + B) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return _obj(name, bm, mat, **kw)


def sphere(name, mat, center, radii, seg=16, rings=10, rot=None, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1)
    rx, ry, rz = radii if isinstance(radii, (tuple, list)) else (radii,) * 3
    bmesh.ops.scale(bm, vec=Vector((rx, rz, ry)), verts=bm.verts)
    _place(bm, center, rot)
    for f in bm.faces:
        f.smooth = True
    return _obj(name, bm, mat, **kw)


def poly(name, mat, pts, thickness=0.0, **kw):
    """Flat polygon through game points (convex/planar). thickness extrudes along normal."""
    bm = bmesh.new()
    vs = [bm.verts.new(gv(*p)) for p in pts]
    f = bm.faces.new(vs)
    if thickness:
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        nv = [e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=f.normal * -thickness, verts=nv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mat, **kw)


def mesh(name, mat, verts, faces, smooth=False, **kw):
    """Arbitrary mesh from game-space verts and faces (index lists)."""
    bm = bmesh.new()
    vs = [bm.verts.new(gv(*v)) for v in verts]
    for f in faces:
        try:
            bf = bm.faces.new([vs[i] for i in f])
            bf.smooth = smooth
        except ValueError:
            pass
    return _obj(name, bm, mat, **kw)


def grid(name, mat, x0, z0, x1, z1, nx, nz, height=lambda x, z: 0.0, **kw):
    """Subdivided ground patch (good for vertex-lit terrain)."""
    verts, faces = [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            z = z0 + (z1 - z0) * j / nz
            verts.append((x, height(x, z), z))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + nx + 1, a + nx + 2, a + 1))
    return mesh(name, mat, verts, faces, **kw)


def skin(name, mat, verts, edges, radii, subdiv=2, **kw):
    """Organic tube shape (trunks, limbs, bodies) from a skeleton using the Skin modifier.
    verts: game points, edges: index pairs, radii: (rx, ry) per vertex."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([gv(*v) for v in verts], edges, [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    sk = ob.modifiers.new('skin', 'SKIN')
    for i, r in enumerate(radii):
        r = r if isinstance(r, (tuple, list)) else (r, r)
        me.skin_vertices[0].data[i].radius = r
    me.skin_vertices[0].data[0].use_root = True
    if subdiv:
        sb = ob.modifiers.new('sub', 'SUBSURF')
        sb.levels = sb.render_levels = subdiv
    apply_mods(ob)
    me = ob.data   # apply_mods replaced the mesh datablock
    if mat is not None:
        me.materials.append(mat)
    for f in me.polygons:
        f.use_smooth = True
    ob['kind'] = kw.get('kind') or (mat['kind'] if mat is not None else 'vc')
    ob['lm'] = kw.get('lm', 'main')
    if kw.get('dyn'):
        ob['dyn'] = kw['dyn']
    if kw.get('pivot') is not None:
        pv = gv(*kw['pivot'])
        me.transform(Matrix.Translation(-pv))
        ob.location = pv
    world_uv(ob)
    return ob


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def bevel(ob, width=0.01, segments=2):
    """Bevel every edge of an existing object (catches highlights in the bake)."""
    md = ob.modifiers.new('bevel', 'BEVEL')
    md.width = width
    md.segments = segments
    md.limit_method = 'ANGLE'
    apply_mods(ob)
    world_uv(ob)
    return ob


# ------------------------------------------------------------------ lights

def point(center, color=(1, .7, .4), power=60, radius=0.05, name='lamp'):
    L = bpy.data.lights.new(name, 'POINT')
    L.color = color
    L.energy = power
    L.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, L)
    ob.location = gv(*center)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def spot(center, target, color=(1, .85, .7), power=500, angle=0.9, blend=0.6, radius=0.05, name='spot'):
    L = bpy.data.lights.new(name, 'SPOT')
    L.color = color
    L.energy = power
    L.spot_size = angle
    L.spot_blend = blend
    L.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, L)
    ob.location = gv(*center)
    d = gv(*target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def area(center, size, normal_to, color=(1, .7, .45), power=40, name='area'):
    """Rectangular light at game center facing toward game point normal_to."""
    L = bpy.data.lights.new(name, 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = size
    L.color = color
    L.energy = power
    ob = bpy.data.objects.new(name, L)
    ob.location = gv(*center)
    d = gv(*normal_to) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sun(direction_to=(-6, 12, 8), color=(.62, .72, .9), strength=0.25, angle=0.2, name='moon'):
    """direction_to: game-space vector pointing TOWARD the light."""
    L = bpy.data.lights.new(name, 'SUN')
    L.color = color
    L.energy = strength
    L.angle = angle
    ob = bpy.data.objects.new(name, L)
    d = gv(*direction_to)
    ob.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ bake + export

def _select(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def join(objs, name):
    if len(objs) == 1:
        objs[0].name = name
        return objs[0]
    _select(objs)
    keep = {k: objs[0][k] for k in objs[0].keys()}
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    for k, v in keep.items():
        ob[k] = v
    return ob


def _lightmap_uv(objs, margin):
    for o in objs:
        me = o.data
        if 'Lightmap' not in me.uv_layers:
            me.uv_layers.new(name='Lightmap')
        me.uv_layers.active = me.uv_layers['Lightmap']
    _select(objs)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')


def _encode_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def _dilate_blur(px, valid, iters=10):
    """Fill empty texels from neighbours (seam padding), then a light denoise blur."""
    out = px.copy()
    v = valid.copy()
    for _ in range(iters):
        acc = np.zeros_like(out)
        cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * v[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(v.astype(np.float32), dy, 0), dx, 1)
        grow = (~v) & (cnt > 0)
        out[grow] = acc[grow] / cnt[grow][:, None]
        v = v | grow
    return out


def _denoise(px, valid, strength=1):
    """Edge-unaware small blur restricted to valid texels (removes bake grain)."""
    out = px.copy()
    w = valid.astype(np.float32)
    for _ in range(strength):
        acc = out * w[..., None] * 2
        cnt = w * 2
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(out * w[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(w, dy, 0), dx, 1)
        m = valid & (cnt > 0)
        out[m] = acc[m] / cnt[m][:, None]
    return out


def bake_and_export(scene_name, lm_size=2048, samples=None, denoise=2, margin=0.004, keep_blend=True):
    """Bake every 'lm' group to its own atlas and every 'vc' object to vertex colours,
    then export game/assets/baked/<scene_name>.glb + lightmap .webp files + manifest json."""
    sc = bpy.context.scene
    if samples:
        sc.cycles.samples = samples
    if QUICK:
        lm_size = {k: min(v, 512) for k, v in lm_size.items()} if isinstance(lm_size, dict) else min(lm_size, 512)
        sc.cycles.samples = min(sc.cycles.samples, 16)
    os.makedirs(GAME_DIR, exist_ok=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']
    for o in meshes:
        if o.modifiers:
            apply_mods(o)
    # 1. join static geometry per (kind, group) to minimise draw calls
    buckets = {}
    for o in meshes:
        if o.get('dyn'):
            continue
        buckets.setdefault((o['kind'], o.get('lm', 'main'), bool(o.get('hd_only'))), []).append(o)
    for (kind, grp, hdo), objs in buckets.items():
        j = join(objs, f'{kind}_{grp}' + ('_hdonly' if hdo else ''))
        if hdo:
            j['hd_only'] = True
    meshes = [o for o in sc.objects if o.type == 'MESH']
    manifest = {'scene': scene_name, 'lm_scale': LM_SCALE, 'vc_scale': VC_SCALE, 'lightmaps': {}}
    sc.render.bake.use_pass_direct = True
    sc.render.bake.use_pass_indirect = True
    sc.render.bake.use_pass_color = False
    sc.render.bake.margin = 6
    sc.cycles.bake_type = 'DIFFUSE'
    # 2. lightmap groups
    groups = {}
    for o in meshes:
        if o['kind'] == 'lm':
            groups.setdefault(o.get('lm', 'main'), []).append(o)
    for grp, objs in groups.items():
        size = lm_size if not isinstance(lm_size, dict) else lm_size.get(grp, 1024)
        if QUICK:
            size = min(size, 512)
        _lightmap_uv(objs, margin)
        img = bpy.data.images.new(f'lm_{grp}', size, size, float_buffer=True, alpha=True)
        img.generated_color = (0, 0, 0, 0)
        for o in objs:
            for m in o.data.materials:
                nt = m.node_tree
                n = nt.nodes.get('BakeTarget') or nt.nodes.new('ShaderNodeTexImage')
                n.name = 'BakeTarget'
                n.image = img
                nt.nodes.active = n
        _select(objs)
        print(f'[bake] lightmap {grp}: {len(objs)} objects, {size}px, {sc.cycles.samples} spp', flush=True)
        bpy.ops.object.bake(type='DIFFUSE', target='IMAGE_TEXTURES', use_clear=True, margin=6)
        px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)
        valid = px[..., 3] > 0.5
        rgb = _denoise(px[..., :3], valid, denoise)
        rgb = _dilate_blur(rgb, valid, 8)
        enc = _encode_srgb(rgb / LM_SCALE)[::-1]   # blender images are bottom-up
        from PIL import Image
        full = Image.fromarray((enc * 255 + .5).astype(np.uint8))
        fn_hd, fn = f'{scene_name}_lm_{grp}_hd.webp', f'{scene_name}_lm_{grp}.webp'
        full.save(os.path.join(GAME_DIR, fn_hd), quality=93, method=6)          # HD tier: full bake size
        lite = full if size <= LIGHT_LM else full.resize((LIGHT_LM, LIGHT_LM), Image.LANCZOS)
        lite.save(os.path.join(GAME_DIR, fn), quality=92, method=6)             # LIGHT tier: <= 1024
        manifest['lightmaps'][grp] = fn
        manifest.setdefault('lightmaps_hd', {})[grp] = fn_hd
        for o in objs:
            for m in o.data.materials:
                nt = m.node_tree
                if 'BakeTarget' in nt.nodes:
                    nt.nodes.remove(nt.nodes['BakeTarget'])
            o.data.uv_layers.active = o.data.uv_layers['UVMap']
            o['lightmap'] = grp
    # 3. vertex-colour objects
    vcs = [o for o in meshes if o['kind'] == 'vc']
    if vcs:
        for o in vcs:
            me = o.data
            ca = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
            me.color_attributes.active_color = ca
        _select(vcs)
        print(f'[bake] vertex colours: {len(vcs)} objects', flush=True)
        bpy.ops.object.bake(type='DIFFUSE', target='VERTEX_COLORS', use_clear=True)
        for o in vcs:
            ca = o.data.color_attributes['Col']
            arr = np.array([c for d in ca.data for c in d.color], np.float32).reshape(-1, 4)
            arr[:, :3] = np.clip(arr[:, :3] / VC_SCALE, 0, 1)
            arr[:, 3] = 1
            ca.data.foreach_set('color', arr.ravel())
    # 4. export
    for o in meshes:
        o['kind'] = o['kind']
    _select(meshes)
    path_hd = os.path.join(GAME_DIR, f'{scene_name}_hd.glb')
    path = os.path.join(GAME_DIR, f'{scene_name}.glb')
    kw = dict(filepath=path_hd, export_format='GLB', use_selection=True, export_extras=True,
              export_normals=True, export_tangents=True, export_apply=True, export_texcoords=True, export_materials='EXPORT',
              export_image_format='JPEG', export_yup=True, export_cameras=False, export_lights=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    # LIGHT tier = HD file minus normal/roughness maps, textures <= 512
    import glbtool
    # lightmapped hd_only geometry is structural (e.g. brick behind chipped plaster): keep it in LIGHT too
    keep = [o.name for o in meshes if o.get('hd_only') and o['kind'] == 'lm']
    glbtool.lighten(path_hd, path, LIGHT_TEX, keep)
    manifest['hd'] = f'{scene_name}_hd.glb'
    with open(os.path.join(GAME_DIR, f'{scene_name}.json'), 'w') as f:
        json.dump(manifest, f, indent=1)
    if keep_blend:
        os.makedirs(WORK, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f'{scene_name}.blend'))
    print(f'[export] {path} ({os.path.getsize(path) // 1024} KB) + HD {os.path.getsize(path_hd) // 1024} KB', flush=True)
    return path


def preview(path, eye, look, lens=24, res=(540, 960), samples=None):
    """Quick Cycles render from a game-space eye position (for progress photos).
    Call BEFORE bake_and_export (it renders with the real lights)."""
    sc = bpy.context.scene
    cam = bpy.data.cameras.new('cam')
    cam.lens = lens
    ob = bpy.data.objects.new('cam', cam)
    sc.collection.objects.link(ob)
    ob.location = gv(*eye)
    ob.rotation_euler = (gv(*look) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = ob
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    old = sc.cycles.samples
    sc.cycles.samples = samples or (16 if QUICK else 64)
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    sc.cycles.samples = old
    sc.cycles.use_denoising = False
    bpy.data.objects.remove(ob)
    return path


# ------------------------------------------------------------------ unique images (added for interior_back)

def image_material(name, path, kind='lm', unlit=False, strength=1.0, double=False):
    """Material showing ONE unique (non-tiling) image file, e.g. a photograph or a painted
    mirror. The caller sets UVs (see set_uv).
    unlit=True makes it kind 'glow': the image drives Base Color AND Emission Color
    (x strength), so the .glb carries it as baseColorTexture + emissiveTexture
    (emissiveFactor 1). The runtime should draw it as MeshBasicMaterial({map}) with no
    lightmap: it shows exactly the painted pixels."""
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = 0.85
    it = nt.nodes.new('ShaderNodeTexImage')
    it.name = 'BaseTex'
    it.image = bpy.data.images.load(path, check_existing=True)
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    nt.links.new(uv.outputs['UV'], it.inputs['Vector'])
    nt.links.new(it.outputs['Color'], p.inputs['Base Color'])
    if unlit:
        nt.links.new(it.outputs['Color'], p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = strength
        kind = 'glow'
        m['unlit_map'] = True
    m.use_backface_culling = not double
    m['kind'] = kind
    m['meters'] = 1.0
    m['double'] = bool(double)
    _mats[name] = m
    return m


def set_uv(ob, fn):
    """Overwrite UVMap: fn(x, y, z) in GAME world coords -> (u, v), v up (image bottom = 0)."""
    me = ob.data
    uvl = me.uv_layers['UVMap'].data
    mw = ob.matrix_world
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            uvl[li].uv = fn(co.x, co.z, -co.y)
    return ob
