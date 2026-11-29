/* The Watcher (STORY.md §2): presence events and lives. Pure state on s.w; main.js turns the returned events into
   sound, light and UI.
   idle → warn (2.6 s; +0.8 s the first time ever) → eyes closed when it ends? → pass (keep holding 3.5 s) → gone
                                                    → not closed → 0.5 s grace → caught
   pass: letting go → 0.5 s grace to close again, else caught.  caught → lunge (1.0 s) → black (1.8 s) → respawn/game over
   Placement: inside the room the player is in (per-zone bounds), on free floor, in line of sight; the pass path stays
   inside the rooms, clear of walls/furniture, and never closer than 0.9 m to the player. No valid spot → retry in 3 s. */
import { freeAt, barriers } from './rules.js';
export const W={WARN:2.6,FIRST:.8,PASS:3.5,GRACE:.5,LUNGE:1.0,BLACK:1.8,FADE:.9,RANDOM_MIN:45,RANDOM_MAX:80,RANDOM_CAP:4,GAP:20,RETRY:3,RESUME:1.5,SIDE:.9};
export function newWatcher(){return {state:'idle',t:0,kind:'',x:0,z:-6,yaw:0,ax:0,az:0,mx:0,mz:0,bx:0,bz:0,grace:0,hold:0,closedFor:0,randomLeft:W.RANDOM_CAP,nextRandom:-1,afterPhoto:-1,lastEnd:-99,retryAt:-1,forcedRadio:false,forcedLock:false,autoRandom:false,ex:0,ez:0,walking:false,count:0,survived:0,caught:0,failed:0,warnLen:W.WARN,enabled:true};}
/* rooms: [minX, maxX, minZ, maxZ] */
export const ROOMS={foyer:[-5.3,5.3,-5.1,-.4],hall:[-1.25,1.25,-7.45,-5.5],back:[-2.25,2.25,-12.1,-7.9]};
export const MIN_D={foyer:2.0,hall:1.2,back:1.5};
/* named spots she likes: doorways, the end of the corridor, corners */
const SPOTS={foyer:[[0,-4.7],[-.9,-.75],[4.4,-3.9],[-4.4,-3.9],[3.9,-1.2]],hall:[[0,-7.25],[0,-5.65]],back:[[0,-8.15],[1.75,-9.9],[-1.6,-9.4],[1.2,-11.0]]};
export function zoneOf(z){return z<-7.62?'back':z<-5.35?'hall':'foyer';}
export const inRoom=(x,z,r=.15)=>{for(const k in ROOMS){const b=ROOMS[k];if(x>b[0]+r&&x<b[1]-r&&z>b[2]+r&&z<b[3]-r)return k;}return '';};
/** straight line a→b crosses no wall/furniture box and stays in the rooms (doorways between rooms are allowed) */
export function clear(bs,ax,az,bx,bz,skipEnd=0){
  const d=Math.hypot(bx-ax,bz-az),n=Math.max(1,Math.ceil(d/.1));
  for(let i=0;i<=n;i++){const f=i/n;if(d*(1-f)<skipEnd)break;const x=ax+(bx-ax)*f,z=az+(bz-az)*f;
    if(!inRoom(x,z,0)&&!(Math.abs(x)<.7&&((z<-5.0&&z>-5.6)||(z<-7.3&&z>-8.0))))return false;
    for(const b of bs)if(x>b[0]&&x<b[2]&&z>b[1]&&z<b[3])return false;}
  return true;
}
const segFree=(s,bs,ax,az,bx,bz)=>{const d=Math.hypot(bx-ax,bz-az),n=Math.max(1,Math.ceil(d/.12));for(let i=0;i<=n;i++){const f=i/n,x=ax+(bx-ax)*f,z=az+(bz-az)*f;if(!inRoom(x,z,.1)&&!(Math.abs(x)<.6&&((z<-5.0&&z>-5.6)||(z<-7.3&&z>-8.0))))return false;if(!freeAt(s,x,z,bs,.18))return false;}return true;};
/** distance from point p to segment a→b */
function segDist(px,pz,ax,az,bx,bz){const dx=bx-ax,dz=bz-az,l2=dx*dx+dz*dz||1e-6,t=Math.max(0,Math.min(1,((px-ax)*dx+(pz-az)*dz)/l2));return Math.hypot(ax+dx*t-px,az+dz*t-pz);}
export function valid(s,bs,x,z,zone){
  const b=ROOMS[zoneOf(z)];if(!(x>b[0]+.25&&x<b[1]-.25&&z>b[2]+.25&&z<b[3]-.25))return false;
  const d=Math.hypot(x-s.x,z-s.z);if(d<MIN_D[zone]||d>7.5)return false;
  return freeAt(s,x,z,bs,.3)&&clear(bs,x,z,s.x,s.z,.3);
}
/** pick her spot and her pass path; false when nothing valid */
function place(s,w,rand){
  const bs=barriers(s),zone=zoneOf(s.z),fx=-Math.sin(s.yawNow||0),fz=-Math.cos(s.yawNow||0);
  const cand=[];
  for(const [x,z] of SPOTS[zone])if(valid(s,bs,x,z,zone))cand.push([x,z,1]);
  /* the corridor is short: she may also stand in the doorway at either end */
  if(zone==='hall'){if(valid(s,bs,0,-4.7,zone))cand.push([0,-4.7,1]);if(s.roomOpen&&valid(s,bs,0,-8.2,zone))cand.push([0,-8.2,1]);}
  /* behind the player (90–180° from the view direction) */
  for(let i=0;i<12;i++){const ang=Math.PI*(.5+rand())*(rand()<.5?-1:1),dist=MIN_D[zone]+rand()*.8;
    const c=Math.cos(ang),sn=Math.sin(ang),x=s.x+(fx*c-fz*sn)*dist,z=s.z+(fx*sn+fz*c)*dist;
    if(valid(s,bs,x,z,zone)){cand.push([x,z,1.4]);break;}}
  /* anywhere else in the room */
  if(!cand.length){const b=ROOMS[zone];for(let i=0;i<30;i++){const x=b[0]+rand()*(b[1]-b[0]),z=b[2]+rand()*(b[3]-b[2]);if(valid(s,bs,x,z,zone)){cand.push([x,z,1]);break;}}}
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
export function canStart(s,w,speaking){return w.enabled&&w.state==='idle'&&s.slammed&&!['reveal','done'].includes(s.phase)&&!speaking&&s.age-w.lastEnd>6&&s.age>=w.retryAt;}
/** start an event; '' (and a retry in 3 s) when there is no valid place for her */
/* doorways between rooms (and the front door from outside): where she walks in from when she isn't in your room */
const DOORS={foyer:[[0,-5.25,'hall'],[0,-.55,'out']],hall:[[0,-5.6,'foyer'],[0,-7.5,'back']],back:[[0,-7.95,'hall']]};
function entry(s,w,origin){
  w.ex=w.ax;w.ez=w.az;if(!origin)return;
  const zone=zoneOf(s.z),bs=barriers(s);
  const ok=(x,z)=>clear(bs,x,z,w.ax,w.az,0)&&segDist(s.x,s.z,x,z,w.ax,w.az)>=W.SIDE;
  if(origin.zone===zone&&inRoom(origin.x,origin.z,.2)&&ok(origin.x,origin.z)){w.ex=origin.x;w.ez=origin.z;return;}
  /* the doorway of your room that is nearest to where she was */
  let best=null,bd=1e9;for(const [x,z] of DOORS[zone]){const d=Math.hypot(x-origin.x,z-origin.z);if(d<bd&&ok(x,z)){bd=d;best=[x,z];}}
  if(best){w.ex=best[0];w.ez=best[1];}
}
export function start(s,w,kind,rand,first,origin){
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
  if(w.state!=='idle'&&['reveal','done'].includes(s.phase)){w.state='idle';w.t=0;w.lastEnd=s.age;return 'cancel';}
  w.t+=dt;
  if(w.hold>0&&(w.state==='warn'||w.state==='pass')){w.hold-=dt;if(!eyes){w.t-=dt;w.grace=0;return '';}w.hold=0;}
  switch(w.state){
    case 'idle':{
      if(!(w.enabled&&s.slammed&&!['reveal','done'].includes(s.phase)&&s.age-w.lastEnd>6&&s.age>=w.retryAt))return '';
      /* scripted: mid-tuning on the radio (even over a line; the radio can't lock in before it) */
      if(!w.forcedRadio&&overlay==='radio'&&(ctx.radioTime>2.6||ctx.radioClear>.5)){const e=start(s,w,'radio',rand,first);if(e)w.forcedRadio=true;return e;}
      if(speaking)return '';
      if(!w.forcedLock&&s.lockWrong>=3&&!s.lockDone){const e=start(s,w,'lock',rand,first);if(e)w.forcedLock=true;return e;}
      if(s.age-w.lastEnd<W.GAP)return '';
      /* one random visit after the photo, in the foyer or the corridor */
      if(!w.autoRandom)return '';
      if(w.afterPhoto>0&&s.age>=w.afterPhoto&&s.z>-7.6&&w.randomLeft>0){const e=start(s,w,'random',rand,first);if(e){w.afterPhoto=0;w.nextRandom=Math.max(w.nextRandom,s.age+W.RANDOM_MIN);}return e;}
      if(w.nextRandom>0&&s.age>=w.nextRandom&&w.randomLeft>0){const e=start(s,w,'random',rand,first);if(e)w.nextRandom=s.age+W.RANDOM_MIN+rand()*(W.RANDOM_MAX-W.RANDOM_MIN);return e;}
      return '';
    }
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
