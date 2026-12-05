/* v8 house: placeholder interior built from layout.js (until the LAYOUT_V8 scenes stream in), the story props of the
   evening chores and the midnight puzzles, the phone torch / lighter / lanterns (baked.js DYN), the TV static, the family
   photo (evening vs midnight), wet footprints, the breath puff, the rooftop placeholder and the doors.
   Everything is MeshBasicMaterial with fake vertex lighting + dynify(), so the power cut and the torch work the same on
   placeholders and on baked art. Per-room groups are culled to the room you're in and its neighbours. */
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { dynify, DYN, loadBaked } from './baked.js';
import { ROOMS, WALLS0, WALLS1, FURN, BEDS, LAMPS, DARK, STAIR, ROOF_Y, CEIL, roomAt } from './layout.js';
import { targets } from './rules.js';
import { tex } from './scenery.js';
const COL={wall:0x9c8a6c,wall2:0x8a7a62,floor:0x5c4a3a,tile:0x7a7266,ceil:0xa89e8c,wood:0x5a3d28,metal:0x7d8286,fabric:0x7a5045,steel:0xa8adb0,box:0x9a7a52,tv:0x1a1a1a,roof:0x77736b,parapet:0x8d877c,tank:0x1c1d1f,bed:0x8a6b4c,sheet:0xc8bfae};
/** fake baked light at a point (power ON): ambient + lamps, darker low down, nothing in the dark section */
function lightAt(x,y,z,lvl){if(lvl===1)return .5;let L=.16;for(const [lx,ly,lz,r] of LAMPS){const d2=(x-lx)**2+(y-ly)**2*.6+(z-lz)**2;L+=.6/(1+d2/(r*r*.3));}
  if(z<DARK[1]&&z>DARK[0]&&Math.abs(x)<.9)L*=.35;return Math.min(.95,L*(.72+.28*Math.min(1,y/1.2)));}
const _c=new T.Color(),_v=new T.Vector3();
/** box geometry with per-vertex colours (albedo × fake light) in world space */
function litBox(x0,y0,z0,x1,y1,z1,color,lvl=0,shade=1){
  const g=new T.BoxGeometry(Math.max(.01,x1-x0),Math.max(.01,y1-y0),Math.max(.01,z1-z0));g.translate((x0+x1)/2,(y0+y1)/2,(z0+z1)/2);
  const p=g.attributes.position,n=g.attributes.normal,c=new Float32Array(p.count*3);_c.set(color);
  for(let i=0;i<p.count;i++){const L=lightAt(p.getX(i)+n.getX(i)*.05,p.getY(i),p.getZ(i)+n.getZ(i)*.05,lvl)*shade*(n.getY(i)>.5?1.05:n.getY(i)<-.5?.8:.92);c[i*3]=_c.r*L;c[i*3+1]=_c.g*L;c[i*3+2]=_c.b*L;}
  g.setAttribute('color',new T.BufferAttribute(c,3));g.deleteAttribute('normal');g.deleteAttribute('uv');return g;}
const VCM=()=>dynify(new T.MeshBasicMaterial({vertexColors:true,fog:true}),1);
/* polished steel (thali, tumbler, spoon) without real reflections: a lathe whose vertex colours carry a fake room
   reflection - bright where the surface looks up at the tube light, a pale horizon band on the walls, dark underneath */
function steelLathe(prof,seg=32){
  const g=new T.LatheGeometry(prof.map(([r,y])=>new T.Vector2(r,y)),seg);g.computeVertexNormals();
  const p=g.attributes.position,n=g.attributes.normal,c=new Float32Array(p.count*3),H=Math.max(...prof.map(q=>q[1]))||1;
  for(let i=0;i<p.count;i++){const ny=n.getY(i),side=1-Math.abs(ny),t=p.getY(i)/H,a=Math.atan2(p.getZ(i),p.getX(i));
    const r=Math.hypot(p.getX(i),p.getZ(i)),up=Math.max(ny,0);
    /* polished steel: mid-dark grey, a sharp pale band (the tube light) and a dark one on the walls, faint turned rings
       and a soft streak on the flat well, the red tablecloth caught low on the walls */
    let k=.24+.14*up+side*(.46*Math.exp(-(((t-.64)/.07)**2))-.16*Math.exp(-(((t-.32)/.12)**2)))+.07*Math.cos(a*2)
      +up*(.05*Math.sin(r*170)+.16*Math.exp(-(((r-.05)/.025)**2))*Math.max(Math.cos(a-.6),0));
    k=Math.min(.92,Math.max(.07,k));const red=side*.10*Math.exp(-(((t-.10)/.14)**2));
    c[i*3]=k*.93+red;c[i*3+1]=k*.96;c[i*3+2]=k;}
  g.setAttribute('color',new T.BufferAttribute(c,3));g.deleteAttribute('uv');return g;}
/* Indian steel tumbler (rolled rim, two turned grooves, open top), thali with a raised rim, a spoon */
const TUMBLER=[[0,0],[.0285,0],[.031,.0025],[.0312,.007],[.0322,.03],[.0318,.032],[.0326,.034],[.0350,.090],[.0346,.092],[.0354,.094],[.0362,.106],[.0372,.1095],[.0366,.1115],[.0350,.1100],[.0342,.1060],[.0298,.010],[.0270,.007],[0,.007]];
const THALI=[[0,0],[.098,0],[.103,.0025],[.124,.017],[.1305,.0205],[.1295,.0222],[.1235,.0195],[.102,.0045],[0,.0045]];
function spoonGeo(){const b=new T.SphereGeometry(1,16,8);b.scale(.019,.0045,.027);b.translate(0,.004,-.075);const h=new T.CylinderGeometry(.0035,.005,.13,8);h.rotateX(Math.PI/2);h.scale(1.6,.55,1);h.translate(0,.006,.02);
  const g=mergeGeometries([b.toNonIndexed(),h.toNonIndexed()]);g.deleteAttribute('uv');g.computeVertexNormals();const n=g.attributes.normal,c=new Float32Array(n.count*3);
  for(let i=0;i<n.count;i++){const k=Math.min(.88,Math.max(.12,.36+.36*n.getY(i)));c[i*3]=k*.93;c[i*3+1]=k*.96;c[i*3+2]=k;}g.setAttribute('color',new T.BufferAttribute(c,3));return g;}
function stackGeo(prof,n,dy){const one=steelLathe(prof);return mergeGeometries(Array.from({length:n},(_,i)=>one.clone().translate(0,i*dy,0)));}
export function makeHouse(scene,camera,glow){
  const root=new T.Group();scene.add(root);const vcm=VCM();
  /* ---------- placeholder rooms (one merged mesh per room) ---------- */
  const rooms={},parts={};
  const add=(room,g)=>{(parts[room]=parts[room]||[]).push(g);};
  const roomOfBox=(b,lvl=0)=>roomAt((b[0]+b[2])/2,(b[1]+b[3])/2,lvl,-.4)||'hall';
  for(const k in ROOMS){const r=ROOMS[k];if(k==='living'||k==='room')continue;const lvl=r[4];
    if(lvl===1){add('roof',litBox(r[0]-.1,ROOF_Y-.25,r[2]-.1,r[1]+.1,ROOF_Y,r[3]+.1,COL.roof,1));continue;}
    add(k,litBox(r[0],-.05,r[2],r[1],0,r[3],k==='kitchen'?COL.tile:COL.floor));if(k!=='stairs')add(k,litBox(r[0],CEIL,r[2],r[1],CEIL+.06,r[3],COL.ceil));}
  for(const b of WALLS0){const zc=(b[1]+b[3])/2;if(zc>-5.5&&Math.abs((b[0]+b[2])/2)>1.0){/* the living-room back wall: interior_foyer draws its living-room face; this is its back (side rooms) */for(const [x0,x1] of [[b[0],Math.min(b[2],-.85)],[Math.max(b[0],.85),b[2]]])if(x1>x0)add(roomAt((x0+x1)/2,-5.7,0)||'hall',litBox(x0,0,-5.52,x1,CEIL,-5.47,COL.wall));continue;}
    if(zc<-18.0)continue;/* THE ROOM walls are interior_back's (shifted) */
    add(roomOfBox(b),litBox(b[0],0,b[1],b[2],CEIL,b[3],COL.wall));}
  /* the narrowed arch: fillers left/right of x ±0.70 inside the old wide opening */
  add('hall',litBox(-1.64,0,-5.5,-.7,CEIL,-5.2,COL.wall));add('hall',litBox(.7,0,-5.5,1.64,CEIL,-5.2,COL.wall));add('hall',litBox(-.7,2.4,-5.5,.7,CEIL,-5.2,COL.wall));
  const KIND={table:[COL.wood,1],counter:[COL.wall2,1],shelf:[COL.metal,1],box:[COL.box,1],trunk:[COL.metal,1],almirah:[COL.wood,1],bed:[COL.bed,1],tv:[COL.tv,1],dresser:[COL.wood,1]};
  for(const f of FURN){const [id,x,z,w,d,h,kind]=f;if(z<-18.1||id==='tv')continue;const [c]=KIND[kind]||[COL.box];const rm=roomAt(x,z,0,-.5)||'hall';
    if(kind==='table'){add(rm,litBox(x-w*.38,.72,z-d*.3,x+w*.38,.78,z+d*.3,c));for(const sx of [-1,1])for(const sz of [-1,1])add(rm,litBox(x+sx*w*.34-.03,0,z+sz*d*.25-.03,x+sx*w*.34+.03,.72,z+sz*d*.25+.03,c));}
    else if(kind==='bed'){add(rm,litBox(x-w/2,.3,z-d/2,x+w/2,h,z+d/2,COL.sheet));add(rm,litBox(x-w/2,0,z-d/2,x+w/2,.3,z+d/2,c,0,.7));}
    else add(rm,litBox(x-w/2,0,z-d/2,x+w/2,h,z+d/2,c));}
  /* guest cots: legs + frame + mattress, 0.38 m clear underneath */
  for(const [,x,z] of BEDS){add('guest',litBox(x-.45,.38,z-.97,x+.45,.5,z+.97,COL.sheet));for(const sx of [-1,1])for(const sz of [-1,1])add('guest',litBox(x+sx*.42-.03,0,z+sz*.94-.03,x+sx*.42+.03,.38,z+sz*.94+.03,COL.wood));}
  /* stairs: 15 risers along −z */
  for(let i=0;i<15;i++){const z0=STAIR.zb-i*(STAIR.zb-STAIR.zt)/15,y=(i+1)*ROOF_Y/15;add('stairs',litBox(STAIR.x0,0,z0-(STAIR.zb-STAIR.zt)/15,STAIR.x1,y,z0,COL.wall2));}
  add('stairs',litBox(STAIR.x0,ROOF_Y-.05,STAIR.zl,STAIR.x1,ROOF_Y,STAIR.zt,COL.wall2));
  /* rooftop: parapet, mumty, water tank, clothes-line poles */
  for(const b of WALLS1){const tank=Math.abs(b[0]-.8)<.01;add('roof',litBox(b[0],ROOF_Y,b[1],b[2],ROOF_Y+(tank?1.1:b[0]<-1.6&&b[2]<-1.6&&b[1]<-14.9?2.4:.9),b[3],tank?COL.tank:COL.parapet,1));}
  add('roof',litBox(1.0,ROOF_Y+1.1,-22,1.9,ROOF_Y+1.75,-21.1,COL.tank,1));
  for(const [x,z] of [[-1,-13.6],[2.8,-13.6],[-1,-17.4],[2.8,-17.4]])add('roof',litBox(x-.03,ROOF_Y,z-.03,x+.03,ROOF_Y+1.9,z+.03,COL.metal,1));
  for(const z of [-13.6,-17.4])add('roof',litBox(-1,ROOF_Y+1.85,z-.01,2.8,ROOF_Y+1.87,z+.01,COL.metal,1));
  /* hanging wet clothes */
  for(let i=0;i<5;i++)add('roof',litBox(-.6+i*.7,ROOF_Y+1.15,-13.62,-.2+i*.7,ROOF_Y+1.85,-13.58,[0x8a3030,0x30508a,0xd0c8b0,0x2a6a40,0x9a7a30][i],1));
  for(const k in parts){const m=new T.Mesh(mergeGeometries(parts[k],false),vcm);m.matrixAutoUpdate=false;root.add(m);rooms[k]=m;}
  /* ---------- doors (placeholder leaves on their hinge pivots; baked door_* nodes win) ---------- */
  const doorMat=VCM(),doors={};
  for(const [n,hx,hz,len,dir] of [['door_storage',-.775,-10.30,-.9,-1],['door_guest',.775,-9.10,.9,1],['door_cousin2',.775,-10.65,.9,1],['door_parents',.775,-14.10,.9,1]]){
    const g=new T.Group();g.position.set(hx,0,hz);const leaf=new T.Mesh(litBox(-.03,0,0,.03,2.1,len,COL.wood),doorMat);g.add(leaf);root.add(g);doors[n]={g,open:1,want:1,dir,leaf};}
  /* ---------- story props ---------- */
  const bm=c=>dynify(new T.MeshBasicMaterial({color:c,fog:true}),1);
  const BOXG=new T.BoxGeometry(1,1,1),CYLG=new T.CylinderGeometry(1,1,1,12);
  const mk=(g,m,x,y,z,sx,sy,sz,p=root)=>{const o=new T.Mesh(g,m);o.position.set(x,y,z);o.scale.set(sx,sy,sz);p.add(o);return o;};
  const bagM=[bm(0x30406a),bm(0x6a2e2a),bm(0x3d3d3a)];
  const bags=[1,2,3].map(i=>{const t=targets['bag_'+i],g=new T.Group();g.position.set(t.x,0,t.z);mk(BOXG,bagM[i-1],0,.22,0,i===3?.5:.42,i===3?.44:.32,.26,g);mk(BOXG,bm(0x111111),0,.42,0,.18,.05,.04,g);root.add(g);return g;});
  const LUG=[[1.70,.55,-7.15],[2.95,.55,-7.15],[4.20,.55,-7.15]];
  const steel=bm(0xc4c8cc),steelM=dynify(new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,fog:true}),.35);
  const TUMG=steelLathe(TUMBLER),THG=steelLathe(THALI,40),SPG=spoonGeo(),THS=stackGeo(THALI,4,.011),TUS=stackGeo(TUMBLER,2,.012);
  const SPOTS=[[-2.9,-6.48],[-1.7,-6.48],[-2.9,-7.02],[-1.7,-7.02]];
  const sets=SPOTS.map(([x,z])=>{const g=new T.Group();g.position.set(x,.765,z);const plate=mk(THG,steelM,0,.0,0,1,1,1,g),spoon=mk(SPG,steelM,.17,.0,0,1,1,1,g),glass=mk(TUMG,steelM,-.17,.0,-.08,1,1,1,g);root.add(g);
    const ring=new T.Mesh(new T.RingGeometry(.14,.16,24),new T.MeshBasicMaterial({color:0xe8c890,transparent:true,opacity:.35,depthWrite:false}));ring.rotation.x=-Math.PI/2;ring.position.y=.002;g.add(ring);return {g,plate,spoon,glass,ring};});
  const stack=new T.Group();stack.position.set(-1.3,.93,-9.25);root.add(stack);const stP=mk(THS,steelM,0,0,0,1,1,1,stack),stS=mk(BOXG,steel,.2,.02,0,.08,.04,.16,stack),stG=mk(TUS,steelM,-.2,0,0,1,1,1,stack);
  const food=mk(CYLG,bm(0xc07a2a),-1.7,.785,-7.02,.09,.02,.09);food.visible=false;
  /* carried things: in front of the camera, low */
  const carry=new T.Group();camera.add(carry);carry.position.set(.0,-.42,-.55);
  const cBag=new T.Group();carry.add(cBag);mk(BOXG,bagM[0],0,0,0,.36,.26,.2,cBag);const cPlates=mk(THS,steelM,0,.01,0,.95,1,.95,carry),cPlate=mk(THG,steelM,0,.014,0,1,1,1,carry);
  /* real luggage (props_luggage.glb, pivot = base centre on the floor, front -Z): every bag slot and the carry hold one clone
     of each kind and show the one that matches the bag (porch: bag i; cots / hands: the bags in the order they were picked up).
     The boxes above stay as the fallback until (or unless) the file loads. */
  const LUGK=['luggage_duffel','luggage_backpack','luggage_suitcase'],LUGS=[1,1,.82],LUGR=[.3,-.4,.15];const bagOrder=[];let lugOK=false;
  const lugSet=(g,k)=>{if(!g.userData.lug)return;g.userData.lug.forEach((o,j)=>o.visible=j===k);};
  loadBaked('props_luggage').then(b=>{const put=(g,sc,ry,y)=>{for(const c of [...g.children])c.visible=false;g.userData.lug=LUGK.map((n,j)=>{const o=b.nodes[n].clone(true);o.position.set(0,y,0);o.rotation.set(0,ry[j]||0,0);o.scale.setScalar(sc*LUGS[j]);o.traverse(m=>{m.matrixAutoUpdate=true;});g.add(o);return o;});};
    bags.forEach((g,i)=>{put(g,1,LUGR,0);lugSet(g,i);});
    /* in the hands: about the size of the old carry box, turned a little so the top and the handles read */
    cBag.children[0].visible=false;const h=new T.Group();h.rotation.set(.3,.5,0);cBag.add(h);put(h,.72,[0,0,0],0);h.userData.lug.forEach((o,j)=>o.position.y=[.04,-.07,-.11][j]);lugSet(h,0);cBag.userData.h=h;lugOK=true;})
    .catch(e=>console.warn('[house] luggage',String(e)));
  /* fuses + fuse box sockets */
  const fuseM=bm(0xd8d2c0),fuses={k:mk(CYLG,fuseM,-2.75,.8,-9.15,.02,.07,.02),p:mk(CYLG,fuseM,-3.95,.82,-12.25,.02,.07,.02),r:mk(CYLG,fuseM,.75,ROOF_Y+.03,-21.1,.02,.07,.02)};
  for(const f of Object.values(fuses))f.rotation.z=Math.PI/2;
  const fbox=mk(BOXG,bm(0x6c7072),-.66,1.55,-14.6,.08,.4,.3);const sockets=[1.62,1.52,1.42].map(y=>{const o=mk(CYLG,fuseM,-.61,y,-14.6,.018,.06,.018);o.rotation.z=Math.PI/2;o.visible=false;return o;});
  /* the TV (placeholder cabinet + CRT) and its screen: black glass, or static with her in the snow */
  const tvG=new T.Group();root.add(tvG);mk(BOXG,bm(0x3a2618),5.15,.3,-3.55,.6,.6,1.2,tvG);mk(BOXG,bm(0x202020),5.12,.9,-3.55,.55,.55,.7,tvG);
  const snow=document.createElement('canvas');snow.width=64;snow.height=48;const sx=snow.getContext('2d'),snowTex=new T.CanvasTexture(snow);snowTex.colorSpace=T.SRGBColorSpace;
  const screenM=new T.MeshBasicMaterial({color:0x050607,fog:true}),screen=new T.Mesh(new T.PlaneGeometry(.6,.46),screenM);screen.position.set(4.83,1.0,-3.55);screen.rotation.y=-Math.PI/2;root.add(screen);
  let snowOn=false;
  const snowImg=sx.createImageData(64,48);
  function drawSnow(level,age){const d=snowImg,a=d.data;for(let i=0;i<a.length;i+=4){const v=Math.random()*255;a[i]=a[i+1]=a[i+2]=v;a[i+3]=255;}sx.putImageData(d,0,0);
    if(level>0){/* her: a dark standing figure, bigger (closer) with each look-away */const h=14+30*level,w=h*.28,cx=32+Math.sin(age*.7)*2,top=46-h;sx.fillStyle=`rgba(0,0,0,${.55+.35*level})`;sx.beginPath();sx.ellipse(cx,top+h*.1,w*.32,h*.1,0,0,7);sx.fill();sx.fillRect(cx-w/2,top+h*.18,w,h*.82);
      if(level>.7){sx.fillStyle='rgba(235,235,225,.9)';sx.fillRect(cx-2,top+h*.08,1.5,1.2);sx.fillRect(cx+1,top+h*.08,1.5,1.2);}}
    snowTex.needsUpdate=true;}
  /* the family photo: evening (7, one turned away + blurred) and midnight (8, that one closer to the camera) */
  const photoTex=night=>tex(256,192,(c,w,h)=>{const g=c.createLinearGradient(0,0,0,h);g.addColorStop(0,'#8d7a5a');g.addColorStop(1,'#4e3f2c');c.fillStyle=g;c.fillRect(0,0,w,h);
    c.fillStyle='#3a2e22';c.fillRect(w*.08,h*.12,w*.84,h*.42);c.fillStyle='#2a2018';for(let i=0;i<4;i++)c.fillRect(w*(.14+i*.2),h*.2,w*.08,h*.12);c.fillRect(w*.46,h*.32,w*.08,h*.22);
    const fig=(x,y,s,col,turned,blur)=>{c.save();if(blur)c.filter='blur(2.2px)';c.fillStyle=col;c.beginPath();c.ellipse(x,y-s*.55,s*.12,s*.14,0,0,7);c.fill();c.fillRect(x-s*.18,y-s*.42,s*.36,s*.62);
      if(!turned){c.fillStyle='rgba(30,20,12,.8)';c.fillRect(x-s*.06,y-s*.58,s*.03,s*.02);c.fillRect(x+s*.03,y-s*.58,s*.03,s*.02);}else{c.fillStyle='#120c08';c.beginPath();c.ellipse(x,y-s*.55,s*.12,s*.14,0,0,7);c.fill();}c.restore();};
    const row=[[.16,.86],[.3,.88],[.44,.87],[.58,.88],[.72,.86],[.86,.87]];for(const [i,[x,y]] of row.entries())fig(w*x,h*y,h*.5,['#c9b296','#b89e80','#d2b89a','#a88e70','#c4aa8a','#b49a7c'][i],false,false);
    if(night)fig(w*.52,h*1.02,h*.82,'#d9d6cc',true,true);else fig(w*.5,h*.62,h*.36,'#cfc8b8',true,true);
    for(let i=0;i<3000;i++){c.fillStyle=Math.random()<.5?'rgba(240,230,200,.08)':'rgba(10,8,5,.12)';c.fillRect(Math.random()*w,Math.random()*h,2,2);}
    c.strokeStyle='#2a1c10';c.lineWidth=10;c.strokeRect(0,0,w,h);});
  const photoDay=photoTex(false),photoNight=photoTex(true);
  const photoM=dynify(new T.MeshBasicMaterial({map:photoDay,fog:true}),1,false),photo=new T.Mesh(new T.PlaneGeometry(.34,.26),photoM);
  photo.position.set(-1.10,1.235,-3.27);photo.rotation.x=-.16;root.add(photo);
  /* calendar on the kitchen wall: May 2016, the 19th circled */
  const calTex=tex(128,160,(c,w,h)=>{c.fillStyle='#ece4d2';c.fillRect(0,0,w,h);c.fillStyle='#a33';c.fillRect(0,0,w,34);c.fillStyle='#fff';c.font='bold 18px sans-serif';c.fillText('MAY 2016',18,24);
    c.fillStyle='#333';c.font='12px sans-serif';for(let d=1;d<=31;d++){const i=d+6-1,x=6+(i%7)*17,y=52+Math.floor(i/7)*20;c.fillText(String(d),x,y);if(d===19){c.strokeStyle='#c00';c.lineWidth=2;c.beginPath();c.arc(x+6,y-4,9,0,7);c.stroke();}}});
  const cal=new T.Mesh(new T.PlaneGeometry(.32,.4),dynify(new T.MeshBasicMaterial({map:calTex,fog:true}),1));cal.position.set(-4.55,1.7,-9.59);root.add(cal);
  /* wet footprints: a pool of decals, laid ahead of the torch */
  const fpTex=tex(32,64,(c,w,h)=>{c.fillStyle='rgba(20,28,34,.85)';c.beginPath();c.ellipse(w*.5,h*.62,w*.3,h*.3,0,0,7);c.fill();for(let i=0;i<5;i++){c.beginPath();c.arc(w*(.25+i*.12),h*.22-(i===0?2:0),3,0,7);c.fill();}});
  const fpM=dynify(new T.MeshBasicMaterial({map:fpTex,transparent:true,depthWrite:false,fog:true,color:0x9aa8b0}),1);const fps=[];for(let i=0;i<14;i++){const m=new T.Mesh(new T.PlaneGeometry(.11,.24),fpM);m.rotation.x=-Math.PI/2;m.visible=false;m.renderOrder=1;root.add(m);fps.push(m);}
  let fpAt=-99;
  function footprints(x,z,dx,dz,age,from=1.2){const l=Math.hypot(dx,dz)||1;dx/=l;dz/=l;for(let i=0;i<fps.length;i++){const d=from+i*.34,side=(i%2?1:-1)*.1,m=fps[i];m.position.set(x+dx*d-dz*side,.006,z+dz*d+dx*side);m.rotation.z=Math.atan2(-dx,-dz)+Math.PI;m.visible=true;}fpAt=age;}
  /* the torch: phone in the right hand, a faint beam; the lighter flame; breath puff */
  const hand=new T.Group();camera.add(hand);hand.position.set(.24,-.31,-.42);hand.scale.setScalar(.7);
  const phone=mk(BOXG,new T.MeshBasicMaterial({color:0x0d0e10}),0,0,0,.07,.012,.14,hand);phone.rotation.x=-.5;
  const led=new T.Mesh(new T.CircleGeometry(.006,8),new T.MeshBasicMaterial({color:0xfff6e0}));led.position.set(.02,.01,-.06);phone.add(led);led.rotation.x=-Math.PI/2;
  const beamTex=tex(32,128,(c,w,h)=>{const g=c.createLinearGradient(0,h,0,0);g.addColorStop(0,'rgba(255,248,230,.55)');g.addColorStop(1,'rgba(255,248,230,0)');c.fillStyle=g;c.fillRect(0,0,w,h);const e=c.createLinearGradient(0,0,w,0);e.addColorStop(0,'rgba(0,0,0,1)');e.addColorStop(.5,'rgba(0,0,0,0)');e.addColorStop(1,'rgba(0,0,0,1)');c.globalCompositeOperation='destination-out';c.fillStyle=e;c.fillRect(0,0,w,h);});
  const beamG=new T.ConeGeometry(.9,4,16,1,true);beamG.translate(0,-2,0);beamG.rotateX(Math.PI/2);beamG.translate(0,0,-.1);
  const beam=new T.Mesh(beamG,new T.MeshBasicMaterial({map:beamTex,transparent:true,opacity:.05,blending:T.AdditiveBlending,depthWrite:false,side:T.DoubleSide,fog:true}));beam.rotation.x=0;hand.add(beam);beam.position.set(0,.02,-.05);
  const flame=new T.Sprite(new T.SpriteMaterial({map:glow,color:0xffa050,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));flame.scale.set(.05,.09,1);flame.visible=false;root.add(flame);
  const flameCore=new T.Sprite(new T.SpriteMaterial({map:glow,color:0xfff0c0,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));flameCore.scale.set(.02,.04,1);flame.add(flameCore);
  const puffTex=tex(64,64,(c,w,h)=>{const g=c.createRadialGradient(w/2,h/2,2,w/2,h/2,w/2);g.addColorStop(0,'rgba(230,236,240,.5)');g.addColorStop(1,'rgba(230,236,240,0)');c.fillStyle=g;c.fillRect(0,0,w,h);});
  const puff=new T.Sprite(new T.SpriteMaterial({map:puffTex,transparent:true,depthWrite:false,opacity:0}));camera.add(puff);puff.position.set(0,-.12,-.5);
  const lantern=new T.Sprite(new T.SpriteMaterial({map:glow,color:0xffb060,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));lantern.scale.set(.4,.4,1);lantern.visible=false;root.add(lantern);
  const lantern2=lantern.clone();lantern2.material=lantern.material;root.add(lantern2);
  const phoneGlows=[0,1].map(()=>{const g=new T.Sprite(new T.SpriteMaterial({map:glow,color:0xdfe8ff,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));g.scale.set(.2,.2,1);g.visible=false;root.add(g);return g;});
  const _cool=new T.Color(.85,.9,1);let fpHand=null,lowK=0;const ledPos=new T.Vector3(),swayV=new T.Vector3();
  const ledDot=new T.Sprite(new T.SpriteMaterial({map:glow,color:0xeef4ff,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));ledDot.scale.set(.025,.025,1);
  /* the hand + phone carry their own light (baked soft light with a skin floor, the LED + flare are emissive): the power cut
     and the cold OFF look must not black them out */
  function setHand(b){fpHand=b;if(b)b.root.traverse(o=>{const u=o.isMesh&&o.material.userData.dyn;if(u){u.uNoOff.value=1;u.uSelf.value=1;const m=o.material;if(!m.userData.glow&&!m.userData.handDim){m.userData.handDim=1;m.color.multiplyScalar(.62);if(m.userData.base)m.userData.base.color.multiplyScalar(.62);}}});}
  /* baked v8 scenes take over: their nodes drive the doors/photo/TV/fuses, placeholders hide */
  const live={};let bakedStack=null;const fans=[],hinged={};
  function attach(name,b){live[name]=b;
    if(name==='interior_hall_rooms'||name==='interior_dining_kitchen'){for(const k in rooms)if(k!=='roof'&&(name==='interior_hall_rooms'?!['kitchen','storage'].includes(k):['kitchen','storage'].includes(k)))rooms[k].visible=false;}
    if(name==='rooftop'&&rooms.roof)rooms.roof.visible=false;
    for(const n of ['door_storage','door_guest','door_cousin2','door_parents'])if(b.nodes[n]){doors[n].g.visible=false;doors[n].node=b.nodes[n];doors[n].rest=b.nodes[n].rotation.y;}
    if(b.nodes.tv_screen){b.nodes.tv_screen.traverse(o=>{if(o.isMesh){o.userData.tvBase=o.material;}});tvG.visible=false;screen.visible=false;}
    if(b.nodes.family_photo||b.nodes.family_photo_day){photo.visible=false;}
    if(b.nodes.calendar)cal.visible=false;
    if(b.nodes.place_stack)bakedStack=b.nodes;
    for(const [n,o] of Object.entries(b.nodes)){if(/^fan_/.test(n))fans.push(o);if(['fusebox_door','cupboard_hide_door_l','cupboard_hide_door_r','door_roof'].includes(n)){o.userData.rest=o.rotation.y;hinged[n]=o;}}
    for(const [k,n] of [['k','fuse_1'],['p','fuse_2'],['r','fuse_3']])if(b.nodes[n]){fuses[k].visible=false;fuses[k]=b.nodes[n];}
    if(b.nodes.fusebox){fbox.visible=false;for(let i=0;i<3;i++)if(b.nodes['fuse_in_'+(i+1)]){sockets[i].visible=false;sockets[i]=b.nodes['fuse_in_'+(i+1)];}}
  }
  function release(name){if(live[name])for(const o of Object.values(live[name].nodes)){const i=fans.indexOf(o);if(i>=0)fans.splice(i,1);for(const k in hinged)if(hinged[k]===o)delete hinged[k];}
    if(live[name]&&live[name].nodes.place_stack)bakedStack=null;delete live[name];}
  const owned=new Set(Object.keys(rooms));
  /* which placeholder rooms to draw: yours + neighbours through the hallway (cheap culling) */
  const NEAR={living:['hall'],hall:['kitchen','storage','guest','cousin2','parents','stairs','living'],kitchen:['hall'],storage:['hall'],guest:['hall'],cousin2:['hall'],parents:['hall'],stairs:['hall','roof'],roof:['stairs'],room:['hall']};
  const fwd=new T.Vector3(),cpos=new T.Vector3(),tdir=new T.Vector3(0,0,-1);
  /** per frame: fx = world.fx (story values from main) */
  function apply(s,fx,dt,age){
    root.visible=!['ride','parked'].includes(s.phase);
    const me=roomAt(s.x,s.z,s.lvl)||(s.z>-.2?'out':'hall'),near=NEAR[me]||['hall'];
    for(const k of owned){const m=rooms[k];if(!m)continue;const ownedByBaked=(k==='roof'&&live.rooftop)||(['kitchen','storage'].includes(k)&&live.interior_dining_kitchen)||(!['kitchen','storage','roof'].includes(k)&&live.interior_hall_rooms);
      m.visible=!ownedByBaked&&(k===me||near.includes(k)||(me==='out'&&k==='hall')||(me==='living'&&k==='hall'));}
    /* doors: open (rest) unless a slam sequence shuts them; they creak back open */
    for(const k in doors){const d=doors[k];if(d.reopenAt&&s.age>=d.reopenAt){d.reopenAt=0;d.want=1;}d.open+=(d.want-d.open)*Math.min(1,dt*(d.want<d.open?14:.8));const ang=1.35*d.open;if(d.node)d.node.rotation.y=d.rest+ang;else d.g.rotation.y=ang;}
    /* ceiling fans turn only with the power; hinged doors (LAYOUT §4 signs: fusebox + cupboard-left open with NEGATIVE y) */
    const pw=fx.power*(fx.flick||1);for(const f of fans)f.rotation.y+=dt*9*pw;
    const H=(n,a)=>{const o=hinged[n];if(o)o.rotation.y+=(o.userData.rest+a-o.rotation.y)*Math.min(1,dt*6);};
    H('door_roof',1.3);H('fusebox_door',s.fuseboxSeen||s.fused?-1.6:0);H('cupboard_hide_door_l',s.hidden==='cupboard'?-.35:0);H('cupboard_hide_door_r',s.hidden==='cupboard'?.35:0);
    /* chores */
    if(!s.bagTaken)bagOrder.length=0;else for(let k=1;k<=3;k++)if(s.bagTaken[k]&&!bagOrder.includes(k-1))bagOrder.push(k-1);
    /* cot slot n holds the n-th bag picked up (bag i keeps its own model); the hands show the one picked up last */
    if(lugOK)lugSet(cBag.userData.h,bagOrder[s.bags]??bagOrder[bagOrder.length-1]??0);
    for(let i=0;i<3;i++){const b=bags[i],taken=s.bagTaken&&s.bagTaken[i+1],o=bagOrder.indexOf(i),slot=bagOrder.length?(o>=0&&o<s.bags?o:-1):(i<s.bags?i:-1);if(!taken)b.position.set(targets['bag_'+(i+1)].x,0,targets['bag_'+(i+1)].z);b.visible=(s.ch===1||s.ch===2)&&!taken||slot>=0;if(slot>=0){b.position.set(LUG[slot][0],LUG[slot][1]-.05,LUG[slot][2]);}}
    for(let i=0;i<4;i++){const st=sets[i],have=s.seats[i]||[];st.plate.visible=have.includes('plates')||s.ch===3||s.ch===4;st.spoon.visible=have.includes('spoons')||s.ch===3;st.glass.visible=have.includes('glasses')||s.ch===3;
      st.ring.visible=s.phase==='chores'&&!!s.carrying&&s.carrying!=='bag'&&!have.includes(s.carrying);st.ring.material.opacity=.25+.15*Math.sin(age*4);
      if(i===3&&s.ch===3&&s.plateClear)st.plate.visible=st.spoon.visible=st.glass.visible=false;}
    stack.visible=!bakedStack&&s.ch===2&&s.table.glasses<4;
    if(bakedStack){const N=bakedStack;if(N.place_stack)N.place_stack.visible=s.table.plates<4||s.ch<2;for(let i=1;i<=4;i++){if(N['stack_spoon_'+i])N['stack_spoon_'+i].visible=s.ch<2||i>s.table.spoons;if(N['stack_glass_'+i])N['stack_glass_'+i].visible=s.ch<2||i>s.table.glasses;}}stP.visible=s.table.plates<4;stS.visible=s.table.spoons<4;stG.visible=s.table.glasses<4;
    food.visible=s.ch===3&&s.eat<3&&!s.plateClear;if(food.visible)food.scale.set(.09*(1-s.eat*.28),.02,.09*(1-s.eat*.28));
    cBag.visible=s.carrying==='bag';cPlates.visible=['plates','spoons','glasses'].includes(s.carrying);cPlate.visible=s.carrying==='plate';
    /* fuses: lying where they are until found; in the box once fixed */
    for(const k of ['k','p','r'])if(fuses[k])fuses[k].visible=s.ch===5&&!s.fuses[k];
    for(let i=0;i<3;i++)if(sockets[i])sockets[i].visible=!!s.fused;
    /* photo: evening / midnight */
    const night=s.ch>=5;photoM.map=night?photoNight:photoDay;
    for(const b of Object.values(live)){const n1=b.nodes.family_photo_day||b.nodes.family_photo,n2=b.nodes.family_photo_night||b.nodes.family_photo_midnight;if(n1&&n2){n1.visible=!night;n2.visible=night;}}
    /* TV: static with her in the snow */
    const tvOn=fx.tv>0;if(tvOn){drawSnow(fx.tv,age);}
    if(tvOn!==snowOn){snowOn=tvOn;screenM.map=tvOn?snowTex:null;screenM.color.set(tvOn?0xffffff:0x050607);screenM.needsUpdate=true;
      for(const b of Object.values(live))if(b.nodes.tv_screen)b.nodes.tv_screen.traverse(o=>{if(o.isMesh){if(tvOn){if(!o.userData.tvOn)o.userData.tvOn=new T.MeshBasicMaterial({map:snowTex});o.material=o.userData.tvOn;}else o.material=o.userData.tvBase;}});}
    /* footprints fade after 25 s */
    if(fpAt>0){const k=Math.max(0,1-(age-fpAt)/25);fpM.opacity=k;if(!k){for(const f of fps)f.visible=false;fpAt=-99;}}
    /* torch */
    camera.getWorldDirection(fwd);camera.getWorldPosition(cpos);
    /* the phone in a nervous hand: it lags the view a little, sways, and the LED flickers now and then */
    tdir.lerp(fwd,Math.min(1,dt*7)).normalize();tdir.x+=Math.sin(age*1.7)*.012+Math.sin(age*5.3)*.004;tdir.y+=Math.sin(age*1.3+1)*.01;tdir.normalize();
    const flick=.93+.05*Math.sin(age*37)*Math.sin(age*11.3)-(Math.sin(age*.9)>.985?.35:0);
    const tOn=fx.torch,showPhone=tOn>0||fx.phoneOut;hand.visible=showPhone;beam.visible=tOn>0;beam.material.opacity=.03*tOn;
    if(fpHand){phone.visible=false;const r=fpHand.root;r.visible=showPhone;
      if(!r.userData.fit){r.userData.fit=1;r.userData.p0=r.position.clone();r.scale.multiplyScalar(.6);
        /* we see the BACK of the phone: hide a lit SCREEN (a big glow plane), keep a small LED glow; no game-side darkening of the hand */
        const g=fpHand.nodes.fp_phone_glow;if(g){const bb=new T.Box3().setFromObject(g),sz=bb.getSize(new T.Vector3());if(Math.max(sz.x,sz.y,sz.z)>.03)g.visible=false;}}
      r.position.copy(r.userData.p0).add(swayV.set(.035+Math.sin(age*1.3)*.004,.012+Math.sin(age*2.1)*.004,0));
      /* phone lowered (the ending: the family's lanterns light the room), still lighting the floor ahead */
      lowK+=((fx.phoneLow?1:0)-lowK)*Math.min(1,dt*3);if(lowK>.001){r.position.y-=.2*lowK;r.position.x+=.03*lowK;}
      const L=fpHand.bones.led||fpHand.nodes.led;if(L){if(ledDot.parent!==L)L.add(ledDot);ledDot.visible=showPhone&&tOn>0;}}
    else phone.visible=true;
    const led=fpHand&&(fpHand.bones.led||fpHand.nodes.led);if(led&&showPhone){led.getWorldPosition(ledPos);DYN.uTorch.value.set(ledPos.x,ledPos.y,ledPos.z,tOn*2.2*flick);}
    else DYN.uTorch.value.set(cpos.x+fwd.z*-.12,cpos.y-.12,cpos.z-fwd.x*-.12,tOn*2.2*flick);DYN.uTorchDir.value.set(tdir.x,tdir.y,tdir.z,.93);
    /* lighter / lanterns */
    if(fx.lighter){flame.visible=true;flame.position.copy(fx.lighter);const fl=1+.18*Math.sin(age*23)*Math.sin(age*7.7)+.08*Math.sin(age*51);flame.scale.set(.045*fl,.085*fl,1);
      DYN.uPt0.value.set(fx.lighter.x,fx.lighter.y+.05,fx.lighter.z,.75*fl);}else{flame.visible=false;DYN.uPt0.value.w=0;}
    if(fx.lantern){lantern.visible=true;lantern.position.copy(fx.lantern);const fl=1+.06*Math.sin(age*13);DYN.uPt1.value.set(fx.lantern.x,fx.lantern.y,fx.lantern.z,1.6*fl);}else{lantern.visible=false;DYN.uPt1.value.w=0;}
    /* the ending: a second lantern (it borrows the lighter's light) and the phone torches in the family's hands */
    lantern2.visible=!!fx.lantern2;if(fx.lantern2){lantern2.position.copy(fx.lantern2);if(!fx.lighter)DYN.uPt0.value.set(fx.lantern2.x,fx.lantern2.y,fx.lantern2.z,1.1*(1+.07*Math.sin(age*11+1)));}
    phoneGlows.forEach((g,i)=>{const p=fx.phones&&fx.phones[i];g.visible=!!p;if(p)g.position.copy(p);});
    /* breath puff in the cold */
    if(fx.cold>0){const ph=(age%2.6)/2.6;puff.material.opacity=fx.cold*.5*Math.max(0,Math.sin(Math.min(1,ph/.45)*Math.PI));const k=ph/.45;puff.position.set(0,-.12+k*.04,-.45-k*.15);puff.scale.setScalar(.12+k*.2);}else puff.material.opacity=0;
  }
  /** slam the hallway doors one after another (returns their positions, far → near, for the sounds) */
  function slamDoors(px,pz){const list=Object.entries(doors).map(([k,d])=>{const p=d.node?d.node.getWorldPosition(new T.Vector3()):d.g.position;return [k,p.x,p.z,Math.hypot(p.x-px,p.z-pz)];}).sort((a,b)=>b[3]-a[3]);return list;}
  /** shut a door (v=true) or open it; reopenAt (s.age) reopens it by itself, so a slammed door never stays shut when the
      game's timers are cleared (hunt, retry) */
  function shut(name,v,reopenAt=0){const d=doors[name];if(!d)return;d.want=v?0:1;d.reopenAt=v?reopenAt:0;}
  /** a new run: doors open, footprints gone */
  function reset(){for(const k in doors){const d=doors[k];d.want=1;d.reopenAt=0;}for(const f of fps)f.visible=false;fpAt=-99;fpM.opacity=0;}
  return {get fp(){return fpHand;},root,apply,attach,release,setHand,footprints,slamDoors,shut,reset,rooms,doors,get placeholderRooms(){return Object.keys(rooms).filter(k=>rooms[k].visible);}};
}
