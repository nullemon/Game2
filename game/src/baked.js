/* Baked scenery from the Blender pipeline (blender/bl.py).
   Every surface is drawn with MeshBasicMaterial: texture x lighting that Blender pre-computed
   (lightmap atlas on uv1, or vertex colours). No real-time lights, so it runs on cheap phones.

   Zones stream in as the player approaches and are disposed once left behind:
     const zones = makeZones(scene, {road:['landscape_road'], yard:['exterior']});
     zones.want(['road','yard']);   // call every frame with the zones that should be resident
*/
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const BASE = new URL('assets/baked/', document.baseURI);
const loader = new GLTFLoader();
const texLoader = new T.TextureLoader();

/** Which baked scenes exist in this build (lets the game fall back while scenes are being made). */
export const AVAILABLE = new Set();
/** false in the LIGHT-only APK (built with android/build_apk.py --lite): no *_hd files shipped */
export let HD_AVAILABLE = true;
try { const r = await fetch(new URL('lite.json', BASE)); if (r.ok) HD_AVAILABLE = false; } catch (e) { /* full build */ }
let listed = null;
try { const r = await fetch(new URL('index.json', BASE)); if (r.ok) listed = await r.json(); } catch (e) { /* dev build: probe */ }
if (listed) for (const n of listed) AVAILABLE.add(n);
else await Promise.all(['exterior', 'landscape_road', 'landscape_house', 'car', 'characters_car', 'characters_dad', 'interior_foyer', 'interior_back', 'watcher'].map(async n => {
  try { const r = await fetch(new URL(`${n}.json`, BASE)); if (r.ok) AVAILABLE.add(n); } catch (e) { /* not in this build */ }
}));
/* optional scenes made by other pipelines (animated Watcher, story props): light up as soon as their manifest exists */
await Promise.all(['watcher', 'props', 'alka_props'].filter(n => !AVAILABLE.has(n)).map(async n => {
  try { const r = await fetch(new URL(`${n}.json`, BASE)); if (r.ok) AVAILABLE.add(n); } catch (e) { /* not made yet */ }
}));

/** shared tuning, changed live by world.js (lightning, story lighting) */
export const LOOK = { exposure: 1.0, flash: 0, gain: 1.75, dim: 1 };
/** 'light' = unlit baked look for every phone; 'hd' = PBR detail maps + wet reflections for good phones */
export let TIER = 'light';
export function setTier(t) { TIER = t === 'hd' ? 'hd' : 'light'; }
const all = new Set();
const shared = new Map();   // name|size -> texture   // every converted material, for global updates

function info(o) {
  const d = {};
  for (let p = o; p; p = p.parent) { for (const k of ['kind', 'lightmap', 'dyn']) if (d[k] === undefined && p.userData[k] !== undefined) d[k] = p.userData[k]; }
  return d;
}

function convert(mesh, lightmaps, man) {
  const src = mesh.material, ud = src.userData || {}, { kind: okind, lightmap } = info(mesh);
  const kind = ud.kind || okind || 'lm';
  let map = src.map || null;
  /* the same named image embedded in several scenes (e.g. the leaf atlas) is uploaded to the GPU once */
  if (map && map.name && map.image) {
    const key = `${map.name}|${map.image.width}x${map.image.height}`, have = shared.get(key);
    if (have && have !== map) { map.dispose(); map = have; } else shared.set(key, map);
  }
  if (map) { map.anisotropy = TIER === 'hd' ? 8 : 4; map.colorSpace = T.SRGBColorSpace; }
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
    if (src.normalMap) { m.normalScale.copy(src.normalScale); src.normalMap.anisotropy = 8; }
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
  m.userData.sheltered = ['foyer', 'back', 'car', 'house'].includes(lightmap);
  if (src.alphaTest || (map && src.transparent)) { m.alphaTest = .45; m.transparent = false; }
  m.userData.base = { color: m.color.clone(), lmi: m.lightMapIntensity };
  m.name = src.name;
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
  await Promise.all(Object.entries((hd && man.lightmaps_hd) || man.lightmaps || {}).map(async ([g, file]) => {
    const t = await texLoader.loadAsync(new URL(file, BASE).href);
    t.flipY = false; t.channel = 1; t.colorSpace = T.SRGBColorSpace; t.generateMipmaps = true;
    lightmaps[g] = t;
  }));
  const gltf = await loader.loadAsync(new URL(hd ? man.hd : `${name}.glb`, BASE).href);
  const root = gltf.scene, nodes = {}, bones = {};
  const animated = gltf.animations && gltf.animations.length > 0;
  root.traverse(o => {
    /* skinned/animated scenes keep every matrix live (bones and animated nodes move every frame) */
    if (o.isMesh) { convert(o, lightmaps, man); o.matrixAutoUpdate = animated || o.isSkinnedMesh || !!info(o).dyn; if (!o.matrixAutoUpdate) o.updateMatrix(); }
    if (o.isBone && !bones[o.name]) bones[o.name] = o;
    if (o.userData && o.userData.dyn && !nodes[o.userData.dyn]) nodes[o.userData.dyn] = o;
  });
  /* the contract names nodes by their glTF name too (e.g. the skinned root 'dad'); fall back to names when no dyn tag */
  root.traverse(o => { if (o.name && !nodes[o.name] && !o.isBone) nodes[o.name] = o; });
  root.updateMatrixWorld(true);
  const dispose = () => {
    root.removeFromParent();
    root.traverse(o => { if (o.isMesh) { o.geometry.dispose(); all.delete(o.material); if (o.material.map) o.material.map.dispose(); o.material.dispose(); if (o.isSkinnedMesh && o.skeleton) o.skeleton.dispose(); } });
    for (const t of Object.values(lightmaps)) t.dispose();
  };
  return { root, nodes, bones, animations: gltf.animations || [], dispose };
}

/** Apply exposure / lightning flash to every baked material (cheap: uniforms only). */
export function applyLook(indoor) {
  for (const m of all) {
    const b = m.userData.base; if (!b) continue;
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
