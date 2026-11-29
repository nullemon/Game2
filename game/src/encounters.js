/* Encounter director (HORROR_V7 §1): tension, not a fixed timer.
   - tension 0..1 rises with time (inside), faster while a puzzle is open and on puzzle progress; drops after encounters
   - a beat fires at a random time in a window of ~25–70 s (shorter with tension, ×0.55 while a puzzle is open)
   - ~1 in 3 beats is a fake-out (creak, door drift, flicker, knock…); the same encounter type never twice in a row
   - encounter types: glimpse · lookaway · behind · reflection · peek · hunt · outside. Only a hunt can cost a life
     (main.js starts it through watcher.js, walking in from her real position).
   Pure-ish state on s.e; ctx gives the view tests; emit(event, data) tells main.js what to play/show. */
import { barriers, freeAt } from './rules.js';
import { ROOMS, zoneOf, clear, inRoom } from './watcher.js';
export const E={WIN_MIN:25,WIN_MAX:70,PUZZLE:.55,FAKE:1/3,HUNT_GAP:45,HUNT_CAUGHT:60,HUNT_CAP:4,SEE:.5,AWAY:.6};
export const TYPES=['glimpse','lookaway','behind','reflection','peek','hunt','outside'];
export function newEncounters(){return {tension:.15,next:-1,last:'',type:'',t:0,x:0,z:0,y:0,yaw:0,vis:false,anim:'',lean:0,phase:'',seen:0,away:0,approaches:0,
  surf:-1,face:0,huntAt:-99,huntCool:-99,hunts:0,beats:0,fakes:0,counts:{},log:[],enabled:true,outsideDone:0,roadside:false};}
/* where she can cross at the edge of your view: [ax,az,bx,bz,needsRoomOpen] */
const CROSS=[[-1.2,-5.95,1.2,-5.95,0],[-1.1,-7.25,1.1,-7.25,0],[-1.9,-8.6,1.9,-8.6,1],[-1.05,-6.6,1.05,-6.6,0],[-4.3,-4.95,-2.9,-4.95,0],[2.0,-4.95,4.3,-4.95,0]];
/* doorframes she peeks from: [x,z,leanX,leanZ,needsRoomOpen,zone she's in] */
const PEEK=[[-.98,-8.05,1,0,1,'back'],[.98,-8.05,-1,0,1,'back'],[-1.22,-5.8,1,0,0,'hall'],[1.22,-5.8,-1,0,0,'hall'],[-1.2,-7.15,1,0,0,'hall'],[1.2,-7.15,-1,0,0,'hall']];
/* outside: between the trees by the gate */
const TREES=[[-3.7,12.1],[4.6,11.7],[-6.4,10.9],[6.9,10.6],[-2.6,13.6]];
/* reflective surfaces: [x,y,z, nx,nz, name] (normal = the side you look from) */
export const SURF=[[3.05,1.45,-.22,0,-1,'window'],[-1.10,1.225,-3.29,0,1,'photo'],[3.045,1.212,-3.18,0,1,'radio']];
const FAKES_IN=['creak','wallknock','gutter','door','above','dust','giggle','whisper','clock'],FAKES_OUT=['wind','branch','crow'];
const ang=(s,yaw,x,z)=>{const dx=x-s.x,dz=z-s.z,d=Math.hypot(dx,dz)||1e-3;return Math.acos(Math.max(-1,Math.min(1,(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d)));};
function pick(list,rand){return list[Math.floor(rand()*list.length)];}
function schedule(s,e,ctx){const w=E.WIN_MAX-(E.WIN_MAX-E.WIN_MIN)*e.tension;e.next=s.age+w*(ctx.overlay?E.PUZZLE:1)*(.75+.5*ctx.rand());}
/** tension bumps from story progress (photo, radio, ledger, wrong code, lock…) */
export function bump(e,v){e.tension=Math.max(0,Math.min(1,e.tension+v));}
function end(s,e,emit,react){const t=e.type;e.vis=false;e.type='';e.phase='';e.last=t;bump(e,t==='hunt'?-.6:-.35);emit('end',{type:t,react});}
/** which encounter types make sense right now */
function options(s,e,ctx){
  const o=[],inside=s.slammed,zone=inside?zoneOf(s.z):'out';
  if(!inside){if(e.outsideDone<2&&['gate','walk','ring','knock'].includes(s.phase))o.push('outside');return o;}
  if(ctx.overlay){o.push('behind');}
  else{
    if(crossing(s,e,ctx,false))o.push('glimpse');
    o.push('lookaway','behind');
    if(surface(s,ctx)>=0)o.push('reflection');
    if(peekSpot(s,ctx,false))o.push('peek');
  }
  if(s.age-e.huntAt>E.HUNT_GAP&&s.age>e.huntCool&&e.hunts<E.HUNT_CAP&&!ctx.speaking)o.push('hunt');
  return o.filter(t=>t!==e.last);
}
function crossing(s,e,ctx,apply){
  const bs=barriers(s);let best=null;
  for(const c of CROSS){if(c[4]&&!s.roomOpen)continue;const mx=(c[0]+c[2])/2,mz=(c[1]+c[3])/2,d=Math.hypot(mx-s.x,mz-s.z);if(d<2.6||d>9)continue;
    const a=ang(s,ctx.yaw,mx,mz);if(a<.22||a>.95)continue;if(!clear(bs,s.x,s.z,mx,mz,.2))continue;best=c;break;}
  if(best&&apply){const flip=ctx.rand()<.5;e.ax=flip?best[2]:best[0];e.az=flip?best[3]:best[1];e.bx=flip?best[0]:best[2];e.bz=flip?best[1]:best[3];}
  return !!best;
}
function peekSpot(s,ctx,apply,e){
  const bs=barriers(s),zone=zoneOf(s.z);
  for(const p of PEEK){if(p[4]&&!s.roomOpen)continue;if(p[5]===zone)continue;const d=Math.hypot(p[0]-s.x,p[1]-s.z);if(d<2.2||d>8)continue;
    if(ang(s,ctx.yaw,p[0]+p[2]*.3,p[1])>.6)continue;if(!clear(bs,s.x,s.z,p[0]+p[2]*.35,p[1]+p[3]*.35,.3))continue;
    if(apply){e.x=p[0];e.z=p[1];e.lx=p[2];e.lz=p[3];}return true;}
  return false;
}
function surface(s,ctx){for(let i=0;i<SURF.length;i++){const f=SURF[i],dx=f[0]-s.x,dz=f[2]-s.z,d=Math.hypot(dx,dz);if(d>3.6||d<.5)continue;
  if((-dx*f[3]-dz*f[4])/d<.5)continue;/* you're on its front side */if(ang(s,ctx.yaw,f[0],f[2])<.55)return i;}return -1;}
/** a free floor spot in your room, not in view, 3–5 m away, in line of sight */
function lookSpot(s,ctx){const zone=zoneOf(s.z),b=ROOMS[zone],bs=barriers(s);
  for(let i=0;i<40;i++){const x=b[0]+.3+ctx.rand()*(b[1]-b[0]-.6),z=b[2]+.3+ctx.rand()*(b[3]-b[2]-.6),d=Math.hypot(x-s.x,z-s.z);
    if(d<2.6||d>5.5||!freeAt(s,x,z,bs,.3)||!clear(bs,x,z,s.x,s.z,.3))continue;if(ang(s,ctx.yaw,x,z)<1.3)continue;return [x,z];}return null;}
/** start a beat now (main/studio can force one with type) */
export function beat(s,e,ctx,emit,force){
  e.beats++;
  const opts=options(s,e,ctx);
  const fake=!force&&(ctx.rand()<E.FAKE||!opts.length);
  if(fake){e.fakes++;const name=pick(s.slammed?FAKES_IN:FAKES_OUT,ctx.rand);e.log.push([+s.age.toFixed(1),'fake:'+name]);emit('fake',{name});bump(e,-.08);return 'fake';}
  let type=force||'';
  if(!type){/* weights: hunts grow with tension; glimpses and peeks are the common ones */
    const W={glimpse:3,lookaway:2,behind:2,reflection:3,peek:2.5,hunt:.4+3*e.tension*e.tension,outside:4};let sum=0;for(const t of opts)sum+=W[t];let r=ctx.rand()*sum;type=opts[opts.length-1];for(const t of opts){r-=W[t];if(r<=0){type=t;break;}}}
  return startType(s,e,ctx,emit,type);
}
export function startType(s,e,ctx,emit,type){
  e.type=type;e.t=0;e.phase='';e.vis=false;e.seen=0;e.away=0;e.approaches=0;e.face=0;e.y=0;e.lean=0;
  switch(type){
    case 'glimpse':if(!crossing(s,e,ctx,true))return abort(e);e.x=e.ax;e.z=e.az;e.vis=true;e.anim='glimpse';e.len=Math.hypot(e.bx-e.ax,e.bz-e.az);e.yaw=Math.atan2(-(e.bx-e.ax),-(e.bz-e.az));break;
    case 'lookaway':{const p=lookSpot(s,ctx);if(!p)return abort(e);e.x=p[0];e.z=p[1];e.vis=true;e.anim='stand';e.phase='wait';break;}
    case 'behind':{const a=Math.PI*(.85+ctx.rand()*.3),fx=-Math.sin(ctx.yaw),fz=-Math.cos(ctx.yaw),c=Math.cos(a),sn=Math.sin(a);
      e.x=s.x+(fx*c-fz*sn)*1.25;e.z=s.z+(fx*sn+fz*c)*1.25;e.phase='steps';emit('behind',{x:e.x,z:e.z});break;}
    case 'reflection':{const i=surface(s,ctx);if(i<0)return abort(e);e.surf=i;e.phase='show';emit('reflect',{surf:SURF[i][5]});break;}
    case 'peek':if(!peekSpot(s,ctx,true,e))return abort(e);e.vis=true;e.anim='peek';e.phase='out';break;
    case 'outside':{let p=null;for(const t of TREES){const d=Math.hypot(t[0]-s.x,t[1]-s.z);if(d<4.5||d>14)continue;if(ang(s,ctx.yaw,t[0],t[1])<.9)continue;p=t;break;}
      if(!p)return abort(e);e.x=p[0];e.z=p[1];e.vis=true;e.anim='stand';e.phase='wait';e.outsideDone++;break;}
    case 'hunt':e.huntAt=s.age;e.hunts++;emit('hunt',{});break;
  }
  e.counts[type]=(e.counts[type]||0)+1;e.log.push([+s.age.toFixed(1),type]);emit('start',{type});
  if(e.vis)e.yaw=type==='glimpse'?e.yaw:Math.atan2(-(s.x-e.x),-(s.z-e.z));
  return type;
}
function abort(e){e.type='';e.vis=false;return '';}
/**
 * advance. ctx: {yaw, rand, overlay, speaking, hunting (watcher.js presence on), see(x,y,z)→angle off-centre or -1 when not visible,
 * jumpscares}. emit(event,data) events: start/end/fake/hunt/behind/reflect/face/move/vanish.
 */
export function update(s,e,dt,ctx,emit){
  if(['reveal','done','ride','parked'].includes(s.phase)){if(e.type&&e.type!=='hunt')end(s,e,emit,false);return;}
  if(e.type==='hunt'){if(!ctx.hunting)end(s,e,emit,false);return;}
  if(e.type){e.t+=dt;step(s,e,dt,ctx,emit);return;}
  if(!e.enabled)return;
  /* tension: time inside, more with a puzzle open */
  if(s.slammed)bump(e,dt*(ctx.overlay?.012:.004));
  if(e.next<0){schedule(s,e,ctx);return;}
  if(s.age<e.next||ctx.hunting||ctx.speaking)return;
  schedule(s,e,ctx);
  beat(s,e,ctx,emit);
}
function step(s,e,dt,ctx,emit){
  const see=ctx.see(e.x,e.y+1.5,e.z);
  switch(e.type){
    case 'glimpse':{/* 2.2 m/s across the doorway; looking straight at her ends it */
      const k=Math.min(1,e.t*2.2/e.len);e.x=e.ax+(e.bx-e.ax)*k;e.z=e.az+(e.bz-e.az)*k;
      if((see>=0&&see<.12)||k>=1)end(s,e,emit,true);break;}
    case 'lookaway':{/* statue: seen → stays still; look away → gone, or closer; the 3rd approach is a hunt */
      if(see>=0){e.seen+=dt;e.away=0;if(e.phase==='wait'&&e.seen>.25){e.phase='seen';emit('seen',{});}}
      else if(e.phase==='seen'){e.away+=dt;if(e.away>E.AWAY){
        if(ctx.rand()<.4||e.approaches>=3){end(s,e,emit,true);break;}
        e.approaches++;const nx=e.x+(s.x-e.x)*.4,nz=e.z+(s.z-e.z)*.4,bs=barriers(s);
        if(Math.hypot(nx-s.x,nz-s.z)>1.5&&freeAt(s,nx,nz,bs,.3)&&inRoom(nx,nz,.2)){e.x=nx;e.z=nz;}e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));e.phase='seen';e.away=0;
        if(e.approaches>=3){e.vis=false;emit('escalate',{x:e.x,z:e.z});e.type='hunt';e.huntAt=s.age;e.hunts++;e.counts.hunt=(e.counts.hunt||0)+1;e.log.push([+s.age.toFixed(1),'hunt(escalated)']);break;}
        emit('move',{});}}
      if(e.t>(e.phase==='wait'?10:22))end(s,e,emit,false);break;}
    case 'behind':{/* steps + breath behind you; turn and: nothing — or her face for 2 frames */
      const a=ang(s,ctx.yaw,e.x,e.z);
      if(e.phase==='steps'&&a<.6&&e.t>.3){e.phase='turned';if(ctx.jumpscares&&ctx.rand()<.35){e.vis=true;e.anim='face';e.face=2;e.yaw=Math.atan2(-(s.x-e.x),-(s.z-e.z));emit('face',{});}}
      else if(e.vis&&--e.face<=0)e.vis=false;
      if((e.phase==='turned'&&!e.vis&&e.t>.5)||e.t>4)end(s,e,emit,true);break;}
    case 'reflection':{const f=SURF[e.surf],a=ang(s,ctx.yaw,f[0],f[2]);
      if(a>1.7||e.t>6||Math.hypot(f[0]-s.x,f[2]-s.z)>4.2)end(s,e,emit,a>1.7);break;}
    case 'peek':{/* lean out 0.5 s, hold, pull back; held gaze pulls her back early */
      if(see>=0&&see<.15)e.seen+=dt;
      e.lean=e.t<.5?e.t/.5:e.t<1.6&&e.seen<.4?1:Math.max(0,1-(e.t-(e.seen>=.4?e.t:1.6))/.35);
      if(e.seen>=.4&&e.phase==='out'){e.phase='back';e.t=Math.max(e.t,1.6);}
      if(e.t>2.1)end(s,e,emit,true);break;}
    case 'outside':{if(see>=0){e.seen+=dt;if(e.phase==='wait'&&e.seen>.5){e.phase='seen';emit('seen',{});}}else if(e.phase==='seen'){e.away+=dt;if(e.away>.4)end(s,e,emit,true);}
      if(e.t>16)end(s,e,emit,false);break;}
  }
}
/** a hunt ended (survived or caught): cooldown */
export function huntOver(s,e,caught){if(caught)e.huntCool=s.age+E.HUNT_CAUGHT;e.huntAt=s.age;}
export function stats(e){return {beats:e.beats,fakes:e.fakes,fakeShare:e.beats?+(e.fakes/e.beats).toFixed(2):0,counts:{...e.counts},tension:+e.tension.toFixed(2)};}
