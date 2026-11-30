/* The Watcher's Hunts (v8): the close-your-eyes presence, 3 lives. Pure state on s.w; main.js turns events into sound,
   light and UI. idle → warn (2.6 s; +0.8 s the first time ever) → eyes closed (or breath held while hiding) → pass (3.5 s)
   → gone; not closed → 0.5 s grace → caught → lunge (1.0 s) → black (1.8 s) → respawn / game over.
   Placement: inside the room the player is in (layout.js bounds), on free floor, in line of sight; the pass stays inside
   the rooms, clear of walls/furniture, never closer than 0.9 m. No valid spot → retry in 3 s. */
import { freeAt, barriers } from './rules.js';
import { ROOMS as LROOMS, DOORS as LDOORS, NODES, roomAt } from './layout.js';
export const W={WARN:2.6,FIRST:.8,PASS:3.5,GRACE:.5,LUNGE:1.0,BLACK:1.8,FADE:.9,RANDOM_MIN:45,RANDOM_MAX:80,RANDOM_CAP:4,GAP:20,RETRY:3,RESUME:1.5,SIDE:.9};
export function newWatcher(){return {state:'idle',t:0,kind:'',x:0,z:-6,yaw:0,ax:0,az:0,mx:0,mz:0,bx:0,bz:0,grace:0,hold:0,closedFor:0,randomLeft:W.RANDOM_CAP,nextRandom:-1,afterPhoto:-1,lastEnd:-99,retryAt:-1,forcedRadio:false,forcedLock:false,autoRandom:false,ex:0,ez:0,walking:false,count:0,survived:0,caught:0,failed:0,warnLen:W.WARN,enabled:true};}
/* rooms: id → [minX, maxX, minZ, maxZ] (ground floor + roof share x/z; the level is checked by the caller) */
export const ROOMS={};for(const k in LROOMS)ROOMS[k]=LROOMS[k].slice(0,4);
const MIN={living:2.0,hall:1.6,room:1.5};export const MIN_D=new Proxy({},{get:(o,k)=>MIN[k]||1.5});
/* spots she likes: her floor waypoints in that room */
const SPOTS={};for(const k in NODES){const n=NODES[k];if(n[1]>.5&&n[3]!=='roof')continue;(SPOTS[n[3]]=SPOTS[n[3]]||[]).push([n[0],n[2]]);}
/** the room of a point; outside the house → 'out' */
export function zoneOf(x,z,lvl=0){if(z===undefined){z=x;x=0;}if(z>-.17&&lvl===0)return 'out';return roomAt(x,z,lvl,0)||(lvl===1?'roof':'hall');}
let LV=0;/* the level the current query runs on (set by start/valid from s.lvl) */
export const setLevel=l=>{LV=l||0;};
export const inRoom=(x,z,r=.15)=>roomAt(x,z,LV,r);
const DOORLIST=Object.values(LDOORS).filter(d=>!d.closed&&d.b!=='out');
const inDoor=(x,z)=>DOORLIST.some(d=>d.axis==='z'?Math.abs(x-d.x)<.45&&Math.abs(z-d.z)<d.w/2-.1:Math.abs(z-d.z)<.45&&Math.abs(x-d.x)<d.w/2-.1);
/** straight line a→b crosses no wall/furniture box and stays in the rooms (doorways between rooms are allowed) */
export function clear(bs,ax,az,bx,bz,skipEnd=0){
  const d=Math.hypot(bx-ax,bz-az),n=Math.max(1,Math.ceil(d/.1));
  for(let i=0;i<=n;i++){const f=i/n;if(d*(1-f)<skipEnd)break;const x=ax+(bx-ax)*f,z=az+(bz-az)*f;
    if(!inRoom(x,z,0)&&!inDoor(x,z))return false;
    for(const b of bs)if(x>b[0]&&x<b[2]&&z>b[1]&&z<b[3])return false;}
  return true;
}
const segFree=(s,bs,ax,az,bx,bz)=>{const d=Math.hypot(bx-ax,bz-az),n=Math.max(1,Math.ceil(d/.12));for(let i=0;i<=n;i++){const f=i/n,x=ax+(bx-ax)*f,z=az+(bz-az)*f;if(!inRoom(x,z,.1)&&!inDoor(x,z))return false;if(!freeAt(s,x,z,bs,.18))return false;}return true;};
/** distance from point p to segment a→b */
function segDist(px,pz,ax,az,bx,bz){const dx=bx-ax,dz=bz-az,l2=dx*dx+dz*dz||1e-6,t=Math.max(0,Math.min(1,((px-ax)*dx+(pz-az)*dz)/l2));return Math.hypot(ax+dx*t-px,az+dz*t-pz);}
export function valid(s,bs,x,z,zone){
  const b=ROOMS[zoneOf(x,z,s.lvl)];if(!b||!(x>b[0]+.25&&x<b[1]-.25&&z>b[2]+.25&&z<b[3]-.25))return false;
  const d=Math.hypot(x-s.x,z-s.z);if(d<MIN_D[zone]||d>7.5)return false;
  return freeAt(s,x,z,bs,.3)&&clear(bs,x,z,s.x,s.z,.3);
}
/** pick her spot and her pass path; false when nothing valid */
function place(s,w,rand){
  setLevel(s.lvl);const bs=barriers(s),zone=zoneOf(s.x,s.z,s.lvl),fx=-Math.sin(s.yawNow||0),fz=-Math.cos(s.yawNow||0);
  const cand=[];
  for(const [x,z] of SPOTS[zone]||[])if(valid(s,bs,x,z,zone))cand.push([x,z,1]);
  /* the long hallway: anywhere along it ahead of or behind you */
  if(zone==='hall')for(const dz of [-2.4,-3.6,2.4,3.6]){const z=s.z+dz;if(valid(s,bs,0,z,zone))cand.push([0,z,1]);}
  /* behind the player (90–180° from the view direction) */
  for(let i=0;i<12;i++){const ang=Math.PI*(.5+rand())*(rand()<.5?-1:1),dist=MIN_D[zone]+rand()*.8;
    const c=Math.cos(ang),sn=Math.sin(ang),x=s.x+(fx*c-fz*sn)*dist,z=s.z+(fx*sn+fz*c)*dist;
    if(valid(s,bs,x,z,zone)){cand.push([x,z,1.4]);break;}}
  /* anywhere else in the room */
  if(!cand.length&&ROOMS[zone]){const b=ROOMS[zone];for(let i=0;i<30;i++){const x=b[0]+rand()*(b[1]-b[0]),z=b[2]+rand()*(b[3]-b[2]);if(valid(s,bs,x,z,zone)){cand.push([x,z,1]);break;}}}
  if(!cand.length)return false;
  let pick=cand[0];
  if(cand.length>1){let sum=0;for(const c of cand)sum+=c[2];let r=rand()*sum;for(const c of cand){r-=c[2];if(r<=0){pick=c;break;}}}
  w.x=w.ax=pick[0];w.z=w.az=pick[1];w.yaw=Math.atan2(-(s.x-w.x),-(s.z-w.z));
  /* the pass: spot → beside you (≥0.9 m to the side) → past you; try both sides and a few offsets */
  const vx=s.x-w.x,vz=s.z-w.z,l=Math.hypot(vx,vz)||1,ux=vx/l,uz=vz/l,px=-uz,pz=ux,first=rand()<.5?-1:1;
  for(const off of [1.0,1.25,1.5,1.8])for(const side of [first,-first]){
    const mx=s.x+px*off*side,mz=s.z+pz*off*side;
    if(segDist(s.x,s.z,w.ax,w.az,mx,mz)<W.SIDE||!segFree(s,bs,w.ax,w.az,mx,mz))continue;
    for(const ahead of [2.0,1.4,.8]){const bx=mx+ux*ahead,bz=mz+uz*ahead;if(segFree(s,bs,mx,mz,bx,bz)){w.mx=mx;w.mz=mz;w.bx=bx;w.bz=bz;return true;}}
    w.mx=w.bx=mx;w.mz=w.bz=mz;return true;
  }
  /* no clear way past: she stays where she is (you only hear her) */
  w.mx=w.bx=w.ax;w.mz=w.bz=w.az;return true;
}
/** can an event start now? (inside after the slam, not in a cutscene or a voiced line) */
export const HUNT_PHASES=['search','fused','loop','lock','chase','room'];
export function canStart(s,w,speaking){return w.enabled&&w.state==='idle'&&HUNT_PHASES.includes(s.phase)&&!speaking&&s.age-w.lastEnd>6&&s.age>=w.retryAt;}
/** start an event; '' (and a retry in 3 s) when there is no valid place for her */
/* doorways between rooms (and the front door from outside): where she walks in from when she isn't in your room */
const DOORS={};for(const d of DOORLIST)for(const r of [d.a,d.b]){if(!LROOMS[r])continue;const R=LROOMS[r],cx=(R[0]+R[1])/2,cz=(R[2]+R[3])/2,ax=d.axis==='z',p=ax?[d.x+Math.sign(cx-d.x)*.4,d.z]:[d.x,d.z+Math.sign(cz-d.z)*.4];(DOORS[r]=DOORS[r]||[]).push([p[0],p[1],r===d.a?d.b:d.a]);}
function entry(s,w,origin){
  w.ex=w.ax;w.ez=w.az;if(!origin)return;
  const zone=zoneOf(s.x,s.z,s.lvl),bs=barriers(s);
  const ok=(x,z)=>clear(bs,x,z,w.ax,w.az,0)&&segDist(s.x,s.z,x,z,w.ax,w.az)>=W.SIDE;
  if(origin.zone===zone&&inRoom(origin.x,origin.z,.2)&&ok(origin.x,origin.z)){w.ex=origin.x;w.ez=origin.z;return;}
  /* the doorway of your room that is nearest to where she was */
  let best=null,bd=1e9;for(const [x,z] of DOORS[zone]||[]){const d=Math.hypot(x-origin.x,z-origin.z);if(d<bd&&ok(x,z)){bd=d;best=[x,z];}}
  if(best){w.ex=best[0];w.ez=best[1];}
}
export function start(s0,w,kind,rand,first,origin){
  /* hiding under a bed / in the cupboard: place her as if you stood where you crawled in */
  const s=s0.hidden&&s0.hideFrom?{...s0,x:s0.hideFrom.x,z:s0.hideFrom.z,yawNow:s0.hideFrom.yaw}:s0;
  if(!place(s,w,rand)){w.retryAt=s.age+W.RETRY;w.failed++;return '';}
  entry(s,w,origin);w.x=w.ex;w.z=w.ez;
  w.state='warn';w.t=0;w.kind=kind;w.grace=0;w.hold=0;w.closedFor=0;w.count++;w.warnLen=W.WARN+(first?W.FIRST:0);
  if(kind==='random')w.randomLeft=Math.max(0,w.randomLeft-1);return 'warn';
}
/** schedule the random ones (call once the front door slams) */
export function arm(s,w,rand){if(w.nextRandom<0)w.nextRandom=s.age+W.RANDOM_MIN+rand()*(W.RANDOM_MAX-W.RANDOM_MIN);}
/** back from pause/background mid-event: 1.5 s to find the button again (the event waits while you aren't holding) */
export function resumed(w){if(w.state==='warn'||w.state==='pass')w.hold=W.RESUME;}
/**
 * advance; eyes = the close-eyes control is held. Returns an event:
 * 'warn' (started), 'pass', 'peek', 'survived', 'caught', 'black', 'lost', 'end', 'cancel' or ''.
 */
export function update(s,w,dt,eyes,ctx){
  const {speaking,rand,overlay,first}=ctx;
  /* the ending (mirror reveal) is never interrupted: any event just stops */
  if(w.state!=='idle'&&!HUNT_PHASES.includes(s.phase)&&w.state!=='black'){w.state='idle';w.t=0;w.lastEnd=s.age;return 'cancel';}
  w.t+=dt;
  if(w.hold>0&&(w.state==='warn'||w.state==='pass')){w.hold-=dt;if(!eyes){w.t-=dt;w.grace=0;return '';}w.hold=0;}
  switch(w.state){
    case 'idle':return '';/* v8: hunts are started by the encounter director (encounters.js) */
    case 'warn':
      /* she walks in from where she really was to her spot during the warning */
      {const k=Math.min(1,w.t/(w.warnLen*.85)),mv=Math.hypot(w.ax-w.ex,w.az-w.ez)>.05;w.x=w.ex+(w.ax-w.ex)*k;w.z=w.ez+(w.az-w.ez)*k;w.walking=mv&&k<1;
       w.yaw=w.walking?Math.atan2(-(w.ax-w.ex),-(w.az-w.ez)):Math.atan2(-(s.x-w.x),-(s.z-w.z));}
      if(w.t<w.warnLen)return '';
      if(eyes){w.state='pass';w.t=0;w.closedFor=0;return 'pass';}
      w.grace+=dt;if(w.grace<W.GRACE)return '';
      w.state='caught';w.t=0;w.caught++;return 'caught';
    case 'pass':{
      /* two legs: spot → beside you → past you */
      const k=Math.min(1,w.t/W.PASS);
      if(k<.5){const f=k*2;w.x=w.ax+(w.mx-w.ax)*f;w.z=w.az+(w.mz-w.az)*f;if(Math.hypot(w.mx-w.ax,w.mz-w.az)>.05)w.yaw=Math.atan2(-(w.mx-w.ax),-(w.mz-w.az));}
      else{const f=(k-.5)*2;w.x=w.mx+(w.bx-w.mx)*f;w.z=w.mz+(w.bz-w.mz)*f;if(Math.hypot(w.bx-w.mx,w.bz-w.mz)>.05)w.yaw=Math.atan2(-(w.bx-w.mx),-(w.bz-w.mz));}
      if(eyes){w.grace=0;w.closedFor+=dt;}
      else{w.grace+=dt;if(w.grace>=W.GRACE){w.state='caught';w.t=0;w.caught++;return 'caught';}}
      if(w.t>=W.PASS&&eyes){w.state='gone';w.t=0;w.survived++;return 'survived';}
      if(w.t>=W.PASS+W.GRACE){w.state='caught';w.t=0;w.caught++;return 'caught';}
      return !eyes&&w.grace<=dt+1e-6?'peek':'';
    }
    case 'gone':if(w.t>=.6){w.state='idle';w.lastEnd=s.age;return 'end';}return '';
    case 'caught':if(w.t>=W.LUNGE){w.state='black';w.t=0;return 'black';}return '';
    case 'black':if(w.t>=W.BLACK){w.state='idle';w.lastEnd=s.age;w.t=0;return 'lost';}return '';
  }
  return '';
}
/** instantly end an event as survived (debug / tests) */
export function skip(s,w){if(w.state==='idle')return;w.state='idle';w.lastEnd=s.age;w.survived++;}
export const active=w=>w.state!=='idle';
