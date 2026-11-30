"""One-off patch of the baked interior_living glbs (the generator interior_living.py already has the same changes):
* family photo: images -> v8_family_photo_day/_night.png (7 / 8 people), nodes + materials renamed
  family_photo -> family_photo_day, family_photo_midnight -> family_photo_night
* drop the duplicate arch reveal faces (material v8_wall_offwhite) that z-fought the foyer's own reveals (white arch)"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import glbtool, v8_optimize as O
B = O.BAKED
REN = {'family_photo': 'family_photo_day', 'family_photo_midnight': 'family_photo_night'}
IMG = {'family_photo_day': os.path.join(HERE, 'out', 'tex', 'v8', 'v8_family_photo_day.png'),
       'family_photo_night': os.path.join(HERE, 'out', 'tex', 'v8', 'v8_family_photo_night.png')}
for suf in ('', '_hd'):
    p = os.path.join(B, f'interior_living{suf}.glb')
    js, b = glbtool.read_glb(p); b = bytearray(b)
    for n in js['nodes']:
        if n.get('name') in REN:
            n['name'] = REN[n['name']]
            if (n.get('extras') or {}).get('dyn'):
                n['extras']['dyn'] = n['name']
    for m in js['materials']:
        if m.get('name') in REN:
            m['name'] = REN[m['name']]
        if m.get('name') in IMG:
            data = open(IMG[m['name']], 'rb').read()
            while len(b) % 4:
                b += b'\0'
            js['bufferViews'].append({'buffer': 0, 'byteOffset': len(b), 'byteLength': len(data)}); b += data
            js['images'].append({'name': m['name'], 'mimeType': 'image/png', 'bufferView': len(js['bufferViews']) - 1})
            js['textures'].append({'source': len(js['images']) - 1, 'sampler': js['textures'][0].get('sampler', 0)} if js['textures'] and 'sampler' in js['textures'][0] else {'source': len(js['images']) - 1})
            ti = len(js['textures']) - 1
            for k in ('baseColorTexture',):
                if k in m.get('pbrMetallicRoughness', {}):
                    m['pbrMetallicRoughness'][k] = {'index': ti}
            if 'emissiveTexture' in m:
                m['emissiveTexture'] = {'index': ti}
    bad = [i for i, m in enumerate(js['materials']) if m.get('name') == 'v8_wall_offwhite']
    for me in js['meshes']:
        me['primitives'] = [pr for pr in me['primitives'] if pr.get('material') not in bad]
    js['buffers'] = [{'byteLength': len(b)}]
    O.compact(js, b, p)
    print('patched', p)
mp = os.path.join(B, 'interior_living.json'); m = json.load(open(mp))
m['nodes'] = {REN.get(k, k): v for k, v in m['nodes'].items()}
m['spots'] = {REN.get(k, k): v for k, v in m['spots'].items()}
json.dump(m, open(mp, 'w'), indent=1)
