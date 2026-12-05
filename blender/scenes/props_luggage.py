"""The family's luggage (v8): three real bags replacing house.js's coloured boxes.
Outputs game/assets/baked/props_luggage.glb (LIGHT: textures <= 512) + props_luggage_hd.glb (HD) + props_luggage.json.

Nodes (dyn = node name), each its own vertex-lit ('vc') mesh with the PIVOT AT THE CENTRE OF ITS BASE on the floor (y=0),
front toward -Z, metres:
  luggage_duffel    navy nylon duffel, two carry handles + shoulder strap, zip   (~0.50 x 0.27 x 0.27)  = house.js bag_1 / cBag
  luggage_backpack  maroon canvas backpack, front pocket, shoulder straps       (~0.31 x 0.44 x 0.24)  = bag_2
  luggage_suitcase  charcoal hard-shell trolley case, 4 spinner wheels, handles (~0.40 x 0.72 x 0.25)  = bag_3
Light baked with the family characters' rig (scenes/characters_family.light_rig), so they sit with the NPCs.
Run: python scenes/props_luggage.py"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); import bl
import math, json
import numpy as np
import bpy
import mh
import mh_anim as A

HERE = os.path.dirname(os.path.abspath(__file__))
PREV = os.path.join(HERE, '..', 'out', 'previews')
SCENE = 'props_luggage'
NODES = ('luggage_duffel', 'luggage_backpack', 'luggage_suitcase')
SPREAD = {'luggage_duffel': (-.75, 0, 0), 'luggage_backpack': (0, 0, 0), 'luggage_suitcase': (.7, 0, 0)}   # bake/preview layout


# ------------------------------------------------------------------ textures (sRGB, numpy)

def _weave(size, base, seed, fine=4, slub=.06):
    """woven synthetic: a fine over-under crosshatch, slubs, a little wear"""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    w = .5 + .25 * np.sin(xx * 2 * math.pi / fine) * np.sign(np.sin(yy * 2 * math.pi / (fine * 2))) \
        + .25 * np.sin(yy * 2 * math.pi / fine) * np.sign(np.sin(xx * 2 * math.pi / (fine * 2)))
    n = mh.noise2((size, size), size / 8, seed=seed, octaves=3)
    s = np.clip(rng.normal(0, 1, (size, size)), -2, 2)
    col = np.array(base)[None, None] * (.86 + .14 * w[..., None]) * (.9 + .2 * n[..., None]) * (1 + slub * s[..., None])
    return np.clip(col, 0, 1)


def _shell(size, base, seed):
    """hard polycarbonate shell: vertical micro-ribs, a soft sheen gradient, scuffs"""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size] / size
    rib = .5 + .5 * np.sin(xx * 2 * math.pi * 28)
    col = np.array(base)[None, None] * (.88 + .12 * rib[..., None])
    n = mh.noise2((size, size), size / 4, seed=seed, octaves=3)
    col *= (.93 + .1 * n[..., None])
    for _ in range(40):                                  # light scuffs
        x0, y0 = rng.uniform(0, size, 2)
        L, a = rng.uniform(4, 30), rng.uniform(0, math.pi)
        for t in np.linspace(0, 1, int(L)):
            x, y = int(x0 + math.cos(a) * L * t) % size, int(y0 + math.sin(a) * L * t) % size
            col[y, x] = np.minimum(1, col[y, x] * 1.35 + .03)
    return np.clip(col, 0, 1)


def materials(tex):
    def tm(name, img, meters, rough=.7):
        m = mh.tex_material(name, img, rough=rough)
        m['meters'] = meters
        return m
    M = {
        'navy': tm('lug_nylon_navy', mh.save_img(_weave(tex, (.14, .19, .34), 3), f'lug_nylon_navy_{tex}'), .12, .65),
        'maroon': tm('lug_canvas_maroon', mh.save_img(_weave(tex, (.36, .12, .11), 5, fine=6, slub=.1), f'lug_canvas_maroon_{tex}'), .16, .8),
        'shell': tm('lug_shell', mh.save_img(_shell(tex, (.20, .21, .22), 7), f'lug_shell_{tex}'), .45, .35),
    }
    f = lambda n, c, r=.6: mh.flat_material(n, c, rough=r)
    M.update(webbing=f('lug_webbing', (.03, .03, .035), .75), zip=f('lug_zip', (.05, .05, .055), .5),
             metal=f('lug_metal', (.55, .56, .58), .3), rubber=f('lug_rubber', (.025, .025, .028), .8),
             trim=f('lug_trim', (.08, .085, .09), .55), navy_dk=f('lug_navy_dk', (.06, .08, .15), .7),
             maroon_dk=f('lug_maroon_dk', (.16, .05, .05), .8), mesh=f('lug_mesh', (.04, .04, .045), .9))
    return M


# ------------------------------------------------------------------ geometry helpers (game coords, metres)

def arch(name, mat, pts, r, seg=6):
    """a strap/handle as a chain of rods through pts"""
    out = []
    for i in range(len(pts) - 1):
        out.append(bl.rod(f'{name}{i}', mat, pts[i], pts[i + 1], r, seg=seg))
    return out


def strap(name, mat, pts, w, t, up=(0, 1, 0)):
    """a flat strap (webbing) along pts: a ribbon of width w, thickness t, its face normal ~ up"""
    pts = np.asarray(pts, float)
    vs, fs = [], []
    up = np.asarray(up, float)
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        s = np.cross(d, up)
        s /= np.linalg.norm(s)
        n = np.cross(s, d)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vs.append(p + s * a * w / 2 + n * b * t / 2)
    for i in range(len(pts) - 1):
        for k in range(4):
            a0, a1 = i * 4 + k, i * 4 + (k + 1) % 4
            fs.append([a0, a1, a1 + 4, a0 + 4])
    fs.append([3, 2, 1, 0])
    e = (len(pts) - 1) * 4
    fs.append([e, e + 1, e + 2, e + 3])
    o = mh.make_mesh(name, np.array(vs), fs, mat=mat, smooth=False)
    mh._recalc(o)
    o['kind'] = 'vc'
    return o


def finish(name, parts):
    for o in parts:
        o['kind'] = 'vc'
        if o.data.uv_layers.get('UVMap') is None:
            bl.world_uv(o)
    ob = bl.join(parts, name)
    ob['kind'] = 'vc'
    ob['dyn'] = name
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


# ------------------------------------------------------------------ the bags

def build_duffel(M):
    W, H, D = .50, .27, .27
    p = [bl.box('duf_body', M['navy'], (0, H / 2, 0), (W, H, D), bevel=.085)]
    for sx in (-1, 1):   # darker round end panels with a piping ring
        p.append(bl.cyl('duf_end', M['navy_dk'], (sx * (W / 2 - .002), H / 2, 0), .105, .012, seg=16, rot=(0, 0, math.pi / 2)))
        p += arch('duf_dring', M['metal'], [(sx * (W / 2 + .004), H * .72, -.02), (sx * (W / 2 + .018), H * .78, 0), (sx * (W / 2 + .004), H * .72, .02)], .004, seg=4)
    # zip along the top, with a puller
    p.append(bl.box('duf_zip', M['zip'], (0, H + .001, 0), (W - .12, .006, .018)))
    p.append(bl.box('duf_pull', M['metal'], (.13, H + .006, .012), (.012, .004, .035)))
    # front pocket
    p.append(bl.box('duf_pocket', M['navy'], (0, H * .42, -D / 2 - .008), (.26, .13, .03), bevel=.012))
    p.append(bl.box('duf_pzip', M['zip'], (0, H * .42 + .055, -D / 2 - .022), (.22, .006, .005)))
    # webbing bands under the bag up both sides to the two carry handles
    for sx in (-1, 1):
        x = sx * .085
        band = [(x, H * .55, -D / 2 - .003), (x, H * .2, -D / 2 - .004), (x, .004, -D * .3), (x, .002, 0), (x, .004, D * .3),
                (x, H * .2, D / 2 + .004), (x, H * .55, D / 2 + .003)]
        p.append(strap('duf_band', M['webbing'], band, .032, .004, up=(0, 0, 1)))
    for sz in (-1, 1):   # the two handles, arching up and meeting over the zip
        z = sz * .055
        hp = [(-.085, H * .82, z * 1.6), (-.075, H + .06, z * .9), (-.03, H + .095, z * .4), (.03, H + .095, z * .4), (.075, H + .06, z * .9), (.085, H * .82, z * 1.6)]
        p.append(strap('duf_handle', M['webbing'], hp, .03, .006, up=(0, 0, 1)))
    p.append(bl.box('duf_grip', M['webbing'], (0, H + .098, 0), (.11, .03, .045), bevel=.01))
    # the shoulder strap lying loose over the bag, clipped to the end rings
    sp = [(-.262, H * .78, 0), (-.24, H + .02, -.03), (-.12, H + .045, -.08), (0, H + .035, -.10), (.12, H + .03, -.07), (.24, H + .02, -.02), (.262, H * .78, 0)]
    p.append(strap('duf_shoulder', M['webbing'], sp, .036, .004))
    p.append(bl.box('duf_pad', M['rubber'], (0, H + .04, -.10), (.16, .012, .055), bevel=.004))
    return finish('luggage_duffel', p)


def build_backpack(M):
    W, H, D = .30, .42, .16
    y0 = .0
    p = [bl.box('bp_body', M['maroon'], (0, H / 2, 0), (W, H, D), bevel=.06)]
    p.append(bl.box('bp_top', M['maroon'], (0, H - .02, .0), (W - .06, .05, D - .03), bevel=.025))   # rounded top
    p.append(bl.box('bp_base', M['maroon_dk'], (0, .02, 0), (W - .01, .04, D - .005), bevel=.015))
    # front pocket + zips
    p.append(bl.box('bp_pocket', M['maroon'], (0, .14, -D / 2 - .03), (.23, .19, .06), bevel=.028))
    p.append(bl.box('bp_pzip', M['zip'], (0, .232, -D / 2 - .045), (.19, .006, .02)))
    for pts in ([(-.13, .06, -D / 2 - .004), (-.142, .25, -D / 2 - .004), (-.09, .38, -D / 2 + .012), (0, .408, -D / 2 + .022),
                 (.09, .38, -D / 2 + .012), (.142, .25, -D / 2 - .004), (.13, .06, -D / 2 - .004)],):
        p.append(strap('bp_zip', M['zip'], pts, .012, .004, up=(0, 0, -1)))
    p.append(bl.box('bp_pull', M['webbing'], (.09, .372, -D / 2 + .004), (.012, .04, .006)))
    p.append(bl.box('bp_pull2', M['webbing'], (.08, .235, -D / 2 - .066), (.012, .035, .006)))
    # side mesh bottle pockets
    for sx in (-1, 1):
        p.append(bl.box('bp_side', M['mesh'], (sx * (W / 2 + .012), .1, 0), (.03, .16, .11), bevel=.012))
    # top grab loop
    p.append(strap('bp_loop', M['webbing'], [(0, H - .005, .045), (0, H + .035, .03), (0, H + .045, 0), (0, H + .035, -.03), (0, H - .005, -.045)], .028, .005, up=(1, 0, 0)))
    # padded shoulder straps on the back
    for sx in (-1, 1):
        x = sx * .075
        pts = [(x, H - .04, D / 2 - .01), (x * 1.1, H - .07, D / 2 + .035), (x * 1.35, H - .2, D / 2 + .05), (x * 1.55, .16, D / 2 + .035), (x * 1.6, .06, D / 2 + .005)]
        p.append(strap('bp_strap', M['maroon_dk'], pts, .055, .02, up=(0, 0, 1)))
        p.append(bl.box('bp_buckle', M['webbing'], (x * 1.6, .045, D / 2 - .004), (.035, .04, .012)))
    return finish('luggage_backpack', p)


def build_suitcase(M):
    W, H, D = .40, .58, .24
    yb = .055                                   # wheels lift the shell
    p = [bl.box('sc_shell', M['shell'], (0, yb + H / 2, 0), (W, H, D), bevel=.04)]
    # the zip seam + trim band round the middle of the depth
    p.append(bl.box('sc_seam', M['trim'], (0, yb + H / 2, 0), (W + .008, H + .008, .022), bevel=.044))
    # raised ribs on the front + back shells
    for sz in (-1, 1):
        for x in (-.11, 0, .11):
            p.append(bl.box('sc_rib', M['shell'], (x, yb + H / 2, sz * (D / 2 + .004)), (.028, H - .1, .012), bevel=.005))
    # spinner wheels: a housing + a wheel at each corner
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (W / 2 - .045), sz * (D / 2 - .045)
            p.append(bl.box('sc_hous', M['rubber'], (x, yb - .006, z), (.055, .028, .05), bevel=.008))
            p.append(bl.cyl('sc_wheel', M['rubber'], (x, .026, z + .006 * sz), .026, .02, seg=10, rot=(0, 0, math.pi / 2)))
            p.append(bl.cyl('sc_hub', M['metal'], (x, .026, z + .006 * sz), .009, .022, seg=8, rot=(0, 0, math.pi / 2)))
    # telescopic trolley handle on the back, part extended
    top = yb + H
    for sx in (-1, 1):
        p.append(bl.box('sc_tube', M['metal'], (sx * .075, top + .05, D / 2 - .035), (.018, .12, .018)))
    p.append(bl.box('sc_tbar', M['trim'], (0, top + .115, D / 2 - .035), (.2, .03, .035), bevel=.012))
    p.append(bl.box('sc_tbase', M['trim'], (0, top + .004, D / 2 - .035), (.2, .014, .045), bevel=.006))
    # top carry handle
    p.append(bl.box('sc_hbase', M['trim'], (0, top + .006, -.01), (.16, .012, .04), bevel=.005))
    p += arch('sc_handle', M['rubber'], [(-.06, top + .006, -.01), (-.045, top + .035, -.01), (.045, top + .035, -.01), (.06, top + .006, -.01)], .011, seg=6)
    # a side handle + a TSA lock on the front
    p.append(bl.box('sc_side', M['rubber'], (W / 2 + .014, yb + H / 2, 0), (.016, .12, .03), bevel=.006))
    p.append(bl.box('sc_lock', M['metal'], (-.12, top - .07, -D / 2 - .01), (.05, .035, .012), bevel=.004))
    # a faded airline tag
    p.append(bl.box('sc_tag', bl.material('lug_tag', color=(.85, .80, .62), kind='vc'), (.155, top - .05, -D / 2 - .03), (.045, .08, .003)))
    return finish('luggage_suitcase', p)


def light_rig():
    floor = bl.material('occ_floor', color=(.09, .075, .06), kind='vc')
    mh.occluder('occ_floor', (0, -.05, 0), (6, .1, 6), floor)
    bl.point((-1.25, 2.35, -1.35), color=(1.0, .62, .30), power=150, radius=.06, name='lamp_warm')
    bl.sun((.35, .9, 1.4), color=(.55, .66, .92), strength=.45, angle=.12, name='moon')
    bl.area((1.6, 1.4, 1.2), (1.2, 1.2), (0, 1.2, 0), color=(.45, .55, .8), power=6, name='sky_fill')


def run():
    bl.reset(threads=2)
    mh.reset_cache()
    bl.world(color=(.012, .018, .034), strength=1.0)
    M = materials(1024)
    nodes = [build_duffel(M), build_backpack(M), build_suitcase(M)]
    for o in nodes:
        o.location = bl.gv(*SPREAD[o.name])
        print(f'[lug] {o.name:18s} tris {mh.ob_tris(o):5d}', flush=True)
    bpy.context.view_layer.update()
    light_rig()
    if os.environ.get('NOPREV') != '1':
        mh.qa_render(os.path.join(PREV, 'v8_luggage_models.png'), (.35, 1.15, -1.85), (0, .25, 0), lens=35, res=(900, 600), samples=32)
        bl.preview(os.path.join(PREV, 'v8_luggage_lit.png'), (.35, 1.15, -1.85), (0, .25, 0), lens=35, res=(900, 600), samples=48)
    A.bake_vc(nodes, samples=int(os.environ.get('SAMPLES', '96')))
    for o in nodes:
        o.location = (0, 0, 0)
    for o in [o for o in bpy.context.scene.objects if o.name.startswith('occ_')]:
        bpy.data.objects.remove(o, do_unlink=True)
    import glbtool
    G = bl.GAME_DIR
    for o in nodes:
        A.vc_to_point(o)
    bl._select(nodes)
    hd = os.path.join(G, f'{SCENE}_hd.glb')
    kw = dict(filepath=hd, export_format='GLB', use_selection=True, export_extras=True, export_normals=True, export_tangents=False,
              export_apply=False, export_texcoords=True, export_materials='EXPORT', export_image_format='AUTO', export_yup=True,
              export_cameras=False, export_lights=False, export_animations=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    lite = os.path.join(G, f'{SCENE}.glb')
    glbtool.lighten(hd, lite, bl.LIGHT_TEX)
    man = {'scene': SCENE, 'lm_scale': bl.LM_SCALE, 'vc_scale': bl.VC_SCALE, 'lightmaps': {}, 'hd': f'{SCENE}_hd.glb',
           'nodes': {n: [0.0, 0.0, 0.0] for n in NODES},
           'pivot': 'each node: centre of its base on the floor, front toward -Z, metres'}
    json.dump(man, open(os.path.join(G, f'{SCENE}.json'), 'w'), indent=1)
    for p in (lite, hd):
        print('[lug] export', os.path.basename(p), A.glb_stats(p), flush=True)


if __name__ == '__main__':
    run()
