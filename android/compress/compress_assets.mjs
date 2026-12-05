#!/usr/bin/env node
/* Phone-friendly asset stage for the APK/AAB: GPU-compressed textures (KTX2 / Basis Universal) + meshopt geometry + leaner audio.
   Run by android/build_apk.py; by hand:

     cd android/compress && npm ci
     node android/compress/compress_assets.mjs --src game --dst android/.tools/stage/game [--jobs 4] [--no-audio]

   Copies game/ to --dst (game/ is never modified), then in --dst:
   - assets/baked/*.glb (LIGHT): colour textures -> KTX2 ETC1S q255; normal/roughness/occlusion -> KTX2 UASTC (linear)
   - assets/baked/*_hd.glb (HD): the same, with colour capped to 1024 px and detail maps to 512 px at build time
     (what baked.js used to do at runtime with a canvas: the full-size image is never decoded on the phone)
   - every glb: EXT_meshopt_compression + KHR_mesh_quantization of UVs (14 bit), vertex colours (12 bit: no banding in
     the baked dark gradients) and normals. POSITION stays float: quantizing it moves a scale/offset onto the node and shifts
     the pivot of everything the game rotates or re-parents (the front door leaves ended up in the hall)
   - LIGHT lightmaps (*_lm_*.webp, not _hd): -> KTX2 UASTC q3, no RDO, zstd 19 (ETC1S banded the dark gradients: they are
     multiplied ~8x in the shader), manifests repointed to the .ktx2. HD lightmaps stay WebP
   - audio: VO -> mono 48 kbps MP3, SFX -> 64 kbps MP3, only when smaller (loudness unchanged, measured within 0.5 LU)
   The runtime side (KTX2Loader + basis transcoder + meshopt decoder) ships in game/packs/render-3d/.../addons.
   Results are cached by content + settings in android/.tools/compress-cache: re-runs only convert files that changed.
   Needs node 18+, ffmpeg, and toktx (KTX-Software 4.4.2): --toktx <path>, else android/.tools/ktx/ (downloaded once,
   sha256-checked; Linux x86_64), else toktx on PATH. */
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRTextureBasisu, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { reorder, quantize } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
import { execFileSync, spawnSync } from 'child_process';
import crypto from 'crypto';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2), arg = (k, d) => { const i = argv.indexOf('--' + k); return i < 0 ? d : argv[i + 1]; }, flag = k => argv.includes('--' + k);
const SRC = path.resolve(arg('src', path.join(HERE, '../game'))), DST = path.resolve(arg('dst', ''));
const TOOLS = path.join(HERE, '..', '.tools');
const JOBS = +arg('jobs', Math.min(4, os.cpus().length)), CACHE = path.resolve(arg('cache', path.join(TOOLS, 'compress-cache')));
const ONLY = arg('only', '');   // regexp on file name (debug)
if (!DST || DST === SRC || (DST + path.sep).startsWith(SRC + path.sep)) { console.error('--dst must be a folder outside --src'); process.exit(1); }
/* toktx: pinned KTX-Software release, downloaded once into android/.tools/ktx and checked against its sha256 */
const KTX = { ver: '4.4.2', sha256: 'a8781bad05f9624edbf910b7f258cd0a4ba7d3e63b49ecc0a0ab440bf6a0a245',
  url: 'https://github.com/KhronosGroup/KTX-Software/releases/download/v4.4.2/KTX-Software-4.4.2-Linux-x86_64.tar.bz2' };
function findToktx() {
  if (arg('toktx')) return { bin: path.resolve(arg('toktx')), env: process.env };
  const dir = path.join(TOOLS, 'ktx', 'KTX-Software-' + KTX.ver + '-Linux-x86_64'), bin = path.join(dir, 'bin', 'toktx');
  const env = { ...process.env, LD_LIBRARY_PATH: path.join(dir, 'lib') + (process.env.LD_LIBRARY_PATH ? ':' + process.env.LD_LIBRARY_PATH : '') };
  if (!fs.existsSync(bin) && process.platform === 'linux' && process.arch === 'x64') {
    const tar = path.join(TOOLS, 'ktx-' + KTX.ver + '.tar.bz2'); fs.mkdirSync(path.dirname(dir), { recursive: true });
    console.log('downloading KTX-Software', KTX.ver);
    execFileSync('curl', ['-fsSL', '-o', tar, KTX.url], { stdio: 'inherit' });
    const got = crypto.createHash('sha256').update(fs.readFileSync(tar)).digest('hex');
    if (got !== KTX.sha256) { fs.rmSync(tar); throw new Error('KTX-Software download: sha256 mismatch ' + got); }
    execFileSync('tar', ['xjf', tar, '-C', path.dirname(dir)]); fs.rmSync(tar);
  }
  if (fs.existsSync(bin)) return { bin, env };
  return { bin: 'toktx', env: process.env };   // on PATH
}
const TOKTX = findToktx();
{ const r = spawnSync(TOKTX.bin, ['--version'], { env: TOKTX.env }), v = String(r.stdout) + String(r.stderr);   /* toktx prints its version on stderr */ if (!/v4\.[3-9]|v[5-9]\./.test(v)) throw new Error('toktx 4.3+ needed, got ' + v); }
const VERSION = 'v3';  // bump to invalidate the cache when settings change
const SET = {
  etc1s: ['--encode', 'etc1s', '--clevel', '2', '--qlevel', '255'],
  uastcDetail: ['--encode', 'uastc', '--uastc_quality', '2', '--uastc_rdo_l', '2', '--zcmp', '19'],
  uastcLightmap: ['--encode', 'uastc', '--uastc_quality', '3', '--zcmp', '19'],
  hdCap: { color: 1024, detail: 512 },
  quant: { quantizeTexcoord: 14, quantizeColor: 12, quantizeNormal: 10, quantizePosition: 14 },
  vo: ['-ac', '1', '-b:a', '48k'], sfx: ['-b:a', '64k'],
};
const KEY = VERSION + JSON.stringify(SET);
fs.mkdirSync(CACHE, { recursive: true });
const hash = (...parts) => { const h = crypto.createHash('sha1'); h.update(KEY); for (const p of parts) h.update(p); return h.digest('hex'); };
const tmpdir = fs.mkdtempSync(path.join(os.tmpdir(), 'cmpassets-'));
function toktx(buf, ext, opts, label) {
  const inp = path.join(tmpdir, crypto.randomUUID() + ext), out = inp + '.ktx2';
  fs.writeFileSync(inp, buf);
  try { execFileSync(TOKTX.bin, ['--t2', '--genmipmap', '--threads', String(JOBS), ...opts, out, inp], { stdio: ['ignore', 'pipe', 'pipe'], env: TOKTX.env }); }
  catch (e) { throw new Error(`toktx failed for ${label}: ${e.stderr}`); }
  const r = fs.readFileSync(out); fs.rmSync(inp); fs.rmSync(out); return r;
}

/* ---------- copy ---------- */
fs.rmSync(DST, { recursive: true, force: true });
fs.cpSync(SRC, DST, { recursive: true, filter: s => !/\/\.git(\/|$)/.test(s) });
const BAKED = path.join(DST, 'assets/baked');
const stats = { glbIn: 0, glbOut: 0, lmIn: 0, lmOut: 0, audIn: 0, audOut: 0 };

/* ---------- glb ---------- */
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
await MeshoptEncoder.ready;
const COLOR_SLOTS = new Set(['baseColorTexture', 'emissiveTexture', 'diffuseTexture']);
async function glbConvert(file) {
  const hd = /_hd\.glb$/.test(file), src = fs.readFileSync(file);
  const cf = path.join(CACHE, hash(src, 'glb' + hd, path.basename(file)) + '.glb');
  if (fs.existsSync(cf)) return fs.readFileSync(cf);
  const doc = await io.readBinary(new Uint8Array(src)), root = doc.getRoot();
  /* empty meshes (no primitives) break quantization: keep the node (dyn markers are looked up by name) */
  /* primitives without positions (seen in car.glb: tail_rib, door_handle_bk) draw nothing and break quantization */
  for (const m of root.listMeshes()) for (const p of m.listPrimitives()) { const pos = p.getAttribute('POSITION'); if (!pos || !pos.getCount()) { m.removePrimitive(p); p.dispose(); } }
  for (const m of root.listMeshes()) if (!m.listPrimitives().length) { for (const n of root.listNodes()) if (n.getMesh() === m) n.setMesh(null); m.dispose(); }
  const basisu = doc.createExtension(KHRTextureBasisu).setRequired(true);
  for (const tex of root.listTextures()) {
    const slots = new Set();
    for (const info of doc.getGraph().listParentEdges(tex)) if (info.getName) slots.add(info.getName());
    const color = [...slots].some(s => COLOR_SLOTS.has(s)) || !slots.size;
    const mime = tex.getMimeType(); if (mime === 'image/ktx2') continue;
    const size = tex.getSize() || [0, 0], cap = hd ? (color ? SET.hdCap.color : SET.hdCap.detail) : 0, big = Math.max(...size);
    const opts = [...(color ? SET.etc1s : SET.uastcDetail), '--assign_oetf', color ? 'srgb' : 'linear'];
    /* Basis/KTX2 wants block-aligned (multiple-of-4) sizes: three's KTX2Loader warns otherwise and some drivers reject the upload */
    const k = cap && big > cap ? cap / big : 1, m4 = v => Math.max(4, Math.round(v * k / 4) * 4), w = m4(size[0]), h = m4(size[1]);
    if (w !== size[0] || h !== size[1]) opts.push('--resize', `${w}x${h}`);
    const ktx = toktx(Buffer.from(tex.getImage()), mime === 'image/png' ? '.png' : '.jpg', opts, `${path.basename(file)}:${tex.getName()}`);
    tex.setImage(new Uint8Array(ktx)).setMimeType('image/ktx2'); if (tex.getURI()) tex.setURI(tex.getURI().replace(/\.(png|jpe?g)$/i, '.ktx2'));
  }
  /* POSITION stays float: quantizing it moves a dequantization scale/offset onto the node, which shifts the pivot of every node
     the game rotates or re-parents (doors, gates, props: measured — the front door leaves ended up in the hall) */
  await doc.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }), quantize({ pattern: /^(?!POSITION)/, patternTargets: /^(?!POSITION)/, ...SET.quant }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const out = Buffer.from(await io.writeBinary(doc));
  fs.writeFileSync(cf, out); return out;
}
const glbs = fs.readdirSync(BAKED).filter(f => f.endsWith('.glb') && (!ONLY || new RegExp(ONLY).test(f))).sort((a, b) => /_hd\./.test(a) - /_hd\./.test(b) || a.localeCompare(b));   // LIGHT first
for (const f of glbs) {
  const p = path.join(BAKED, f), a = fs.statSync(p).size, t0 = Date.now();
  if (flag('light-only') && /_hd\.glb$/.test(f)) continue;
  const out = await glbConvert(p); fs.writeFileSync(p, out);
  stats.glbIn += a; stats.glbOut += out.length;
  console.log(`glb  ${f.padEnd(34)} ${(a / 1e6).toFixed(2)} -> ${(out.length / 1e6).toFixed(2)} MB  ${((Date.now() - t0) / 1000).toFixed(1)} s`);
}

/* ---------- lightmaps (LIGHT set only) + manifests ---------- */
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const sharp = require('sharp');
for (const f of fs.readdirSync(BAKED).filter(f => /_lm_.*\.webp$/.test(f) && !/_hd\.webp$/.test(f) && (!ONLY || new RegExp(ONLY).test(f)))) {
  const p = path.join(BAKED, f), src = fs.readFileSync(p), cf = path.join(CACHE, hash(src, 'lm', f) + '.ktx2');
  let out; if (fs.existsSync(cf)) out = fs.readFileSync(cf);
  else { const png = await sharp(src).png().toBuffer(); out = toktx(png, '.png', [...SET.uastcLightmap, '--assign_oetf', 'srgb'], f); fs.writeFileSync(cf, out); }
  fs.writeFileSync(p.replace(/\.webp$/, '.ktx2'), out); fs.rmSync(p);
  stats.lmIn += src.length; stats.lmOut += out.length;
  console.log(`lm   ${f.padEnd(44)} ${(src.length / 1e3).toFixed(0)} -> ${(out.length / 1e3).toFixed(0)} KB`);
}
for (const f of fs.readdirSync(BAKED).filter(f => f.endsWith('.json') && f !== 'index.json')) {
  const p = path.join(BAKED, f), man = JSON.parse(fs.readFileSync(p, 'utf8')); let ch = false;
  for (const k of ['lightmaps', 'lightmaps_on', 'lightmaps_off']) if (man[k]) for (const g of Object.keys(man[k])) {
    const n = man[k][g].replace(/\.webp$/, '.ktx2'); if (n !== man[k][g] && fs.existsSync(path.join(BAKED, n))) { man[k][g] = n; ch = true; } }
  if (ch) fs.writeFileSync(p, JSON.stringify(man, null, 1));
}

/* ---------- audio ---------- */
if (!flag('no-audio')) for (const [dir, opts] of [['assets/audio/vo', SET.vo], ['assets/audio/sfx', SET.sfx]]) {
  const d = path.join(DST, dir); if (!fs.existsSync(d)) continue;
  for (const f of fs.readdirSync(d).filter(f => f.endsWith('.mp3') && (!ONLY || new RegExp(ONLY).test(f)))) {
    const p = path.join(d, f), src = fs.readFileSync(p), cf = path.join(CACHE, hash(src, dir, f) + '.mp3');
    let out; if (fs.existsSync(cf)) out = fs.readFileSync(cf);
    else { const o = path.join(tmpdir, 'a.mp3'); execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', p, ...opts, '-ar', '44100', '-map_metadata', '-1', o]); out = fs.readFileSync(o); if (out.length >= src.length) out = src; fs.writeFileSync(cf, out); }
    fs.writeFileSync(p, out); stats.audIn += src.length; stats.audOut += out.length;
  }
}

/* ---------- runtime side must be in the game: KTX2Loader + basis transcoder + meshopt decoder ---------- */
const PACK = fs.readdirSync(path.join(DST, 'packs/render-3d')).find(d => d.startsWith('three@'));
for (const f of ['loaders/KTX2Loader.js', 'libs/basis/basis_transcoder.js', 'libs/basis/basis_transcoder.wasm', 'libs/meshopt_decoder.module.js'])
  if (!fs.existsSync(path.join(DST, 'packs/render-3d', PACK, 'files/addons', f))) throw new Error('game/packs is missing three addon ' + f);
fs.rmSync(tmpdir, { recursive: true, force: true });
const mb = b => (b / 1e6).toFixed(1);
console.log(`\nglb ${mb(stats.glbIn)} -> ${mb(stats.glbOut)} MB · lightmaps ${mb(stats.lmIn)} -> ${mb(stats.lmOut)} MB · audio ${mb(stats.audIn)} -> ${mb(stats.audOut)} MB`);
