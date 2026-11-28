/* The Watcher (STORY.md §2): presence events and lives. Pure state on s.w; main.js turns the returned events into
   sound, light and UI.
   idle → warn (2.6 s; +0.8 s the first time ever) → eyes closed when it ends? → pass (keep holding 3.5 s) → gone
                                                    → not closed → 0.5 s grace → caught
   pass: letting go → 0.5 s grace to close again, else caught.  caught → lunge (1.0 s) → black (1.8 s) → respawn/game over */
import { freeAt, barriers } from './rules.js';
export const W={WARN:2.6,FIRST:.8,PASS:3.5,GRACE:.5,LUNGE:1.0,BLACK:1.8,FADE:.9,RANDOM_MIN:45,RANDOM_MAX:80,RANDOM_CAP:4,GAP:20};
export function newWatcher(){return {state:'idle',t:0,kind:'',x:0,z:-6,yaw:0,ax:0,az:0,bx:0,bz:0,grace:0,closedFor:0,randomLeft:W.RANDOM_CAP,nextRandom:-1,afterPhoto:-1,lastEnd:-99,forcedRadio:false,forcedLock:false,count:0,survived:0,caught:0,warnLen:W.WARN,enabled:true};}
/* where she stands during the warning: a doorway, the end of the corridor, or behind you */
const SPOTS={foyer:[[0,-5.75],[-.9,-.75],[4.7,-4.6],[-4.8,-4.4]],hall:[[0,-7.25],[0,-4.9]],back:[[0,-7.95],[1.75,-9.9],[-1.7,-9.6]]};
function zoneOf(z){return z<-7.62?'back':z<-5.35?'hall':'foyer';}
function place(s,w,rand){
  const bs=barriers(s),fx=-Math.sin(s.yawNow||0),fz=-Math.cos(s.yawNow||0);
  const cand=[];
  for(const [x,z] of SPOTS[zoneOf(s.z)]){const d=Math.hypot(x-s.x,z-s.z);if(d>1.9&&d<7.5&&freeAt(s,x,z,bs,.2))cand.push([x,z,1]);}
  /* behind the player (90–180° from the view direction), 2–2.6 m away, if there is floor there */
  for(let i=0;i<8;i++){const ang=Math.PI*(.5+rand()*1)*(rand()<.5?-1:1),dist=2+rand()*.6;
    const c=Math.cos(ang),sn=Math.sin(ang),dx=fx*c-fz*sn,dz=fx*sn+fz*c,x=s.x+dx*dist,z=s.z+dz*dist;
    if(zoneOf(z)===zoneOf(s.z)&&freeAt(s,x,z,bs,.2)){cand.push([x,z,1.4]);break;}}
  let pick=cand.length?cand[0]:[s.x-fx*2,s.z-fz*2];
  if(cand.length>1){let sum=0;for(const c of cand)sum+=c[2];let r=rand()*sum;for(const c of cand){r-=c[2];if(r<=0){pick=c;break;}}}
  w.x=w.ax=pick[0];w.z=w.az=pick[1];
  /* the pass: from her spot, past your shoulder, to the far side */
  const vx=s.x-w.x,vz=s.z-w.z,l=Math.hypot(vx,vz)||1,side=rand()<.5?-1:1;
  w.bx=s.x+vx/l*2.2+(-vz/l)*.55*side;w.bz=s.z+vz/l*2.2+(vx/l)*.55*side;
  w.yaw=Math.atan2(-(s.x-w.x),-(s.z-w.z));
}
/** can an event start now? (inside after the slam, not in a cutscene or a voiced line) */
export function canStart(s,w,speaking){return w.enabled&&w.state==='idle'&&s.slammed&&!['reveal','done'].includes(s.phase)&&!speaking&&s.age-w.lastEnd>6;}
export function start(s,w,kind,rand,first){
  w.state='warn';w.t=0;w.kind=kind;w.grace=0;w.closedFor=0;w.count++;w.warnLen=W.WARN+(first?W.FIRST:0);place(s,w,rand);
  if(kind==='random')w.randomLeft=Math.max(0,w.randomLeft-1);return 'warn';
}
/** schedule the random ones (call once the front door slams) */
export function arm(s,w,rand){if(w.nextRandom<0)w.nextRandom=s.age+W.RANDOM_MIN+rand()*(W.RANDOM_MAX-W.RANDOM_MIN);}
/**
 * advance; eyes = the close-eyes control is held. Returns an event:
 * 'warn' (started), 'pass', 'peek', 'survived', 'caught', 'black', 'end' (respawn or game over is up to main) or ''.
 */
export function update(s,w,dt,eyes,ctx){
  const {speaking,rand,overlay,first}=ctx;
  w.t+=dt;
  switch(w.state){
    case 'idle':{
      if(!canStart(s,w,speaking))return '';
      /* scripted: mid-tuning on the radio */
      if(!w.forcedRadio&&overlay==='radio'&&ctx.radioTime>2.6){w.forcedRadio=true;return start(s,w,'radio',rand,first);}
      if(!w.forcedLock&&s.lockWrong>=3&&!s.lockDone){w.forcedLock=true;return start(s,w,'lock',rand,first);}
      if(s.age-w.lastEnd<W.GAP)return '';
      /* one random visit after the photo, in the foyer or the corridor */
      if(w.afterPhoto>0&&s.age>=w.afterPhoto&&s.z>-7.6&&w.randomLeft>0){w.afterPhoto=0;w.nextRandom=Math.max(w.nextRandom,s.age+W.RANDOM_MIN);return start(s,w,'random',rand,first);}
      if(w.nextRandom>0&&s.age>=w.nextRandom&&w.randomLeft>0){w.nextRandom=s.age+W.RANDOM_MIN+rand()*(W.RANDOM_MAX-W.RANDOM_MIN);return start(s,w,'random',rand,first);}
      return '';
    }
    case 'warn':
      if(w.t<w.warnLen)return '';
      if(eyes){w.state='pass';w.t=0;w.closedFor=0;return 'pass';}
      w.grace+=dt;if(w.grace<W.GRACE)return '';
      w.state='caught';w.t=0;w.caught++;return 'caught';
    case 'pass':{
      const k=Math.min(1,w.t/W.PASS);w.x=w.ax+(w.bx-w.ax)*k;w.z=w.az+(w.bz-w.az)*k;w.yaw=Math.atan2(-(w.bx-w.ax),-(w.bz-w.az));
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
