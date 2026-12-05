/* The v8 cast: Dad, Mom, Cousin, Sister, Aunt Alka, Cousin 2. Placeholder figures (posable: stand / walk / sit / lie,
   talk nods from the voice amplitude) until the character pipeline ships `characters_<id>.glb` (skinned root node `<id>`,
   clips `<id>_<clip>`: idle talk walk sit_idle sit_eat bed_relax lie_sleep laugh run wave carry_bag cook point
   startled_jump look_worried run_in stand_confused). Dad uses the existing characters_dad.glb (dad_idle/walk/talk/phone/wave)
   whenever it is loaded. Every material is dynified: the power cut darkens them, the lighter and the torch light them.
   main.js writes c[id] = {x,z,y,yaw,anim,vis,car:[lx,ly,lz]} every frame; world.js calls apply(). */
import * as T from 'three';
import { dynify } from './baked.js';
import { makeActor } from './actors.js';
export const IDS=['dad','mom','cousin','sister','alka','cousin2'];
const LOOK={dad:{shirt:0xd8d4c8,pants:0x3a3a40,skin:0x8a6244,hair:0x1a1614,h:1.74},mom:{shirt:0x3f6e52,pants:0x3f6e52,skin:0x93694a,hair:0x120e0c,h:1.58,saree:1,bun:1},
  cousin:{shirt:0x2f5f9a,pants:0x2b2f3a,skin:0x8e6646,hair:0x141110,h:1.66},sister:{shirt:0x7a4a8e,pants:0x7a4a8e,skin:0x9a7050,hair:0x0e0b0a,h:1.6,long:1},
  alka:{shirt:0x7c2430,pants:0x7c2430,skin:0x93694a,hair:0x1c1512,h:1.56,saree:1,bun:1},cousin2:{shirt:0x5d6065,pants:0x2a2c33,skin:0x86603f,hair:0x161210,h:1.78}};
const BOX=new T.BoxGeometry(1,1,1),SPH=new T.SphereGeometry(1,10,8);
function shaded(geo,color,top=1.1,bot=.62){const g=geo.clone(),p=g.attributes.position,c=new Float32Array(p.count*3),col=new T.Color(color);
  for(let i=0;i<p.count;i++){const k=bot+(top-bot)*(p.getY(i)*.5+.5);c[i*3]=col.r*k;c[i*3+1]=col.g*k;c[i*3+2]=col.b*k;}g.setAttribute('color',new T.BufferAttribute(c,3));return g;}
const VM=()=>dynify(new T.MeshBasicMaterial({vertexColors:true,fog:true}),1);
/** a simple posable person: root at the feet; pelvis → thighs/shins, torso → head/arms */
function figure(L){
  const m=VM(),root=new T.Group(),pel=new T.Group(),h=L.h/1.7,part=(p,geo,col,x,y,z,sx,sy,sz)=>{const o=new T.Mesh(shaded(geo,col),m);o.position.set(x,y,z);o.scale.set(sx,sy,sz);p.add(o);return o;};
  root.add(pel);pel.position.y=.92*h;
  const torso=new T.Group();pel.add(torso);
  part(torso,BOX,L.shirt,0,.3*h,0,.36*h,.6*h,.2*h);if(L.saree)part(torso,BOX,L.shirt,0,-.15*h,0,.4*h,.45*h,.26*h);
  const neck=new T.Group();neck.position.y=.62*h;torso.add(neck);const head=new T.Group();neck.add(head);
  part(head,SPH,L.skin,0,.12*h,0,.1*h,.125*h,.11*h);part(head,SPH,L.hair,0,.18*h,.015*h,.105*h,.08*h,.11*h);
  if(L.long)part(head,BOX,L.hair,0,0,.07*h,.2*h,.32*h,.05*h);if(L.bun)part(head,SPH,L.hair,0,.16*h,.11*h,.06*h,.06*h,.06*h);
  part(head,SPH,0x1a1010,-.035*h,.13*h,-.1*h,.012*h,.012*h,.008*h);part(head,SPH,0x1a1010,.035*h,.13*h,-.1*h,.012*h,.012*h,.008*h);
  const arms=[-1,1].map(sd=>{const a=new T.Group();a.position.set(sd*.23*h,.56*h,0);torso.add(a);part(a,BOX,L.shirt,0,-.14*h,0,.09*h,.3*h,.1*h);const fo=new T.Group();fo.position.y=-.3*h;a.add(fo);part(fo,BOX,L.skin,0,-.13*h,0,.075*h,.28*h,.08*h);return {a,fo};});
  const legs=[-1,1].map(sd=>{const t=new T.Group();t.position.set(sd*.1*h,0,0);pel.add(t);part(t,BOX,L.pants,0,-.22*h,0,.14*h,.45*h,.15*h);const sh=new T.Group();sh.position.y=-.45*h;t.add(sh);part(sh,BOX,L.pants,0,-.2*h,0,.12*h,.42*h,.13*h);part(sh,BOX,0x1d1a17,0,-.43*h,-.05*h,.11*h,.06*h,.24*h);return {t,sh};});
  root.rotation.order='YXZ';return {root,pel,torso,neck,head,arms,legs,h,mat:m};
}
/** pose a placeholder for an animation name at time t (amp = voice amplitude) */
function pose(f,anim,t,amp,id){
  const h=f.h,walk=/walk|run|carry/.test(anim),run=/run/.test(anim),sit=/^sit/.test(anim),lie=/lie|bed/.test(anim);
  f.root.rotation.x=0;f.pel.position.set(0,.92*h,0);f.pel.rotation.set(0,0,0);f.torso.rotation.set(0,0,0);f.neck.rotation.set(0,0,0);
  for(const l of f.legs){l.t.rotation.set(0,0,0);l.sh.rotation.set(0,0,0);}for(const a of f.arms){a.a.rotation.set(0,0,0);a.fo.rotation.set(0,0,0);}
  const ph=t*(run?11:6.4);
  if(walk){const sw=run?.75:.45;f.legs[0].t.rotation.x=Math.sin(ph)*sw;f.legs[1].t.rotation.x=-Math.sin(ph)*sw;f.legs[0].sh.rotation.x=Math.max(0,-Math.sin(ph))*sw;f.legs[1].sh.rotation.x=Math.max(0,Math.sin(ph))*sw;
    f.arms[0].a.rotation.x=-Math.sin(ph)*sw*.8;f.arms[1].a.rotation.x=Math.sin(ph)*sw*.8;f.pel.position.y+=Math.abs(Math.sin(ph))*.03;if(run)f.torso.rotation.x=-.25;}
  if(sit&&anim==='sit_floor'){f.pel.position.y=.13*h;for(const l of f.legs){l.t.rotation.x=-Math.PI/2;l.sh.rotation.x=Math.PI/2.4;}}
  else if(anim==='lighter'){f.pel.position.y=.13*h;for(const l of f.legs){l.t.rotation.x=-Math.PI/2;l.sh.rotation.x=Math.PI/2.4;}f.arms[1].a.rotation.x=-1.2;f.arms[1].fo.rotation.x=-.9;}
  else if(sit){f.pel.position.y=.47*h;for(const l of f.legs){l.t.rotation.x=-Math.PI/2;l.sh.rotation.x=Math.PI/2;}f.arms[0].a.rotation.x=f.arms[1].a.rotation.x=-.5;f.arms[0].fo.rotation.x=f.arms[1].fo.rotation.x=-.6;
    if(anim==='sit_eat'){f.arms[1].a.rotation.x=-.9-.3*Math.max(0,Math.sin(t*2.2));f.arms[1].fo.rotation.x=-1.2;}}
  if(lie){f.root.rotation.x=Math.PI/2;f.pel.position.set(0,.12*h,0);f.arms[0].a.rotation.z=.15;f.arms[1].a.rotation.z=-.15;f.torso.rotation.x=Math.sin(t*1.3)*.012;if(anim==='bed_relax'){f.neck.rotation.x=.5;f.arms[0].a.rotation.x=-2.6;f.arms[0].fo.rotation.x=-1.8;}}
  if(anim==='wave'){f.arms[1].a.rotation.z=-2.5;f.arms[1].fo.rotation.z=Math.sin(t*9)*.4;}
  if(anim==='point'){f.arms[1].a.rotation.x=-1.5;}
  if(anim==='cook'){f.arms[0].a.rotation.x=f.arms[1].a.rotation.x=-.9;f.arms[1].fo.rotation.y=Math.sin(t*3)*.5;}
  if(anim==='laugh'){f.torso.rotation.x=-.12+Math.sin(t*14)*.05;f.neck.rotation.x=-.2;}
  if(anim==='startled_jump'){f.pel.position.y+=Math.max(0,Math.sin(Math.min(1,(t%2)/.4)*Math.PI))*.12;f.arms[0].a.rotation.z=.8;f.arms[1].a.rotation.z=-.8;}
  if(anim==='look_worried'||anim==='stand_confused'){f.neck.rotation.z=Math.sin(t*.9)*.12;f.neck.rotation.x=.08;if(anim==='stand_confused'){f.arms[0].a.rotation.x=-.4;f.arms[0].fo.rotation.x=-1.4;}}
  if(anim==='carry_bag'){f.arms[1].a.rotation.x=-.2;}
  /* talking: small nods + a hand */
  if(amp>.02){f.neck.rotation.x+=Math.sin(t*7.3)*.05*amp+.03*amp;f.neck.rotation.y+=Math.sin(t*2.9)*.06*amp;if(!sit&&!lie&&!walk)f.arms[0].fo.rotation.x=-.8-.3*Math.sin(t*3)*amp;}
  else if(!walk){f.torso.rotation.z=Math.sin(t*.8+id.length)*.01;f.neck.rotation.y+=Math.sin(t*.37+id.length)*.05;}
}
const FALLBACK={sit_eat:['sit_idle'],sit_floor:['sit_idle'],lighter:['sit_floor','sit_idle'],bed_relax:['lie_sleep','sit_idle'],run_in:['run','walk'],run:['walk'],stand_confused:['look_worried','idle'],look_worried:['idle'],carry_bag:['walk'],cook:['idle'],point:['talk','idle'],laugh:['talk','idle'],startled_jump:['look_worried','idle'],wave:['idle'],talk:['idle'],phone:['talk','idle']};
export function makeCast(scene){
  const root=new T.Group();scene.add(root);const figs={},glbs={},srcs={},state={};
  for(const id of IDS){figs[id]=figure(LOOK[id]);root.add(figs[id].root);figs[id].root.visible=false;state[id]={x:0,z:0,y:0,yaw:0,anim:'idle',vis:false,t:0,car:null};}
  /** a characters_* scene loaded: take over every cast member whose root node it carries */
  /* run_in clips: their root motion (Root.position z, run_in_dist → 0) is taken out of the clip and kept as a curve, so the
     game moves the character itself (main.js runIn) and the legs run in place: no dependence on how the skin binds the Root */
  function fixRunIn(b){for(const c of b.animations||[]){if(!/_run_in$/.test(c.name)||c.rootCurve)continue;
    for(const t of c.tracks){if(!/(^|\/)Root\.position$/.test(t.name))continue;const v=t.values,n=v.length/3,z1=v[(n-1)*3+2];
      c.rootCurve={t:Array.from(t.times),z:Array.from({length:n},(_,i)=>v[i*3+2]-z1)};for(let i=0;i<n;i++)v[i*3+2]=z1;}}}
  function attach(name,b){fixRunIn(b);const actor=makeActor(b);let used=false;
    for(const id of IDS){const n=b.nodes[id];if(!n)continue;if(name==='characters_dad'&&id!=='dad')continue;const e={node:n,actor,b,name};(srcs[id]=srcs[id]||[]).push(e);glbs[id]=e;figs[id].root.visible=false;used=true;}
    if(used)scene.add(b.root);return used;}
  /** a characters_* scene unloaded (zone left, tier switch): only the entries that came from that very load go back to placeholders */
  function release(name,b){const gone=new Set();for(const id of IDS){if(!srcs[id])continue;srcs[id]=srcs[id].filter(e=>{const x=e.name===name&&(!b||e.b===b);if(x)gone.add(e.actor);return !x;});
    /* another loaded scene still carrying this character (e.g. characters_car vs characters_cousin) takes over */const last=srcs[id][srcs[id].length-1];if(last)glbs[id]=last;else delete glbs[id];}for(const a of gone)a.dispose();}
  const talk=[[null,0],[null,0]];
  function clipFor(id,anim,actor){const tryN=[anim,...(FALLBACK[anim]||[]),'idle'];for(const a of tryN){if(actor.has(`${id}_${a}`))return `${id}_${a}`;}return '';}
  /** per frame: speaker = who is talking (cast id or ''), amp = voice amplitude, carRoot = the car group (seats) */
  function apply(dt,age,speaker,amp,carRoot){
    const done=new Set();
    for(const id of IDS){const c=state[id],f=figs[id],g=glbs[id];c.t+=dt;
      const obj=g?g.node:f.root;const parent=c.car&&carRoot?carRoot:root;if(!g&&obj.parent!==parent)parent.add(obj);
      obj.visible=c.vis;if(!c.vis){continue;}
      if(c.car&&carRoot&&!g){obj.position.set(c.car[0],c.car[1],c.car[2]);obj.rotation.set(0,c.car[3]||0,0);}else{obj.position.set(c.x,c.y||0,c.z);obj.rotation.set(0,c.yaw,0);}
      const a=speaker===id?amp:0;
      if(g){const fl=g.b.nodes[id+'_flame'];if(fl)fl.visible=c.anim==='lighter';const clip=clipFor(id,c.anim,g.actor);if(clip)g.actor.play(clip,c.snap?0:.25);c.snap=false;const act=g.actor.actions[clip],sp=(g.b.man&&g.b.man.speeds)||{};if(act&&/_(walk|run|carry_bag)$/.test(clip))act.timeScale=c.speed?Math.min(2.5,c.speed/(sp[clip]||(/run/.test(clip)?3:1))):1;
        if(!done.has(g.actor)){talk[0][0]=obj;talk[0][1]=a;talk[1][0]=null;g.actor.update(dt,talk);done.add(g.actor);}
        if(!clip||!g.actor.mixer){/* static glb: lie/sit by rotating the root */if(/lie|bed/.test(c.anim))obj.rotation.x=-Math.PI/2;}}
      else pose(f,c.anim,c.t,a,id);}
  }
  const vis=()=>{const o={};for(const id of IDS)o[id]=state[id].vis?(glbs[id]?'glb':'placeholder'):false;return o;};
  /** world position of a character's node (e.g. cousin2_flame) when its glb is loaded */
  function nodePos(id,name,out){const g=glbs[id],n=g&&(g.b.bones[name.replace(/^\w+_/,'')]||g.b.nodes[name]);if(!n)return null;n.getWorldPosition(out);return out;}
  /** world position of one bone of a character (e.g. hand_r), null without its glb */
  function bonePos(id,bn,out){const g=glbs[id],b=g&&g.b.bones[bn];if(!b)return null;b.getWorldPosition(out);return out;}
  /** the run_in clip: its length and how far its root motion carries the character (manifest run_in_dist) */
  function runIn(id){const g=glbs[id],a=g&&g.actor.actions[id+'_run_in'];if(!a)return null;const cl=a.getClip(),rc=cl.rootCurve;
    /* at(τ): how far behind the arrival spot the character still is, τ seconds into the clip */
    const at=τ=>{if(!rc)return Math.max(0,1-τ/cl.duration)*((g.b.man&&g.b.man.run_in_dist)||3);const T=rc.t;if(τ<=T[0])return rc.z[0];for(let i=1;i<T.length;i++)if(τ<=T[i]){const k=(τ-T[i-1])/(T[i]-T[i-1]);return rc.z[i-1]+(rc.z[i]-rc.z[i-1])*k;}return rc.z[rc.z.length-1];};
    return {dur:cl.duration,at};}
  const nodeOf=id=>glbs[id]?glbs[id].node:figs[id].root;
  return {state,apply,attach,release,vis,figs,nodePos,bonePos,runIn,nodeOf,get glb(){return Object.keys(glbs);}};
}
