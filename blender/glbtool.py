"""Make the LIGHT-tier .glb from an HD .glb (pure python + Pillow, no Blender needed).

    python3 blender/glbtool.py in_hd.glb out_light.glb [--max 512]

* drops normal / occlusion / metallicRoughness textures from every material
* re-encodes every remaining image to at most --max px (JPEG q86, PNG kept PNG when it has alpha)
* removes images/textures that are no longer referenced and repacks the binary chunk
"""
import io, json, struct, sys
from PIL import Image


def read_glb(path):
    b = open(path, 'rb').read()
    magic, ver, length = struct.unpack('<III', b[:12])
    assert magic == 0x46546C67, 'not a glb'
    off, js, bin_ = 12, None, b''
    while off < length:
        clen, ctype = struct.unpack('<II', b[off:off + 8])
        chunk = b[off + 8:off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(chunk.decode('utf8'))
        elif ctype == 0x004E4942:
            bin_ = chunk
        off += 8 + clen
    return js, bin_


def write_glb(path, js, bin_):
    jb = json.dumps(js, separators=(',', ':')).encode('utf8')
    jb += b' ' * ((4 - len(jb) % 4) % 4)
    bb = bin_ + b'\0' * ((4 - len(bin_) % 4) % 4)
    total = 12 + 8 + len(jb) + (8 + len(bb) if bb else 0)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(jb), 0x4E4F534A) + jb)
        if bb:
            f.write(struct.pack('<II', len(bb), 0x004E4942) + bb)


def view_bytes(js, bin_, i):
    bv = js['bufferViews'][i]
    o = bv.get('byteOffset', 0)
    return bin_[o:o + bv['byteLength']]


def lighten(src, dst, max_px=512, keep_hd_only=()):
    js, bin_ = read_glb(src)
    for m in js.get('materials', []):
        m.pop('normalTexture', None)
        m.pop('occlusionTexture', None)
        pbr = m.get('pbrMetallicRoughness', {})
        pbr.pop('metallicRoughnessTexture', None)
    # which textures are still referenced?
    used_tex = set()

    def walk(o):
        if isinstance(o, dict):
            if 'index' in o and isinstance(o['index'], int) and set(o) <= {'index', 'texCoord', 'extensions', 'scale', 'strength', 'extras'}:
                used_tex.add(o['index'])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(js.get('materials', []))
    textures = js.get('textures', [])
    used_img = sorted({textures[t]['source'] for t in used_tex if 'source' in textures[t]})
    # new image payloads
    new_imgs = {}
    for ii in used_img:
        im = js['images'][ii]
        data = view_bytes(js, bin_, im['bufferView'])
        pil = Image.open(io.BytesIO(data))
        if max(pil.size) > max_px:
            s = max_px / max(pil.size)
            pil = pil.resize((max(1, round(pil.width * s)), max(1, round(pil.height * s))), Image.LANCZOS)
        out = io.BytesIO()
        if pil.mode in ('RGBA', 'LA') or im.get('mimeType') == 'image/png' and 'A' in pil.getbands():
            pil.save(out, 'PNG', optimize=True); mime = 'image/png'
        else:
            pil.convert('RGB').save(out, 'JPEG', quality=86, optimize=True, progressive=True); mime = 'image/jpeg'
        new_imgs[ii] = (out.getvalue(), mime)
    # decorative HD-only detail is not shipped in LIGHT at all
    for nd in js.get('nodes', []):
        if (nd.get('extras') or {}).get('hd_only') and nd.get('name') not in keep_hd_only:
            nd.pop('mesh', None)
    used_mesh = {nd['mesh'] for nd in js.get('nodes', []) if 'mesh' in nd}
    for mi, me in enumerate(js.get('meshes', [])):
        if mi not in used_mesh:
            me['primitives'] = [{'attributes': {}}]
    # LIGHT tier draws unlit (MeshBasicMaterial): normals/tangents are dead weight
    for me in js.get('meshes', []):
        for pr in me['primitives']:
            for k in ('NORMAL', 'TANGENT'):
                pr['attributes'].pop(k, None)
    used_acc = set()
    for me in js.get('meshes', []):
        for pr in me['primitives']:
            used_acc.update(pr['attributes'].values())
            if 'indices' in pr:
                used_acc.add(pr['indices'])
            for tg in pr.get('targets', []):
                used_acc.update(tg.values())
    for sk in js.get('skins', []):
        if 'inverseBindMatrices' in sk:
            used_acc.add(sk['inverseBindMatrices'])
    for an in js.get('animations', []):
        for sm in an.get('samplers', []):
            used_acc.update([sm['input'], sm['output']])
    acc_remap, new_acc = {}, []
    for ai, acc in enumerate(js.get('accessors', [])):
        if ai in used_acc:
            acc_remap[ai] = len(new_acc); new_acc.append(acc)
    js['accessors'] = new_acc
    for me in js.get('meshes', []):
        for pr in me['primitives']:
            pr['attributes'] = {k: acc_remap[v] for k, v in pr['attributes'].items()}
            if 'indices' in pr:
                pr['indices'] = acc_remap[pr['indices']]
            if 'targets' in pr:
                pr['targets'] = [{k: acc_remap[v] for k, v in tg.items()} for tg in pr['targets']]
    for sk in js.get('skins', []):
        if 'inverseBindMatrices' in sk:
            sk['inverseBindMatrices'] = acc_remap[sk['inverseBindMatrices']]
    for an in js.get('animations', []):
        for sm in an.get('samplers', []):
            sm['input'], sm['output'] = acc_remap[sm['input']], acc_remap[sm['output']]
    used_views = {a['bufferView'] for a in new_acc if 'bufferView' in a}
    # rebuild buffer: copy used non-image views, append new images
    image_views = {im['bufferView'] for im in js.get('images', []) if 'bufferView' in im}
    new_bin = bytearray()
    remap_view = {}
    new_views = []
    for vi, bv in enumerate(js['bufferViews']):
        if vi in image_views or vi not in used_views:
            continue
        data = view_bytes(js, bin_, vi)
        while len(new_bin) % 4:
            new_bin += b'\0'
        nbv = dict(bv); nbv['byteOffset'] = len(new_bin); nbv['buffer'] = 0
        new_bin += data
        remap_view[vi] = len(new_views); new_views.append(nbv)
    for acc in js.get('accessors', []):
        if 'bufferView' in acc:
            acc['bufferView'] = remap_view[acc['bufferView']]
    img_remap, new_images = {}, []
    for ii in used_img:
        data, mime = new_imgs[ii]
        while len(new_bin) % 4:
            new_bin += b'\0'
        new_views.append({'buffer': 0, 'byteOffset': len(new_bin), 'byteLength': len(data)})
        new_bin += data
        im = dict(js['images'][ii]); im['bufferView'] = len(new_views) - 1; im['mimeType'] = mime
        img_remap[ii] = len(new_images); new_images.append(im)
    tex_remap, new_textures = {}, []
    for ti in sorted(used_tex):
        t = dict(textures[ti])
        if 'source' in t:
            t['source'] = img_remap[t['source']]
        tex_remap[ti] = len(new_textures); new_textures.append(t)

    def fix(o):
        if isinstance(o, dict):
            if 'index' in o and isinstance(o['index'], int) and set(o) <= {'index', 'texCoord', 'extensions', 'scale', 'strength', 'extras'}:
                o['index'] = tex_remap[o['index']]
            for v in o.values():
                fix(v)
        elif isinstance(o, list):
            for v in o:
                fix(v)
    fix(js.get('materials', []))
    js['bufferViews'] = new_views
    js['images'] = new_images
    js['textures'] = new_textures
    if not new_images:
        js.pop('images'); js.pop('textures', None); js.pop('samplers', None)
    js['buffers'] = [{'byteLength': len(new_bin)}]
    write_glb(dst, js, bytes(new_bin))
    return dst


if __name__ == '__main__':
    a = sys.argv[1:]
    mx = 512
    if '--max' in a:
        i = a.index('--max'); mx = int(a[i + 1]); del a[i:i + 2]
    keep = []
    if '--keep' in a:
        i = a.index('--keep'); keep = a[i + 1].split(','); del a[i:i + 2]
    lighten(a[0], a[1], mx, keep)
    import os
    print(a[1], os.path.getsize(a[0]) // 1024, 'KB ->', os.path.getsize(a[1]) // 1024, 'KB')
