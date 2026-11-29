/* Encounter director (v8): tension, not a fixed timer.
   - tension 0..1 rises with time at midnight (faster with an overlay open / on progress), drops after encounters
   - beats fire at random in a window (systems.js DIRECTOR.timing per chapter; shorter with tension)
   - a bag of beats keeps ~1 in 3 a fake-out; at midnight a fake can TURN REAL: silence, then the real thing
   - the same encounter never twice in a row
   Types: glimpse (also 'drag' along the floor) · peek · lookaway ('stand' in the torchlight) · crawl (ceiling, limbs wrong)
   · behind (→ face_close) · reflection (black TV / window / photo glass) · reach (an arm from a dark doorway) · torchout
   (the torch dies when she's near) · tvstatic (her in the snow) · hunt (the only one that can cost a life).
   Pure-ish state on s.e; ctx gives the view tests; emit(event,data) tells main.js what to play/show. */
import { barriers, freeAt } from './rules.js';
import { ROOMS, clear, inRoom, setLevel } from './watcher.js';
import { NODES, roomAt } from './layout.js';
import { ENCOUNTERS, FAKES, DIRECTOR, CHAIN, on } from './systems.js';
export const E={HUNT_GAP:50,HUNT_CAUGHT:60,AWAY:.6};
export function newEncounters(){return {tension:.15,next:-1,last:'',key:'',type:'',t:0,x:0,z:0,y:0,yaw:0,vis:false,anim:'',phase:'',seen:0,away:0,approaches:0,
  surf:-1,face:0,huntAt:-99,huntCool:-99,hunts:0,beats:0,fakes:0,chained:0,counts:{},keyCounts:{},log:[],enabled:true,chain:null,torchOff:0,tv:0,bag:null};}
/* hallway crossings / far-end floor drags: [ax,az,bx,bz] */
const CROSS=[[-1.25,-8.6,1.25,-8.6],[-1.25,-12.4,1.25,-12.4],[-1.25,-17.5,1.25,-17.5],[-1.25,-20.2,1.25,-20.2],[-1.2,-22.2,1.2,-22.2],[-4.3,-4.95,-2.9,-4.95],[2.0,-4.95,4.3,-4.95],[1.2,-6.9,-1.2,-7.0]];
/* doorframes she peeks from: [jamb x (room-side wall face), jamb z, her yaw, zone you must be in, dark-section only] */
const PEEK=[[-1.63,-6.6,-Math.PI/2,'hall'],[-1.63,-13.0,-Math.PI/2,'hall'],[-1.63,-15.8,-Math.PI/2,'hall',1],[1.63,-7.3,Math.PI/2,'hall'],[1.63,-12.4,Math.PI/2,'hall'],[1.63,-16.6,Math.PI/2,'hall',1],[-.7,-22.96,Math.PI,'hall',1]];
/* reach: a dark side doorway; she stands inside, arm out into the hall: [x,z,yaw (facing the hall)] */
const REACH=[[-1.9,-7.1,-Math.PI/2],[-1.9,-13.5,-Math.PI/2],[-1.9,-16.3,-Math.PI/2],[1.9,-6.8,Math.PI/2],[1.9,-11.9,Math.PI/2],[1.9,-16.0,Math.PI/2]];
/* reflective surfaces: [x,y,z, nx,nz, name] (normal = the side you look from) */
export const SURF=[[-2.05,1.02,-4.68,0,1,'tv'],[6.28,1.4,-7.6,-1,0,'gwindow'],[-1.10,1.225,-3.29,0,1,'photo']];
const ang=(s,yaw,x,z)=>{const dx=x-s.x,dz=z-s.z,d=Math.hypot(dx,dz)||1e-3;return Math.acos(Math.max(-1,Math.min(1,(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d)));};
const pick=(list,rand)=>list[Math.floor(rand()*list.length)];
const T=s=>DIRECTOR.timing[s.ch]||DIRECTOR.timing[5];
function schedule(s,e,ctx){const [a,b]=T(s).win,w=b-(b-a)*e.tension;e.next=s.age+w*(ctx.overlay?.6:1)*(.7+.6*ctx.rand());}
export function bump(e,v){e.tension=Math.max(0,Math.min(1,e.tension+v));}
function end(s,e,emit,react){const t=e.type,k=e.key;e.vis=false;e.type='';e.phase='';e.last=k;e.torchOff=0;e.tv=0;bump(e,t==='hunt'?-.6:-.3);emit('end',{type:t,key:k,react});}
const zone=s=>roomAt(s.x,s.z,s.lvl||0);
function options(s,e,ctx){
  const o=[];
  for(const k in ENCOUNTERS){const c=ENCOUNTERS[k],t=c.type||k;
    if(!on(c.when,s)||k===e.last)continue;if(c.max!==undefined&&(e.keyCounts[k]||0)>=c.max)continue;if(ctx.overlay&&!c.duringPuzzle)continue;
    if(c.dark&&!(s.z<-14&&s.z>-21))continue;
    if(t==='glimpse'&&!crossing(s,e,ctx,false,c))continue;
    if(t==='reflection'&&surface(s,ctx)<0)continue;
    if(t==='peek'&&!peekSpot(s,ctx,false,null,c))continue;
    if(t==='crawl'&&!crawlSpot(s,ctx,false))continue;
    if(t==='reach'&&!reachSpot(s,ctx,false))continue;
    if(t==='lookaway'&&!lookSpot(s,ctx))continue;
    if(t==='hunt'&&!(s.age-e.huntAt>E.HUNT_GAP&&s.age>e.huntCool&&!ctx.speaking))continue;
    o.push(k);}
  return o;
}
function crossing(s,e,ctx,apply,c){
  setLevel(s.lvl);const bs=barriers(s);let best=null;const far=c&&c.anim==='drag';
  for(const cr of CROSS){const mx=(cr[0]+cr[2])/2,mz=(cr[1]+cr[3])/2,d=Math.hypot(mx-s.x,mz-s.z);if(d<(far?4.5:2.6)||d>11)continue;
    const a=ang(s,ctx.yaw,mx,mz);if(far?a>.5:(a<.2||a>.95))continue;if(!clear(bs,s.x,s.z,mx,mz,.2))continue;best=cr;break;}
  if(best&&apply){const flip=ctx.rand()<.5;e.ax=flip?best[2]:best[0];e.az=flip?best[3]:best[1];e.bx=flip?best[0]:best[2];e.bz=flip?best[1]:best[3];}
  return !!best;
}
function peekSpot(s,ctx,apply,e,c){
  setLevel(s.lvl);const bs=barriers(s),zn=zone(s);
  for(const p of PEEK){if(p[3]!==zn)continue;if(p[4]&&!(s.roomAjar||s.roomOpen)&&p[1]<-22)continue;if(c&&c.dark&&!p[4])continue;
    const d=Math.hypot(p[0]-s.x,p[1]-s.z);if(d<2.2||d>9)continue;
    const cc=Math.cos(p[2]),sn=Math.sin(p[2]),hx=p[0]-cc*.12,hz=p[1]+sn*.12;
    if(ang(s,ctx.yaw,hx,hz)>.65)continue;if(!clear(bs,s.x,s.z,hx,hz,.45))continue;
    if(apply){e.yaw=p[2];e.x=p[0]-(-.14*cc-.12*sn);e.z=p[1]-(.14*sn-.12*cc);}return true;}
  return false;
}
function crawlSpot(s,ctx,apply,e){
  for(const k of ['c1','c2','c3','c4','c5']){const n=NODES[k];if(n[3]!==zone(s))continue;const d=Math.hypot(n[0]-s.x,n[2]-s.z);if(d<3||d>9)continue;
    if(ctx.see(n[0],2.7,n[2])<0||ang(s,ctx.yaw,n[0],n[2])>.7)continue;
    if(apply){e.x=n[0];e.z=n[2];e.y=2.72;const dz=Math.sign(s.z-n[2])||1;e.ax=n[0];e.az=n[2];e.bx=n[0];e.bz=n[2]+dz*Math.min(3.2,d-1.6);e.yaw=dz>0?Math.PI:0;}return true;}
  return false;
}
function reachSpot(s,ctx,apply,e){
  for(const r of REACH){const d=Math.hypot(r[0]-s.x,r[1]-s.z);if(d<1.4||d>3.6)continue;const a=ang(s,ctx.yaw,r[0],r[1]);if(a<.25||a>1.0)continue;
    if(apply){e.x=r[0];e.z=r[1];e.yaw=r[2];}return true;}
  return false;
}
function surface(s,ctx){for(let i=0;i<SURF.length;i++){const f=SURF[i],dx=f[0]-s.x,dz=f[2]-s.z,d=Math.hypot(dx,dz);if(d>3.8||d<.5)continue;
  if((-dx*f[3]-dz*f[4])/d<.5)continue;if(ang(s,ctx.yaw,f[0],f[2])<.55)return i;}return -1;}
/** a free floor spot in your room, in the torch's reach ahead (2.8–6 m), in line of sight */
function lookSpot(s,ctx){const zn=zone(s),b=ROOMS[zn];if(!b)return null;setLevel(s.lvl);const bs=barriers(s);
  for(let i=0;i<40;i++){const x=b[0]+.3+ctx.rand()*(b[1]-b[0]-.6),z=b[2]+.3+ctx.rand()*(b[3]-b[2]-.6),d=Math.hypot(x-s.x,z-s.z);
    if(d<2.8||d>6.5||!freeAt(s,x,z,bs,.3)||!clear(bs,x,z,s.x,s.z,.3))continue;if(ang(s,ctx.yaw,x,z)>.32)continue;return [x,z];}return null;}
function fakeName(s,ctx){return pick(FAKES[s.ch]||FAKES[5],ctx.rand);}
/** start a beat now */
export function beat(s,e,ctx,emit,force){
  e.beats++;
  const opts=options(s,e,ctx);
  if(!e.bag||!e.bag.length){const f=T(s).fake;e.bag=f>=.5?[true,false]:[true,false,false];for(let i=e.bag.length-1;i>0;i--){const j=Math.floor(ctx.rand()*(i+1));[e.bag[i],e.bag[j]]=[e.bag[j],e.bag[i]];}}
  const fake=!force&&(e.bag.pop()||!opts.length);
  if(fake){e.fakes++;const name=fakeName(s,ctx);e.log.push([+s.age.toFixed(1),'fake:'+name]);emit('fake',{name});bump(e,-.05);
    /* the fake-out that turns real: silence, then her */
    if(s.ch===5&&ctx.rand()<CHAIN.p){const sil=CHAIN.silence[0]+ctx.rand()*(CHAIN.silence[1]-CHAIN.silence[0]);e.chain={at:s.age+1.2+sil,into:pick(CHAIN.into,ctx.rand)};emit('silence',{at:s.age+1.2,sec:sil});}
    return 'fake';}
  let key=force||'';
  if(!key){const Wt={};for(const k of opts){const c=ENCOUNTERS[k];Wt[k]=c.weight+(c.tensionWeight||0)*e.tension*e.tension;}let sum=0;for(const k of opts)sum+=Wt[k];let r=ctx.rand()*sum;key=opts[opts.length-1];for(const k of opts){r-=Wt[k];if(r<=0){key=k;break;}}}
  return startType(s,e,ctx,emit,key);
}
/** start an encounter by table key (or plain type) */
export function startType(s,e,ctx,emit,key){
  const c=ENCOUNTERS[key]||{},type=c.type||key;
  e.type=type;e.key=key;e.t=0;e.phase='';e.vis=false;e.tt=0;e.seen=0;e.away=0;e.approaches=0;e.face=0;e.y=0;e.torchOff=0;e.tv=0;e.anim='';
  switch(type){
    case 'glimpse':if(!crossing(s,e,ctx,true,c))return abort(e);e.x=e.ax;e.z=e.az;e.vis=true;e.anim=c.anim||'glimpse';e.len=Math.hypot(e.bx-e.ax,e.bz-e.az);e.yaw=Math.atan2(-(e.bx-e.ax),-(e.bz-e.az));e.speed=c.anim==='drag'?1.3:2.3;break;
    case 'lookaway':{const p=lookSpot(s,ctx);if(!p)return abort(e);e.x=p[0];e.z=p[1];e.vis=true;e.anim='stand';e.phase='wait';break;}
    case 'behind':{const a=Math.PI*(.85+ctx.rand()*.3),fx=-Math.sin(ctx.yaw),fz=-Math.cos(ctx.yaw),cc=Math.cos(a),sn=Math.sin(a);
      e.x=s.x+(fx*cc-fz*sn)*1.1;e.z=s.z+(fx*sn+fz*cc)*1.1;e.phase='steps';emit('behind',{x:e.x,z:e.z});break;}
    case 'reflection':{const i=surface(s,ctx);if(i<0)return abort(e);e.surf=i;e.phase='show';emit('reflect',{surf:SURF[i][5]});break;}
    case 'peek':if(!peekSpot(s,ctx,true,e,c))return abort(e);e.vis=true;e.anim='peek';e.phase='out';break;
    case 'crawl':if(!crawlSpot(s,ctx,true,e))return abort(e);e.vis=true;e.anim='crawl';e.phase='crawl';break;
    case 'reach':if(!reachSpot(s,ctx,true,e))return abort(e);e.vis=true;e.anim='reach';e.phase='reach';break;
    case 'torchout':e.phase='dark';e.torchOff=1;emit('torchout',{});break;
    case 'tvstatic':e.phase='tv';e.tv=.25;emit('tv',{});break;
    case 'hunt':e.huntAt=s.age;e.hunts++;emit('hunt',{});break;
  }
  e.counts[type]=(e.counts[type]||0)+1;e.keyCounts[key]=(e.keyCounts[key]||0)+1;e.log.push([+s.age.toFixed(1),key]);emit('start',{type,key});
  if(e.vis&&type==='lookaway')e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));
  return type;
}
function abort(e){e.type='';e.key='';e.vis=false;return '';}
/** advance. ctx: {yaw, rand, overlay, speaking, hunting, see(x,y,z)→angle|-1, lit(x,y,z)→bool (in the torch), jumpscares} */
export function update(s,e,dt,ctx,emit){
  if(!on(DIRECTOR.when,s)){if(e.type&&e.type!=='hunt')end(s,e,emit,false);e.chain=null;return;}
  if(e.type==='hunt'){if(!ctx.hunting)end(s,e,emit,false);return;}
  if(e.type){e.t+=dt;step(s,e,dt,ctx,emit);return;}
  if(!e.enabled)return;
  if(e.chain&&s.age>=e.chain.at&&!ctx.hunting){const into=e.chain.into;e.chain=null;e.chained++;const t=options(s,{...e,last:''},ctx).includes(into)?into:'behind';e.log.push([+s.age.toFixed(1),'chain→'+t]);startType(s,e,ctx,emit,t);return;}
  if(e.chain)return;
  if(s.ch===5)bump(e,dt*(ctx.overlay?.012:.006));
  if(e.next<0){schedule(s,e,ctx);return;}
  if(s.age<e.next||ctx.hunting||ctx.speaking)return;
  if(s.ch===2&&Object.values(e.keyCounts).reduce((a,b)=>a+b,0)>=T(s).cap){e.next=s.age+999;return;}
  schedule(s,e,ctx);
  beat(s,e,ctx,emit);
}
function step(s,e,dt,ctx,emit){
  const see=ctx.see(e.x,(e.y||0)+1.5,e.z);
  switch(e.type){
    case 'glimpse':{const k=Math.min(1,e.t*e.speed/e.len);e.x=e.ax+(e.bx-e.ax)*k;e.z=e.az+(e.bz-e.az)*k;
      if((see>=0&&see<.1&&e.anim!=='drag')||k>=1)end(s,e,emit,true);break;}
    case 'lookaway':{/* standing in the torchlight: seen → still; look away → gone, or closer; the 3rd approach is a hunt */
      if(see>=0){e.seen+=dt;e.away=0;if(e.phase==='wait'&&e.seen>.25){e.phase='seen';emit('seen',{});}}
      else if(e.phase==='seen'){e.away+=dt;if(e.away>E.AWAY){
        if(ctx.rand()<.35||e.approaches>=3||s.ch!==5){end(s,e,emit,true);break;}
        e.approaches++;e.anim=e.approaches===2?'crouch':'stand';const nx=e.x+(s.x-e.x)*.45,nz=e.z+(s.z-e.z)*.45;setLevel(s.lvl);const bs=barriers(s);
        if(Math.hypot(nx-s.x,nz-s.z)>1.3&&freeAt(s,nx,nz,bs,.3)&&inRoom(nx,nz,.2)){e.x=nx;e.z=nz;}e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));e.phase='seen';e.away=0;
        if(e.approaches>=3&&ENCOUNTERS.hunt&&on(ENCOUNTERS.hunt.when,s)){e.vis=false;emit('escalate',{x:e.x,z:e.z});e.type='hunt';e.huntAt=s.age;e.hunts++;e.counts.hunt=(e.counts.hunt||0)+1;e.log.push([+s.age.toFixed(1),'hunt(escalated)']);break;}
        emit('move',{});}}
      if(e.t>(e.phase==='wait'?9:20))end(s,e,emit,false);break;}
    case 'behind':{/* steps + breath behind you; turn and: nothing — or her face, right there */
      const a=ang(s,ctx.yaw,e.x,e.z);
      if(e.phase==='steps'&&a<.65&&e.t>.3){e.phase='turned';if(ctx.jumpscares&&ctx.rand()<.6){e.vis=true;e.anim='face';e.face=.42;e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));emit('face',{});}}
      else if(e.vis){e.face-=dt;if(e.face<=0){e.vis=false;emit('vanish',{});}}
      if((e.phase==='turned'&&!e.vis&&e.t>.5)||e.t>5)end(s,e,emit,true);break;}
    case 'reflection':{const f=SURF[e.surf],a=ang(s,ctx.yaw,f[0],f[2]);if(a>1.7||e.t>6||Math.hypot(f[0]-s.x,f[2]-s.z)>4.4)end(s,e,emit,a>1.7);break;}
    case 'peek':{const hx=e.x+(-Math.cos(e.yaw))*.26,a2=ctx.see(hx,1.5,e.z);if(e.t>1.15&&a2>=0&&a2<.15)e.seen+=dt;if(e.seen>=.5||e.t>2.9)end(s,e,emit,true);break;}
    case 'crawl':{/* across the ceiling toward you; held in the light: the head snaps round, then she scurries off */
      if(e.phase==='crawl'){const k=Math.min(1,e.t/2.6);e.x=e.ax+(e.bx-e.ax)*k;e.z=e.az+(e.bz-e.az)*k;if(see>=0&&see<.35)e.seen+=dt;
        if(e.seen>.55||k>=1){e.phase='snap';e.tt=e.t;e.anim='snap';emit('snap',{});}}
      else if(e.phase==='snap'){if(e.t-e.tt>.55){e.phase='flee';e.tt=e.t;e.anim='crawl';e.fd=-Math.sign(e.bz-e.az)||1;e.yaw+=Math.PI;e.fz=e.z;}}
      else{const k=(e.t-e.tt)*4.2;e.z=e.fz+e.fd*k;if(e.t-e.tt>1.1||see<0)end(s,e,emit,true);}
      if(e.t>7)end(s,e,emit,false);break;}
    case 'reach':{/* in the light she snatches the arm back */const lit=ctx.lit(e.x,1.3,e.z);if(lit)e.seen+=dt;
      if(e.seen>.22&&e.phase==='reach'){e.phase='back';e.tt=e.t;emit('hiss',{x:e.x,z:e.z});}
      if((e.phase==='back'&&e.t-e.tt>.35)||e.t>4.5)end(s,e,emit,true);break;}
    case 'torchout':{/* 2 s of black, breath at your ear; the light comes back on her */
      if(e.phase==='dark'&&e.t>2.1){e.phase='lit';e.torchOff=0;e.tt=e.t;const fx=-Math.sin(ctx.yaw),fz=-Math.cos(ctx.yaw),d=ctx.jumpscares?1.15:3.0;
        setLevel(s.lvl);const bs=barriers(s);let x=s.x+fx*d,z=s.z+fz*d;if(!freeAt(s,x,z,bs,.2)){x=s.x+fx*.9;z=s.z+fz*.9;}
        e.x=x;e.z=z;e.vis=true;e.anim=ctx.jumpscares?'face':'stand';e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));emit('torchback',{close:ctx.jumpscares});}
      if(e.phase==='lit'&&e.t-e.tt>(ctx.jumpscares?.45:1.1)){e.phase='gone';e.vis=false;e.torchOff=.5;e.tt=e.t;emit('vanish',{});}
      if(e.phase==='gone'){e.torchOff=e.t-e.tt<.35?.6:0;if(e.t-e.tt>.4)end(s,e,emit,true);}break;}
    case 'tvstatic':{/* her in the snow: closer every time you look away; look long enough and it pops off */
      const f=SURF[0],a=ctx.see(f[0],f[1],f[2]);if(a>=0&&a<.6){e.seen+=dt;if(e.phase==='tv'&&e.away>.6){e.tv=Math.min(1,e.tv+.25);emit('move',{});}e.away=0;e.phase='seen';}else{e.away+=dt;}
      if(e.seen>3.2||e.t>14||e.tv>=1&&e.seen>1.2){end(s,e,emit,true);emit('tvoff',{});}else if(e.phase==='seen'&&a<0)e.phase='tv';break;}
  }
}
export function huntOver(s,e,caught){if(caught)e.huntCool=s.age+E.HUNT_CAUGHT;e.huntAt=s.age;}
export function stats(e){return {beats:e.beats,fakes:e.fakes,chained:e.chained,fakeShare:e.beats?+(e.fakes/e.beats).toFixed(2):0,counts:{...e.counts},tension:+e.tension.toFixed(2)};}
