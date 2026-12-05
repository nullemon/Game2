/* Baked scenery from the Blender pipeline (blender/bl.py).
   Every surface is drawn with MeshBasicMaterial: texture x lighting that Blender pre-computed
   (lightmap atlas on uv1, or vertex colours). No real-time lights, so it runs on cheap phones.

   Zones stream in as the player approaches and are disposed once left behind:
     const zones = makeZones(scene, {road:['landscape_road'], yard:['exterior']});
     zones.want(['road','yard']);   // call every frame with the zones that should be resident
*/
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const BASE = new URL('assets/baked/', document.baseURI);
const loader = new GLTFLoader();
const texLoader = new T.TextureLoader();
/* phone build (android/compress_assets): glb textures + LIGHT lightmaps are KTX2 (Basis Universal, transcoded to ASTC/ETC2 on the
   phone: 4-8x less GPU memory than PNG/JPG decoded to RGBA) and geometry is meshopt-compressed. Plain glb/webp still load. */
loader.setMeshoptDecoder(MeshoptDecoder);
let ktx2 = null;
/** call once with the renderer (KTX2 needs to know which compressed formats the GPU supports) */
export function initLoaders(renderer) {
  if (ktx2) return;
  ktx2 = new KTX2Loader().setTranscoderPath(new URL('packs/render-3d/three@0.186.0/files/addons/libs/basis/', document.baseURI).href).setWorkerLimit(2).detectSupport(renderer);
  loader.setKTX2Loader(ktx2);
}
/** texture size caps per tier, applied to KTX2 textures by dropping their top mip levels (no re-decode, no extra files).
    LOW keeps faces (characters / watcher) and lightmaps sharp: the baked light is the look of the game. */
export const TEX_CAP = { low: { map: 256, face: 512, lm: 1024 }, light: { map: 1024, face: 1024, lm: 1024 }, hd: { map: 1024, face: 2048, lm: 2048 } };
function capMips(t, max) {
  if (!t || !t.isCompressedTexture || !t.mipmaps || t.mipmaps.length < 2 || t.userData.mipCapped) return;
  t.userData.mipCapped = 1;
  while (t.mipmaps.length > 1 && Math.max(t.mipmaps[0].width, t.mipmaps[0].height) > max) t.mipmaps.shift();
  t.image = { width: t.mipmaps[0].width, height: t.mipmaps[0].height }; t.needsUpdate = true;
}
const loadTex = url => (/\.ktx2$/.test(url) && ktx2 ? ktx2 : texLoader).loadAsync(url);
function lmSetup(t) { t.flipY = false; t.channel = 1; t.colorSpace = T.SRGBColorSpace; if (!t.isCompressedTexture) t.generateMipmaps = true; else capMips(t, TEX_CAP[TIER].lm); return t; }

/** v8 scenes from the env/character pipelines (LAYOUT_V8.md §1 + the cast): used as soon as their manifest exists */
export const V8_SCENES = ['interior_living', 'interior_dining_kitchen', 'interior_hall_rooms', 'interior_room', 'rooftop',
  'characters_cousin', 'characters_sister', 'characters_alka', 'characters_cousin2', 'characters_mom', 'hands_fp'];
/** Which baked scenes exist in this build (lets the game fall back while scenes are being made). */
export const AVAILABLE = new Set();
/** false in the LIGHT-only APK (built with android/build_apk.py --lite): no *_hd files shipped */
export let HD_AVAILABLE = true;
try { const r = await fetch(new URL('lite.json', BASE)); if (r.ok) HD_AVAILABLE = false; } catch (e) { /* full build */ }
let listed = null;
try { const r = await fetch(new URL('index.json', BASE)); if (r.ok) listed = await r.json(); } catch (e) { /* dev build: probe */ }
if (listed) for (const n of listed) AVAILABLE.add(n);
else await Promise.all(['exterior', 'landscape_road', 'landscape_house', 'car', 'characters_car', 'characters_dad', 'watcher'].map(async n => {
  try { const r = await fetch(new URL(`${n}.json`, BASE)); if (r.ok) AVAILABLE.add(n); } catch (e) { /* not in this build */ }
}));
/* optional scenes made by other pipelines (animated Watcher, story props): light up as soon as their manifest exists */
await Promise.all(['watcher', 'props', 'alka_props', ...V8_SCENES].filter(n => !AVAILABLE.has(n)).map(async n => {
  try { const r = await fetch(new URL(`${n}.json`, BASE)); if (r.ok) AVAILABLE.add(n); } catch (e) { /* not made yet */ }
}));


/* ---------- v8 dynamic light on baked surfaces ----------
   Baked materials ignore real-time lights, so the power cut, the phone torch and the lighter are a few lines added to every
   converted material: darken (unless the scene ships its own OFF lighting), then add a torch cone from the camera and two
   warm point lights (lighter / lanterns), lit by the surface's own colour. One shader for every scene: cheap on phones. */
export const DYN = {
  uPow: { value: 1 }, uAmb: { value: .03 }, uFlashD: { value: 0 }, uOffGain: { value: .35 },
  /* daylight for the drive (chapter 0 before the time skip): the scenery is baked at night, so outdoors the baked light is
     dimmed (uDayK.x) and an overcast sky term (uDay.rgb x albedo) added; vertex-lit meshes are scaled by uDayVc.rgb.
     Inside the car's cabin box (uCar = car x, z, cos, sin of its yaw) the sky term is uDayK.y and the vc gain uDayVc.w.
     uDay.w = strength (0 = the night look). */
  uDay: { value: new T.Vector4(0, 0, 0, 0) }, uDayVc: { value: new T.Vector4(1, 1, 1, 1) }, uDayK: { value: new T.Vector2(.5, .5) },
  uCar: { value: new T.Vector4(0, 1e4, 1, 0) },
  uTorch: { value: new T.Vector4(0, 0, 0, 0) }, uTorchDir: { value: new T.Vector4(0, 0, -1, .93) },
  uPt0: { value: new T.Vector4(0, -50, 0, 0) }, uPt1: { value: new T.Vector4(0, -50, 0, 0) },
  /* power-ON room fill: the env tone pass left the storage room (one 14 W bulb) and the bedrooms too dark to read, so their
     bulbs get a little real-time warm light, clipped to the room's box so it never leaks through a wall.
     uFillBox[i] = (x0, x1, z0, z1), uFillPt[i] = (bulb x, y, z, strength) */
  uFillBox: { value: [new T.Vector4(-5.49, -.79, -12.61, -9.69), new T.Vector4(.79, 5.49, -9.36, -5.44), new T.Vector4(.79, 5.49, -12.61, -9.39)] },
  uFillPt: { value: [new T.Vector4(-3.0, 2.5, -11.1, .85), new T.Vector4(3.1, 2.4, -7.4, .5), new T.Vector4(3.2, 2.4, -11.0, .25)] }
};
const NODYN = /[?&]nodyn/.test(location.search);
export function dynify(m, alb = 1, pw = false, self = false) {
  if (m.userData.dyn || NODYN) return m;
  const u = { uAlb: { value: alb }, uDA: { value: 0 }, uSelf: { value: self ? 1 : 0 }, uPw: { value: pw ? 1 : 0 }, uNoOff: { value: 0 }, uKey: { value: 0 } };
  m.userData.dyn = u;
  const prev = m.onBeforeCompile;
  m.onBeforeCompile = (sh, r) => {
    if (prev) prev(sh, r);
    Object.assign(sh.uniforms, DYN, u);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vDynW;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvDynW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vDynW; uniform float uPow, uAmb, uFlashD, uAlb, uSelf, uPw, uOffGain, uNoOff, uKey; uniform vec4 uTorch, uTorchDir, uPt0, uPt1, uFillBox[3], uFillPt[3];
uniform vec4 uDay, uDayVc, uCar; uniform vec2 uDayK; uniform float uDA;`)
      .replace('#include <opaque_fragment>', `{
  /* the power only matters inside the house (main shell + rear extension, under the ceiling) */
  float inH = min(1.0, step(abs(vDynW.x), 5.65) * step(vDynW.z, -.1) * step(-12.9, vDynW.z) + step(abs(vDynW.x), 3.25) * step(vDynW.z, -12.9) * step(-23.1, vDynW.z)) * step(vDynW.y, 3.05);
  float dk = uPw > .5 ? uPow : mix(1.0, mix(mix(uAmb, 1.0, uPow), 1.0, uSelf), inH);
  vec3 alb = clamp(diffuseColor.rgb * uAlb, 0.0, 1.0);
  /* power off inside: whatever light the surface has (OFF bake = moon through windows) becomes faint, desaturated, cold */
  float offK = (1.0 - uPow) * inH * (1.0 - uPw) * (1.0 - uNoOff);
  vec3 base = outgoingLight * dk;
  /* the drive by day: grey monsoon daylight over the night bake (outdoors; the cabin keeps its bake + a softer sky term) */
  float dayO = uDay.w * (1.0 - inH);
  if (dayO > .001) {
    vec2 cd = vDynW.xz - uCar.xy;
    float clx = uCar.z * cd.x - uCar.w * cd.y, clz = uCar.w * cd.x + uCar.z * cd.y;
    float inCar = step(abs(clx), .99) * step(-1.42, clz) * step(clz, 1.75) * step(vDynW.y, 2.3);
#if defined( USE_COLOR ) && defined( USE_MAP )
    /* textured vertex-lit (trees, poles, the car's small parts): the albedo is map x colour / (vc_scale x gain) = uDA */
    if (uDA > 0.0) base = base * mix(1.0, mix(uDayK.x, 1.0, inCar), dayO) + clamp(sampledDiffuseColor.rgb * diffuse * uDA, 0.0, 1.0) * uDay.rgb * dayO * mix(1.0, uDayK.y, inCar);
    else base *= mix(vec3(1.0), uDayVc.rgb * mix(1.0, uDayVc.w, inCar), dayO);
#elif defined( USE_COLOR )
    base *= mix(vec3(1.0), uDayVc.rgb * mix(1.0, uDayVc.w, inCar), dayO);
#else
    base = base * mix(1.0, mix(uDayK.x, 1.0, inCar), dayO) + alb * uDay.rgb * dayO * mix(1.0, uDayK.y, inCar);
#endif
  }
  float lum = dot(base, vec3(.3, .59, .11));
  base = mix(base, vec3(lum) * vec3(.5, .62, .95) * uOffGain, offK);
  /* power ON: warm bulb fill in the rooms the bake left dim (gated to each room's box) */
  if (uPow > .01 && uPw < .5) for (int i = 0; i < 3; i++) {
    vec4 bx = uFillBox[i]; float inB = step(bx.x, vDynW.x) * step(vDynW.x, bx.y) * step(bx.z, vDynW.z) * step(vDynW.z, bx.w) * step(vDynW.y, 3.0);
    vec3 fv = vDynW - uFillPt[i].xyz;
    base += alb * vec3(1.0, .78, .52) * uFillPt[i].w * uPow * inB * (1.0 - uSelf) / (1.0 + dot(fv, fv) * .12);
  }
  /* lightning still reveals the whole room for a moment */
  base += alb * uFlashD * vec3(.72, .8, 1.0) * offK;
  /* the phone LED: cool white, ~25-30 deg core falling to ~45 deg, real distance falloff */
  vec3 tv = vDynW - uTorch.xyz; float td = max(length(tv), .05);
  float cs = dot(tv / td, uTorchDir.xyz);
  float core = smoothstep(.924, .968, cs), pen = smoothstep(.86, .935, cs);
  float cone = (core * .8 + pen * .2) * uTorch.w / (1.0 + td * td * .32);
  vec3 p0 = vDynW - uPt0.xyz; float l0 = uPt0.w / (1.0 + dot(p0, p0) * 2.4);
  vec3 p1 = vDynW - uPt1.xyz; float l1 = uPt1.w / (1.0 + dot(p1, p1) * 1.1);
  /* a cold key light for her face close-ups (watcher only, set per material) */
  base = mix(base, alb * vec3(.78, .84, .95) * uKey, step(.01, uKey));
  outgoingLight = base + alb * (cone * vec3(.93, .97, 1.0) + (l0 + l1) * vec3(1.0, .6, .28)) * (1.0 - uPow * .85);
}
#include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'dyn' + (prev ? 'p' : '');
  m.needsUpdate = true;
  return m;
}
/* power ON/OFF for the v8 scenes: lightmaps_off (+_hd) swap material.lightMap; COLOR_1 = OFF vertex colours */
const powered = new Set();
export let POWER = 1;
export function setPower(on) {
  POWER = on ? 1 : 0; DYN.uPow.value = POWER;
  for (const b of powered) b.power(on);
}

/** shared tuning, changed live by world.js (lightning, story lighting) */
export const LOOK = { exposure: 1.0, flash: 0, gain: 1.75, dim: 1 };
/** 'light' = unlit baked look for every phone; 'hd' = PBR detail maps + wet reflections for good phones */
export let TIER = 'light';
/** 'low' = LIGHT assets at a lower render scale / texture cap / 30 fps for 2-3 GB phones */
export function setTier(t) { TIER = t === 'hd' || t === 'low' ? t : 'light'; }
const all = new Set();
const shared = new Map();   // name|size -> {tex, refs}: an image embedded in several scenes is uploaded once; freed when the last scene using it is released

function info(o) {
  const d = {};
  for (let p = o; p; p = p.parent) { for (const k of ['kind', 'lightmap', 'dyn']) if (d[k] === undefined && p.userData[k] !== undefined) d[k] = p.userData[k]; }
  return d;
}

/* HD texture cap: the HD scenes ship 2048² albedo/detail maps; at midnight that was ~1.5 GB of GPU textures. Anything larger than
   HD_CAP[kind] is redrawn smaller once at load (a canvas), which roughly halves the peak with little visible loss on a phone. */
export const HD_CAP = { map: 1024, detail: 512 };
function capTex(tex, max) {
  const im = tex && tex.image; if (!im || !im.width || tex.userData.capped || tex.isCompressedTexture) return;   /* KTX2: capped at build time */
  tex.userData.capped = 1; const m = Math.max(im.width, im.height); if (m <= max) return;
  try {
    const k = max / m, c = document.createElement('canvas'); c.width = Math.max(1, Math.round(im.width * k)); c.height = Math.max(1, Math.round(im.height * k));
    c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); if (im.close) im.close(); tex.image = c; tex.needsUpdate = true;
  } catch (e) { /* keep the full-size image */ }
}
function convert(mesh, lightmaps, man, used, face) {
  const src = mesh.material, ud = src.userData || {}, { kind: okind, lightmap } = info(mesh);
  const kind = ud.kind || okind || 'lm';
  let map = src.map || null;
  /* the same named image embedded in several scenes (e.g. the leaf atlas) is uploaded to the GPU once */
  if (map && map.name && map.image) {
    const key = `${map.name}|${map.image.width}x${map.image.height}`;
    let e = shared.get(key);
    if (e && e.tex !== map) { map.dispose(); map = e.tex; } else if (!e) { e = { tex: map, refs: 0 }; shared.set(key, e); }
    if (!used.has(key)) { used.add(key); e.refs++; }
    map.userData.sharedKey = key;
  }
  if (map) capMips(map, TEX_CAP[TIER][face ? 'face' : 'map']);
  if (map) { map.anisotropy = TIER === 'hd' ? 8 : TIER === 'low' ? 2 : 4; map.colorSpace = T.SRGBColorSpace; if (TIER === 'hd') capTex(map, HD_CAP.map); }
  let m;
  const base = src.color ? src.color.clone() : new T.Color(1, 1, 1);
  if (ud.unlit_map && map) {
    m = new T.MeshBasicMaterial({ map, color: 0xffffff, fog: false });
    m.userData.glow = true;
  } else if (kind === 'glow') {
    const e = src.emissive ? src.emissive.clone() : new T.Color(1, .7, .4);
    m = new T.MeshBasicMaterial({ color: e.multiplyScalar(Math.min(1, (src.emissiveIntensity || 1) * .32)), fog: true });
    m.userData.glow = true;
  } else if (kind === 'puddle') {
    m = puddleMaterial();
    mesh.renderOrder = 1;
  } else if (!(lightmaps[lightmap] && mesh.geometry.attributes.uv1)) {
    m = new T.MeshBasicMaterial({ map, color: base.multiplyScalar((man.vc_scale || 3) * LOOK.gain), vertexColors: !!mesh.geometry.attributes.color, fog: true });
  } else if (TIER === 'hd') {
    /* same baked light, plus photo-scanned normal/roughness detail catching the wet-night reflections */
    const lm = lightmaps[lightmap];
    m = new T.MeshStandardMaterial({ map, color: base, lightMap: lm, lightMapIntensity: Math.PI * (man.lm_scale || 4) * LOOK.gain,
      roughness: src.roughness ?? .85, metalness: 0, roughnessMap: src.roughnessMap || null, normalMap: src.normalMap || null, envMapIntensity: .45, fog: true });
    if (src.normalMap) { m.normalScale.copy(src.normalScale); src.normalMap.anisotropy = 8; capTex(src.normalMap, HD_CAP.detail); }
    if (src.roughnessMap && src.roughnessMap !== src.normalMap) capTex(src.roughnessMap, HD_CAP.detail);
    if (!mesh.geometry.attributes.normal) mesh.geometry.computeVertexNormals();
  } else {
    const lm = lightmaps[lightmap];
    m = new T.MeshBasicMaterial({ map, color: base, lightMap: lm, lightMapIntensity: Math.PI * (man.lm_scale || 4) * LOOK.gain, fog: true });
  }
  m.side = src.side;
  /* real glass: see the night through windows (car side/rear glass, foyer windows, the right front window) */
  const clear = { car_g_glass: .4, fy_window_glass: .28, ex_glass_clear: .3 }[src.name];
  if (clear !== undefined) { m.transparent = true; m.opacity = clear; m.depthWrite = false; m.color.multiplyScalar(kind === 'glow' ? 1 : 1.6); mesh.renderOrder = 2; }
  /* indoor / covered surfaces only get a little lightning */
  m.userData.sheltered = ['foyer', 'back', 'car', 'house', 'living', 'dining', 'hall', 'bed', 'room'].includes(lightmap);
  m.userData.win = /^win_/.test(src.name || '');
  if (src.alphaTest || (map && src.transparent)) { m.alphaTest = .45; m.transparent = false; }
  m.userData.base = { color: m.color.clone(), lmi: m.lightMapIntensity };
  m.name = src.name;
  if (!m.userData.puddle) dynify(m, ud.unlit_map ? 1 : 1 / Math.max(1, m.color ? Math.max(m.color.r, m.color.g, m.color.b) : 1), /^pw_/.test(src.name || ''), /^win_/.test(src.name || '') || ud.unlit_map);
  /* textured vertex-lit materials: their true albedo for the daylight term (the colour carries vc_scale x gain) */
  if (m.userData.dyn && m.vertexColors && m.map) m.userData.dyn.uDA.value = 1 / ((man.vc_scale || 3) * LOOK.gain);
  src.dispose();
  mesh.material = m;
  all.add(m);
  // basic materials never use normals: free them
  if (!m.isMeshStandardMaterial) for (const a of ['normal', 'tangent']) if (mesh.geometry.attributes[a]) mesh.geometry.deleteAttribute(a);
  /* skinned characters: MeshBasicMaterial skins fine (three picks skinning from the object); their rest-pose bounds
     don't follow the animation, so never frustum-cull them */
  if (mesh.isSkinnedMesh) mesh.frustumCulled = false;
}

/* Rain puddles: dark water that mirrors the overcast sky, with animated rain ripples (one cheap shader). */
export const RAIN = { time: { value: 0 }, flash: { value: 0 } };
function puddleMaterial() {
  const m = new T.MeshBasicMaterial({ color: 0x1a2733, transparent: true, opacity: .9, depthWrite: false, fog: true });
  m.userData.puddle = true;
  m.onBeforeCompile = sh => {
    sh.uniforms.uTime = RAIN.time; sh.uniforms.uFlash = RAIN.flash;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vW; uniform float uTime; uniform float uFlash;
float h21(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ripples(vec2 p){
  float r = 0.0;
  for (int k = 0; k < 2; k++) {
    vec2 q = p * (k == 0 ? 3.0 : 4.7) + float(k) * 3.7;
    vec2 c = floor(q), f = fract(q) - 0.5;
    float o = h21(c + float(k));
    float t = fract(uTime * 0.9 + o);
    vec2 off = vec2(h21(c + 1.3), h21(c + 2.1)) - 0.5;
    float d = length(f - off * 0.5);
    float ring = smoothstep(0.035, 0.0, abs(d - t * 0.45)) * (1.0 - t);
    r += ring;
  }
  return r;
}`).replace('#include <opaque_fragment>', `
  vec3 V = normalize(cameraPosition - vW);
  float fres = pow(1.0 - clamp(V.y, 0.0, 1.0), 3.0);
  vec3 sky = mix(vec3(0.020, 0.028, 0.036), vec3(0.075, 0.092, 0.115), fres) * (1.0 + uFlash * 2.5);
  outgoingLight = mix(outgoingLight, sky, 0.6 + 0.3 * fres) + ripples(vW.xz) * vec3(0.07, 0.085, 0.10);
  #include <opaque_fragment>`);
  };
  return m;
}

/** Load one baked scene. Returns {root, nodes:{dynName: Object3D}, animations: AnimationClip[], bones:{name: Bone}, dispose()} */
export async function loadBaked(name) {
  const man = await (await fetch(new URL(`${name}.json`, BASE))).json();
  const lightmaps = {};
  const hd = TIER === 'hd' && !!man.hd;
  await Promise.all(Object.entries((hd && (man.lightmaps_on_hd || man.lightmaps_hd)) || man.lightmaps_on || man.lightmaps || {}).map(async ([g, file]) => {
    lightmaps[g] = lmSetup(await loadTex(new URL(file, BASE).href));
  }));
  /* an HD file that isn't there (yet) falls back to the LIGHT one */
  const gltf = await loader.loadAsync(new URL(hd ? man.hd : `${name}.glb`, BASE).href).catch(e => { if (!hd) throw e; console.info('[baked] no HD file for', name, '- using LIGHT'); return loader.loadAsync(new URL(`${name}.glb`, BASE).href); });
  const root = gltf.scene, nodes = {}, bones = {}, used = new Set();
  const animated = gltf.animations && gltf.animations.length > 0;
  root.traverse(o => {
    /* skinned/animated scenes keep every matrix live (bones and animated nodes move every frame) */
    if (o.isMesh) { convert(o, lightmaps, man, used, /^(characters_|watcher|hands_fp)/.test(name)); o.matrixAutoUpdate = animated || o.isSkinnedMesh || !!info(o).dyn; if (!o.matrixAutoUpdate) o.updateMatrix(); }
    if (o.isBone && !bones[o.name]) bones[o.name] = o;
    if (o.userData && o.userData.dyn && !nodes[o.userData.dyn]) nodes[o.userData.dyn] = o;
  });
  /* the contract names nodes by their glTF name too (e.g. the skinned root 'dad'); fall back to names when no dyn tag */
  root.traverse(o => { if (o.name && !nodes[o.name] && !o.isBone) nodes[o.name] = o; });
  root.updateMatrixWorld(true);
  /* power OFF data: COLOR_1 vertex colours now; OFF lightmaps fetched the first time the power goes */
  const offKey = (hd && man.lightmaps_off_hd) ? 'lightmaps_off_hd' : 'lightmaps_off', hasOff = !!man[offKey];
  const vcol = []; root.traverse(o => { if (o.isMesh && o.geometry.attributes.color_1) vcol.push([o, o.geometry.attributes.color, o.geometry.attributes.color_1]); });
  let offMaps = null, offLoading = false, isOn = true;
  const lmMeshes = []; root.traverse(o => { if (o.isMesh && o.material.lightMap) lmMeshes.push(o); });
  /* the OFF data has its own exposure (manifest lm_scale_off / vc_scale_off) */
  const lmOff = (man.lm_scale_off ?? man.lm_scale ?? 4) / (man.lm_scale || 4), vcOff = (man.vc_scale_off ?? man.vc_scale ?? 3) / (man.vc_scale || 3);
  const baseOn = new Map(); root.traverse(o => { if (o.isMesh && o.material.userData.base) baseOn.set(o.material, { color: o.material.userData.base.color.clone(), lmi: o.material.userData.base.lmi }); });
  const unused = new Set();
  function applyPower() {
    unused.clear();
    for (const [o, on, off] of vcol) { o.geometry.attributes.color = isOn ? on : off; const b = baseOn.get(o.material); if (b) o.material.userData.base.color.copy(b.color).multiplyScalar(isOn ? 1 : vcOff); o.material.userData.dyn && (o.material.userData.dyn.uSelf.value = isOn ? 0 : 1); }
    if (offMaps) for (const o of lmMeshes) { const g = Object.keys(lightmaps).find(k => lightmaps[k] === o.material.lightMap || offMaps[k] === o.material.lightMap); if (!g || !offMaps[g]) continue;
      const was = o.material.lightMap; o.material.lightMap = isOn ? lightmaps[g] : offMaps[g]; if (was && was !== o.material.lightMap) unused.add(was); const b = baseOn.get(o.material); if (b) o.material.userData.base.lmi = b.lmi * (isOn ? 1 : lmOff); if (o.material.userData.dyn) o.material.userData.dyn.uSelf.value = isOn ? 0 : 1; }
  }
  const pb = { power(on) { isOn = !!on; if (!isOn && hasOff && !offMaps && !offLoading) { offLoading = true;
      Promise.all(Object.entries(man[offKey]).map(async ([g, file]) => { return [g, lmSetup(await loadTex(new URL(file, BASE).href))]; }))
        .then(list => { offMaps = Object.fromEntries(list); applyPower(); freeUnused(); }).catch(e => console.warn('[baked] off lightmaps', name, String(e))); }
    applyPower(); freeUnused(); } };
  /* only one lightmap set lives on the GPU at a time (ON or OFF): halves the HD texture memory */
  function freeUnused() { for (const tx of unused) tx.dispose(); unused.clear(); }
  if (vcol.length || hasOff) { powered.add(pb); if (!POWER) pb.power(false); }
  const dispose = () => {
    powered.delete(pb); if (offMaps) for (const tx of Object.values(offMaps)) tx.dispose();
    root.removeFromParent();
    root.traverse(o => { if (o.isMesh) { const m = o.material; o.geometry.dispose(); all.delete(m);
      if (m.map && !m.map.userData.sharedKey) m.map.dispose();
      for (const k of ['normalMap', 'roughnessMap']) if (m[k]) m[k].dispose();
      m.dispose(); if (o.isSkinnedMesh && o.skeleton) o.skeleton.dispose(); } });
    /* shared images: drop this scene's reference; the last one out frees the texture (a freed one is never handed out again) */
    for (const key of used) { const e = shared.get(key); if (e && --e.refs <= 0) { e.tex.dispose(); shared.delete(key); } }
    used.clear();
    for (const t of Object.values(lightmaps)) t.dispose();
  };
  return { root, nodes, bones, animations: gltf.animations || [], dispose, man };
}

/** Apply exposure / lightning flash to every baked material (cheap: uniforms only). */
export function applyLook(indoor) {
  for (const m of all) {
    const b = m.userData.base; if (!b) continue;
    if (m.userData.win) { m.color.copy(b.color).multiplyScalar(1 + LOOK.flash * 1.6); continue; }/* rain-streaked window glass flares with the lightning */
    if (m.userData.glow) { if (m.userData.sheltered) m.color.copy(b.color).multiplyScalar(.25 + .75 * LOOK.dim); continue; }
    /* dim: the lanterns gutter when the Watcher is near (indoor / sheltered surfaces only) */
    const f = (1 + LOOK.flash * (indoor || m.userData.sheltered ? .25 : 1.1)) * (m.userData.sheltered ? LOOK.dim : 1);
    if (m.lightMap) m.lightMapIntensity = b.lmi * f; else m.color.copy(b.color).multiplyScalar(f);
  }
}

/** Zone streaming: zones = {zoneName: [sceneNames]}; place(name, loaded) attaches a loaded scene. */
export function makeZones(zones, place, release) {
  const state = {}; // scene -> 'loading' | {loaded}
  const tokens = {}; // scene -> the request that currently owns it (a reload after a tier switch wins over the stale one)
  return {
    state,
    want(list) {
      const keep = new Set(list.flatMap(z => zones[z] || []).filter(n => AVAILABLE.has(n)));
      for (const n of keep) if (!state[n]) {
        state[n] = 'loading'; const tok = tokens[n] = {};
        loadBaked(n).then(b => { if (tokens[n] !== tok || state[n] !== 'loading') { b.dispose(); return; } state[n] = b; place(n, b); })
          .catch(e => { if (tokens[n] !== tok) return; console.warn('baked scene failed', n, String(e)); state[n] = 'failed'; });
      }
      for (const n of Object.keys(state)) if (!keep.has(n) && state[n] !== 'failed') {
        const b = state[n]; delete state[n]; delete tokens[n];
        if (b !== 'loading') { release && release(n, b); b.dispose(); }
      }
    },
    ready: n => typeof state[n] === 'object',
  };
}
