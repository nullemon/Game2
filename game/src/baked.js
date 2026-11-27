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
await Promise.all(['exterior', 'landscape_road', 'landscape_house', 'car', 'characters_car', 'characters_dad', 'interior_foyer', 'interior_back'].map(async n => {
  try { const r = await fetch(new URL(`${n}.json`, BASE)); if (r.ok) AVAILABLE.add(n); } catch (e) { /* not in this build */ }
}));

/** shared tuning, changed live by world.js (lightning, story lighting) */
export const LOOK = { exposure: 1.0, flash: 0, gain: 1.75 };
const all = new Set();   // every converted material, for global updates

function info(o) {
  const d = {};
  for (let p = o; p; p = p.parent) { for (const k of ['kind', 'lightmap', 'dyn']) if (d[k] === undefined && p.userData[k] !== undefined) d[k] = p.userData[k]; }
  return d;
}

function convert(mesh, lightmaps, man) {
  const src = mesh.material, ud = src.userData || {}, { kind: okind, lightmap } = info(mesh);
  const kind = ud.kind || okind || 'lm';
  const map = src.map || null;
  if (map) { map.anisotropy = 4; map.colorSpace = T.SRGBColorSpace; }
  let m;
  const base = src.color ? src.color.clone() : new T.Color(1, 1, 1);
  if (kind === 'glow') {
    const e = src.emissive ? src.emissive.clone() : new T.Color(1, .7, .4);
    m = new T.MeshBasicMaterial({ color: e.multiplyScalar(Math.min(3, (src.emissiveIntensity || 1) * .32)), fog: true });
    m.userData.glow = true;
  } else if (kind === 'puddle') {
    m = new T.MeshBasicMaterial({ color: 0x0d151c, transparent: true, opacity: .82, depthWrite: false, fog: true });
    m.userData.puddle = true;
    mesh.renderOrder = 1;
  } else if (!(lightmaps[lightmap] && mesh.geometry.attributes.uv1)) {
    m = new T.MeshBasicMaterial({ map, color: base.multiplyScalar((man.vc_scale || 3) * LOOK.gain), vertexColors: !!mesh.geometry.attributes.color, fog: true });
  } else {
    const lm = lightmaps[lightmap];
    m = new T.MeshBasicMaterial({ map, color: base, lightMap: lm, lightMapIntensity: Math.PI * (man.lm_scale || 4) * LOOK.gain, fog: true });
  }
  m.side = src.side;
  if (src.alphaTest || (map && src.transparent)) { m.alphaTest = .45; m.transparent = false; }
  m.userData.base = { color: m.color.clone(), lmi: m.lightMapIntensity };
  m.name = src.name;
  src.dispose();
  mesh.material = m;
  all.add(m);
  // basic materials never use normals: free them
  if (mesh.geometry.attributes.normal) mesh.geometry.deleteAttribute('normal');
}

/** Load one baked scene. Returns {root, nodes:{dynName: Object3D}, dispose()} */
export async function loadBaked(name) {
  const man = await (await fetch(new URL(`${name}.json`, BASE))).json();
  const lightmaps = {};
  await Promise.all(Object.entries(man.lightmaps || {}).map(async ([g, file]) => {
    const t = await texLoader.loadAsync(new URL(file, BASE).href);
    t.flipY = false; t.channel = 1; t.colorSpace = T.SRGBColorSpace; t.generateMipmaps = true;
    lightmaps[g] = t;
  }));
  const gltf = await loader.loadAsync(new URL(`${name}.glb`, BASE).href);
  const root = gltf.scene, nodes = {};
  root.traverse(o => {
    if (o.isMesh) { convert(o, lightmaps, man); o.matrixAutoUpdate = !!info(o).dyn; if (!o.matrixAutoUpdate) o.updateMatrix(); }
    if (o.userData && o.userData.dyn && !nodes[o.userData.dyn]) nodes[o.userData.dyn] = o;
  });
  root.updateMatrixWorld(true);
  const dispose = () => {
    root.removeFromParent();
    root.traverse(o => { if (o.isMesh) { o.geometry.dispose(); all.delete(o.material); if (o.material.map) o.material.map.dispose(); o.material.dispose(); } });
    for (const t of Object.values(lightmaps)) t.dispose();
  };
  return { root, nodes, dispose };
}

/** Apply exposure / lightning flash to every baked material (cheap: uniforms only). */
export function applyLook(indoor) {
  const f = 1 + LOOK.flash * (indoor ? .25 : 1.1);
  for (const m of all) {
    const b = m.userData.base; if (!b || m.userData.glow) continue;
    if (m.lightMap) m.lightMapIntensity = b.lmi * f; else m.color.copy(b.color).multiplyScalar(f);
  }
}

/** Zone streaming: zones = {zoneName: [sceneNames]}; place(name, loaded) attaches a loaded scene. */
export function makeZones(zones, place, release) {
  const state = {}; // scene -> 'loading' | {loaded}
  return {
    state,
    want(list) {
      const keep = new Set(list.flatMap(z => zones[z] || []).filter(n => AVAILABLE.has(n)));
      for (const n of keep) if (!state[n]) {
        state[n] = 'loading';
        loadBaked(n).then(b => { if (state[n] !== 'loading') { b.dispose(); return; } state[n] = b; place(n, b); })
          .catch(e => { console.warn('baked scene failed', n, String(e)); state[n] = 'failed'; });
      }
      for (const n of Object.keys(state)) if (!keep.has(n) && state[n] !== 'failed') {
        const b = state[n]; delete state[n];
        if (b !== 'loading') { release && release(n, b); b.dispose(); }
      }
    },
    ready: n => typeof state[n] === 'object',
  };
}
