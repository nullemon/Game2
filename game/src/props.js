/* Story props (STORY.md §5): post box + flap, key, gate chain, crow, combo lock + wheels, radio dial, photo_alt,
   and the Watcher stand-in figure. Simple placeholder meshes now; when props.glb loads its nodes take over (same
   animation parameters), and the placeholders hide. */
import * as T from 'three';
import { tex, halo } from './scenery.js';
import { SPOT } from './alka.js';
const basic=(c,o={})=>new T.MeshBasicMaterial({color:c,fog:true,...o});
const BOX=new T.BoxGeometry(1,1,1),CYL=new T.CylinderGeometry(1,1,1,10),TOR=new T.TorusGeometry(1,.22,5,10);
function add(p,g,m,x,y,z,sx=1,sy=1,sz=1){const o=new T.Mesh(g,m);o.position.set(x,y,z);o.scale.set(sx,sy,sz);p.add(o);return o;}
/** the pale, too-thin woman (placeholder painting until watcher.glb ships): a canvas cut-out on a yaw billboard */
export function watcherTexture(){
  return tex(256,640,(c,w,h)=>{
    c.clearRect(0,0,w,h);
    const g=c.createLinearGradient(0,h*.2,0,h);g.addColorStop(0,'#cfd3d0');g.addColorStop(.6,'#a9b0ae');g.addColorStop(1,'#5d6462');
    // saree body: narrow, long
    c.fillStyle=g;c.beginPath();c.moveTo(w*.40,h*.20);c.quadraticCurveTo(w*.30,h*.45,w*.36,h*.97);c.lineTo(w*.64,h*.97);c.quadraticCurveTo(w*.70,h*.45,w*.60,h*.20);c.closePath();c.fill();
    // wet folds
    c.strokeStyle='rgba(60,68,70,.45)';c.lineWidth=2;for(let i=0;i<7;i++){c.beginPath();c.moveTo(w*(.40+i*.03),h*.3);c.quadraticCurveTo(w*(.38+i*.035),h*.65,w*(.39+i*.035),h*.96);c.stroke();}
    // arms: too long, hanging
    c.strokeStyle='#d9dcd6';c.lineCap='round';c.lineWidth=7;for(const sx of [-1,1]){c.beginPath();c.moveTo(w*(.5+sx*.11),h*.22);c.quadraticCurveTo(w*(.5+sx*.2),h*.45,w*(.5+sx*.17),h*.66);c.stroke();
      c.lineWidth=3;for(let f=0;f<4;f++){c.beginPath();c.moveTo(w*(.5+sx*.17),h*.66);c.lineTo(w*(.5+sx*(.155+f*.01)),h*(.70+f*.006));c.stroke();}c.lineWidth=7;}
    // head + long wet black hair over the face, down to the waist
    c.fillStyle='#e6e6df';c.beginPath();c.ellipse(w*.5,h*.12,w*.085,h*.055,0,0,7);c.fill();
    c.fillStyle='#070808';c.beginPath();c.moveTo(w*.40,h*.07);c.quadraticCurveTo(w*.5,h*.035,w*.60,h*.07);c.lineTo(w*.66,h*.46);c.quadraticCurveTo(w*.5,h*.52,w*.34,h*.46);c.closePath();c.fill();
    c.strokeStyle='rgba(10,10,10,.9)';c.lineWidth=2;for(let i=0;i<26;i++){const x0=w*(.40+i*.0078);c.beginPath();c.moveTo(x0,h*.08);c.quadraticCurveTo(x0+Math.sin(i*1.7)*6,h*.3,x0+Math.sin(i)*9,h*(.46+(i%5)*.012));c.stroke();}
    // a sliver of face and one eye through the hair
    c.fillStyle='#d8d9d1';c.fillRect(w*.505,h*.105,w*.03,h*.05);c.fillStyle='#000';c.beginPath();c.ellipse(w*.52,h*.12,3,2.2,0,0,7);c.fill();
    // fade the feet into the dark
    c.globalCompositeOperation='destination-out';const f=c.createLinearGradient(0,h*.82,0,h);f.addColorStop(0,'rgba(0,0,0,0)');f.addColorStop(1,'rgba(0,0,0,1)');c.fillStyle=f;c.fillRect(0,h*.8,w,h*.2);
  },1,1);
}
/** the jumpscare face (fallback when neither the Watcher model nor the mirror apparition is loaded) */
export function faceCanvas(){
  const cv=document.createElement('canvas');cv.width=512;cv.height=512;const c=cv.getContext('2d');if(!c)return cv;
  c.fillStyle='#000';c.fillRect(0,0,512,512);
  const g=c.createRadialGradient(256,250,20,256,260,190);g.addColorStop(0,'#d9dbd2');g.addColorStop(.7,'#9da19a');g.addColorStop(1,'#20221f');
  c.fillStyle=g;c.beginPath();c.ellipse(256,265,128,175,0,0,7);c.fill();
  c.fillStyle='#050505';for(const x of [200,312]){c.beginPath();c.ellipse(x,230,34,40,0,0,7);c.fill();}
  c.fillStyle='#e8e2d0';for(const x of [204,308]){c.beginPath();c.arc(x,232,3,0,7);c.fill();}
  c.fillStyle='#0a0303';c.beginPath();c.ellipse(256,362,40,62,0,0,7);c.fill();
  c.strokeStyle='rgba(4,4,4,.92)';c.lineWidth=5;for(let i=0;i<46;i++){const x=110+i*6.6;c.beginPath();c.moveTo(x,40);c.bezierCurveTo(x+Math.sin(i)*30,170,x-20+Math.cos(i*1.3)*40,320,x+Math.sin(i*2.1)*25,512);c.stroke();}
  return cv;
}
export function makeProps(scene,glow){
  const root=new T.Group();scene.add(root);
  const rust=basic(0x2c1a14),iron=basic(0x3a3d3e),brass=basic(0x7a5a2c),black=basic(0x060607),dark=basic(0x0d0a09);
  /* post box on the left gate pillar (below the name plaque, on the render face at z 8.45), flap hinged at the top */
  const post=new T.Group();post.position.set(-1.40,.99,8.51);root.add(post);
  add(post,BOX,rust,0,0,0,.24,.30,.12);add(post,BOX,dark,0,.05,.061,.16,.022,.004);add(post,BOX,rust,0,.16,0,.27,.025,.14);
  const flap=new T.Group();flap.position.set(0,.075,.063);post.add(flap);add(flap,BOX,rust,0,-.035,0,.19,.07,.01);
  /* key: glows faintly once dropped */
  const key=new T.Group();key.position.set(-1.35,.03,8.80);root.add(key);
  add(key,BOX,iron,0,0,0,.11,.012,.014);const ring=add(key,TOR,iron,-.07,0,0,.022,.022,.022);ring.rotation.x=Math.PI/2;add(key,BOX,iron,.05,0,.012,.012,.01,.022);
  const keyGlow=halo(key,glow,0,.04,0,.32,.45);key.visible=false;
  /* chain + padlock across the gate at the latch */
  const chain=new T.Group();chain.position.set(0,1.0,8.20);root.add(chain);
  const steel=basic(0x6a6c6a);
  for(let i=0;i<11;i++){const l=add(chain,TOR,steel,-.30+i*.06,Math.sin(i/10*Math.PI)*-.07,0,.04,.028,.04);l.rotation.y=i%2?Math.PI/2:0;}
  add(chain,BOX,brass,0,-.17,.03,.10,.11,.04);const shk=add(chain,TOR,steel,0,-.10,.03,.032,.04,.032);
  /* crow: body + two wings, bursts out of the box toward the camera */
  const crow=new T.Group();root.add(crow);crow.visible=false;
  const ds=new T.MeshBasicMaterial({color:0x060607,fog:true,side:T.DoubleSide});
  add(crow,BOX,black,0,0,0,.07,.07,.2);add(crow,BOX,black,0,.025,-.12,.05,.05,.06);add(crow,BOX,basic(0x2a2a26),0,.02,-.165,.012,.012,.04);
  const tail=new T.BufferGeometry();tail.setAttribute('position',new T.Float32BufferAttribute([0,0,.08, -.06,0,.22, .06,0,.22],3));add(crow,tail,ds,0,0,0);
  const wingGeo=sx=>{const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute([0,0,-.06, 0,0,.07, sx*.16,0,-.04, sx*.16,0,-.04, 0,0,.07, sx*.31,0,.05],3));return g;};
  const wings=[-1,1].map(sx=>{const wg=new T.Group();wg.position.set(sx*.03,.02,0);crow.add(wg);add(wg,wingGeo(sx),ds,0,0,0);return wg;});
  /* combination padlock on the back-room door hasp, 4 wheels */
  const lock=new T.Group();lock.position.set(.60,1.05,-22.98);root.add(lock);
  add(lock,BOX,brass,0,0,0,.075,.095,.035);const shackle=add(lock,TOR,iron,0,.07,0,.026,.034,.026);
  const wheels=[0,1,2,3].map(i=>{const w=add(lock,CYL,brass,-.027+i*.018,-.018,.02,.008,.014,.008);w.rotation.z=Math.PI/2;return w;});
  /* photo_alt: the child is gone (canvas painting, unlit, over the portrait under glass) */
  const altTex=tex(256,320,(c,w,h)=>{c.fillStyle='#6e5a3f';c.fillRect(0,0,w,h);const g=c.createRadialGradient(w*.5,h*.45,10,w*.5,h*.5,w*.7);g.addColorStop(0,'#c4a77a');g.addColorStop(1,'#4a3a26');c.fillStyle=g;c.fillRect(6,6,w-12,h-12);
    c.fillStyle='#2b2016';c.beginPath();c.ellipse(w*.33,h*.33,w*.07,h*.065,0,0,7);c.fill();c.fillRect(w*.24,h*.39,w*.18,h*.5);
    c.fillStyle='rgba(30,22,14,.35)';c.beginPath();c.ellipse(w*.66,h*.6,w*.09,h*.25,0,0,7);c.fill();
    for(let i=0;i<900;i++){c.fillStyle=`rgba(${Math.random()<.5?20:240},${Math.random()<.5?15:220},10,${Math.random()*.12})`;c.fillRect(Math.random()*w,Math.random()*h,2,2);}},1,1);
  const alt=new T.Mesh(new T.PlaneGeometry(.33,.40),new T.MeshBasicMaterial({map:altTex,fog:true,color:0x9a9088}));
  const altPivot=new T.Group();altPivot.position.set(-1.10,1.225,-3.30);altPivot.rotation.x=-.16;altPivot.add(alt);alt.position.z=.012;root.add(altPivot);altPivot.visible=false;
  /* the Watcher stand-in, the figure in the upstairs window, the corridor runner */
  const wTex=watcherTexture();
  const figMat=new T.MeshBasicMaterial({map:wTex,transparent:true,alphaTest:.35,fog:true,color:0xb9c0c0,side:T.DoubleSide});
  const figGeo=new T.PlaneGeometry(.62,1.78);figGeo.translate(0,.89,0);
  const fig=new T.Mesh(figGeo,figMat);fig.visible=false;root.add(fig);
  const winFig=new T.Mesh(figGeo,figMat);winFig.scale.setScalar(.7);winFig.position.set(1.23,3.36,.19);winFig.visible=false;root.add(winFig);
  const runner=new T.Mesh(figGeo,new T.MeshBasicMaterial({map:wTex,transparent:true,alphaTest:.35,fog:true,color:0x4c5050}));runner.visible=false;root.add(runner);
  let glb=null;const base=new Map();
  const P={post,flap,key,chain,crow,lock,wheels,altPivot};
  /* drive placeholder or glb node: n = glb node name, ph = placeholder */
  const node=n=>glb&&glb.nodes[n]||null;
  function attach(b){glb=b;for(const [n,o] of Object.entries(b.nodes))if(/^combo_/.test(n)&&o.parent&&!/^combo_/.test(o.parent.name||'')&&!o.userData.shifted){o.position.z+=-15.48;o.userData.shifted=true;o.updateMatrix();}for(const [n,o] of Object.entries(b.nodes))base.set(n,{p:o.position.clone(),r:o.rotation.clone(),v:o.visible});
    if(node('postbox'))post.visible=false;if(node('key'))key.visible=false;if(node('gate_chain'))chain.visible=false;if(node('crow'))crow.visible=false;if(node('combo_lock'))lock.visible=false;if(node('photo_alt'))altPivot.visible=false;
    const pa=node('photo_alt');if(pa)pa.visible=false;const k=node('key');if(k)k.visible=false;const c=node('crow');if(c)c.visible=false;}
  function release(){glb=null;base.clear();}
  const v3=new T.Vector3(),cam=new T.Vector3();
  let flapA=0,chainY=0,chainT=-1,lockT=-1;
  /** f: per-frame story values from main (see world.fx) */
  function apply(s,f,camera,dt,age){
    const k=Math.min(1,dt*8);
    flapA+=((s.key>0?-1.15:0)-flapA)*k;
    const gl=!!glb;
    /* post box */
    const pb=node('postbox'),pf=node('postbox_flap');
    if(pf){const b0=base.get('postbox_flap');pf.rotation.x=b0.r.x+flapA*1.65;}else flap.rotation.x=flapA;
    if(!pb)post.visible=true;
    /* key: falls out of the box (0.35 s), then lies glowing; hidden once picked up */
    const kn=node('key')||key,kb=base.get('key');
    const kt=f.keyT>=0?Math.min(1,f.keyT/.35):1;
    kn.visible=s.key===1;
    /* the faint glow follows whichever key is shown and is gone once it is picked up (also across reloads) */
    if(keyGlow.parent!==root){root.add(keyGlow);keyGlow.scale.setScalar(.36);}keyGlow.visible=s.key===1&&kn.visible;
    if(keyGlow.visible){kn.getWorldPosition(keyGlow.position);keyGlow.position.y+=.05;keyGlow.material.opacity=.32+.14*Math.sin(age*3.1);}
    if(s.key===1){const y=(1-kt*kt)*.95;if(kb){kn.position.copy(kb.p);kn.position.y+=y;}else key.position.y=.03+y;kn.rotation.y=(1-kt)*6;
}
    /* chain: drops when the gate is unlocked */
    const cn=node('gate_chain')||chain,cb=base.get('gate_chain');
    if(s.gateOpen){if(chainT<0)chainT=0;chainT+=dt;chainY=Math.min(.95,chainT*chainT*4.9);cn.visible=chainT<.55;}else{chainT=-1;chainY=0;cn.visible=true;}
    if(cb){cn.position.copy(cb.p);cn.position.y-=chainY;}else chain.position.y=1.0-chainY;
    if(!node('gate_chain'))shk.position.y=s.key===2&&s.gateOpen?-.03:-.07;
    /* crow: 0.8 s burst from the box toward (and past) the camera */
    const cr=node('crow')||crow;
    if(f.crowT>=0&&f.crowT<.8){const t=f.crowT/.8;cr.visible=true;camera.getWorldPosition(cam);v3.set(-1.40,1.045,8.70);
      v3.lerp(cam,Math.min(1,t*1.08));v3.y+=Math.sin(t*Math.PI)*.35-.1*t;v3.x+=(t*t)*.6;cr.position.copy(v3);cr.lookAt(cam);
      const fl=Math.sin(f.crowT*48);if(!node('crow')){wings[0].rotation.z=fl*.9;wings[1].rotation.z=-fl*.9;}else{const s2=.9+.2*Math.abs(fl);cr.scale.set(1,s2,1);}}
    else cr.visible=false;
    /* combination lock: wheels show the digits, rattles on a wrong code, falls when opened */
    const ln=node('combo_lock')||lock,lb=base.get('combo_lock');
    if(s.lockDone){if(lockT<0)lockT=0;lockT+=dt;}else lockT=-1;
    ln.visible=lockT<.95;
    /* glb lock: shackle pops (+12 mm, swings about Y), the hasp swings off, the staple follows the door */
    const sk=node('combo_shackle'),hs=node('combo_hasp'),stp=node('combo_staple');
    if(sk){const b0=base.get('combo_shackle');sk.position.copy(b0.p);sk.rotation.copy(b0.r);if(lockT>0){const k1=Math.min(1,lockT/.2);sk.position.y+=.012*k1;sk.rotation.y=b0.r.y+1.2*Math.min(1,Math.max(0,(lockT-.15)/.2));}}
    if(hs){const b0=base.get('combo_hasp');hs.rotation.y=b0.r.y+(lockT>0?1.6*Math.min(1,Math.max(0,(lockT-.3)/.3)):0);}
    if(stp&&f.doorRoomY!==undefined){const b0=base.get('combo_staple');stp.rotation.y=b0.r.y+f.doorRoomY;}
    const rat=f.rattleT>=0&&f.rattleT<.45?Math.sin(f.rattleT*70)*.012*(1-f.rattleT/.45):0;
    if(lb){ln.position.copy(lb.p);ln.position.x+=rat;if(lockT>.45)ln.position.y-=(lockT-.45)*(lockT-.45)*4.9;}else{lock.position.set(.60+rat,1.05-(lockT>0?lockT*lockT*4.9:0),-22.98);shackle.position.y=s.lockDone?.09:.07;}
    for(let i=0;i<4;i++){const wn=node(`combo_wheel_${i}`),d=(s.lockDigits?s.lockDigits[i]:0)*Math.PI/5;
      if(wn){const b0=base.get(`combo_wheel_${i}`);wn.rotation.x=b0.r.x+d;}else wheels[i].rotation.x=d;}
    /* radio dial needle */
    const rn=node('radio_needle'),rk=node('radio_knob');
    if(s.radio&&(rn||rk)){const fq=530+s.radio.p*1070;if(rn){const b0=base.get('radio_needle');rn.position.x=b0.p.x-.09+.18*Math.max(0,fq-550)/1050;}if(rk){const b0=base.get('radio_knob');rk.rotation.z=b0.r.z-s.radio.p*Math.PI*3;}}
    else{const rd=node('radio_dial');if(rd&&s.radio&&!rn){const b0=base.get('radio_dial');rd.rotation.z=b0.r.z-(s.radio.p-.5)*2.4;}}
    /* the photo changes: the child is gone */
    const pa=node('photo_alt');if(pa)pa.visible=s.photoAlt;else altPivot.visible=s.photoAlt;
    /* window figure (0.4 s), corridor runner (0.3 s) */
    winFig.visible=f.winT>=0&&f.winT<.4;if(winFig.visible){camera.getWorldPosition(cam);winFig.rotation.y=Math.atan2(cam.x-winFig.position.x,cam.z-winFig.position.z);}
    runner.visible=f.runT>=0&&f.runT<.3&&!f.runnerModel;if(runner.visible){const t=f.runT/.3;runner.position.set(-1.25+2.5*t,0,-7.2);runner.rotation.y=0;}
    if(gl&&!node('postbox'))post.visible=true;
  }
  /* ---------------- Aunt Alka's traces (placeholders until alka_props.glb) ---------------- */
  const A=new T.Group();root.add(A);
  const cupM=basic(0xd8d0c0),teaM=basic(0x6a3a18),woodM=basic(0x3a2416),shawlM=new T.MeshBasicMaterial({color:0x6e1f24,fog:true,side:T.DoubleSide}),paperM=new T.MeshBasicMaterial({color:0xcbb892,fog:true,side:T.DoubleSide}),rubber=basic(0x231a14);
  const cup=new T.Group();cup.position.set(...SPOT.chai);A.add(cup);add(cup,CYL,cupM,0,.035,0,.035,.07,.035);add(cup,CYL,teaM,0,.069,0,.031,.004,.031);add(cup,CYL,cupM,0,.002,0,.06,.004,.06);
  const steamTex=tex(64,128,(c,w,h)=>{const g=c.createRadialGradient(w/2,h*.7,2,w/2,h*.6,w*.5);g.addColorStop(0,'rgba(255,255,255,.55)');g.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=g;c.fillRect(0,0,w,h);},1,1);
  const steam=[0,1,2].map(i=>{const sp=new T.Sprite(new T.SpriteMaterial({map:steamTex,transparent:true,depthWrite:false,opacity:.3,fog:true}));sp.scale.set(.07,.16,1);cup.add(sp);return sp;});
  const shawlGeo=new T.PlaneGeometry(.55,.8,4,6);{const p=shawlGeo.attributes.position;for(let i=0;i<p.count;i++)p.setZ(i,Math.sin(p.getX(i)*9)*.025+Math.sin(p.getY(i)*7)*.02);}
  const shawlA=new T.Mesh(shawlGeo,shawlM);shawlA.position.set(SPOT.shawl_chair[0],.5,SPOT.shawl_chair[2]);shawlA.rotation.set(-1.1,Math.PI/2,0);A.add(shawlA);
  const shawlB=new T.Mesh(shawlGeo,shawlM);shawlB.position.set(...SPOT.shawl_rail);shawlB.rotation.set(0,-Math.PI/2,0);shawlB.visible=false;A.add(shawlB);
  const rocker=new T.Group();rocker.position.set(SPOT.rocker[0],0,SPOT.rocker[2]);A.add(rocker);const rk=new T.Group();rocker.add(rk);rocker.rotation.y=.6;
  add(rk,BOX,woodM,0,.42,0,.46,.05,.44);add(rk,BOX,woodM,0,.78,-.21,.46,.7,.05);for(const x of [-.2,.2]){add(rk,BOX,woodM,x,.21,0,.04,.42,.04);const r1=add(rk,TOR,woodM,x,.02,0,.42,.42,.08);r1.rotation.y=Math.PI/2;r1.scale.set(.06,.42,.42);}
  const chap=new T.Group();chap.position.set(...SPOT.chappals);A.add(chap);for(const x of [-.07,.07])add(chap,BOX,rubber,x,.01,0,.09,.018,.24);
  const puddle=new T.Mesh(new T.CircleGeometry(.22,16),new T.MeshBasicMaterial({color:0x1d2630,transparent:true,opacity:.55,fog:true,depthWrite:false}));puddle.rotation.x=-Math.PI/2;puddle.position.set(SPOT.chappals[0],.004,SPOT.chappals[2]);A.add(puddle);
  const phone=new T.Group();phone.position.set(SPOT.phone[0],.72,SPOT.phone[2]);A.add(phone);add(phone,BOX,basic(0x111111),0,.04,0,.16,.08,.2);add(phone,BOX,basic(0x161616),0,.1,0,.2,.04,.06);
  const letters=[1,2,3].map(i=>{const m=new T.Mesh(new T.PlaneGeometry(.16,.21),paperM);m.position.set(...SPOT['letter_'+i]);m.position.y+=.012;m.rotation.set(-Math.PI/2,0,.4*i);A.add(m);return m;});
  const letterGlow=letters.map(l=>{const h=halo(A,glow,l.position.x,l.position.y+.05,l.position.z,.3,.25);return h;});
  /* reflections: her figure in the glass (window, photo, radio face) */
  const reflMat=new T.MeshBasicMaterial({map:wTex,transparent:true,opacity:0,depthWrite:false,fog:true,color:0xbfc6c6});
  const refl={window:[3.05,1.32,-.19,0,0,.42,.95],photo:[-1.10,1.21,-3.278,-.16,0,.15,.26],radio:[3.045,1.20,-3.176,0,0,.07,.12]};
  const reflQ={};for(const k in refl){const r=refl[k],m=new T.Mesh(new T.PlaneGeometry(1,1),reflMat);m.position.set(r[0],r[1],r[2]);m.rotation.set(r[3],k==='window'?Math.PI:0,0);m.scale.set(r[5],r[6],1);m.visible=false;m.renderOrder=4;A.add(m);reflQ[k]=m;}
  /* frosted glass upstairs: a shadow passing behind it */
  const frost=new T.Mesh(figGeo,new T.MeshBasicMaterial({map:wTex,transparent:true,alphaTest:.3,color:0x050506,opacity:.7,fog:false}));frost.scale.setScalar(.62);frost.visible=false;A.add(frost);
  let ag=null;const abase=new Map();
  const an=n=>ag&&ag.nodes[n]||null;
  function attachAlka(b){ag=b;for(const [n,o] of Object.entries(b.nodes))abase.set(n,{p:o.position.clone(),r:o.rotation.clone()});
    if(an('alka_chai'))cup.visible=false;if(an('alka_rocker'))rocker.visible=false;if(an('alka_chappals')){chap.visible=false;}if(an('alka_phone'))phone.visible=false;
    if(an('alka_shawl_chair'))shawlA.visible=false;if(an('alka_shawl_rail'))shawlB.visible=false;for(let i=0;i<3;i++)if(an('alka_letter_'+(i+1)))letters[i].visible=false;}
  function releaseAlka(){ag=null;abase.clear();}
  /** world positions of Alka's things (glb nodes when loaded) */
  function alkaSpot(name,out){const n=an('alka_'+name);if(n){n.getWorldPosition(out);return true;}return false;}
  function applyAlka(s,f,camera,dt,age){
    const a=s.a;A.visible=!!a&&!['ride','parked'].includes(s.phase);if(!a)return;
    /* steam curls up from the cup */
    for(let i=0;i<3;i++){const t=(age*.35+i/3)%1,sp=steam[i];sp.position.set(Math.sin(age*1.3+i*2)*.015*t,.09+t*.2,0);sp.material.opacity=.32*Math.sin(t*Math.PI);sp.scale.set(.05+t*.06,.12+t*.1,1);}
    const st=an('alka_steam');if(st){const b0=abase.get('alka_steam');st.scale.setScalar(1+.08*Math.sin(age*2.1));st.position.y=b0.p.y+.01*Math.sin(age*1.4);}
    /* the shawl */
    const onRail=a.shawl==='rail';const sc=an('alka_shawl_chair')||shawlA,sr=an('alka_shawl_rail')||shawlB;sc.visible=!onRail;sr.visible=onRail;
    /* the rocking chair rocks until you look at it */
    const rr=an('alka_rocker');const rot=Math.sin(age*2.2)*.12*a.rock;if(rr){const b0=abase.get('alka_rocker');rr.rotation.z=b0.r.z+rot;}else rk.rotation.x=rot;
    /* letters: gone once picked up; a faint glint until then (letter 1 only once the post box has been opened) */
    for(let i=0;i<3;i++){const ln=an('alka_letter_'+(i+1))||letters[i],show=!a.letters[i]&&(i>0||s.key>=1);ln.visible=show;letterGlow[i].visible=show&&!ag;letterGlow[i].material.opacity=.18+.08*Math.sin(age*2.4+i);}
    const ph=an('alka_phone_handset');if(ph){const b0=abase.get('alka_phone_handset');const r=a.phone==='ringing'&&(age%2.4)<1.2;ph.position.y=b0.p.y+(r?Math.abs(Math.sin(age*60))*.006:0);ph.rotation.z=b0.r.z+(r?Math.sin(age*75)*.04:0);}
    /* steam: a soft alpha plane, turned to you, breathing */
    if(st){if(!st.userData.ok){st.traverse(o=>{if(o.isMesh){o.material.transparent=true;o.material.depthWrite=false;o.material.blending=T.AdditiveBlending;}});st.userData.ok=true;}camera.getWorldPosition(cam);st.rotation.y=Math.atan2(cam.x-st.position.x,cam.z-st.position.z);st.traverse(o=>{if(o.isMesh)o.material.opacity=.35+.2*Math.sin(age*1.7);});}
    /* reflection */
    for(const k in reflQ)reflQ[k].visible=f.reflect===k;if(f.reflect){reflMat.opacity=Math.min(.6,(f.reflectT||0)*1.5);if(f.reflTex&&reflMat.map!==f.reflTex){reflMat.map=f.reflTex;reflMat.needsUpdate=true;}}
    /* frosted glass shadow: 2.4 s across */
    const ft=f.frostT;frost.visible=ft>=0&&ft<2.4;if(frost.visible){const k=ft/2.4;frost.position.set(SPOT.frost[0]-.45+.9*k,SPOT.frost[1]-.95,SPOT.frost[2]);camera.getWorldPosition(cam);frost.rotation.y=0;frost.material.opacity=.7*Math.sin(k*Math.PI);}
  }
  return {root,attach,release,apply,fig,figMat,P,attachAlka,releaseAlka,applyAlka,alkaSpot,alkaGroup:A};
}
