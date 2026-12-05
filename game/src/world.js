import * as T from 'three';
import {group,mat,unlit,box,orb,cyl,rod,quad,mesh,bake,tex,glowTex,halo,person,surfaces,rng} from './scenery.js';
import {landscape,manor} from './outdoors.js';
import {interior} from './indoors.js';
import {AVAILABLE,makeZones,applyLook,LOOK,RAIN,TIER,setTier,initLoaders} from './baked.js';
import {makeActor} from './actors.js';
import {makeProps} from './props.js';
import {makeHouse} from './house.js';
import {makeCast,IDS as CAST_IDS} from './cast.js';
import {DYN,setPower,V8_SCENES} from './baked.js';
import {MIRRORS,BACK_DZ,EYE,roomAt} from './layout.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
/* HD wet-night reflections: a tiny procedural environment (dark overcast sky, warm lamp glints) */
function nightEnvironment(r){
 const env=new T.Scene(),sky=new T.Mesh(new T.SphereGeometry(10,24,12),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,vertexShader:'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:'varying vec3 d;void main(){float h=clamp(d.y*.5+.5,0.,1.);gl_FragColor=vec4(mix(vec3(.004,.005,.006),vec3(.035,.045,.058),pow(h,1.6)),1.);}'}));env.add(sky);
 const warm=new T.MeshBasicMaterial({color:new T.Color(1,.55,.22).multiplyScalar(1.6)});
 for(const [x,y,z,s] of [[-3,1.2,-6,.7],[4,1.6,-7,.5],[-6,2,4,.45],[2,.6,8,.35]]){const b=new T.Mesh(new T.SphereGeometry(s,12,8),warm);b.position.set(x,y,z);env.add(b);}
 const pm=new T.PMREMGenerator(r),tx=pm.fromScene(env,.02).texture;pm.dispose();return tx;}
function carBuild(scene,m,gl,lite=false){
 const root=group(scene),g=group(),body=mat(0x415057),rubber=mat(0x1d2121),dash=mat(0x323838),seat=mat(0x4e4540),pipe=mat(0x6e665a),floor=mat(0x30302b),tail=unlit(0x682a23);
 box(g,body,0,.47,.03,1.95,.44,4.36);box(g,body,0,.70,-1.63,1.89,.20,1.16);box(g,body,0,.72,1.71,1.96,.28,.86);
 if(!lite){
 const headliner=mat(0x59524a), seatEdge=mat(0x62564b);
 box(g,floor,0,.468,.11,1.83,.068,2.98);box(g,body,0,2.245,.26,1.91,.082,2.43);box(g,headliner,0,2.194,.19,1.86,.079,2.26);
 for(const x of [-1,1]){
  for(const z of [-1.36,1.43]){const wh=cyl(g,rubber,x*.965,.36,z,.36,.211);wh.rotation.z=Math.PI/2;const rim=cyl(g,m.iron,x*1.075,.36,z,.217,.034);rim.rotation.z=Math.PI/2;}
  box(g,body,x*.974,.677,.16,.056,.48,2.96);box(g,dash,x*.929,.886,.14,.070,.10,2.87);box(g,pipe,x*.901,.864,.34,.024,.025,2.44);
  rod(g,body,x*.946,.89,-1.29,x*.878,2.22,-.88,.060);rod(g,body,x*.96,.88,.39,x*.906,2.24,.49,.048);rod(g,body,x*.961,.88,1.63,x*.884,2.248,1.37,.067);
  box(g,m.lightGlass,x*.652,.627,-2.226,.51,.211,.058);box(g,tail,x*.712,.655,2.226,.34,.13,.042);
  box(g,seat,x*.483,.631,-.28,.64,.16,.575);box(g,seat,x*.483,.92,.140,.658,.641,.177,-.14);orb(g,seat,x*.48,1.211,.169,.172,.096,.079);box(g,pipe,x*.483,.807,.239,.46,.237,.019,-.14);
  for(const u of [-.28,.28])rod(g,seatEdge,x*.483+u,.63,.278,x*.483+u,1.194,.198,.009);
  box(g,seat,x*.478,.628,1.19,.83,.22,.73);box(g,seat,x*.478,.919,1.515,.83,.52,.184,-.15);
 }
 box(g,dash,0,.922,-1.215,1.84,.225,.409,.11);box(g,pipe,0,1.012,-1.095,1.75,.045,.056,.10);
 box(g,body,0,.95,-1.347,1.90,.089,.103);box(g,headliner,0,2.18,-.899,1.88,.103,.101);
 box(g,m.iron,0,.45,-2.237,1.86,.096,.105);box(g,m.iron,0,.45,2.23,1.86,.093,.106);
 box(g,m.dark,.49,1.062,-.993,.41,.145,.09,-.25);for(const x of [.39,.56]){const t=cyl(g,m.lightGlass,x,1.079,-.930,.056,.009);t.rotation.x=1.35;}
 const wheel=mesh(g,new T.TorusGeometry(.183,.027,5,16),rubber,.486,1.116,-.854,0,0);wheel.rotation.x=-.32;box(g,rubber,.486,1.115,-.853,.294,.038,.028);box(g,rubber,.486,1.09,-.853,.04,.157,.024);
 rod(g,m.dark,0,1.846,-.945,0,1.731,-.987,.024);box(g,m.dark,0,1.734,-.985,.36,.119,.046);box(g,m.glass,0,1.736,-.953,.32,.085,.018);
 const mom=person(g,0x76624f,0x221c19,0x986e52,true);mom.position.set(-.48,.246,-.366);const driver=person(g,0x8a8670,0x211e1c,0x987053,true);driver.position.set(.48,.246,-.366);
 box(g,pipe,.205,.723,-.465,.055,.171,.058);rod(g,dash,.20,.735,-.47,.19,.925,-.55,.022);orb(g,rubber,.19,.932,-.551,.056,.037,.047);
 }
 const carBody=lite?group(root):bake(g,root);
 const windshield=unlit(0x9ab0bd,{transparent:true,opacity:.08,depthWrite:false,side:T.DoubleSide});
 quad(root,windshield,[-.942,.993,-1.32],[.942,.993,-1.32],[.879,2.18,-.893],[-.879,2.18,-.893]);
 const wiper=group(root,-.64,1.006,-1.305);wiper.rotation.x=.345;
 const wi=group(wiper);rod(wi,rubber,0,0,0,.50,.027,0,.013);rod(wi,rubber,.14,.028,0,.64,.028,0,.024);
 const drng=rng(158),n=130,st=new Float32Array(n*6),seed=[];
 for(let i=0;i<n;i++)seed.push([drng()*1.77-.885,.04+drng()*.92,drng()]);
 const gb=new T.BufferGeometry();gb.setAttribute('position',new T.BufferAttribute(st,3));const lm=new T.LineBasicMaterial({color:0xc4dbe3,transparent:true,opacity:.48,depthWrite:false});const lines=new T.LineSegments(gb,lm);lines.frustumCulled=false;root.add(lines);
 const head=new T.SpotLight(0xffddae,255,27,.52,.76,1.52);head.position.set(0,.71,-2.18);head.target.position.set(0,.54,-16);root.add(head,head.target);
 /* headlight pool on the road: baked scenes ignore real-time lights, so fake it with an additive ground quad */
 const beamTex=tex(64,256,(c,w,h)=>{const g=c.createLinearGradient(0,h,0,0);g.addColorStop(0,'rgba(255,226,175,.95)');g.addColorStop(.3,'rgba(255,214,158,.45)');g.addColorStop(1,'rgba(255,200,140,0)');c.fillStyle=g;c.fillRect(0,0,w,h);
  const e=c.createLinearGradient(0,0,w,0);e.addColorStop(0,'rgba(0,0,0,1)');e.addColorStop(.32,'rgba(0,0,0,0)');e.addColorStop(.68,'rgba(0,0,0,0)');e.addColorStop(1,'rgba(0,0,0,1)');c.globalCompositeOperation='destination-out';c.fillStyle=e;c.fillRect(0,0,w,h);});
 beamTex.wrapS=beamTex.wrapT=T.ClampToEdgeWrapping;
 const beam=quad(root,new T.MeshBasicMaterial({map:beamTex,color:0xffd9a8,transparent:true,opacity:.5,blending:T.AdditiveBlending,depthWrite:false,side:T.DoubleSide,fog:true}),[-.85,.05,-2.3],[.85,.05,-2.3],[3.2,.05,-14],[-3.2,.05,-14]);beam.renderOrder=3;
 const cab=new T.PointLight(0xce9a64,2.1,4,1.55);cab.position.set(.10,1.03,-.95);root.add(cab);
 function apply(t,ride){wi.rotation.z=.10+1.38*Math.pow(.5-.5*Math.cos(t*4.8),1.34);lines.visible=ride;for(let i=0;i<n&&ride;i++){const [a,b,v]=seed[i], yy=.04+((b-t*(.14+v*.20))%.90+.90)%.90,xx=a+.011*Math.sin(t*2+i),l=.035+v*.044;st.set([xx,1+yy,-1.322+yy*.449,xx+.021,1+yy+l,-1.323+(yy+l)*.449],i*6);}gb.attributes.position.needsUpdate=true;}
 /* parked headlights read from the house (foyer window): two soft glows on the lamps */
 const lamps=[-1,1].map(x=>{const h=halo(root,gl,x*.652,.63,-2.3,1.1,.85);h.visible=false;return h;});
 return {root,head,cab,apply,body:carBody,wi,beam,lamps};
}
function storm(scene,max){
 const r=rng(765),g=new T.BufferGeometry(), N=Math.max(max,1800),p=new Float32Array(N*6),s=new Float32Array(N*2);
 for(let i=0;i<N;i++){const x=r()*50-25,y=r()*14,z=r()*74-22;p.set([x,y,z,x,y,z],i*6);s[i*2]=r()*.64+.3;s[i*2+1]=s[i*2]+1;}
 g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('streak',new T.BufferAttribute(s,1));
 const mat=new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{uTime:{value:0},uFlash:{value:0}},vertexShader:`attribute float streak; uniform float uTime; varying float dim; void main(){ float s = fract(streak); vec3 p=position; p.y=mod(p.y-uTime*(10.0+s*7.0), 14.0); p.x=mod(p.x+25.0+uTime*2.45,50.0)-25.0; p.z=mod(p.z+22.0+uTime*.83,74.0)-22.0; bool inRoof=(abs(p.x)<5.85&&p.z<2.85&&p.z>-12.65&&p.y<7.7)||(abs(p.x)<3.2&&p.z<-12.65&&p.z>-23.1&&p.y<3.35); p+=step(1.0,streak)*vec3(-.038,.22+s*.39,-.019); vec4 v=modelViewMatrix*vec4(p,1.0); dim= (inRoof ? 0.0 : 1.0) * smoothstep(.28,2.55,-v.z)* (1.0-smoothstep(14.0,43.0,-v.z)); gl_Position=projectionMatrix*v; }`,fragmentShader:`uniform float uFlash; varying float dim; void main(){gl_FragColor=vec4(.66,.78,.86,dim*(.24+uFlash*.15));}`});
 const lines=new T.LineSegments(g,mat);lines.frustumCulled=false;scene.add(lines);return {g,mat};
}
/* average baked vertex light over vertices that share a position, so dense cloth reads smooth, not faceted */
function smoothVertexLight(root){root.traverse(o=>{const g=o.geometry,c=g&&g.attributes.color,p=g&&g.attributes.position;if(!c||!p)return;
 const acc=new Map(),key=i=>`${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`;
 for(let i=0;i<p.count;i++){const k=key(i);let a=acc.get(k);if(!a)acc.set(k,a=[0,0,0,0]);a[0]+=c.getX(i);a[1]+=c.getY(i);a[2]+=c.getZ(i);a[3]++;}
 for(let i=0;i<p.count;i++){const a=acc.get(key(i));c.setXYZ(i,a[0]/a[3],a[1]/a[3],a[2]/a[3]);}c.needsUpdate=true;});}
/** per-frame story values main.js writes for the renderer (no allocations) */
function api_fx(){return {dim:1,shake:0,amp:0,speaker:'',w:null,lunge3d:false,torch:0,phoneOut:false,lighter:null,lantern:null,cold:0,tv:0,power:1,flick:1,bolt:0,her:null,eye:EYE,lean:0,stretch:0,speakerId:'',carry:'',crowT:-1,keyT:-1,winT:-1,runT:-1,rattleT:-1,dustT:-1,runnerModel:false,doorRoomY:0,enc:null,road:null,reflect:'',reflectT:0,reflTex:null,frostT:-1};}
/** LOW tier (2-3 GB phones, Mali-G52 / Adreno 610 class): render scale cap (CSS px per pixel), dynamic-resolution floor, 30 fps cap, rain streaks */
export const LOW={scale:1.0,floor:.62,fps30:true,rain:700};
export function makeWorld(parent,cfg,tier='light'){
 setTier(tier);
 const r=new T.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});r.domElement.className='tr-canvas';parent.append(r.domElement);initLoaders(r);
 r.outputColorSpace=T.SRGBColorSpace;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.01;
 const scene=new T.Scene(),sky=new T.Color(cfg.storm.sky),backdrop=sky.clone(),fog=new T.FogExp2(sky.clone(),cfg.storm.fog);scene.background=backdrop;scene.fog=fog;
 const camera=new T.PerspectiveCamera(cfg.walk.lens,1,.044,104);camera.rotation.order='YXZ';
 const clouds=tex(384,192,(c,w,h)=>{
  const rr=rng(126),d=c.createImageData(w,h),layers=[4,8,16,32,64].map(n=>({n,p:Array.from({length:n*n},rr)}));
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    let v=0;
    for(const [i,{n,p}] of layers.entries()){
      const ax=x*n/w,ay=y*n/h,ix=Math.floor(ax),iy=Math.floor(ay),a=ax-ix,b=ay-iy,fx=a*a*(3-2*a),fy=b*b*(3-2*b);
      const jx=(ix+1)%n,jy=(iy+1)%n,J=ix+iy*n;v+=T.MathUtils.lerp(T.MathUtils.lerp(p[J],p[jx+iy*n],fx),T.MathUtils.lerp(p[ix+jy*n],p[jx+jy*n],fx),fy)*(.53**i);
    }
    const k=(x+y*w)*4,t=Math.max(0,1-Math.abs(y-h*.49)/(h*.34)),q=216+Math.round((v-.80)*(46+50*t));d.data.set([q,q,q,255],k);
  }c.putImageData(d,0,0);
 });
 const vault=mesh(scene,new T.SphereGeometry(86,24,12),unlit(sky.clone(),{map:clouds,side:T.BackSide,fog:false,depthWrite:false}),0,0,4);vault.renderOrder=-90;
 const exterior=group(scene),houseGroup=group(scene),insideGroup=group(scene);
 /* When every Blender scene ships, skip the old procedural scenery entirely (it cost 1.5-3.6 s at boot) and
    keep only the small pieces the game still drives: pivots for doors/gate/Dad, lantern halos, windshield, rain. */
 /* v8: the living room + the room come from interior_living / interior_room (the v7 foyer/back room are only a dev fallback) */
 const full=['exterior','landscape_road','landscape_house','car','characters_dad','characters_car'].every(n=>AVAILABLE.has(n))&&(AVAILABLE.has('interior_living')||AVAILABLE.has('interior_foyer'))&&(AVAILABLE.has('interior_room')||AVAILABLE.has('interior_back'));
 const glow=glowTex(), m=full?{}:surfaces();
 const H=(p,x,y,z,sz,o=.65)=>halo(p,glow,x,y,z,sz,o);
 const yard=full?(H(scene,-2.86,3.48,14,1.08),{gateParts:[group(scene),group(scene)],shell:group(scene)}):landscape(exterior,m,glow);
 const house=full?(()=>{const dad=group(houseGroup),arm=group(dad);H(houseGroup,4.2,2.35,.46,1.1);H(houseGroup,1.23,4.6,.31,1.85,.36);H(houseGroup,-3.29,1.61,.37,1.85,.36);
   return {dad,arm,frontGlow:H(houseGroup,-1.07,2.24,.484,1.35),shell:group(houseGroup)};})():manor(houseGroup,m,glow);
 const inn=full?{front:group(),room:group(),sheet:group(insideGroup),apparition:group(insideGroup),shell:group(insideGroup),
   foyerGlow:H(insideGroup,-1.37,1.88,-3.25,1.19),hallGlow:H(insideGroup,-1.285,2.06,-6.21,1.08),roomGlow:H(insideGroup,-1.80,1.74,-9.46,.95)}:interior(insideGroup,m,glow);
 const car=carBuild(scene,m,glow,full), rain=storm(scene,cfg.storm.drops);
 houseGroup.add(inn.front);
 /* Blender-baked scenery streams in by zone; anything not baked yet falls back to the procedural doodle. */
 const baked={};
 const uploads=[];
 /* v8 zones (LAYOUT_V8 §1): new scenes when shipped, else the old foyer/back room stand in (the back room moved by BACK_DZ) */
 const has=n=>AVAILABLE.has(n),pickS=(a,b)=>has(a)?a:b,CASTS=V8_SCENES.filter(n=>n.startsWith('characters_'));
 const ZONES={road:['landscape_road','car','characters_car'],yard:['exterior','landscape_house','characters_dad','props'],living:[pickS('interior_living','interior_foyer'),'watcher','alka_props'],
  dining:['interior_dining_kitchen'],hall:['interior_hall_rooms'],room:[pickS('interior_room','interior_back')],roof:['rooftop'],cast:[...CASTS,'watcher'],fp:['hands_fp']};
 const actors={},props=makeProps(scene,glow);scene.add(camera);const housev8=makeHouse(scene,camera,glow),cast=makeCast(scene);
 const zones=makeZones(ZONES,
  (n,b)=>{baked[n]=b;console.info('[baked] loaded',n);
   /* spread GPU uploads over frames (big stalls on slow phones otherwise); compile shaders off the critical path */
   b.root.traverse(o=>{if(o.isMesh)for(const t of [o.material.map,o.material.lightMap])if(t&&!uploads.includes(t))uploads.push(t);});
   if(r.compileAsync)r.compileAsync(b.root,camera,scene).catch(()=>{});
   if(n==='exterior'){houseGroup.add(b.root);house.shell.visible=false;for(const g of yard.gateParts)g.visible=false;inn.front.visible=false;}
   else if(n.startsWith('interior_')&&!['interior_foyer','interior_back'].includes(n)||n==='rooftop'){insideGroup.add(b.root);housev8.attach(n,b);if(b.nodes.door_room)b.nodes.door_room.userData.v8=true;if(n==='interior_room'&&b.nodes.apparition)b.nodes.apparition.visible=false;}
   else if(n.startsWith('characters_')&&n!=='characters_car'&&n!=='characters_dad'&&cast.attach(n,b)){}
   else if(n==='hands_fp'){/* authored in camera space: the phone in your right hand, LED = torch origin */camera.add(b.root);housev8.setHand(b);}
   else if(n==='interior_foyer'||n==='interior_back'){insideGroup.add(b.root);if(n==='interior_back'){b.root.position.z=BACK_DZ;b.root.updateMatrixWorld(true);}if(n==='interior_foyer')inn.shell.visible=false;
     if(n==='interior_back'&&b.nodes.apparition)b.nodes.apparition.visible=false;
     if(n==='interior_back'&&b.nodes.sheet)smoothVertexLight(b.nodes.sheet);
     if(n==='interior_foyer'&&!b.sofaHalo)b.sofaHalo=halo(b.root,glow,2.30,1.765,-5.0,1.1,.42);}
   else if(n==='characters_dad'){cast.attach(n,b);house.dad.visible=false;}
   else if(n==='characters_car'){car.root.add(b.root);actors[n]=makeActor(b);}
   else if(n==='watcher'){scene.add(b.root);b.root.visible=false;actors[n]=makeActor(b);b.mats=[];b.root.traverse(o=>{if(o.isMesh&&!b.mats.includes(o.material))b.mats.push(o.material);});
     /* she has to read in the torch beam: a stronger response to the torch than the walls */
     for(const m of b.mats)if(m.userData.dyn)m.userData.dyn.uAlb.value*=2.2;}
   else if(n==='props'){scene.add(b.root);b.root.updateMatrixWorld(true);
     /* indoor props live with the house interior (hidden with it); the rest stays with the yard */
     b.moved=[];for(const c of [...b.root.children]){c.getWorldPosition(wpos);if(wpos.z<-.5){insideGroup.attach(c);b.moved.push(c);}}
     props.attach(b);}
   else if(n==='alka_props'){scene.add(b.root);b.root.updateMatrixWorld(true);b.moved=[];for(const c of [...b.root.children]){c.getWorldPosition(wpos);if(wpos.z<-.5){insideGroup.attach(c);b.moved.push(c);}}props.attachAlka(b);}
   else if(n==='car'){car.root.add(b.root);car.body.visible=false;car.wi.visible=false;}
   else if(n==='landscape_road'||n==='landscape_house'){exterior.add(b.root);if(AVAILABLE.has('landscape_road')&&AVAILABLE.has('landscape_house'))yard.shell.visible=false;}
   else scene.add(b.root);
  },
  (n,rb)=>{delete baked[n];/* drop its textures from the upload queue: initTexture() on a texture disposed with the zone re-creates a GL texture nothing frees (HD tablet: +~70 per chapter-select pass when frames were slow) */
   if(rb&&rb.root&&uploads.length)rb.root.traverse(o=>{if(o.isMesh)for(const t of [o.material.map,o.material.lightMap]){const i=t?uploads.indexOf(t):-1;if(i>=0)uploads.splice(i,1);}});
   housev8.release(n);if(n==='hands_fp')housev8.setHand(null);cast.release(n,rb);if(actors[n]){actors[n].dispose();delete actors[n];}if(n==='alka_props')props.releaseAlka();if((n==='props'||n==='alka_props')&&rb&&rb.moved){if(n==='props')props.release();if(rb&&rb.moved)for(const c of rb.moved){c.removeFromParent();c.traverse(o=>{if(o.isMesh){o.geometry.dispose();o.material.dispose();}});}}
   if(n==='exterior'){house.shell.visible=true;}
  });
 const hemi=new T.HemisphereLight(0xd1e2f7,0x7f756d,.77);scene.add(hemi);
 const moon=new T.DirectionalLight(0x9fb9e1,1.05);moon.position.set(-6,12,8);scene.add(moon);
 const pt=(c,i,d,x,y,z)=>{const l=new T.PointLight(c,i,d,1.75);l.position.set(x,y,z);scene.add(l);return l;};
 const warm=pt(0xffbf7b,18,8,-1.15,2.1,.68),porch=pt(0xe9a56c,9,6,4.1,2.4,.85),foyer=pt(0xf9bc7a,12.5,6.2,-1.34,1.88,-2.92),hall=pt(0xffb370,9.2,4.8,-1.19,1.97,-6.17),room=pt(0xdfab74,8.5,5.1,-1.67,1.76,-9.6),fill=pt(0xc0ccd9,1.7,4,0,1,0);
 let slowHD=0,lockQ=false,budget=1.35,lastFrame=0,mean=16.7,slowFrames=0;
 /* HD only: soft bloom around lamps/windows, rendered through an MSAA target */
 let composer=null,envTex=null;
 function setupTier(){
  if(composer){composer.dispose();composer=null;}
  if(TIER==='hd'){envTex=envTex||nightEnvironment(r);scene.environment=envTex;
   const rt=new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType,samples:4});composer=new EffectComposer(r,rt);composer.addPass(new RenderPass(scene,camera));
   composer.addPass(new UnrealBloomPass(new T.Vector2(256,256),.22,.35,.92));composer.addPass(new OutputPass());}
  else scene.environment=null;
  size();}
 function size(){const w=parent.clientWidth||innerWidth,h=parent.clientHeight||innerHeight;camera.aspect=w/h;camera.fov=w>h?Math.max(50,2*T.MathUtils.radToDeg(Math.atan(Math.tan(T.MathUtils.degToRad(45))*h/w))):cfg.walk.lens;camera.updateProjectionMatrix();const pr=Math.min(window.devicePixelRatio||1,TIER==='low'?LOW.scale:cfg.storm.pixel,budget);r.setPixelRatio(pr);r.setSize(w,h,false);if(composer){composer.setPixelRatio(pr);composer.setSize(w,h);}}
 size();addEventListener('resize',size);cfg.on('walk.lens',size);cfg.on('storm.pixel',size);
 let isCar=false,light=0;
 const flashTint=new T.Color(0x72869b),offset=new T.Vector3();
 /* chapter 0 by day: grey monsoon afternoon until the time-skip card (8:30 PM), then the night (STORY_V8 ch0) */
 const daySky=new T.Color(0x8a969c),DAY={sky:[.62,.66,.68],keep:.40,cabin:.30,vc:[3.4,3.3,3.0],vcCabin:.55};let day=0;
 const fx=api_fx();
 function draw(s,yaw,pitch,bob,brightness){
  /* LOW: 30 fps cap (steadier frame pacing, less heat on cheap SoCs); a forced frame (harness/pause redraw) still draws */
  if(TIER==='low'&&LOW.fps30&&performance.now()-lastFrame<24&&!api.forceDraw)return false;
  const frame=performance.now(), gap=frame-lastFrame;lastFrame=frame;const dt=Math.min(.1,Math.max(0,gap)/1000);
  for(let i=0;i<2&&uploads.length;i++)r.initTexture(uploads.shift());
  if(!lockQ&&gap>5&&gap<370){mean+=(gap-mean)*.075;const floor=TIER==='low'?LOW.floor:.76;if(mean>39&&budget>floor&&++slowFrames>21){budget=Math.max(floor,Math.min(budget,TIER==='low'?LOW.scale:9)-.12);slowFrames=0;size();}else if(mean<30)slowFrames=0;
   /* HD (LIGHT) still too slow at the lowest resolution for ~6 s: tell the game to drop to LIGHT (LOW) */
   if(TIER!=='low'&&budget<=.76&&mean>45){if((slowHD+=gap)>6000&&api.onTooSlow){slowHD=0;api.onTooSlow();}}else slowHD=0;}
  const age=s.age, rev=s.phase==='reveal'?s.t:s.phase==='done'?5.2:0;
  isCar=['ride','parked'].includes(s.phase);let f=isCar?T.MathUtils.clamp(s.phase==='ride'?s.t/(s.rideLen||cfg.story.drive):1,0,1):1;
  const cc=14.45+35*(1-f*f*(3-2*f));car.root.position.set(isCar?Math.sin(f*11)*.53*(1-f):2.87,0,cc+.5);car.root.rotation.y=isCar?Math.cos(f*11)*.085*(1-f):.31;
  /* daylight strength: full at the start of the drive, a little duskier toward the skip; night once the skip card is up */
  day=s.phase==='ride'&&(!s.skipAt||s.t<s.skipAt+.9)?1-.3*T.MathUtils.clamp(s.t/(s.skipAt||60),0,1):0;
  {const ry=car.root.rotation.y;DYN.uDay.value.set(DAY.sky[0],DAY.sky[1],DAY.sky[2],day);DYN.uDayK.value.set(DAY.keep,DAY.cabin);DYN.uDayVc.value.set(DAY.vc[0],DAY.vc[1],DAY.vc[2],DAY.vcCabin);
   DYN.uCar.value.set(car.root.position.x,car.root.position.z,Math.cos(ry),Math.sin(ry));}
  car.root.visible=s.z>-5.40;car.cab.intensity=isCar?2.0:0;car.beam.material.opacity=isCar?.5*(1-.65*day):.16;car.head.intensity=isCar?196:17;car.apply(age,isCar);
  const indoor=s.z<-.19&&!isCar;
  const cycle=((age+4.9)%(s.ch>=4&&s.ch<=6?7.3:11.4));light=(cycle<.36?Math.sin(cycle/.36*Math.PI)*(.82+.18*Math.sin(cycle*85)):(cycle>.48&&cycle<.67?Math.sin((cycle-.48)/.19*Math.PI)*.43:0))*cfg.storm.flash;
  if(s.ch===0||s.ch===1&&s.phase!=='walk'&&s.phase!=='door'&&s.phase!=='enter'&&s.phase!=='gate')light*=.4;if(fx.bolt>0)light=Math.max(light,fx.bolt*cfg.storm.flash);
  const lift=rev>0&&rev<2.4?Math.min(.22,rev*.16)*Math.sin(rev*45):0;
  const sh=fx.shake>0?fx.shake:0,shx=sh*(Math.sin(frame*.091)+Math.sin(frame*.137))*.5,shy=sh*(Math.sin(frame*.113)+Math.sin(frame*.071))*.5;
  if(isCar){camera.position.set(car.root.position.x-.055,1.58+(s.phase==='ride'?Math.sin(age*15)*.010:0),cc+1.28);camera.rotation.set(pitch-.035+shy,yaw+car.root.rotation.y+shx,car.root.rotation.y*.03);}
  else {const push=rev?T.MathUtils.smoothstep(rev,0,1.45)*Math.min(.59,Math.max(0,s.z+11.13)) :0;camera.position.set(s.x-Math.sin(yaw)*push,(s.y||0)+fx.eye+bob+(s.z<2.62&&s.z>-.2?.07:0)+lift*.036,s.z-Math.cos(yaw)*push);camera.rotation.set(pitch+lift*.09+Math.sin(age*.93)*.0035+shy,yaw+lift*.09+Math.sin(age*.61)*.003+shx,lift*.10+bob*.09+shx*.5+fx.lean);}
  {const base=camera.userData.fov0||(camera.userData.fov0=camera.fov),want=base*(1+fx.stretch*.32);if(Math.abs(camera.fov-want)>.05){camera.fov=want;camera.updateProjectionMatrix();}}
  camera.updateMatrixWorld();
  fog.color.copy(sky.set(cfg.storm.sky)).lerp(daySky,day).lerp(flashTint,Math.min(.55,light*.23));backdrop.copy(fog.color);vault.material.color.copy(fog.color);vault.rotation.y=age*.010;fog.density=indoor?cfg.storm.fog*.72:cfg.storm.fog;
  insideGroup.visible=!isCar&&(s.entered||s.z<4.5||s.ch>=2);{/* deep inside (no see-through windows) the yard and the landscape are skipped: fewer draw calls */const out=isCar||s.z>-5.6||(s.y||0)>1.2;exterior.visible=houseGroup.visible=out;for(const n of ['exterior','landscape_house','landscape_road'])if(baked[n])baked[n].root.visible=out;vault.visible=true;}
  /* power: ON/OFF scenes swap their lighting, everything else darkens; a flicker multiplies; lightning shows through */
  if(api.power!==fx.power){api.power=fx.power;setPower(fx.power>0);}DYN.uPow.value=fx.power*fx.flick;DYN.uFlashD.value=fx.power?0:Math.max(light*.32*(indoor?.7:1),fx.bolt*.85);/* a forced bolt (the bed lean) really lights the room */
  moon.intensity=(indoor?.27:1.0)+light*(indoor?.25:1.28);hemi.intensity=(indoor?.38:.77)+light*(indoor?.11:.34);moon.color.set(indoor?0x77929d:0xa8c2e5);
  warm.intensity=17.4+Math.sin(age*12.6)*.42;porch.intensity=indoor?1.5:8.2;
  const dim=fx.dim;foyer.intensity=(s.entered?13:1.2)*(1+Math.sin(age*14)*.035)*dim;hall.intensity=(s.photo?8.2:3.35)*dim;room.intensity=(s.roomOpen?(rev>1.35&&rev<3.3?3.2+3.4*Math.abs(Math.cos(rev*19)):8.1):.60)*dim;
  fill.position.copy(camera.position).addScaledVector(new T.Vector3(Math.sin(yaw),-.11,Math.cos(yaw)),.36);fill.intensity=indoor?2.3:0;
  const lit=s.ch===1&&!s.frontOpen?0:fx.power*fx.flick;house.frontGlow.material.opacity=(.60+Math.sin(age*15.6)*.04)*lit;for(const c of houseGroup.children)if(c.isSprite&&c!==house.frontGlow)c.material.opacity=.36*lit;inn.foyerGlow.material.opacity=.58*dim*fx.power*fx.flick;inn.hallGlow.visible=inn.roomGlow.visible=false;
  for(const n in baked)if(baked[n].sofaHalo)baked[n].sofaHalo.material.opacity=.42*dim*fx.power*fx.flick;
  const kf=Math.min(1,Math.max(gap,1)/16.7),k14=1-Math.pow(.86,kf),k10=1-Math.pow(.9,kf);
  yard.gateParts.forEach((o,i)=>{const dest=s.gateOpen?(i===0?1:-1)*1.45:0;o.rotation.y=T.MathUtils.lerp(o.rotation.y,dest,k14);});
  inn.front.rotation.y=T.MathUtils.lerp(inn.front.rotation.y,s.frontOpen?1.50:0,s.slammed&&!s.frontOpen?1-Math.pow(.55,kf):k10);inn.room.rotation.y=T.MathUtils.lerp(inn.room.rotation.y,s.roomOpen?1.35:s.roomAjar?.12:0,s.roomSlam?1-Math.pow(.5,kf):k10);
  house.dad.visible=false;
  inn.sheet.visible=rev<.95;inn.sheet.position.y=rev>0?-rev*1.15:0;inn.sheet.rotation.x=rev>0?-rev*.72:0;
  inn.apparition.visible=rev>1.06&&rev<3.9;inn.apparition.position.x=rev>0?Math.sin(rev*77)*.009:0;
  rain.g.setDrawRange(0,2*(TIER==='low'?Math.min(LOW.rain,cfg.storm.drops):cfg.storm.drops));rain.mat.uniforms.uTime.value=age;rain.mat.uniforms.uFlash.value=light;
  /* once the front door is open the outside stays visible through it, so everything stays resident */
  {const inside=s.z<-.2&&!isCar,deep=s.z<-9||s.lvl===1;if(s.z>-5)api.nearFront=true;else if(s.z<-9)api.nearFront=false;
   /* zones only grow during a run (v6 BUG #1/#2: dropping the road re-downloaded it at every doorway crossing) — except at
     midnight: the front door stays shut, so the road + car are released (HD memory) */
   const now=isCar?['road','yard','cast']:!inside?['road','yard','living','cast','fp',...(s.gateOpen?['dining','hall','room']:[])]:['road','yard','living','dining','hall','room','cast',...(s.ch>=5||deep?['roof']:[]),'fp'];
   /* the interior starts streaming once the gate is open (the walk up the path hides the HD decode; at the doorway it showed the beige placeholder hall) */
   /* sticky for the run: crossing z=-9 or stepping onto the porch never drops (and re-decodes) a scene, the hands stay */
   for(const z of now)stickyZones.add(z);if(s.ch>=5)stickyZones.delete('road');
   const want=[...stickyZones];zones.want(want);api.zonesWanted=want;}
  /* room culling for the big interior scenes (no occlusion culling on phones): only what can be seen from your room */
  {const rm=isCar?'out':roomAt(s.x,s.z,s.lvl)||(s.z>-.2?'out':s.lvl===1?'roof':'hall'),door=s.roomOpen||s.roomAjar;
   const SEE={out:['interior_living','interior_foyer','interior_hall_rooms'],living:['interior_living','interior_foyer','interior_hall_rooms'],
    hall:['interior_living','interior_foyer','interior_hall_rooms','interior_dining_kitchen',...(door||s.z<-13?['interior_room','interior_back']:[])],
    kitchen:['interior_dining_kitchen','interior_hall_rooms','interior_living','interior_foyer'],storage:['interior_dining_kitchen','interior_hall_rooms'],
    guest:['interior_hall_rooms'],cousin2:['interior_hall_rooms'],parents:['interior_hall_rooms'],stairs:['interior_hall_rooms','rooftop','interior_dining_kitchen'],
    room:['interior_room','interior_back','interior_hall_rooms'],roof:['rooftop','interior_hall_rooms']}[rm]||[];
   for(const n of ['interior_living','interior_foyer','interior_hall_rooms','interior_dining_kitchen','interior_room','interior_back','rooftop'])if(baked[n])baked[n].root.visible=SEE.includes(n)||(n==='interior_hall_rooms');
   api.room=rm;
   /* and the family: nobody is drawn in a room you can't see into */
   const RS={out:['out','living'],living:['living','hall','out'],hall:['hall','living','kitchen','guest','cousin2','parents','stairs','room'],kitchen:['kitchen','hall','living','storage'],storage:['storage','kitchen','hall'],
    guest:['guest','hall'],cousin2:['cousin2','hall'],parents:['parents','hall'],stairs:['stairs','hall','roof'],room:['room','hall'],roof:['roof','stairs']}[rm]||null;
   api.roomSees=RS;}
  const ex=baked.exterior;
  if(ex){const gl=ex.nodes.gate_l,gr=ex.nodes.gate_r,df=ex.nodes.door_front;
   if(gl)gl.rotation.y=yard.gateParts[0].rotation.y;if(gr)gr.rotation.y=yard.gateParts[1].rotation.y;if(df)df.rotation.y=inn.front.rotation.y;}
  const bf=baked.interior_living||baked.interior_foyer;if(bf&&bf.nodes.jhoola)bf.nodes.jhoola.rotation.x=Math.sin(age*.9)*.035+Math.sin(age*.37)*.02;
  {const v=baked.interior_room,dr=v&&v.nodes.door_room;if(dr&&dr.userData.rest===undefined)dr.userData.rest=dr.rotation.y;if(dr)dr.rotation.y=dr.userData.rest+inn.room.rotation.y+(fx.doorT>=0&&fx.doorT<3?Math.sin(fx.doorT/3*Math.PI)*.12:0);}
  const bb=baked.interior_back;
  if(bb){const n=bb.nodes;inn.room.visible=inn.sheet.visible=inn.apparition.visible=false;
   if(n.door_room)n.door_room.rotation.y=inn.room.rotation.y+(fx.doorT>=0&&fx.doorT<3?Math.sin(fx.doorT/3*Math.PI)*.12:0);
   if(n.sheet){n.sheet.visible=rev<.7;n.sheet.position.y=rev>0?-rev*.55:0;n.sheet.position.z=-11.45+(rev>0?rev*.7:0);n.sheet.rotation.x=rev>0?-rev*.35:0;}
   if(n.apparition){n.apparition.visible=rev>1.06&&rev<3.9;n.apparition.position.x=rev>0?Math.sin(rev*77)*.009:0;}}
  /* the family in the car: Mum and Dad (driver) talk during the drive; after parking the car is empty */
  const bcc=baked.characters_car,acc=actors.characters_car,amp=fx.amp,spk=fx.speaker;
  /* Mum waits in the car until the front door slams; Dad sits back behind the wheel once he's walked back */
  const mumIn=isCar,dadIn=isCar;
  for(const l of car.lamps)l.visible=!isCar;
  if(bcc){const dr=bcc.nodes.driver,mu=bcc.nodes.mum;if(dr)dr.visible=dadIn;if(mu)mu.visible=mumIn;
   if(acc&&(mumIn||dadIn)){if(!acc.play(spk==='DAD'?'driver_talk':'driver_drive'))acc.play('driver_drive');if(!acc.play(spk==='MUM'?'mum_talk':'mum_idle'))acc.play('mum_idle');
    if(!acc.mixer){/* no clips: tiny procedural life — Mum turns to the driver while talking, Dad steers */
     if(mu){mu.rotation.y=(spk==='MUM'?-.22*Math.min(1,amp*3+.4):0)+Math.sin(age*.7)*.015;}if(dr){dr.rotation.y=Math.sin(age*.9)*.02+(spk==='DAD'?.06:0);}}
    talk[0][0]=mu;talk[0][1]=spk==='MUM'?amp:0;talk[1][0]=dr;talk[1][1]=spk==='DAD'?amp:0;acc.update(dt,talk);}}
  const bc=baked.car;if(bc&&bc.nodes.wiper)bc.nodes.wiper.rotation.z=car.wi.rotation.z;
  /* the v8 cast (placeholders or characters_*.glb), Cousin + Sister in the back seat during the drive */
  housev8.apply(s,fx,dt,age);cast.apply(dt,age,fx.speakerId,fx.amp,car.root);
  {const bc=baked.characters_car,ac=actors.characters_car;if(isCar&&bc)for(const id of ['cousin','sister']){const n=bc.nodes[id];if(!n)continue;n.visible=true;const g=cast.nodeOf(id);if(g&&cast.state[id].car)g.visible=false;if(ac&&!ac.play(fx.speakerId===id?`${id}_talk`:`${id}_idle`))ac.play(`${id}_idle`);}
   else if(bc)for(const id of ['cousin','sister'])if(bc.nodes[id])bc.nodes[id].visible=false;}
  {const RS=api.roomSees;if(RS)for(const id of CAST_IDS){const c=cast.state[id];if(!c.vis||c.car)continue;const where=roomAt(c.x,c.z,(c.y||0)>2?1:0)||(c.z>-.2?'out':'hall');if(!RS.includes(where)){const g=cast.nodeOf(id);if(g)g.visible=false;}}}
  /* the Watcher: Hunts (warn/pass/caught via watcher.js), encounters (fx.enc) and scripted appearances (fx.her:
     the bed lean, the end of the hall, the room, the chase). Fallback clips + procedural "wrong" limbs until the v8 clips ship. */
  {const w=fx.w,bw=baked.watcher,aw=actors.watcher,wr=bw&&(bw.nodes.watcher||bw.root),fig=props.fig;
   const show=!!w&&(w.state==='warn'||w.state==='pass'||(w.state==='caught'&&fx.lunge3d));
   const her=!show&&fx.her&&fx.her.vis?fx.her:null,en=fx.enc,encOn=!show&&!her&&!!en&&en.vis,src=her||(encOn?en:null);
   const obj=wr||fig;if(wr)fig.visible=false;const vis=show||!!src;if(bw)bw.root.visible=vis;else fig.visible=vis;fx.herClip='';
   if(vis&&wr){wr.rotation.order='YXZ';}
   if(src){const an=src.anim||'stand';let x=src.x,y=src.y||0,z=src.z;
    const face=Math.atan2(-(camera.position.x-x),-(camera.position.z-z)),own=['glimpse','peek','crawl','drag','reach','run','snap','turn','wall'].includes(an);let yw=own?src.yaw:face;
    const CL={glimpse:['watcher_glimpse_walk','watcher_walk'],drag:['watcher_floor_drag','watcher_crouch'],stand:['watcher_stand','watcher_idle'],crouch:['watcher_crouch','watcher_idle'],peek:['watcher_peek','watcher_idle'],turn:['watcher_turn_away','watcher_idle'],
     face:['watcher_face_close','watcher_lunge','watcher_stand'],crawl:['watcher_ceiling_crawl','watcher_crouch'],snap:['watcher_ceiling_crawl','watcher_crouch'],reach:['watcher_reach','watcher_stand'],lean:['watcher_face_close','watcher_lunge','watcher_stand'],
     run:['watcher_chase_run','watcher_walk'],lunge:['watcher_lunge'],wall:['watcher_wall_crawl','watcher_crouch'],idle:['watcher_idle']}[an]||['watcher_idle'];
    let clip='';if(aw)for(const c of CL)if(aw.has(c)){clip=c;break;}const native=clip===CL[0];fx.herClip=clip;
    const ceiling=an==='crawl'||an==='snap'||(an==='wall');
    obj.position.set(x,ceiling&&!native?y:ceiling?y:y,z);obj.rotation.set(0,yw,0);
    if(ceiling&&!native){obj.rotation.z=Math.PI;}/* belly to the ceiling: the crouch, upside down */
    if(an==='lean'&&!native)obj.rotation.x=-(src.lean??.85);
    if(an==='drag'&&!native)obj.position.y-=.25;
    if(an==='peek'&&!(aw&&aw.has('watcher_peek'))){const k=src.t<1.15?src.t/1.15:src.t<2.15?1:Math.max(0,1-(src.t-2.15)/.25);obj.position.x+=-Math.cos(yw)*.34*k;obj.position.z+=Math.sin(yw)*.34*k;}
    if(an==='turn'){const m=Math.max(0,src.t-src.tt-.95)*.67;obj.position.x+=Math.sin(yw)*m;obj.position.z+=Math.cos(yw)*m;}
    if(wr&&aw){if(clip)aw.play(clip,an==='face'?0:.12);const A=aw.actions;
     /* her face close-up without its own clip: the lunge, frozen where her face is clearest (hair parted) */
     if((an==='face'||an==='lean')&&clip==='watcher_lunge'){A.watcher_lunge.time=.42;A.watcher_lunge.paused=true;}else if(A.watcher_lunge&&A.watcher_lunge.paused)A.watcher_lunge.paused=false;
     if(A.watcher_glimpse_walk)A.watcher_glimpse_walk.timeScale=2.2/1.6;if(A.watcher_walk)A.watcher_walk.timeScale=an==='run'?3.4:an==='glimpse'?3.2:1;if(A.watcher_crouch)A.watcher_crouch.timeScale=ceiling?2.4:1;
     /* native locomotion clips are authored at watcher.json speeds (in place): match her real speed */
     if(A.watcher_chase_run)A.watcher_chase_run.timeScale=3.55/3.2;if(A.watcher_ceiling_crawl)A.watcher_ceiling_crawl.timeScale=Math.min(3,(src.phase==='flee'?4.2:1.25)/.55);if(A.watcher_floor_drag)A.watcher_floor_drag.timeScale=(src.speed||.9)/.45;
     talk[0][0]=null;talk[1][0]=null;aw.update(dt,talk);
     /* face close: whatever the clip does, her face right in front of the lens */
     /* the bed lean: she hangs face-down over you; her face fills the middle of the view ~0.4 m from your eyes, the rest of her
        (shoulders, gown, hair) falls away behind it, so no limbs cross the lens */
     if(an==='lean'){camera.getWorldDirection(wdir);wup.set(0,1,0).applyQuaternion(camera.quaternion);wx.crossVectors(wup,wdir).normalize();wbasis.makeBasis(wx,wup,wdir);wr.quaternion.setFromRotationMatrix(wbasis);
      const hd=aw.rigOf(wr).head;if(hd){wr.updateMatrixWorld(true);hd.getWorldPosition(wpos);wgoal.copy(camera.position).addScaledVector(wdir,src.dist||.42).addScaledVector(wup,-.03);wr.position.add(wgoal.sub(wpos));}}
     if(an==='face'||an==='lunge'){const hd=aw.rigOf(wr).head;if(hd){wr.updateMatrixWorld(true);hd.getWorldPosition(wpos);camera.getWorldDirection(wdir);wgoal.copy(camera.position).addScaledVector(wdir,src.dist||.42);wgoal.y+=.02;wr.position.add(wgoal.sub(wpos));}}
     wrongLimbs(aw,wr,an,src,age,native);}
    else if(!wr){obj.rotation.set(0,Math.atan2(camera.position.x-x,camera.position.z-z),ceiling?Math.PI:0);}}
   if(show){
    if(w.state==='caught'){const t=Math.min(1,w.t/1),dist=1.5-1.2*t*t;camera.getWorldDirection(wdir);obj.position.copy(camera.position).addScaledVector(wdir,dist);obj.position.y-=1.58;obj.rotation.set(0,Math.atan2(camera.position.x-obj.position.x,camera.position.z-obj.position.z)+(wr?Math.PI:0),0);
     if(aw){const L=aw.actions.watcher_lunge;if(L&&L.paused){L.paused=false;L.time=0;}aw.play('watcher_lunge',.08);}}
    else{obj.position.set(w.x,fx.wy||0,w.z);
     if(wr){obj.rotation.set(0,w.yaw,0);if(aw){aw.play(w.state==='pass'||w.walking?'watcher_walk':'watcher_idle',.4);const wk=aw.actions.watcher_walk;if(wk)wk.timeScale=Math.min(2.6,Math.max(.6,(Math.hypot(w.mx-w.ax,w.mz-w.az)+Math.hypot(w.bx-w.mx,w.bz-w.mz))/3.5/.36));}}
     else{obj.rotation.set(0,Math.atan2(camera.position.x-w.x,camera.position.z-w.z),Math.sin(age*1.3)*.03);fig.position.y=w.state==='warn'?Math.sin(age*.8)*.01:0;}}
    if(aw){talk[0][0]=null;talk[1][0]=null;aw.update(dt,talk);if(w.state!=='caught')wrongLimbs(aw,wr,'hunt',w,age,false);}
    if(w.state==='caught'&&wr){const hd=aw&&aw.rigOf(wr).head;if(hd){const t=Math.min(1,w.t/1),d=Math.max(.45,1.15-3.5*t*t);wr.updateMatrixWorld(true);hd.getWorldPosition(wpos);
      camera.getWorldDirection(wdir);wgoal.copy(camera.position).addScaledVector(wdir,d);wgoal.y+=.03;wr.position.add(wgoal.sub(wpos));}}}
   if(!bw)props.figMat.opacity=1;
   /* her face close-ups (face, lunge) are always readable: the darkness doesn't swallow her when she's right at the lens */
   if(bw&&bw.mats){const close=(show&&w.state==='caught')||(src&&(src.anim==='face'||src.anim==='lunge'||src.anim==='lean')),key=close?1.15:src&&src.key||0;for(const m of bw.mats)if(m.userData.dyn){m.userData.dyn.uNoOff.value=key?1:0;m.userData.dyn.uKey.value=key;}}}
  /* reflections in the black TV screen / the guest window (props.js does the photo glass) */
  for(const [k,m] of Object.entries(reflQ)){m.visible=fx.reflect===k;if(m.visible){m.material.opacity=Math.min(.55,(fx.reflectT||0)*1.4);if(fx.reflTex&&m.material.map!==fx.reflTex){m.material.map=fx.reflTex;m.material.needsUpdate=true;}}}
  /* her figure for glass reflections: rendered once from the real model (falls back to the painted stand-in) */
  if(fx.reflect&&!reflRT&&baked.watcher)reflTexture();fx.reflTex=reflRT?reflRT.texture:null;
  /* Alka's shawl: the foyer's own static shawl only stands in when alka_props isn't loaded; the rail shawl rides the jhoola */
  {const bf=baked.interior_foyer,ba=baked.alka_props;if(bf&&bf.nodes.shawl)bf.nodes.shawl.visible=!ba&&!!s.a&&s.a.shawl==='chair';
   if(ba&&bf&&bf.nodes.jhoola){const sr=ba.nodes.alka_shawl_rail;if(sr&&sr.parent!==bf.nodes.jhoola)bf.nodes.jhoola.attach(sr);}}
  props.applyAlka(s,fx,camera,dt,age);
  fx.doorRoomY=(baked.interior_room||baked.interior_back)?inn.room.rotation.y:0;props.apply(s,fx,camera,dt,age);
  /* ceiling dust: a burst of falling specks just in front of you (no allocations: one Points buffer) */
  if(fx.dustT>=0&&fx.dustT<2.2){if(!dust.visible){dust.visible=true;dust.position.set(s.x-Math.sin(yaw)*.9,0,s.z-Math.cos(yaw)*.9);}
   const P=dust.geometry.attributes.position,a=P.array;for(let i=0;i<DUSTN;i++){const sd=dustSeed[i],tt=Math.max(0,fx.dustT-sd*.5);a[i*3]=(sd*7.3%1-.5)*1.2+Math.sin(tt*3+i)*.04;a[i*3+1]=2.85-tt*tt*(.9+sd*.8)-tt*.2;a[i*3+2]=((sd*13.1)%1-.5)*1.2;}P.needsUpdate=true;dust.material.opacity=Math.min(1,(2.2-fx.dustT)*1.2)*.85;}
  else dust.visible=false;
  if(baked.props)baked.props.root.visible=(s.phase!=='ride'||s.t>(s.rideLen||14)-5);
  /* the baked lightmaps already contain all lighting: real-time lights only add a hint of normal-map relief in HD */
  {const k=TIER==='hd'?.12:0;for(const l of [hemi,moon,warm,porch,foyer,hall,room,fill,car.head,car.cab])l.intensity*=k;}
  LOOK.flash=light;LOOK.dim=dim;applyLook(indoor);
  /* the lunge: a cold key light on her (brightened vertex light) so the face reads even in the dark corridor */
  {const bw=baked.watcher,w=fx.w;if(bw&&bw.mats&&w&&w.state==='caught'&&fx.lunge3d){const k=1+1.1*Math.min(1,w.t/.35);for(const m of bw.mats){m.color.multiplyScalar(k);m.color.b*=1.08;}}}RAIN.time.value=age;RAIN.flash.value=light;
  r.toneMappingExposure=.74+brightness*.63;
  if(composer)composer.render();else r.render(scene,camera);
 }
 function reset(){for(const o of [...yard.gateParts,inn.front,inn.room])o.rotation.y=0;housev8.reset();stickyZones.clear();}
 const stickyZones=new Set();
 const DUSTN=70,dustSeed=Array.from({length:DUSTN},(_,i)=>((i*0.6180339)%1)),dust=new T.Points(new T.BufferGeometry().setAttribute('position',new T.BufferAttribute(new Float32Array(DUSTN*3),3)),new T.PointsMaterial({color:0xcfc2a8,size:.018,transparent:true,depthWrite:false,fog:true}));dust.frustumCulled=false;dust.visible=false;scene.add(dust);
 let reflRT=null;
 function reflTexture(){const bw=baked.watcher,aw=actors.watcher;if(!bw)return;try{
  reflRT=new T.WebGLRenderTarget(128,256);const tmp=new T.Scene(),cam=new T.PerspectiveCamera(30,.5,.1,20),par=bw.root.parent,vis=bw.root.visible;
  cam.position.set(0,1.0,-4.6);cam.lookAt(0,.98,0);tmp.add(bw.root);bw.root.visible=true;const wr=bw.nodes.watcher||bw.root,p0=wr.position.clone(),r0=wr.rotation.clone();wr.position.set(0,0,0);wr.rotation.set(0,0,0);
  if(aw){aw.play('watcher_stand')||aw.play('watcher_idle');aw.update(.5,[[null,0],[null,0]]);}tmp.updateMatrixWorld(true);
  const cc=r.getClearColor(new T.Color()),ca=r.getClearAlpha();r.setRenderTarget(reflRT);r.setClearColor(0,0);r.clear();r.render(tmp,cam);r.setRenderTarget(null);r.setClearColor(cc,ca);
  wr.position.copy(p0);wr.rotation.copy(r0);par.add(bw.root);bw.root.visible=vis;}catch(e){console.warn('reflection texture',String(e));reflRT=null;}}
 const talk=[[null,0],[null,0]],wup=new T.Vector3(),wx=new T.Vector3(),wbasis=new T.Matrix4(),wdir=new T.Vector3(),wpos=new T.Vector3(),wgoal=new T.Vector3();
 const reflQ={};for(const m of MIRRORS){if(m[5]==='photo')continue;const pl=new T.Mesh(new T.PlaneGeometry(m[5]==='tv'?.32:.6,m[5]==='tv'?.42:1.2),new T.MeshBasicMaterial({map:props.figMat.map,transparent:true,opacity:0,depthWrite:false,fog:true,color:0xbfc6c6}));
  pl.position.set(m[0]+m[3]*.012,m[1],m[2]+m[4]*.012);pl.rotation.y=Math.atan2(m[3],m[4]);pl.visible=false;pl.renderOrder=4;scene.add(pl);reflQ[m[5]]=pl;}
 /* her limbs move wrong: the head turned too far / snapping, arms twitching, neck bent — layered on any clip */
 const wrongRig=new Map();
 function wrongLimbs(aw,wr,an,src,age,native){if(!aw||!wr)return;let r=wrongRig.get(wr);if(!r){r={};wr.traverse(o=>{if(!o.isBone)return;const n=o.name.toLowerCase();if(!r.head&&/(^|[_.:])head$/.test(n))r.head=o;if(!r.neck&&/neck/.test(n))r.neck=o;
    if(!r.armL&&/(upper_?arm|upperarm01)[._]?l/.test(n))r.armL=o;if(!r.armR&&/(upper_?arm|upperarm01)[._]?r/.test(n))r.armR=o;});wrongRig.set(wr,r);}
  const tw=(b,x,y,z)=>{if(!b)return;b.rotation.x+=x;b.rotation.y+=y;b.rotation.z+=z;};
  const jerk=Math.sin(age*31)*Math.max(0,Math.sin(age*2.3))*.35;
  if(an==='snap'){const k=Math.min(1,((src.t||0)-(src.tt||0))/.12);tw(r.head,0,Math.PI*.92*k,0);tw(r.neck,.3*k,0,.4*k);}
  else if(an==='crawl'&&!native){tw(r.head,-.6,Math.PI*.85,0);tw(r.armL,jerk,0,jerk*.6);tw(r.armR,-jerk,0,-jerk*.6);}
  else if(an==='reach'&&!native){tw(r.armR,-1.45,0,-.2+Math.sin(age*9)*.06);tw(r.head,.35,0,.5);}
  else if(an==='lean'&&!native){tw(r.head,.5,0,.35+Math.sin(age*1.3)*.05);tw(r.armL,-.8,0,0);tw(r.armR,-.8,0,0);}
  else if(an==='stand'||an==='hunt'||an==='run'){tw(r.neck,0,0,.45+Math.sin(age*.7)*.05);if(Math.sin(age*1.9)>.93)tw(r.head,0,.8,0);}
 }
 /** a face for the jumpscare fallback: the mirror apparition's painted image when the back room is loaded */
 function apparitionImage(){const b=baked.interior_back,a=b&&b.nodes.apparition;let img=null;if(a)a.traverse(o=>{if(!img&&o.isMesh&&o.material.map&&o.material.map.image)img=o.material.map.image;});return img;}
 /** resolves once every scene of these zones is loaded (or failed), max 20 s */
 function preload(list){zones.want(list);const names=list.flatMap(z=>ZONES[z]||[]).filter(n=>AVAILABLE.has(n));const t0=performance.now();
  return new Promise(res=>{const chk=()=>{if(names.every(n=>zones.state[n]!==undefined&&zones.state[n]!=='loading')||performance.now()-t0>20000){while(uploads.length)r.initTexture(uploads.shift());res();}else setTimeout(chk,80);};chk();});}
 /** switch graphics tier live: every baked scene is unloaded and streams back in the new quality */
 function setGraphics(t){if((t==='hd'||t==='low'?t:'light')===TIER)return;/* LIGHT <-> LOW share the same files: only the render scale / fps change, nothing reloads */if(TIER!=='hd'&&t!=='hd'){setTier(t);budget=1.35;mean=16.7;size();return;}setTier(t);zones.want([]);setupTier();budget=1.35;mean=16.7;size();}
 setupTier();
 const vis=()=>{const o={};const v=x=>{if(!x)return null;for(let p=x;p;p=p.parent)if(!p.visible)return false;return true;};
  const bc=baked.characters_car,bd=baked.characters_dad,bw=baked.watcher,bp=baked.props;o.mum=bc?v(bc.nodes.mum):null;o.driver=bc?v(bc.nodes.driver):null;o.dad=bd?v(bd.nodes.dad):null;o.watcher=bw?v(bw.root):null;o.props=bp?bp.root.visible:null;o.lamps=car.lamps[0].visible;o.carAnims=actors.characters_car?Object.keys(actors.characters_car.actions).length:0;o.carPlaying=actors.characters_car?actors.characters_car.playing('mum'):'';return o;};
 /** debug: visible meshes in the view frustum per source (for the draw-call budget) */
 function drawStats(){const fr=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)),out={};
  const count=(name,root)=>{let n=0;root.traverseVisible(o=>{if(o.isMesh||o.isSprite||o.isPoints||o.isLineSegments){if(!o.frustumCulled||(o.geometry&&(o.geometry.boundingSphere||o.geometry.computeBoundingSphere(),true)&&fr.intersectsObject(o)))n++;}});if(n)out[name]=n;};
  for(const n in baked)count(n,baked[n].root);count('house(placeholder)',housev8.root);count('cast(placeholder)',cast.figs?{traverseVisible:f=>{for(const k in cast.figs)cast.figs[k].root.traverseVisible(f);}}:housev8.root);count('props(placeholder)',props.root);return out;}
 /** dev: what the centre of the view hits (name, material, lightmap scale) */
 function pick(){const rc=new T.Raycaster();rc.setFromCamera(new T.Vector2(0,0),camera);return rc.intersectObjects(scene.children,true).filter(h=>h.object.visible&&h.object.isMesh).slice(0,4).map(h=>{let r=h.object,sc='';while(r){if(r.parent===scene){for(const n in baked)if(baked[n].root===r)sc=n;break;}r=r.parent;}let g='';for(let q=h.object;q&&!g;q=q.parent)g=q.userData&&q.userData.lightmap||'';const m=h.object.material;return {g,d:+h.distance.toFixed(2),o:h.object.name,m:m.name,sc,lmi:m.lightMap?+m.lightMapIntensity.toFixed(2):null,col:m.color&&m.color.getHexString()};});}
 /** dev: estimated GPU texture memory of everything in the scene (RGBA8 + mips), by size class */
 function texMem(){const seen=new Set(),out={MB:0,n:0,big:0,sizes:{}};scene.traverse(o=>{const ms=o.material?[].concat(o.material):[];for(const m of ms)for(const k of ['map','lightMap','normalMap','roughnessMap','alphaMap','emissiveMap','aoMap'])if(m[k]&&!seen.has(m[k])){seen.add(m[k]);const t=m[k],im=t.image;if(!im||!im.width)continue;/* KTX2: the transcoded mip chain is what the GPU holds */const b=t.isCompressedTexture&&t.mipmaps&&t.mipmaps.length?t.mipmaps.reduce((q,l)=>q+(l.data?l.data.byteLength:0),0):im.width*im.height*4*1.33;if(t.isCompressedTexture)out.ktx=(out.ktx||0)+1;out.MB+=b/1048576;out.n++;const c=Math.max(im.width,im.height);out.sizes[c]=(out.sizes[c]||0)+1;out.slot=out.slot||{};out.slot[k]=(out.slot[k]||0)+Math.round(b/1048576);if(c>=2048)(out.bigs=out.bigs||[]).push(k+':'+(m[k].name||m.name));}});out.MB=Math.round(out.MB);return out;}
 const api={drawStats,pick,texMem,cast,house:housev8,power:1,nearFront:true,zonesWanted:[],get baked(){return Object.keys(baked);},alkaSpot:(n,o)=>props.alkaSpot(n,o),get hasAlka(){return !!baked.alka_props;},vis,renderer:r,camera,draw,reset,preload,setGraphics,fx,apparitionImage,get hasWatcher(){return !!baked.watcher;},get hasLean(){return !!(actors.watcher&&actors.watcher.has('watcher_bed_lean'));},get hasProps(){return !!baked.props;},get anims(){const o={};for(const [n,a] of Object.entries(actors))if(a)o[n]=Object.keys(a.actions);return o;},get tier(){return TIER;},onTooSlow:null,canvas:r.domElement,lockQuality(v){lockQ=v;budget=1.35;size();}};
 return api;
}
