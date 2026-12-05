/* v8 game flow (STORY_V8.md): 0 journey · 1 arrival · 2 evening chores · 3 dinner · 4 Cousin 2's room (power cut) ·
   5 midnight (the horror level) · 6 the room (chase) · 7 the explanation. Story beats run as step sequences (seq), driven
   by game time so __studio.step() stays deterministic. rules.js = state/targets/collision, encounters.js + watcher.js =
   her, house.js + cast.js (via world.js) = what you see. */
import * as T from 'three';
import { ASSETS } from '../pixelfork/assets.js';
import { startLoop } from '../pixelfork/loop.js';
import { SAVE } from '../pixelfork/save.js';
import { HAPTICS } from '../pixelfork/haptics.js';
import CONFIG from './config.js';
import * as RULES from './rules.js';
import { newRun,tick,move,findTarget,use,objective,guide,targets,actionFor,respawn,place,setPhase,checklist,CHAPTERS,CODE,MILESTONES,barriers as barriersOf,fusesFound,searchedCount } from './rules.js';
import { ROOMS,roomAt,EYE,SEARCH,STANDS,DARK } from './layout.js';
import { makeWorld } from './world.js';
import { sound } from './sound.js';
import { makeVO } from './vo.js';
import * as WATCH from './watcher.js';
import * as ROAM from './roam.js';
import * as ENC from './encounters.js';
import * as ALKA from './alka.js';
import { makePuzzles,newRadio,clarity,RADIO } from './puzzles.js';
import { faceCanvas } from './props.js';
import { makeUI } from './ui.js';
import { detectTier } from './quality.js';
import { HD_AVAILABLE } from './baked.js';

document.title='The Room I Never Should Have Entered';
const root=/** @type {HTMLElement} */ (document.getElementById('game'));
await ASSETS.load();
const images={cover:ASSETS.image('menu_farmhouse'),title:ASSETS.image('title'),lantern:ASSETS.image('lantern'),hand:ASSETS.image('use_hand')};
const ui=makeUI(root,images),q=ui.q;
ui.el.style.setProperty('--tr-pause-art',`url("${images.cover.src}")`);
const settings={master:.72,ambience:.61,effects:.73,sensitivity:.55,invert:false,vibration:HAPTICS.enabled,brightness:.60,jumpscares:true,...SAVE.get('settings',{})};
const probe=detectTier();if(typeof settings.hd!=='boolean')settings.hd=probe.tier==='hd';if(typeof settings.low!=='boolean')settings.low=probe.tier==='low';
{const m=/[?&]tier=(low|light|hd)/.exec(location.search);if(m){settings.hd=m[1]==='hd';settings.low=m[1]==='low';}}
const tierOf=()=>settings.hd?'hd':settings.low?'low':'light';if(!HD_AVAILABLE)settings.hd=false;console.info('[quality]',probe.tier,'·',probe.reason);
const audio=sound(settings);
const NAMES={DAD:'Dad',MOM:'Mom',MUM:'Mom',YOU:'You',ALKA:'Aunt Alka',COUSIN:'Cousin',SISTER:'Sister',COUSIN2:'Cousin 2',NARRATOR:'',HER:'',WATCHER:'',CHILD:'',ALL:''};
const CASTOF={DAD:'dad',MOM:'mom',MUM:'mom',COUSIN:'cousin',SISTER:'sister',ALKA:'alka',COUSIN2:'cousin2'};
const vlog=[];
const vo=makeVO(audio,{onLine:(sp,text,d,id)=>{vlog.push([+s.age.toFixed(2),id]);say(NAMES[sp]??sp,text,d,sp==='NARRATOR');}});
let rand=Math.random;
let s=newRun(),world,canvas,yaw=0,pitch=0,bob=0,travel=0,foot=0,page='menu',settingsFrom='menu',dialog=null,lastLives=-1,lastPhase='',lastTarget='',lastObj='',knownUse='',lastThunder=-1,curInput='',
 didLook=!!SAVE.get('look-taught',false),didWalk=!!SAVE.get('walk-taught',false),didEyes=!!SAVE.get('eyes-taught',false),aimId=null,stickId=null,lx=0,ly=0,jx=0,jy=0,lastAudio='',needsFrame=true,reached=SAVE.get('chapter',0);
let voiceGen=0,queued=new Set(),speakUntil=0,speaker='',timers=[],overlay='',eyesPointer=false,eyesKey=false,eyesStudio=null,eyelid=0,lidShown=-1,respawnFade=0,shakeUntil=0,shakeAmp=0,heartLevel=0,
 blackT=0,cine=0,seq=null,lineWait=false,cardEl=null,cardUntil=0,choiceCb=null,stepAcc=0,windNext=0,runSpeed=1,breath=1,gasped=0,tyaw=0,tpitch=0,mvx=0,mvy=0,loading=false,held=false,stepping=false,lastLabelAt=-1;
const eyesIds=new Set();const fxT={crow:-1,key:-1,win:-1,door:-1};
const F={/* per-run visual/story flags read by visuals() */torch:0,torchFlick:0,power:1,flick:1,flickUntil:0,lighter:false,lantern:false,cold:0,her:null,eye:EYE,lean:0,stretch:0,bolt:0,tvOn:0,storm:0,winArm:0,glance:0,sleep:0,rear:0,rearPos:null};
if(!HD_AVAILABLE){const r=ui.el.querySelector('[data-tr-setting=hd]');if(r)r.closest('label').style.display='none';}
const keys=new Set(),hud=q('.tr-hud'),stick=q('.tr-stick'),nub=stick.querySelector('b'),usebox=q('.tr-usebox'),tip=q('.tr-use-tooltip'),way=q('.tr-way'),chatter=q('.tr-dialog'),hint=q('.tr-hint'),cinema=q('.tr-black'),
 lives=[...q('.tr-lives').children],eyesBox=q('.tr-eyes'),eyesBtn=q('.tr-eyes-btn'),lid=q('.tr-eyelid'),pulse=q('.tr-pulse'),scare=q('.tr-scare'),scareFace=q('.tr-scare-face'),
 checksEl=q('.tr-checks'),frostEl=q('.tr-frost'),runEl=q('.tr-run'),breathEl=q('.tr-breath'),choiceEl=q('.tr-choice'),card=q('.tr-card');
q('.tr-ticks').hidden=true;
const puzzles=makePuzzles(hud,()=>s,{blocked:()=>eyesClosed()||WATCH.active(s.w),close:()=>closeOverlay(),pull:lockPull,wheel:()=>audio.play('wheel',{x:.6,z:-17.95})});
{const c=hud.querySelector('.tr-pz-lock .tr-pz-card'),p=document.createElement('p');p.className='tr-pz-hint';p.textContent='Scratched on the brass: THE DAY WE CAME · HOW MANY IN THE PHOTO · PLATES ON THE TABLE';c.insertBefore(p,c.querySelector('.tr-pz-actions'));}
const proj=new T.Vector3();
const say=(sp,line,d=4.8,narr=false)=>{dialog={speaker:sp,line,until:s.age+d};chatter.querySelector('b').textContent=sp;chatter.querySelector('b').hidden=!sp;chatter.querySelector('span').textContent=line;chatter.querySelector('span').style.fontStyle=narr?'italic':'';chatter.hidden=false;};
/** a voiced line by id (subtitle + recording if shipped); o = {x,z} to place it in the world. Lines queue. */
function voice(id,o={}){
 if(!o.cut&&speaking()){if(queued.has(id))return speakUntil-s.age;queued.add(id);const g=voiceGen,wait=speakUntil-s.age+.2;later(wait,()=>{queued.delete(id);if(g===voiceGen)voice(id,o);});return wait+vo.length(id);}
 const r=vo.play(id,o);speakUntil=s.age+r.dur;speaker=r.speaker;curLine={id,o};return r.dur;}
let curLine=null,pausedLine=null;
function hushVoice(){vo.stop();voiceGen++;queued.clear();speakUntil=s.age;}
function soundLine(id,fallback,o){if(vo.buffer(id)){vlog.push([+s.age.toFixed(2),id]);vo.play(id,{...o,noDuck:true,owner:false,bus:audio.tBus});return true;}if(fallback)audio.play(fallback,o);return false;}
const later=(sec,fn)=>timers.push({at:s.age+sec,fn});
const speaking=()=>s.age<speakUntil;
const breathHeld=()=>s.hidden&&(eyesPointer||eyesKey||eyesStudio===true)&&gasped<=s.age;
const eyesClosed=()=>s.hidden?breathHeld():eyesStudio!==null?eyesStudio:(eyesPointer||eyesKey);
/* ---------- step sequences: 'line_id' | ['line_id',opts] | seconds | fn() → (nothing | seconds | predicate) ---------- */
function run(name,steps){seq={name,steps,i:0,until:0,cond:null};}
function seqTick(){
 for(let guard=0;seq&&guard<40;guard++){
  if(seq.cond){if(!seq.cond())return;seq.cond=null;}
  if(s.age<seq.until)return;
  if(lineWait){if(speaking())return;lineWait=false;seq.until=s.age+.18;continue;}
  if(seq.i>=seq.steps.length){seq=null;return;}
  const st=seq.steps[seq.i++],cur=seq;
  if(typeof st==='number')seq.until=s.age+st;
  else if(typeof st==='string'){voice(st);lineWait=true;}
  else if(Array.isArray(st)){voice(st[0],st[1]||{});lineWait=!(st[1]&&st[1].nowait);}
  else if(typeof st==='function'){const r=st();if(seq!==cur)continue;if(typeof r==='number')seq.until=s.age+r;else if(typeof r==='function')seq.cond=r;}
 }
}
/* ---------- chapter card (narrator) ---------- */
function showCard(ch,text='',sec=4.2){const C=CHAPTERS[ch];card.hidden=false;card.classList.remove('tr-out');q('.tr-card-ch').textContent=ch>=0?`Chapter ${ch}`:'';q('.tr-card-title').textContent=ch>=0?C.name:text.title||'';q('.tr-card-time').textContent=ch>=0?C.time:'';q('.tr-card-text').textContent=typeof text==='string'?text:text.text||'';cardUntil=s.age+sec;}
function hideCard(){if(card.hidden)return;card.classList.add('tr-out');setTimeout(()=>{if(card.classList.contains('tr-out'))card.hidden=true;},900);cardUntil=0;}
/* ---------- choices (topics, story openings, keep your eyes open) ---------- */
function choose(title,opts,cb){choiceCb=cb;choiceEl.hidden=false;q('.tr-choice-title').textContent=title;const box=q('.tr-choice-opts');box.innerHTML='';
 opts.forEach((o,i)=>{const b=document.createElement('button');b.type='button';b.className='tr-btn';b.textContent=o.label;b.disabled=!!o.used;if(o.used)b.classList.add('tr-used');b.dataset.trChoice=String(i);box.append(b);});resetInput();refresh(true);}
function closeChoice(){choiceEl.hidden=true;choiceCb=null;refresh(true);}
choiceEl.addEventListener('click',e=>{const b=/** @type {HTMLElement} */(e.target).closest('[data-tr-choice]');if(!b||!choiceCb||page!=='game')return;audio.play('tap');const cb=choiceCb;closeChoice();cb(+b.dataset.trChoice);});
function bootWorld(){if(world)return;world=makeWorld(root,CONFIG,tierOf());world.onTooSlow=()=>{const wasHd=world.tier==='hd';if(wasHd)settings.hd=false;else settings.low=true;SAVE.set('settings',settings);world.setGraphics(tierOf());syncSettings();say('Graphics',wasHd?'Switched to Light graphics for smoother play.':'Switched to Low-end mode for smoother play.',3.2);};canvas=world.canvas;canvas.setAttribute('aria-label','Drag to look around');canvas.addEventListener('pointerdown',lookDown);canvas.addEventListener('pointermove',lookMove);for(const ev of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(ev,lookUp);
 /* the phone ran out of GPU memory (HD): don't leave a black screen — save LIGHT and come back at this chapter */
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();const ch=page==='game'||page==='pause'?s.ch:-1;const wasHd=!!settings.hd;if(!wasHd)settings.low=true;settings.hd=false;SAVE.set('settings',settings);
  SAVE.set('ctxlost',{ch,cp:s.cp,hd:wasHd,at:Date.now()});const m=document.createElement('div');m.className='tr-ctxlost';m.textContent=wasHd?'Out of graphics memory — restarting with Light graphics…':'Graphics were reset — restarting…';
  m.style.cssText='position:fixed;inset:0;display:grid;place-items:center;background:#000;color:#ddd;font:16px sans-serif;z-index:99;padding:16px;text-align:center';document.body.append(m);setTimeout(()=>location.reload(),1200);},false);}
function resetInput(){keys.clear();aimId=null;stickId=null;jx=jy=0;eyesPointer=eyesKey=false;eyesIds.clear();if(s.radio)s.radio.dir=0;nub.style.removeProperty('--tr-jx');nub.style.removeProperty('--tr-jy');}
function surface(next){
 const from=page;page=next;resetInput();
 /* pausing keeps the story: game time stops, queued lines and the sequence wait; only the sound stops, and the line that
    was cut off is said again on resume (game over / quitting drop everything) */
 if(from==='game'&&next==='pause'){pausedLine=speaking()&&curLine?curLine:null;vo.stop();speakUntil=s.age;quietLoops();audio.hush();}
 else if(from==='game'&&next!=='game'){pausedLine=null;hushVoice();quietLoops();audio.hush();dialog=null;chatter.hidden=true;}
 if(next==='menu'||next==='over'||next==='end')pausedLine=null;
 if(next==='game'&&from!=='game'&&s.w){audio.unlock();WATCH.resumed(s.w);gasped=Math.max(gasped,s.age+.2);if(pausedLine){const l=pausedLine;pausedLine=null;voice(l.id,{...l.o,cut:true});}}
 for(const view of ui.pages)view.hidden=view.dataset.trPage!==next;
 hud.hidden=next!=='game';
 if(next==='game'){loop.resume();needsFrame=true;sfxCtx('resume');}else{loop.pause();audio.bed('quiet',s.age);lastAudio='';}
 if(next==='menu'){const rec=q('.tr-menu-record');rec.hidden=!reached;rec.textContent=reached?`Reached · ${CHAPTERS[Math.min(reached,7)].name}`:'';}
 if(next==='settings')syncSettings();
 if(next==='chapters')drawChapters();
}
function drawChapters(){const L=q('.tr-chapter-list');L.innerHTML='';CHAPTERS.forEach((c,i)=>{const b=document.createElement('button');b.type='button';b.className='tr-btn';b.dataset.trAction='chapter';b.dataset.trCh=String(i);b.disabled=i>reached;b.innerHTML=`${i}. ${c.name}<small>${i>reached?'Locked':c.time}</small>`;L.append(b);});}
function syncSettings(){for(const e of ui.settings){const k=e.dataset.trSetting;if(!k)continue;if(e.type==='checkbox')e.checked=!!settings[k];else{e.value=String(settings[k]);e.style.setProperty('--tr-range',`${settings[k]*100}%`);}}}
function livesHud(){if(s.lives===lastLives)return;const was=lastLives;lastLives=s.lives;lives.forEach((e,i)=>{e.classList.toggle('tr-out',i>=s.lives);e.classList.toggle('tr-snuff',was>s.lives&&i===s.lives);});q('.tr-lives').setAttribute('aria-label',`${s.lives} of 3 lives`);}
const KEEP_IDS=['watcher_breath','watcher_pass','watcher_scream','g_whisper_2','mid_child_tank','you_who','you_saw','you_nothing','you_behind','watcher_laugh_soft','watcher_hum_close'];
function start(ch=0){
 audio.unlock();audio.play('tap');HAPTICS.tap();
 try{bootWorld();}catch(e){console.warn(String(e));if(window.__bootFail)window.__bootFail('This phone could not start the 3D graphics.',true);return;}
 if(loading)return;loading=true;
 const btns=[...ui.el.querySelectorAll('[data-tr-action=start],[data-tr-action=retry],[data-tr-action=chapter]')],labels=btns.map(b=>b.innerHTML);for(const b of btns){b.textContent='Loading…';b.disabled=true;}
 const zones=ch===0?['road','yard','cast']:ch===1?['road','yard','living','cast']:['yard','living','dining','hall','room','cast','fp',...(ch>=5?['roof']:[])];
 Promise.all([world.preload(zones),vo.ready(ch===0?['car_flash_dad','car_snack_mom','car_sing_cousin']:[],3000)]).then(()=>{loading=false;btns.forEach((b,i)=>{b.innerHTML=labels[i];b.disabled=false;});if(['menu','end','over','chapters'].includes(page))begin(ch);});
}
function begin(ch){
 world.reset();s=newRun();s.w=WATCH.newWatcher();s.r=ROAM.newRoam();s.e=ENC.newEncounters();s.a=ALKA.newAlka();s.radio=newRadio(rand);s.lockDigits=[0,0,0,0];
 yaw=pitch=bob=travel=foot=tyaw=tpitch=mvx=mvy=0;lastLives=-1;lastTarget=lastPhase=lastObj='';lastThunder=-1;dialog=null;chatter.hidden=true;cinema.style.opacity='1';blackT=.4;curInput='';knownUse='';
 hushVoice();speakUntil=0;speaker='';timers=[];overlay='';eyesStudio=null;eyelid=0;lidShown=-1;respawnFade=0;shakeUntil=shakeAmp=0;heartLevel=0;seq=null;lineWait=false;breath=1;gasped=0;runSpeed=1;
 Object.assign(F,{torch:0,torchFlick:0,power:1,flick:1,flickUntil:0,lighter:false,lantern:false,cold:0,her:null,eye:EYE,lean:0,stretch:0,bolt:0,tvOn:0,storm:0,winArm:0,glance:0,sleep:0,rear:0,rearPos:null});
 hud.classList.remove('tr-scared','tr-touch','tr-cine');quietLoops();for(const k in fxT)fxT[k]=-1;vo.stop();puzzles.show('');eyesBox.hidden=true;scare.hidden=true;vlog.length=0;closeChoice();hideCard();card.hidden=true;
 runEl.hidden=true;breathEl.hidden=true;frostEl.style.opacity='0';
 /* every module-level clock compared with s.age restarts with the run (s.age is 0 again after a retry) */
 pullReady=0;knobNext=0;windNext=0;cardUntil=0;stepAcc=0;bsAt=-1;bsCache=null;reflectT=0;lockCursor=0;emptyLine=0;lightning=0;seq2=null;if(phoneH){phoneH.stop(.05);phoneH=null;}
 for(const id in world.cast.state)world.cast.state[id].vis=false;
 vo.fetchAll();vo.prefetch(KEEP_IDS);
 surface('game');chapter(ch,true);refresh(true);livesHud();PF.report('started');
 if(bootMsg){const m=bootMsg;bootMsg='';later(1.5,()=>say('Graphics',m,4));}
}
function reach(ch){if(ch>reached){reached=ch;SAVE.set('chapter',reached);}}
/* ---------- the cast: where everyone is, per beat ---------- */
const C=()=>world.cast.state;
function put(id,x,z,yaw_,anim='idle',y=0){const c=C()[id];Object.assign(c,{x,z,yaw:yaw_,anim,y,vis:true,car:null,path:null,runIn:null});c.t=0;}
const hideCast=(...ids)=>{for(const id of ids.length?ids:Object.keys(C()))C()[id].vis=false;};
/** walk a cast member along points (m/s), then the end anim */
function walk(id,pts,speed=1.25,end='idle',endYaw){const c=C()[id];c.vis=true;c.car=null;c.runIn=null;c.path={pts:pts.slice(),speed,end,endYaw};c.anim=speed>2.2?'run':'walk';}
function castTick(dt){for(const id in C()){const c=C()[id];if(c.runIn){const R=c.runIn;R.t+=dt;const b=Math.abs(R.r.at(R.t));c.x=R.x+Math.sin(R.yaw)*b;c.z=R.z+Math.cos(R.yaw)*b;if(R.t>=R.r.dur){c.runIn=null;c.x=R.x;c.z=R.z;if(c.anim==='run_in'){c.anim=R.end;c.snap=true;c.t=0;}}continue;}if(!c.path)continue;const p=c.path,tgt=p.pts[0];if(!tgt){c.path=null;c.anim=p.end;if(p.endYaw!==undefined)c.yaw=p.endYaw;continue;}
  const dx=tgt[0]-c.x,dz=tgt[1]-c.z,d=Math.hypot(dx,dz),st=p.speed*dt;c.yaw=Math.atan2(-dx,-dz);c.speed=p.speed;if(d<=st){c.x=tgt[0];c.z=tgt[1];p.pts.shift();}else{c.x+=dx/d*st;c.z+=dz/d*st;}}
 /* Dad's walk in chapter 1 comes from rules (s.dad) */
 if(s.ch===1&&C().dad.vis&&!C().dad.path&&['stand','in'].includes(s.dad.mode)){const c=C().dad;c.x=s.dad.x;c.z=s.dad.z;c.yaw=s.dad.yaw;c.anim=s.dad.anim==='walk'?'walk':speaker==='DAD'?'talk':'idle';}
 for(const id of ['dad','mom','cousin','sister','alka','cousin2']){const c=C()[id],lying=/lie|bed/.test(c.anim);/* a lying body: aim at its chest, not its feet */targets[id].x=c.x+(lying?Math.sin(c.yaw)*.3:0);targets[id].z=c.z+(lying?Math.cos(c.yaw)*.3:0);targets[id].y=lying?.7:1.4;}
}
/* ---------- chapters ---------- */
function chapter(n,fresh=false){
 s.ch=n;s.score=n;reach(n);seq=null;lineWait=false;closeOverlay();closeChoice();s.frozen=false;s.seated=false;F.her=null;F.stretch=0;F.lean=0;
 hideCast();s.r.on=false;s.e.enabled=true;s.e.next=-1;s.e.chain=null;
 if(n===0)return chJourney();if(n===1)return chArrival(fresh);if(n===2)return chEvening(fresh);if(n===3)return chDinner(fresh);if(n===4)return chCousin2(fresh);if(n===5)return chMidnight(fresh);if(n===6)return chRoom(fresh);return chEnd(fresh);
}
/* fresh = started from the menu (chapter select / retry): bring the state up to that point */
function prep(n){
 if(n>=1){s.gateOpen=true;s.key=2;}
 if(n>=2){s.frontOpen=true;s.entered=true;s.dad.mode='stand';}
 if(n>=3){Object.assign(s.chores,{bags:true,photo:true,charger:true,table:true});s.bags=3;s.bagTaken={1:1,2:1,3:1};s.charger=true;s.boxes=[1,1,1,1,1];s.table={plates:4,spoons:4,glasses:4};s.seats=[0,1,2,3].map(()=>['plates','spoons','glasses']);s.photoSeen=true;}
 if(n>=4){s.eat=3;s.plateClear=true;}
 if(n>=5){s.power=0;s.frontOpen=false;}
}
function chJourney(){
 setPhase(s,'ride');s.cp='drive';yaw=tyaw=0;
 /* the family in the car: Dad driving, Mom in front (characters_car), Cousin + Sister in the back with you */
 const c=C();Object.assign(c.cousin,{vis:true,car:[-.64,.22,1.12,-.15],anim:'sit_idle'});Object.assign(c.sister,{vis:true,car:[.6,.22,1.12,.15],anim:'sit_idle'});
 const L=id=>vo.length(id);let t=4.6;const cues=[];const cue=(id,gap=.35)=>{cues.push([t,id]);t+=L(id)+gap;};
 cue('car_flash_dad',.8);cue('car_snack_cousin',.2);cue('car_snack_sister',.3);cue('car_snack_mom',.6);cue('car_sing_cousin',.2);cue('car_sing_sister',.6);cue('car_shayari_cousin',.2);cue('car_shayari_dad',.2);cue('car_shayari_sister',.9);
 const skip=t;t+=3.2;cue('car_mum_1',.4);cue('car_dad_late',1.2);s.rideLen=Math.max(CONFIG.story.drive,t+1);s.skipAt=skip;s.rideCues=cues;
 showCard(0,vo.entry('n_ch0').text,4.2);voice('n_ch0');
}
function chArrival(fresh){
 if(fresh){prep(1);s.gateOpen=false;s.key=0;}
 setPhase(s,fresh?'parked':s.phase);s.cp='arrival';F.power=0;
 if(s.phase==='parked'){showCard(1,vo.entry('n_ch1').text,4.6);voice('n_ch1');}
}
function arrivalOut(){/* stepped out of the car: everyone gets out, Dad calls twice, the banter, the post box */
 F.power=0;const c=C();c.dad.vis=true;put('mom',1.2,13.1,0);put('cousin',-.9,12.9,0);put('sister',-1.6,13.3,.2);
 run('arrival',[1.2,['arr_dad_call1',{x:s.dad.x,z:s.dad.z}],2.6,()=>{audio.play('wind');},1.2,['arr_dad_call2',{x:s.dad.x,z:s.dad.z}],2.2,'arr_cousin_joke','arr_sister_reply',.8,()=>{if(s.key<2&&!s.gateOpen)voice('arr_dad_postbox',{x:s.dad.x,z:s.dad.z});}]);
}
function arrivalGate(){/* the gate is open: Dad walks up (rules), the family follows */
 walk('mom',[[.9,9.6],[.7,6],[.6,3.4]],1.15,'idle',0);walk('cousin',[[-.4,9.6],[-.5,6],[-.8,3.5]],1.25,'idle',0);walk('sister',[[-.9,9.8],[-1.0,6],[-1.3,3.7]],1.15,'idle',0);
}
function arrivalDoor(){/* you knock (nothing), knock again, the handle rattles from inside… then the door opens by itself; Aunt Alka steps out; the porch light flickers on */
 s.frozen=true;s.dad.mode='gone';
 run('door',[.3,()=>{audio.play('knock',{x:0,z:.1});HAPTICS.tap();},1.7,()=>{audio.play('knock2',{x:0,z:.1});},1.5,()=>{audio.play('handle_front',{x:0,z:-.1});},.8,
  ()=>{audio.play('frontopen',{x:0,z:0});s.frontOpen=true;},1.2,()=>{put('alka',0,-.6,Math.PI,'idle');walk('alka',[[0,.4]],.8,'wave',Math.PI);},.7,['arr_alka_come',{x:0,z:.3}],()=>{F.flickUntil=s.age+1.6;F.power=1;audio.play('click',{x:0,z:.6});},.4,
  ['mom_alka',{x:.6,z:3.4}],['arr_alka_welcome',{x:0,z:.3}],()=>{walk('alka',[[0,-1.4],[2.5,-2.2]],1.0,'idle');walk('mom',[[.3,1],[.4,-1.6],[1.8,-2.6]],1.1);walk('dad',[[1.2,1.4],[.6,-1.2],[-1.5,-2.6]],1.1);s.frozen=false;setPhase(s,'enter');}]);
}
function chEvening(fresh){
 if(fresh){prep(2);place(s,'evening');yaw=tyaw=0;}
 setPhase(s,'chores');s.cp='evening';F.power=1;s.frontOpen=true;
 put('alka',-3.7,-8.7,0,'cook');put('cousin',3.6,-3.2,-Math.PI/2,'idle');put('sister',3.3,-4.25,Math.PI,'sit_idle');put('dad',2.3,-15.0,Math.PI/2,'sit_idle');put('mom',1.6,-16.5,Math.PI,'idle');put('cousin2',4.25,-11.85,-Math.PI/2,'bed_relax',.5);
 run('evening',[()=>{showCard(-1,{title:'',text:vo.entry('n_enter').text},5.2);},['n_enter'],()=>{showCard(2,vo.entry('n_ch2').text,4);},'n_ch2',()=>{hideCard();},.6,['eve_alka_bags',{x:-3.7,z:-8.7}],['eve_alka_table',{x:-3.7,z:-8.7}],.6,['eve_cousin_charger',{x:3.6,z:-3.2}],.4,['eve_alka_storage',{x:-3.7,z:-8.7}]]);
 /* heavy: a low pressure tone, the heartbeat barely there */
 heartLevel=.25;audio.play('pressure');
}
function chDinner(fresh){
 if(fresh)prep(3);
 setPhase(s,'dinner');s.cp='dinner';F.power=1;s.seated=true;yaw=tyaw=place(s,'dinner');pitch=tpitch=-.25;F.eye=1.15;
 put('cousin',-2.9,-7.55,Math.PI,'sit_eat');put('sister',-2.9,-5.95,0,'sit_eat');put('alka',-3.9,-6.4,-Math.PI/2+.4,'idle');put('cousin2',4.25,-11.85,-Math.PI/2,'bed_relax',.5);put('dad',2.3,-15.0,Math.PI/2,'sit_idle');put('mom',1.6,-16.5,Math.PI,'idle');
 run('dinner',[()=>{showCard(3,vo.entry('n_ch3').text,3.6);},'n_ch3',()=>hideCard(),.6,'din_sister_trip','din_cousin_trip','din_you_trip',.6,'din_cousin_joke','din_sister_nonsense',()=>{audio.play('laugh_all',{x:-2.6,z:-6.8});C().cousin.anim='laugh';C().sister.anim='laugh';soundLine('din_laugh');},2.2,()=>{C().cousin.anim='sit_eat';C().sister.anim='sit_eat';},['din_alka_serve',{x:-3.9,z:-6.4}],()=>()=>s.eat>=3,
  .5,['din_alka_plate',{x:-3.9,z:-6.4}],()=>{/* clear your plate */s.seated=false;F.eye=EYE;s.carrying='plate';s.z=-8.0;pitch=tpitch=0;yaw=tyaw=Math.PI/2+.3;setPhase(s,'clear');}]);
}
function toC2(){setPhase(s,'toC2');run('toc2',['din_cousin_go',()=>{walk('cousin',[[-1.4,-6.7],[0,-7.2],[0,-10.2],[1.6,-10.3],[2.7,-12.0]],1.3,'sit_idle',-Math.PI/2);walk('sister',[[-1.4,-6.7],[0,-7.4],[0,-10.0],[1.6,-10.1],[2.9,-10.0]],1.2,'sit_idle',-Math.PI/2+.6);}]);}
const TOPICS=[['games','Games'],['cars','Cars'],['phones','Smartphones'],['movies','Movies']];
function chCousin2(fresh){
 if(fresh)prep(4);
 setPhase(s,'c2');s.cp='cousin2';F.power=1;s.seated=true;yaw=tyaw=place(s,'cousin2');pitch=tpitch=-.1;F.eye=.98;s.used=[];
 /* Cousin 2 on his bed (LAYOUT lighter_spot), the cousins on the floor */put('cousin2',3.6,-11.55,Math.PI/2,'sit_floor',.52);put('cousin',2.7,-12.15,-Math.PI/2+.3,'sit_floor');put('sister',2.9,-9.95,-Math.PI/2-.5,'sit_floor');
 yaw=tyaw=Math.atan2(-(3.6-s.x),-(-11.55-s.z));
 run('c2',[()=>{showCard(4,vo.entry('n_ch4').text,3.6);},'n_ch4',()=>hideCard(),'r_c2_welcome',.4,()=>{F.storm=.35;pickTopic();return ()=>s.used.length>=3&&!choiceCb&&!seq2;},.8,powerCut]);
}
let seq2=null;/* a sub-sequence for one topic (lets the main c2 sequence wait on it) */
function pickTopic(){if(s.used.length>=3)return;choose('What do you talk about?',TOPICS.map(([k,l])=>({label:l,used:s.used.includes(k)})),i=>{const k=TOPICS[i][0];s.used.push(k);F.storm=Math.min(1,.35+s.used.length*.22);audio.play('window',{x:5.4,z:-10.4});
  seq2=true;const ids=[1,2,3].map(n=>`r_${k}_${n}`);let d=0;for(const id of ids){later(d,()=>voice(id));d+=vo.length(id)+.35;}later(d+.3,()=>{seq2=null;if(s.used.length<3)pickTopic();});});}
function powerCut(){
 /* Click. Total darkness for 1.5 s. Then the lighter: his face in a real flame */
 hushVoice();audio.play('click',{x:.86,z:-10.85});F.power=0;blackT=1.5;audio.play('thunder');HAPTICS.heavy();
 run('cut',[1.5,()=>{audio.play('lighter',{x:3.6,z:-11.55});F.lighter=true;C().cousin2.anim='lighter';},.8,['r_c2_power',{x:3.6,z:-11.2}],'r_cousin_perfect',['r_c2_start',{x:3.6,z:-11.2}],.4,
  ['r_cousin_story'],()=>{soundLine('r_laugh','laugh_all',{x:3,z:-11.3});C().cousin.anim='laugh';C().sister.anim='laugh';},1.8,()=>{C().cousin.anim='sit_floor';C().sister.anim='sit_floor';
   choose('Your turn. Tell them…',[{label:'The well where someone counts at night'},{label:'The woman on the highway'},{label:'The boy whose family vanished'}],i=>{s.story=i+1;});return ()=>!!s.story;},
  ()=>voice('r_you_story_'+'abc'[s.story-1]),()=>()=>!speaking(),1.0,()=>{audio.silence(1.2);},
  ['r_c2_story',{x:3.6,z:-11.2}],1.6,
  /* the prank: Cousin, not the ghost */
  ()=>{voice('r_prank_shout',{x:2.7,z:-12.05,cut:true});audio.play('boo',{x:2.7,z:-12.05});audio.play('sting',{gain:settings.jumpscares?.7:.35});shake(.03,.3);C().sister.anim='startled_jump';HAPTICS.heavy();},1.0,['r_prank_got',{x:2.7,z:-12.05}],'r_prank_sister',()=>{audio.play('laugh_all',{x:3,z:-11.3});C().sister.anim='sit_floor';C().cousin.anim='laugh';},2.6,
  /* one sound nobody in the room made: a single knock from the hallway */
  ()=>{C().cousin.anim='sit_floor';audio.silence(1.6);},1.6,()=>{audio.play('wallknock',{x:.6,z:-10.2,vol:1.1});C().cousin.anim='look_worried';C().sister.anim='look_worried';},1.4,['r_knock_c2',{x:3.6,z:-11.2}],'c2_wind',()=>{audio.play('laugh_all',{x:3,z:-11.3});},2.0,
  /* falling asleep */
  ['r_sister_sleep',{x:2.9,z:-10}],()=>{C().sister.anim='lie_sleep';C().sister.y=.0;voice('you_sleepy');s.blinks=0;return 1;},sleepy]);
}
function sleepy(){/* the eyes keep closing; tap to keep them open twice, then sleep wins */
 F.sleep=s.age;choose('Keep your eyes open',[{label:'Stay awake'}],()=>{s.blinks++;F.sleep=s.age+.4;if(s.blinks<2)later(2.6,sleepy);else later(2.2,fallAsleep);});
 later(7,()=>{if(choiceCb&&s.ch===4){closeChoice();s.blinks=2;fallAsleep();}});}
function fallAsleep(){F.sleep=-1;blackT=99;run('sleep',[1.2,()=>{showCard(-1,{title:'',text:vo.entry('n_sleep').text},4);},'n_sleep',2.2,()=>{hideCard();chapter(5);}]);}
function chMidnight(fresh){
 if(fresh)prep(5);
 setPhase(s,'wake');s.cp='midnight';F.power=0;F.lighter=false;s.frontOpen=false;s.lvl=0;s.y=0;
 /* lie_sleep: node at the pelvis, head toward +Z (the cot heads are at the front wall) */put('cousin',2.95,-6.75,0,'lie_sleep',.5);put('sister',4.2,-6.75,0,'lie_sleep',.5);
 s.x=1.7;s.z=-5.95;yaw=tyaw=Math.PI*.92;pitch=tpitch=1.0;F.eye=.66;s.seated=true;blackT=2.2;
 if(fresh&&retryFlag){retryFlag=false;F.power=0;return midnightSearch(true);}
 run('wake',[()=>{showCard(5,vo.entry('n_ch5').text,4.2);},'n_ch5',()=>hideCard(),1.4,
  /* the touch: very light, on your face */
  touch,1.8,()=>{eyesPrompt('Ignore it','Hold to close your eyes');return ()=>eyesClosed();},()=>{eyesBox.hidden=true;eyesStudio=true;say('','A few minutes pass…',2.4,true);return 3.2;},
  touch,1.2,()=>{eyesPrompt('Open your eyes','Tap');const t0=s.age;eyesPointer=eyesKey=false;eyesIds.clear();return ()=>eyesPointer||eyesKey||eyesStudio===false||s.age-t0>9;},()=>{eyesBox.hidden=true;eyesStudio=null;eyesPointer=eyesKey=false;eyesIds.clear();
   /* she's leaning over you, for a beat, lit by the lightning */
   /* you're looking straight up: her face hangs ~0.4 m over yours (world.js frames it face-down at the centre of the view) */pitch=tpitch=1.3;F.her={vis:true,x:2.28,z:-5.95,y:0,yaw:Math.PI/2,anim:'lean',dist:.5,t:0};F.bolt=1;later(.12,()=>{F.bolt=.6;});later(.35,()=>{F.bolt=0;});
   audio.play(settings.jumpscares?'sting_big':'sting',{gain:settings.jumpscares?1.1:.5});shake(.05,.6);HAPTICS.heavy();soundLine('watcher_breath','coldbreath',{x:2.0,z:-6.0,gain:1});},1.0,
  ()=>{F.her=null;audio.play('cloth_rustle',{x:2.4,z:-6.6});},2.2,()=>{/* sit up, stand */pitch=tpitch=.1;F.eye=EYE;s.seated=false;place(s,'midnight');yaw=tyaw=Math.PI;setPhase(s,'siblings');'';}]);
}
function eyesPrompt(label,sub){eyesBox.hidden=false;eyesBox.classList.remove('tr-held');q('.tr-eyes-label').textContent=label;q('.tr-eyes-sub').textContent=sub;}
function touch(){hud.classList.add('tr-touch');audio.play('touch',{x:s.x+.3,z:s.z-.2});HAPTICS.bump();setTimeout(()=>hud.classList.remove('tr-touch'),1300);}
function midnightSearch(fresh){
 if(fresh){place(s,'midnight');yaw=tyaw=Math.PI;pitch=tpitch=0;F.eye=EYE;s.seated=false;s.torch=true;s.windowSeen=true;s.wake={cousin:2,sister:2};}
 setPhase(s,'search');s.cp='midnight';F.torch=1;s.a.shawl='rail';/* her shawl has moved from the chair to the jhoola rail */s.r.on=true;ROAM.goInside(s.r,'H5');s.e.tension=.25;s.e.next=s.age+10;
 if(!fresh)later(1.5,()=>{audio.play('ringtone',{x:0,z:-20.5,falloff:.18});});later(fresh?1:4.5,()=>voice('mid_you_mom'));later(fresh?4:9,()=>voice('mid_you_momdad'));
}
function chRoom(fresh){
 if(fresh){prep(6);Object.assign(s,{torch:true,fused:true,radioDone:true,lockDone:true,loops:3});SEARCH.forEach(r=>s.searched[r]=true);s.fuses={k:1,p:1,r:1};yaw=tyaw=place(s,'room');}
 setPhase(s,'room');s.cp='room';F.torch=1;F.power=0;s.roomAjar=true;s.r.on=false;
 run('room',[()=>{showCard(6,vo.entry('n_ch6').text,3.6);audio.play('room',{x:0,z:-18.1,gain:1.2});s.roomOpen=true;},'n_ch6',()=>hideCard(),.6,()=>()=>s.z<-18.9,
  /* inside: the torch dims, the cold drops, a gust; you can't move */
  ()=>{s.frozen=true;F.cold=1;F.torchFlick=1.5;soundLine('room_you_breath');audio.play('wind',{gain:1.2});F.lean=.04;later(1.2,()=>{F.lean=0;});audio.silence(2.5);heartLevel=.5;},2.0,
  ()=>{s.roomSlam=false;s.roomAjar=true;s.roomOpen=false;fxT.door=s.age;audio.play('floorcreak',{x:0,z:-18.2});},1.4,
  ()=>{soundLine('g_whisper_1','whisper',{x:1.8,z:-22.3,gain:.8});},2.6,()=>{audio.silence(2);heartLevel=.8;},2.2,
  ()=>{soundLine('g_whisper_2','whisper',{x:s.x+.35,z:s.z-.2,gain:1.1});heartLevel=1;},1.8,
  /* she is right there in the torchlight */
  ()=>{F.torchFlick=0;F.her={vis:true,x:0,z:s.z-2.0,y:0,yaw:0,anim:'stand',t:0};audio.play('sting',{gain:.9});HAPTICS.heavy();later(.5,()=>voice('room_you_whimper',{cut:true}));},1.3,
  ()=>{F.torchFlick=1.2;},.5,()=>{if(settings.jumpscares){F.her={vis:true,x:0,z:s.z-1.0,y:0,anim:'face',dist:.5,t:0};audio.play('sting_big',{gain:1.1});shake(.05,.5);}else F.her={vis:true,x:0,z:s.z-1.4,y:0,anim:'stand',t:0};},.6,
  ()=>{F.her=null;F.torchFlick=0;s.frozen=false;say('','Step back…',2.4,true);s.backFrom=s.z;},()=>()=>s.z>s.backFrom+.35,
  ()=>{audio.play('bare_step',{x:0,z:-18.4,vol:1});later(.4,()=>audio.play('bare_step',{x:0,z:-18.3,vol:1}));soundLine('watcher_breath','coldbreath',{x:0,z:-18.2});},1.0,startChase]);
}
function startChase(){setPhase(s,'chase');s.cp='chase';F.cold=0;runEl.hidden=false;voice('room_you_help');s.roomOpen=true;
 /* she comes out of the dark behind you, fast */
 s.chase={x:0,z:Math.min(-21.2,s.z-2.6),started:s.age,z0:s.z,glances:0,g:-1,ga:0};F.her={vis:true,x:s.chase.x,z:s.chase.z,y:0,yaw:Math.PI,anim:'run',t:0};heartLevel=1;}
function chaseTick(dt){
 const c=s.chase;if(!c||WATCH.active(s.w))return;
 /* she runs the hall straight at you; the hallway stretches in the dark */
 const sp=s.age-c.started<1.2?1.6:3.55,dx=s.x-c.x,dz=s.z-c.z,d=Math.hypot(dx,dz);
 if(d>.01){const st=Math.min(d,sp*dt);c.x+=dx/d*st;c.z+=dz/d*st;}
 F.stretch=Math.abs(s.x)<.75&&s.z<-6?Math.min(1,F.stretch+dt*.8):Math.max(0,F.stretch-dt*2);
 F.her={vis:true,x:c.x,z:c.z,y:0,yaw:Math.atan2(-dx,-dz),anim:'run',t:0};
 /* twice on the run the camera snaps over your shoulder: she's right there in the torch spill, then back to the hall
    (camera only: your feet keep running the way you face) */
 if(c.g<0&&c.glances<2&&d<7&&s.z-c.z0>(c.glances?8.5:3.2)&&Math.cos(Math.atan2(dx,dz)-yaw)<-.3){c.g=0;c.ga=Math.atan2(Math.sin(Math.atan2(dx,dz)-yaw),Math.cos(Math.atan2(dx,dz)-yaw));c.glances++;audio.play('sting',{gain:.7});soundLine('watcher_breath','coldbreath',{x:c.x,z:c.z,gain:1});HAPTICS.bump();}
 if(c.g>=0){c.g+=dt;const g=c.g,e=x=>x*x*(3-2*x),k=g<.22?e(g/.22):g<.82?1:Math.max(0,1-e(Math.min(1,(g-.82)/.26)));F.glance=c.ga*k;F.her.key=k>.5?.9:0;runEl.style.opacity=k>.3?'0':'';if(g>1.08){c.g=-1;F.glance=0;runEl.style.opacity='';}}
 stepAcc+=sp*dt;if(stepAcc>.62){stepAcc=0;audio.play('bare_step',{x:c.x,z:c.z,vol:1.1});}
 if(d<1.05&&s.age-c.started>1){F.glance=0;runEl.style.opacity='';/* too slow: the lunge (telegraphed by her steps + the RUN) */F.her=null;s.w.state='caught';s.w.t=0;s.w.caught++;presenceEvent('caught');return;}
 if(s.z>-5.6){/* out of the hallway: the scream */s.chase=null;F.glance=0;runEl.style.opacity='';F.stretch=0;F.her=null;runEl.hidden=true;hushVoice();voice('room_you_scream',{cut:true});soundLine('room_you_scream','scream');blackT=3.2;F.torch=0;later(2.6,()=>chapter(7));}
}
/** the ending: a family member bursts in with their run_in clip (legs in place; castTick moves them along the clip's own
    root-motion curve, from its run_in_dist behind (x,z) to (x,z), facing yaw) */
function runIn(id,x,z,yaw,end){const r=world.cast.runIn(id),c=C()[id];
 if(!r){put(id,x+Math.sin(yaw)*3,z+Math.cos(yaw)*3,yaw,'run');walk(id,[[x,z]],2.6,end,yaw);return;}
 put(id,x,z,yaw,'run_in');c.runIn={x,z,yaw,end,r,t:0};castTick(0);}
function chEnd(fresh){
 if(fresh){prep(6);s.torch=true;}
 setPhase(s,'ending');s.cp='room';F.power=0;F.torch=1;s.frozen=true;s.r.on=false;s.e.enabled=false;F.her=null;runEl.hidden=true;
 s.x=0;s.z=-5.7;s.lvl=0;s.y=0;yaw=tyaw=Math.PI;pitch=tpitch=0;
 /* everyone runs in with lanterns and phone torches */
 run('end',[()=>{showCard(7,vo.entry('n_ch7').text,3.4);},2.6,()=>{hideCard();blackT=0;},()=>{/* staggered in the living room, all inside the view down the hall */runIn('dad',.45,-4.4,0,'look_worried');later(.35,()=>runIn('mom',-.35,-4.0,-.1,'look_worried'));later(.7,()=>runIn('alka',-1.05,-4.2,-.3,'look_worried'));later(.2,()=>runIn('cousin2',1.15,-3.7,.3,'idle'));
   put('cousin',1.6,-8.5,Math.PI/2,'run');walk('cousin',[[.3,-8.3],[.3,-7.4]],2.6,'look_worried',Math.PI);put('sister',1.6,-8.9,Math.PI/2,'run');walk('sister',[[-.3,-8.5],[-.3,-7.6]],2.4,'look_worried',Math.PI);
   F.lantern=true;},'n_ch7',.3,['end_mom_what',{x:-.35,z:-4.0}],.5,
  ()=>{walk('dad',[[.3,-5.2],[0,-6.4],[0,-17.6],[0,-19.4]],2.2,'look_worried',0);walk('cousin2',[[.5,-5.2],[.3,-6.6],[.3,-17.6],[.4,-19.0]],2.2,'idle',0);say('Dad','Wait here. I’ll check.',2.4);},3.0,()=>{yaw=tyaw=0;},4.2,
  ()=>{voice('end_c2_nobody',{x:C().cousin2.x,z:C().cousin2.z});/* they come back past you and stand where you can see them talk */walk('dad',[[0,-17.0],[.5,-7.0],[.5,-4.45]],1.4,'look_worried',.1);walk('cousin2',[[.3,-17.0],[.45,-7.2],[.55,-5.0],[1.1,-3.8]],1.4,'idle',.3);},3.4,
  ()=>{yaw=tyaw=Math.PI;walk('alka',[[-.8,-4.55]],.8,'stand_confused',-.25);},1.6,['end_alka_beta',{x:-.8,z:-4.55}],()=>()=>!C().dad.path,
  'end_dad_where','end_you_looking','end_dad_roof','end_you_checked',()=>{audio.silence(3);},3.2,
  /* the aftermath: dawn */
  ()=>{blackT=99;F.lantern=false;showCard(-1,{title:'Morning',text:vo.entry('n_after_1').text},6);},'n_after_1',.6,()=>{q('.tr-card-text').textContent=vo.entry('n_after_2').text;},'n_after_2',.6,()=>{q('.tr-card-text').textContent=vo.entry('n_after_3').text;},'n_after_3',1.2,
  ()=>{q('.tr-card-title').textContent='';q('.tr-card-text').textContent=vo.entry('n_end_1').text;},'n_end_1',.8,()=>{q('.tr-card-text').textContent=vo.entry('n_end_2').text;},'n_end_2',1.6,finish]);
}
function finish(){reach(7);hideCard();SAVE.set('done',true);audio.play('end');HAPTICS.success();PF.report('gameover',{score:MILESTONES});surface('end');}
function gameOver(){closeOverlay();closeChoice();surface('over');audio.play('over');setTimeout(()=>{if(page==='over')vo.play('n_gameover');},900);audio.play('sting_big',{gain:.5});HAPTICS.fail();PF.report('gameover',{score:s.ch});}
function shake(amp,sec){if(!settings.jumpscares)return;shakeAmp=Math.max(shakeAmp,amp);shakeUntil=Math.max(shakeUntil,s.age+sec);}
/** a point behind the player */
function behind(dist=1.4){const a=Math.PI*(2/3+rand()/3)*(rand()<.5?-1:1),fx=-Math.sin(yaw),fz=-Math.cos(yaw),c=Math.cos(a),sn=Math.sin(a);return {x:s.x+(fx*c-fz*sn)*dist,z:s.z+(fx*sn+fz*c)*dist};}
const bags=['eve_cousin_box1','eve_cousin_box2','eve_cousin_box3','eve_cousin_box4'];let boxLine=0;
/* ---------- USE results ---------- */
function event(e){if(!e)return;
 if(e.startsWith('talk_'))return talkTo(e.slice(5));
 if(e.startsWith('wake_'))return wakeTry(e);
 if(e.startsWith('searched_'))return searched(e.slice(9));
 switch(e){
 case 'parked':audio.play('engine',{pan:.2});s.ch=1;reach(1);chArrival(false);break;
 case 'dinnercall':voice('alka_dinner',{x:C().alka.x,z:C().alka.z});walk('cousin',[[C().cousin.x,-4.6],[0,-5.0],[-1.3,-6.6],[-2.9,-7.55]],1.3,'sit_idle',Math.PI);break;
 case 'exit':hideCard();hushVoice();yaw=pitch=tyaw=tpitch=0;audio.play('car_door_open');later(.9,()=>audio.play('car_door',{x:1.4,z:13.6}));later(1.6,()=>audio.play('thunder'));arrivalOut();break;
 case 'gatelocked':case 'gatelocked2':audio.play('chain',{x:0,z:8.2});if(e==='gatelocked')later(.6,()=>voice('arr_dad_postbox',{x:s.dad.x,z:s.dad.z}));else say('You','Chained shut. The spare key is in the post box.',2.6);break;
 case 'crow':audio.play('postbox',{x:-1.4,z:8.5});later(.8,()=>audio.play('postbox_close',{x:-1.4,z:8.5}));audio.play('crow',{x:-1.4,z:8.4});fxT.crow=s.age;fxT.key=s.age+.12;shake(.035,.45);HAPTICS.heavy();s.keyReady=false;
  later(.5,()=>{s.keyReady=true;});later(1.0,()=>voice('you_crow'));F.winArm=s.age+20;break;
 case 'key':audio.play('key');HAPTICS.tap();break;
 case 'gate':audio.play('key_jingle',{x:0,z:8.3,vol:.7});audio.play('unlock',{x:0,z:8.2});later(.35,()=>audio.play('chain',{x:0,z:8.2}));later(.65,()=>audio.play('gate',{x:0,z:8.1}));arrivalGate();break;
 case 'door':arrivalDoor();break;
 case 'inside':chapter(2);break;
 case 'bag_up':audio.play('cloth_rustle');HAPTICS.tap();break;
 case 'bag_down':audio.play('cloth_rustle',{x:2.9,z:-7.2});audio.play('floorcreak',{x:2.9,z:-7.2,gain:.5});if(s.bags>=3)say('You','That’s all the luggage.',2.2);break;
 case 'photo':audio.play('photo');run('photo',['eve_you_photo','you_photo_again',.3,['eve_alka_photo',{x:-3.7,z:-8.7}]]);later(.2,()=>{/* the photo glimpse: her, in its glass, for a moment */if(s.ch===2){ectx.yaw=yaw;ENC.startType(s,s.e,ectx,encEmit,'reflection');}});break;
 case 'photo_again':audio.play('photo');voice('you_photo_again');break;
 case 'photo_night':audio.play('photo');if(!s.photoMoved){voice('mid_you_photo2');voice('mid_you_photo');}else voice('mid_you_photo');later(.3,()=>audio.play('sting',{gain:.4}));s.photoMoved=true;break;
 case 'box_1':case 'box_2':case 'box_3':case 'box_4':case 'box_5':audio.play(['cloth_rustle','lockrattle','photo','floorcreak','page'][+e.slice(-1)-1],{x:s.x,z:s.z-.5});voice(bags[boxLine++%4]);break;
 case 'charger':audio.play('key_jingle');run('charger',['you_box_5',['eve_cousin_found',{x:C().cousin.x,z:C().cousin.z}]]);break;
 case 'take_plates':case 'take_spoons':case 'take_glasses':audio.play('cupclink');break;
 case 'set_plates':case 'set_spoons':case 'set_glasses':audio.play('cupclink',{x:s.x,z:s.z-.5});if(s.chores.table)voice('you_table');break;
 case 'calendar':audio.play('page');voice('you_calendar');break;
 case 'tv':voice('you_tv');break;case 'tv_night':say('You','Black. Just my torch in the glass.',2.4);break;
 case 'chai':audio.play('cup',{x:targets.chai.x,z:targets.chai.z});voice('you_chai8');break;case 'rocker':voice('you_rocker');break;case 'chappals':voice('eve_you_chappals');break;
 case 'eat':audio.play('cupclink',{x:-1.7,z:-7.0});C().cousin.anim='sit_eat';break;
 case 'sink':audio.play('cupclink',{x:-5.1,z:-8.3});toC2();break;
 case 'window':audio.play('window',{x:5.4,z:-8.1,vol:.4});voice('mid_you_window');break;
 case 'phone':audio.play('key');F.torch=1;run('phone',[.4,()=>{audio.play('click',{gain:.4});},'mid_you_3am',()=>{midnightSearch(false);}]);break;
 case 'fuse':audio.play('key_jingle',{vol:.6});voice('mid_you_fuse');ENC.bump(s.e,.08);if(fusesFound(s)===1&&!s.fuseboxSeen)later(2,()=>say('You','A fuse… for what?',2));break;
 case 'fusebox_short':audio.play('lockrattle',{x:-.6,z:-14.6,vol:.6});if(!s.fuseboxSeen){s.fuseboxSeen=true;voice('you_fuses');}else say('You',fusesFound(s)<3?`${fusesFound(s)} of 3 fuses.`:'Not yet. Mom, Dad… where are you?',2.4);break;
 case 'fusebox':fuseEvent();break;
 case 'radio_open':openOverlay('radio');audio.play('radio_power',{x:2.82,z:-3.2});audio.play('radio',{x:2.82,z:-3.2});break;
 case 'landline':answerPhone();break;
 case 'hide':hideIn();break;
 case 'lock_open':openOverlay('lock');if(!s.codeSaid){s.codeSaid=true;voice('you_code');}break;
 case 'roomdoor':hideOverlay();chapter(6);break;
 }
}
function hideOverlay(){closeOverlay();}
function talkTo(id){
 const L={dad:{2:'dad_evening'},mom:{2:'eve_mom_help',1:'mom_alka'},cousin:{1:'arr_cousin_joke',2:s.chores.charger?(s.tvTalk=(s.tvTalk||0)+1)%2?'eve_cousin_tv':'eve_cousin_tv2':'eve_cousin_charger',3:'din_cousin_trip'},sister:{1:'arr_sister_reply',2:'sister_evening'},alka:{2:'eve_alka_cooking',3:'din_alka_serve'},cousin2:{2:'cousin2_evening'}}[id]||{};
 const line=L[s.ch];const c=C()[id];if(line){voice(line,{x:c.x,z:c.z});if(c.anim==='idle')c.anim='talk';later(vo.length(line)+.2,()=>{if(c.anim==='talk')c.anim='idle';});}
}
function wakeTry(e){const [, who,n]=e.split('_'),c=C()[who];voice({cousin:['mid_you_hey','mid_you_getup','mid_you_wakeup'],sister:['mid_you_heygetup','mid_you_comeon','mid_you_wakeup']}[who][+n-1]);
 if(+n===2){shake(.015,.4);c.y=.52;later(.3,()=>{c.y=.5;});audio.play('cloth_rustle',{x:c.x,z:c.z});}
 if(+n===3){audio.play('alarm',{x:s.x,z:s.z});if(who==='sister'){/* she talks… with her eyes shut, not moving */later(2.2,()=>{voice('mid_sister_awake',{x:c.x,z:c.z+1,gain:.7});later(vo.length('mid_sister_awake')+.8,()=>say('You','She\u2019s still asleep. She didn\u2019t even open her eyes.',2.8));});}else later(1.6,()=>say('You','Nothing. Not even a twitch.',2.4));}
 /* her: Sister's voice from the kitchen, while Sister sleeps right here */
 if(who==='sister'&&+n===2&&!s.sisterCalled){s.sisterCalled=true;later(vo.length('mid_you_comeon')+1.4,()=>{voice('mid_sister_kitchen',{x:-3.6,z:-8.4,gain:.8});later(vo.length('mid_sister_kitchen')+1,()=>voice('mid_you_notsister'));});}
}
let emptyLine=0;
function searched(r){if(r==='roof'){voice('mid_you_roof_empty');later(3.4,()=>{if(!soundLine('mid_child_tank','',{x:1.45,z:-21.55,gain:1}))soundLine('mid_child_tank','giggle',{x:1.45,z:-21.55,gain:1});later(1.6,()=>voice('you_who'));});}
 else voice(r==='kitchen'?'mid_you_kitchen':r==='cousin2'?'mid_you_c2room':emptyLine++%2?'mid_you_nobody':'mid_you_empty');
 if(searchedCount(s)===3)later(4,()=>voice('mid_you_where'));
 refreshChecks(true);
 if(searchedCount(s)===2&&s.a.phone==='idle'){later(6,()=>{if(ALKA.ring(s,s.a)){phoneH=audio.handle('landline',{x:1.9,z:-4.98,loop:true});if(!phoneH)audio.play('landline',{x:1.9,z:-4.98});}});}}
let phoneH=null;
function answerPhone(){if(s.a.phone!=='ringing')return;s.a.phone='done';s.landline=false;if(phoneH){phoneH.stop(.05);phoneH=null;}audio.play('handle',{x:1.9,z:-4.98,vol:.6});
 later(1.8,()=>{soundLine('watcher_breath','coldbreath',{pan:.25,gain:1});});later(5.6,()=>{if(!speaking())voice('you_nothing');});ENC.bump(s.e,.15);}
function hideIn(){s.frozen=true;s.hideFrom={x:s.x,z:s.z,yaw};if(s.hidden==='bed'){s.x=1.7;s.z=-6.55;F.eye=.22;pitch=tpitch=.05;}else{s.x=3.5;s.z=-8.92;F.eye=1.5;yaw=tyaw=0;pitch=tpitch=-.05;audio.play('handle',{x:3.5,z:-9});}
 audio.play('cloth_rustle',{x:s.x,z:s.z});breathEl.hidden=false;eyesPrompt('Hold your breath','Hold · not too long');later(.4,()=>voice(s.hideSaid?'mid_you_nobreathe':'mid_you_hide'));s.hideSaid=true;refresh(true);}
function unhide(){if(!s.hidden)return;s.hidden='';s.frozen=false;const h=s.hideFrom;s.x=h.x;s.z=h.z;F.eye=EYE;breathEl.hidden=true;if(!WATCH.active(s.w))eyesBox.hidden=true;audio.play('cloth_rustle',{x:s.x,z:s.z});refresh(true);}
function fuseEvent(){
 /* the fuses go in; the lights come back — and she is standing at the end of the hall; then everything blows */
 s.fused=true;s.frozen=true;refreshChecks(true);yaw=tyaw=0;pitch=tpitch=0;
 run('fuse',[()=>audio.play('fuse_in',{x:-.6,z:-14.6}),.5,()=>audio.play('fuse_in',{x:-.6,z:-14.6}),.5,()=>audio.play('fuse_in',{x:-.6,z:-14.6}),.8,
  ()=>{audio.play('click',{x:-.6,z:-14.6});F.power=1;F.flickUntil=s.age+1.4;audio.play('hum_mains');F.her={vis:true,x:STANDS[0][0],z:STANDS[0][1],y:0,anim:'stand',t:0};},1.1,()=>voice('you_lights',{cut:true}),1.1,
  ()=>{audio.play('blowout',{x:0,z:-11.2});audio.play(settings.jumpscares?'sting_big':'sting',{gain:1});shake(.04,.5);F.power=0;F.her=null;F.torchFlick=.8;HAPTICS.heavy();},1.2,
  ()=>{s.frozen=false;F.torchFlick=0;setPhase(s,'loop');s.loopZ=0;ENC.bump(s.e,.2);}]);
}
/* the hallway loop: it repeats; something changes each time; on the third pass she waits at the end — don't look at her */
function loopTick(dt){
 if(s.phase!=='loop')return;
 const inHall=Math.abs(s.x)<.75&&s.z<-12.6;F.stretch=inHall?Math.max(0,Math.min(1,(-12.8-s.z)/3.2)):F.stretch*.9;
 if(!s.saidRoom&&s.z<-12.4){s.saidRoom=true;voice('n_room_feel');}
 if(s.loops>=3){if(F.her&&F.her.loop){const a=see(F.her.x,1.5,F.her.z,true);if(a>=0&&a<.35)s.stare=(s.stare||0)+dt;
    if(s.stare>.7){/* you looked: the head snaps, and the hall starts over */F.her={...F.her,anim:'snap',t:0,tt:0};audio.play('snap',{x:F.her.x,z:F.her.z});audio.play(settings.jumpscares?'sting_big':'sting',{gain:.9});shake(.04,.4);
     s.stare=0;s.fails=(s.fails||0)+1;later(.5,()=>{F.her=null;jump(-13.5);if(s.fails===1)later(.8,()=>voice('you_dontlook'));setupPass(3);});return;}}
  if(s.z<-16.9&&inHall){F.her=null;setPhase(s,'lock');F.stretch=0;audio.play('door_slam_far',{x:0,z:-18.2,gain:.5});s.roomAjar=false;say('','The hallway lets you go.',2.2,true);}return;}
 if(s.z<-16.5&&inHall){s.loops++;jump(-13.4);setupPass(s.loops);if(s.loops===2)soundLine('g_laugh','giggle',{x:0,z:-17.2,gain:.8});}
}
function jump(z){/* masked by a torch flicker */F.torchFlick=.35;s.z=z;audio.play('floorcreak',{x:0,z:z-1});}
function setupPass(n){
 if(n===1){voice('you_loop');later(1.6,()=>doorSlams());}
 if(n===2){world.house.footprints(0,-13.8,0,-1,s.age,.8);audio.play('drip',{x:0,z:-15});}
 if(n===3){s.stare=0;world.house.footprints(0,-13.8,0,-1,s.age,.8);F.her={vis:true,x:STANDS[0][0],z:STANDS[0][1],y:0,anim:'stand',t:0,loop:true};}
}
function doorSlams(){/* down the hallway, toward you, one after another */
 const list=world.house.slamDoors(s.x,s.z);list.forEach(([name,x,z],i)=>later(i*.42,()=>{world.house.shut(name,true,s.age+5+i*.6);audio.play('slam',{x,z,gain:.9});shake(.012,.15);later(5+i*.6,()=>audio.play('creak',{x,z,gain:.4}));}));HAPTICS.bump();}
/* ---------- puzzle overlays: the radio (Mom's voice) and the lock on the room's door ---------- */
function openOverlay(which){overlay=which;s.radio.time=0;s.radio.dir=0;puzzles.show(which);resetInput();refresh(true);}
function closeOverlay(){if(!overlay)return;overlay='';if(s.radio)s.radio.dir=0;puzzles.show('');refresh(true);}
let pullReady=0;
function lockPull(){
 if(overlay!=='lock'||s.lockDone||eyesClosed()||WATCH.active(s.w)||s.age<pullReady)return;
 pullReady=s.age+.6;
 if(s.lockDigits.every((d,i)=>d===CODE[i])){audio.play('lockopen',{x:.6,z:-17.95});HAPTICS.success();s.lockDone=true;later(.45,closeOverlay);later(.8,()=>{say('','It opened.',1.8,true);});return;}
 s.lockWrong++;ENC.bump(s.e,.06);audio.play('lockrattle',{x:.6,z:-17.95});puzzles.rattle();HAPTICS.fail();
 if(s.lockWrong===1)voice('you_wrong_code');else if(s.lockWrong===2)say('You','The calendar… the photo from the evening… the table I set.',3.2);
 else if(s.lockWrong===3&&s.lockDigits[2]===8)say('You','Eight in the photo now. But there were seven this evening.',3.2);
}
let knobNext=0;
function radioUpdate(dt){
 const r=s.radio;if(!r)return;
 if(overlay==='radio'&&!r.locked){r.time+=dt;const frozen=eyesClosed()||WATCH.active(s.w);
  if(!frozen&&r.dir)r.p=Math.max(0,Math.min(1,r.p+r.dir*RADIO.SPEED*dt));r.clear=clarity(r);
  if(!frozen&&Math.abs(r.p-r.target)<RADIO.WINDOW)r.hold+=dt;else r.hold=Math.max(0,r.hold-dt*2);
  if(r.hold>=RADIO.LOCK){r.locked=true;r.clear=1;s.radioDone=true;refreshChecks(true);audio.play('radio_on',{x:2.82,z:-3.2});HAPTICS.success();
   const d=voice('mid_mom_radio',{x:2.82,z:-3.2});later(d+.4,()=>voice('you_radio'));later(1.6,closeOverlay);}
  puzzles.draw();
  if(r.dir&&s.age>knobNext){knobNext=s.age+.16;audio.play('radio_knob',{x:2.82,z:-3.2,vol:.5});}}
 const near=Math.max(0,1-Math.hypot(s.x-2.82,s.z+3.2)/5);
 audio.radio(overlay==='radio'?1:(s.ch===5&&!s.radioDone?.3*near:0),r.locked?1:r.clear);
}
/* ---------- her: Hunts ---------- */
function presenceEvent(e){
 if(!e)return;const w=s.w;
 switch(e){
 case 'warn':if(overlay)closeOverlay();/* the fuse box / radio / lock close: eyes or hide, nothing else */eyesPrompt(s.hidden?'Hold your breath':'Close your eyes',s.hidden?'Hold · not too long':'Hold');if(!didEyes){didEyes=true;SAVE.set('eyes-taught',true);}heartLevel=1;break;
 case 'pass':soundLine('watcher_pass','pass',{pan:-.5});HAPTICS.bump();break;
 case 'survived':heartLevel=.6;if(s.hidden==='bed'&&!s.underBed){s.underBed=true;later(1.1,underBed);}break;
 case 'end':if(!s.hidden)eyesBox.hidden=true;heartLevel=0;ENC.huntOver(s,s.e,false);ROAM.setAt(s.r,w.x,w.z,'');break;
 case 'cancel':if(!s.hidden)eyesBox.hidden=true;heartLevel=0;scare.hidden=true;hud.classList.remove('tr-scared');audio.breath(0,0,0,null);audio.heart(0);break;
 case 'caught':
  hushVoice();closeOverlay();closeChoice();eyesBox.hidden=true;hud.classList.add('tr-scared');eyesStudio=null;eyesPointer=eyesKey=false;HAPTICS.heavy();if(s.hidden){s.hidden='';s.frozen=false;breathEl.hidden=true;F.eye=EYE;}
  {const g=voiceGen,scream=()=>{if(g!==voiceGen||s.w.state!=='caught')return;if(s.phase==='chase')soundLine('g_scream_lunge','',{gain:1.5});if(soundLine('watcher_scream','scream',{gain:s.phase==='chase'?1.1:1.6}))audio.play('sting_big',{gain:.9});};if(settings.jumpscares&&world.hasWatcher)later(.35,scream);else scream();}
  if(settings.jumpscares){shake(.06,1.0);if(!world.hasWatcher){scareFace.style.backgroundImage=`url("${faceURL()}")`;scare.hidden=false;scare.classList.remove('tr-go','tr-blink');void scare.offsetWidth;scare.classList.add('tr-go');}}
  break;
 case 'black':scare.hidden=true;scare.classList.remove('tr-go');heartLevel=0;audio.hush();soundLine('watcher_laugh_soft','giggle',{pan:.3});break;
 case 'lost':
  hud.classList.remove('tr-scared');s.lives=Math.max(0,s.lives-1);livesHud();audio.play('snuff');
  if(s.lives<=0){gameOver();return;}
  ENC.huntOver(s,s.e,true);ROAM.setAt(s.r,w.x,w.z,'');yaw=tyaw=respawn(s);pitch=tpitch=0;mvx=mvy=0;respawnFade=1;F.eye=EYE;F.her=null;
  if(s.phase==='chase'){s.chase=null;startChase();s.chase.z=Math.min(-21.2,s.z-2.8);}
  break;
 }
}
function underBed(){/* she's under the bed with you */if(s.hidden!=='bed')return;const js=settings.jumpscares;F.her={vis:true,x:js?2.05:2.6,z:-6.6,y:.02,yaw:Math.PI/2,anim:js?'face':'drag',dist:.38,t:0};audio.play(js?'sting_big':'sting',{gain:js?1:.5});soundLine('watcher_breath','coldbreath',{x:2,z:-6.6,gain:1.2});shake(.04,.4);HAPTICS.heavy();later(js?.5:1.2,()=>{F.her=null;});}
let facePng='';{const im=new Image();im.onload=()=>{facePng=im.src;};im.onerror=()=>{};im.src=new URL('assets/scares/watcher_face.png',document.baseURI).href;}
let faceSrc='';function faceURL(){if(facePng)return facePng;if(!faceSrc)faceSrc=faceCanvas().toDataURL('image/jpeg',.86);return faceSrc;}
/* ---------- fake-outs + her sounds ---------- */
function fakeOut(e){
 switch(e){
 case 'creak':{const p=behind(2.4+rand()*1.6);audio.play(rand()<.5?'floorcreak':'creak',p);break;}
 case 'wallknock':{const r=s.r,d=Math.hypot(r.x-s.x,r.z-s.z);audio.play('wallknock',r.on&&d<7?{x:r.x,z:r.z}:{x:s.x+(rand()<.5?-1.4:1.4),z:s.z});break;}
 case 'above':audio.play('above');break;
 case 'whisper':soundLine('g_whisper_2','whisper',behind());break;
 case 'giggle':soundLine('mid_child_tank','giggle',{x:s.x+(rand()-.5)*6,z:s.z-3.5});break;
 case 'footprints':{const fx=-Math.sin(yaw),fz=-Math.cos(yaw);world.house.footprints(s.x,s.z,fx,fz,s.age,1.3);audio.play('drip',{x:s.x+fx*2,z:s.z+fz*2});if(!s.fpSaid){s.fpSaid=true;later(1.5,()=>{if(!speaking())voice('mid_you_footprints');});}break;}
 case 'doorslams':if(roomAt(s.x,s.z,s.lvl)==='hall')doorSlams();else audio.play('door_slam_far',{x:0,z:-12});break;
 case 'rocker':audio.play('rockcreak',{x:-3.75,z:-3.45,gain:1});if(!s.auntSaid){s.auntSaid=true;later(1.4,()=>voice('you_aunt'));}break;
 case 'breath':soundLine('watcher_breath','coldbreath',behind(1.1));break;
 case 'scratch':audio.play('scratch',{x:s.x,z:s.z-1.2});break;
 case 'dust':audio.play('dust');break;
 case 'sister':if(!s.sisterCalled){s.sisterCalled=true;voice('mid_sister_kitchen',{x:-3.6,z:-8.4,gain:.8});}else soundLine('g_whisper_2','whisper',behind());break;
 case 'knock3':for(let i=0;i<3;i++)later(i*.6,()=>audio.play('knock_answer',{x:0,z:-18.1}));break;
 }
}
function roamEmit(kind,x,z,zone,lvl){
 if(lvl!==s.lvl){audio.play(kind==='step'?'stepabove':'creakabove',{x,z,falloff:.25});return;}
 const o={x,z,falloff:.45,vol:.6};
 if(kind==='step')audio.play('bare_step',o);else if(kind==='knock')audio.play('wallknock',o);else if(kind==='scratch')audio.play('scratch',o);else audio.play('floorcreak',o);
}
const REACT={glimpse:['you_who','you_saw'],peek:['you_saw','you_who'],lookaway:['you_saw','you_who'],behind:['you_behind','you_nothing'],reflection:['you_behind','you_saw'],crawl:['you_saw','you_who'],reach:['you_who','you_saw'],torchout:['you_nothing','you_behind'],tvstatic:['you_saw','you_nothing']};
function encEmit(ev,d){
 switch(ev){
 case 'hunt':case 'escalate':{const r=s.r,o=ev==='escalate'?{x:d.x,z:d.z,zone:roomAt(d.x,d.z,s.lvl)}:{x:r.x,z:r.z,zone:r.zone};
  const res=WATCH.start(s,s.w,'hunt',rand,!didEyes,o);presenceEvent(res);if(res)soundLine('watcher_hum_close','breath',{x:s.w.x,z:s.w.z});break;}
 case 'behind':audio.play('bare_step',{x:d.x,z:d.z,vol:.8});later(.45,()=>audio.play('bare_step',{x:d.x,z:d.z,vol:.9}));later(.8,()=>soundLine('watcher_breath','coldbreath',{x:d.x,z:d.z,gain:.9}));break;
 case 'face':audio.play('sting_big',{gain:.9});shake(.04,.3);HAPTICS.heavy();break;
 case 'seen':if(s.e.type==='lookaway'){audio.play('heartbeat_one');F.torchFlick=.6;}break;
 case 'move':audio.play('bare_step',{x:s.e.x,z:s.e.z,vol:.6});if(s.e.type==='tvstatic')audio.play('static_burst',{x:4.8,z:-3.55});break;
 case 'snap':audio.play('snap',{x:s.e.x,z:s.e.z});audio.play('sting',{gain:settings.jumpscares?.9:.4});break;
 case 'hiss':soundLine('g_hiss','hiss_back',{x:d.x,z:d.z});break;
 case 'torchout':F.torchFlick=.6;audio.play('click',{gain:.3});later(.5,()=>soundLine('watcher_breath','coldbreath',{x:s.x-Math.sin(yaw)*.8,z:s.z-Math.cos(yaw)*.8,gain:1}));break;
 case 'torchback':if(d.close){audio.play('sting_big',{gain:1});shake(.05,.4);HAPTICS.heavy();}else audio.play('sting',{gain:.5});break;
 case 'tv':audio.play('static_burst',{x:4.8,z:-3.55});break;
 case 'tvoff':audio.play('radio_off',{x:4.8,z:-3.55});break;
 case 'silence':later(Math.max(0,d.at-s.age),()=>audio.silence(d.sec));break;
 case 'fake':fakeOut(d.name);break;
 case 'start':if(d.type==='glimpse')audio.play('bare_step',{x:s.e.x,z:s.e.z,vol:.5});if(d.type==='crawl')audio.play('scratch',{x:s.e.x,z:s.e.z});if(d.type==='peek'||d.type==='reach')audio.play('cloth_rustle',{x:s.e.x,z:s.e.z,vol:.7});break;
 case 'end':{const t=d.type;if(t&&t!=='hunt'){if(s.e.x!==undefined&&s.r.on&&!['behind','reflection','torchout','tvstatic'].includes(t))ROAM.setAt(s.r,s.e.x,s.e.z,'');
   if(d.react&&REACT[t]&&rand()<.45&&!speaking()&&s.ch===5)later(.5+rand()*.6,()=>{if(!WATCH.active(s.w)&&!speaking())voice(REACT[t][rand()<.5?0:1]);});
   if(t==='lookaway'&&rand()<.3)soundLine('watcher_laugh_soft','giggle',{x:s.e.x,z:s.e.z});}break;}
 }
}
/* ---------- view test ---------- */
function see(x,y,z,los=true,skip=.35){
 const cam=world.camera,ey=(s.y||0)+F.eye,dx=x-s.x,dy=y-ey,dz=z-s.z,d=Math.hypot(dx,dz)||1e-3,cp=Math.cos(pitch);
 const fx=-Math.sin(yaw)*cp,fy=Math.sin(pitch),fz=-Math.cos(yaw)*cp,dl=Math.hypot(dx,dy,dz)||1e-3,c=(fx*dx+fy*dy+fz*dz)/dl,a=Math.acos(Math.max(-1,Math.min(1,c)));
 const vh=T.MathUtils.degToRad(cam.fov)/2,hh=Math.atan(Math.tan(vh)*cam.aspect);
 const yawTo=Math.atan2(-dx,-dz);const dyaw=Math.abs(Math.atan2(Math.sin(yawTo-yaw),Math.cos(yawTo-yaw)));const el=Math.abs(Math.atan2(dy,d)-pitch);
 if(dyaw>hh||el>vh)return -1;
 if(los&&s.z<-.2){WATCH.setLevel(s.lvl);if(!WATCH.clear(barriersNow(),s.x,s.z,x,z,skip))return -1;}
 /* in the dark you only see what the torch (or lightning) shows */
 if(F.power===0&&s.ch>=5&&torchK()<.3&&lightning<.3&&d>1.6)return -1;
 return a;}
/** is a point inside the torch beam (and the torch on)? */
function lit(x,y,z){if(torchK()<.3)return false;const a=see(x,y,z,true);return a>=0&&a<.33&&Math.hypot(x-s.x,z-s.z)<7;}
let bsCache=null,bsAt=-1;function barriersNow(){if(bsAt!==s.age){bsAt=s.age;bsCache=barriersOf(s);}return bsCache;}
const ectx={yaw:0,rand,overlay:false,speaking:false,hunting:false,jumpscares:true,see:(x,y,z)=>see(x,y,z,true),lit},actx={rand,see:(x,y,z)=>see(x,y,z,true,.75)};
function surfaceAt(x,z){if(s.lvl===1)return 'stone';const r=roomAt(x,z,0);if(r)return ROOMS[r==='stairs'?'stairs':r][6]==='tile'?'tile':'floor';if(z<.2)return 'tile';if(z<2.7)return 'wood';if(z<8.13)return Math.abs(x)<1.1?'stone':'grass';if(z<12.6)return 'gravel';return 'road';}
/* ---------- input ---------- */
function attempt(){
 if(page!=='game'||loop.paused||overlay||choiceCb||eyesClosed()||WATCH.active(s.w)&&s.w.state!=='warn')return;
 if(s.hidden){if(!WATCH.active(s.w))unhide();return;}
 const id=findTarget(s,yaw,CONFIG.walk.reach,pitch);
 /* while she's coming (warn) the only thing you can use is a hiding place: no doors, fuse box, radio or lock mid-hunt */
 if(WATCH.active(s.w)&&!/^hide/.test(id||'')){audio.play('tap');return;}
 const act=use(s,id,yaw,CONFIG.walk.reach,pitch);
 if(act){HAPTICS.tap();event(act);refresh();refreshChecks();}
 else if(!['ride','parked','door','c2','wake','room','ending'].includes(s.phase)&&!s.frozen){audio.play('tap');if(!dialog||dialog.until-s.age<.55){const g=guide(s),t=g&&targets[g],far=t&&Math.hypot(t.x-s.x,t.z-s.z)>CONFIG.walk.reach+1;const ob=objective(s);if(ob)say('You',far||!g?`${ob}.`:'I need to get closer and face it.',1.6);}}
}
function action(name,el){
 if(name==='use'){attempt();return;}
 if(name==='start'){start(0);return;}
 if(name==='retry'){/* game over: caught in the room or the chase → back to the room (ch6, puzzles stay solved); otherwise the midnight checkpoint, straight into the search */if(s.cp==='room'||s.cp==='chase'){start(6);return;}retryFlag=true;start(5);return;}
 if(name==='chapter'){start(+el.dataset.trCh);return;}
 audio.unlock();audio.play('tap');HAPTICS.tap();
 switch(name){case 'settings':settingsFrom=page;surface('settings');break;case 'chapters':settingsFrom=page;surface('chapters');break;case 'back':surface(settingsFrom==='chapters'?'menu':settingsFrom);break;case 'pause':if(page==='game')surface('pause');break;case 'resume':if(page==='pause')surface('game');break;case 'menu':vo.stop();surface('menu');break;}
}
let retryFlag=false,bootMsg='';
ui.el.addEventListener('click',e=>{if(!(e.target instanceof Element))return;const b=e.target.closest('[data-tr-action]');if(b instanceof HTMLButtonElement)action(b.dataset.trAction,b);});
ui.el.addEventListener('input',e=>{const t=e.target;if(!(t instanceof HTMLInputElement))return;const k=t.dataset.trSetting;if(!k)return;settings[k]=t.type==='checkbox'?t.checked:Number(t.value);if(k==='vibration')HAPTICS.on(t.checked);if((k==='hd'||k==='low')&&world)world.setGraphics(tierOf());if(t.type!=='checkbox')t.style.setProperty('--tr-range',`${settings[k]*100}%`);SAVE.set('settings',settings);audio.volume();});
eyesBtn.addEventListener('pointerdown',e=>{e.preventDefault();if(page!=='game')return;eyesIds.add(e.pointerId);eyesPointer=true;try{eyesBtn.setPointerCapture(e.pointerId);}catch(x){}});
for(const ev of ['pointerup','pointercancel','lostpointercapture'])eyesBtn.addEventListener(ev,e=>{eyesIds.delete(e.pointerId);eyesPointer=eyesIds.size>0;});
eyesBtn.addEventListener('contextmenu',e=>e.preventDefault());
function lookDown(e){if(page!=='game'||overlay||aimId!==null||(e.pointerType==='mouse'&&e.button!==0))return;aimId=e.pointerId;lx=e.clientX;ly=e.clientY;try{canvas.setPointerCapture(aimId);}catch(x){/* pointer already gone */}}
function lookMove(e){if(e.pointerId!==aimId||page!=='game'||overlay)return;
 const dx=e.clientX-lx,dy=e.clientY-ly;lx=e.clientX;ly=e.clientY;
 if(!didLook&&Math.abs(dx)+Math.abs(dy)>2){didLook=true;SAVE.set('look-taught',true);}
 const rate=.0026+settings.sensitivity*.0060;tyaw-=dx*rate;tpitch+=dy*rate*(settings.invert?1:-1);clampLook();}
function clampLook(){if(['ride','parked'].includes(s.phase)){tyaw=T.MathUtils.clamp(tyaw,-1.68,3.1);tpitch=T.MathUtils.clamp(tpitch,-.54,.58);}else tpitch=T.MathUtils.clamp(tpitch,-1.15,1.25);}
function lookUp(e){if(e.pointerId===aimId)aimId=null;}
function setStick(e){const b=stick.getBoundingClientRect(),dx=e.clientX-(b.left+b.width/2),dy=e.clientY-(b.top+b.height/2),rad=b.width*.32,n=Math.max(rad,Math.hypot(dx,dy));jx=dx/n;jy=dy/n;nub.style.setProperty('--tr-jx',`${jx*rad}px`);nub.style.setProperty('--tr-jy',`${jy*rad}px`);}
stick.addEventListener('pointerdown',e=>{if(page!=='game'||stickId!==null)return;e.preventDefault();stickId=e.pointerId;try{stick.setPointerCapture(e.pointerId);}catch(x){}setStick(e);});
stick.addEventListener('pointermove',e=>{if(e.pointerId===stickId)setStick(e);});
for(const ev of ['pointerup','pointercancel','lostpointercapture'])stick.addEventListener(ev,e=>{if(e.pointerId!==stickId)return;stickId=null;jx=jy=0;nub.style.removeProperty('--tr-jx');nub.style.removeProperty('--tr-jy');});
const navKeys=['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowLeft','ArrowDown','ArrowRight','KeyQ','KeyR'];
const presenceOn=()=>WATCH.active(s.w)&&(s.w.state==='warn'||s.w.state==='pass');
addEventListener('keydown',e=>{
 if(e.code==='Escape'&&!e.repeat){if(page==='game'&&overlay){closeOverlay();return;}if(page==='settings'||page==='chapters')action('back');else if(page==='pause')action('resume');else if(page==='game')action('pause');return;}
 if(page!=='game')return;
 if(e.code==='KeyC'||(e.code==='Space'&&(presenceOn()||!eyesBox.hidden))){e.preventDefault();eyesKey=true;return;}
 if(overlay==='radio'){if(['KeyA','ArrowLeft','KeyD','ArrowRight'].includes(e.code)){e.preventDefault();if(!e.repeat&&!s.radio.locked&&!eyesClosed()){s.radio.dir=e.code==='KeyD'||e.code==='ArrowRight'?1:-1;s.radio.p=Math.max(0,Math.min(1,s.radio.p+s.radio.dir*RADIO.NUDGE));}}return;}
 if(overlay==='lock'){if(/^(Digit|Numpad)\d$/.test(e.code)&&!eyesClosed()){s.lockDigits[lockCursor]=+e.code.slice(-1);lockCursor=(lockCursor+1)%4;puzzles.drawLock();audio.play('wheel');}else if((e.code==='Enter'||e.code==='KeyE')&&!e.repeat){e.preventDefault();lockPull();}return;}
 if(navKeys.includes(e.code)){e.preventDefault();keys.add(e.code);}
 if((e.code==='KeyE'||e.code==='Space')&&!e.repeat){e.preventDefault();attempt();}
});
let lockCursor=0;
addEventListener('keyup',e=>{keys.delete(e.code);if(e.code==='KeyC'||e.code==='Space')eyesKey=false;if(overlay==='radio'&&['KeyA','ArrowLeft','KeyD','ArrowRight'].includes(e.code))s.radio.dir=0;});addEventListener('blur',resetInput);
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(page==='game')surface('pause');resetInput();audio.bed('quiet',s.age);lastAudio='';audio.suspend();}else{audio.unlock();if(page==='pause')sfxCtx('suspend');}/* menu, end, game over and pause too: their music/sounds come back; the SFX library's own context (it resumes itself on visible) stays asleep until Resume */});
function sfxCtx(m){try{const c=window.SFX&&SFX.debug&&SFX.debug().context;/* no state test for suspend: SFX's own resume() was just queued and the state still reads 'suspended'; the calls run in order */if(c&&c.state!=='closed'&&(m==='suspend'||c.state==='suspended'))void c[m]().catch(()=>{});}catch(e){}}
PF.on('restart',()=>start(0));PF.on('pause',()=>{resetInput();audio.bed('quiet',s.age);lastAudio='';});PF.on('mute',v=>audio.quiet(typeof v==='object'&&v!==null?!!v.muted:!!v));
/* ---------- HUD ---------- */
let lastChecks='';
function refreshChecks(force=false){const c=checklist(s),key=c?JSON.stringify(c):'';if(key===lastChecks&&!force)return;const prev=lastChecks;lastChecks=key;checksEl.hidden=!c;if(!c)return;
 checksEl.querySelector('b').textContent=c.title;const ul=checksEl.querySelector('ul');const old=prev?JSON.parse(prev).rows:[];ul.innerHTML='';
 c.rows.forEach(([label,done],i)=>{const li=document.createElement('li');li.textContent=label;if(done)li.classList.add('tr-done');if(done&&old[i]&&!old[i][1])li.classList.add('tr-new');ul.append(li);});}
function refresh(force=false){
 const phase=s.phase,still=['ride','parked','door','c2','wake','ending'].includes(phase)||!!overlay||!!choiceCb||s.frozen||s.seated;
 if(lastPhase!==phase+still+!!s.skipped||force){lastPhase=phase+still+!!s.skipped;q('.tr-clock').textContent=phase==='ride'?(!s.skipped?'4:10 PM':'8:30 PM'):(CHAPTERS[s.ch]||CHAPTERS[0]).time.replace(/^May 2016 · /,'');
  stick.hidden=still;usebox.hidden=['ride','door','c2','wake','ending','room','chase'].includes(phase)&&!s.hidden||!!overlay||!!choiceCb;q('.tr-cross').hidden=still&&!s.seated;hud.classList.toggle('tr-cine',['door','wake','ending'].includes(phase));}
 const ob=objective(s);if(ob!==lastObj){lastObj=ob;q('.tr-objective').textContent=ob;q('.tr-obj').hidden=!ob;}
 const id=overlay||choiceCb?'':findTarget(s,yaw,CONFIG.walk.reach,pitch);
 const eyesUp=!eyesBox.hidden;hud.classList.toggle('tr-presence',eyesUp);hud.classList.toggle('tr-pz',!!overlay);if(eyesUp&&!tip.hidden&&!s.hidden)tip.hidden=true;
 const label=s.hidden?(WATCH.active(s.w)?'':'Come out'):id?`${actionFor(s,id)} · ${targets[id].label}`:'';
 if(label!==knownUse||lastTarget!==id){lastTarget=id;knownUse=label;usebox.classList.toggle('tr-ready',!!label);tip.hidden=!label||(eyesUp&&!s.hidden);hud.classList.toggle('tr-hiding',!!s.hidden);tip.textContent=label;usebox.querySelector('button').title=label||'Use';}
 if(dialog&&s.age>=dialog.until){dialog=null;chatter.hidden=true;}
 const message=!didLook&&phase==='ride'&&s.t>3.2?'Drag to look':!didWalk&&phase==='gate'&&s.t<4.6?'Push up to walk':'';
 hint.hidden=!message;if(curInput!==message){curInput=message;hint.querySelector('span').textContent=message;}
}
/* ---------- the frame ---------- */
const wctx={speaking:false,rand,overlay:'',radioTime:0,first:false};
let lightning=0;
const torchK=()=>F.torch*(F.torchFlick>0?(Math.sin(s.age*61)>.2?.15:.9):1)*(s.e&&s.e.torchOff?0:1)*(s.e&&s.e.type==='torchout'&&s.e.phase==='gone'?(Math.sin(s.age*80)>0?1:0):1);
function update(dt){
 if(page!=='game'||(held&&!stepping))return;
 s.yawNow=yaw;
 const ev=tick(s,dt,CONFIG.story);event(ev);if(page!=='game')return;
 for(let i=0;i<timers.length;i++){const tm=timers[i];if(s.age>=tm.at){timers.splice(i--,1);tm.fn();if(page!=='game')return;}}
 seqTick();if(page!=='game')return;
 if(cardUntil&&s.age>cardUntil)hideCard();
 castTick(dt);
 /* the drive: banter, then the time skip */
 if(s.phase==='ride'){while(s.rideCues&&s.rideCues.length&&s.t>=s.rideCues[0][0]){voice(s.rideCues.shift()[1]);}
  if(s.skipAt&&s.t>=s.skipAt&&!s.skipped){s.skipped=true;blackT=2.6;later(.9,()=>showCard(-1,{title:'8:30 PM',text:''},1.8));}
  if(s.t>s.rideLen-7&&s.t<s.rideLen-1&&!s.rearDone){s.rearDone=true;F.rear=s.age;F.rearPos={x:-1.5,z:world.camera.position.z+9};}}
 if(s.phase==='dinnercall'&&s.t>2.5&&roomAt(s.x,s.z,0)==='kitchen'&&Math.hypot(s.x+1.7,s.z+7.55)<1.4)chapter(3);
 if(s.phase==='toC2'&&roomAt(s.x,s.z,0)==='cousin2')chapter(4);
 if(s.ch===2&&!s.darkSaid&&s.z<-14.3&&Math.abs(s.x)<.75){s.darkSaid=true;if(!speaking())voice('eve_you_dark');}
 if(s.ch===5&&s.lvl===1&&!s.roofSaid){s.roofSaid=true;voice('mid_you_roof_call');}
 /* the upstairs window figure after the crow */
 if(s.ch===5&&s.a.shawl==='rail'&&!s.shawlSaid&&F.torch&&roomAt(s.x,s.z,s.lvl)==='living'){const R=ALKA.SPOT.shawl_rail,dx=R[0]-s.x,dz=R[2]-s.z,d=Math.hypot(dx,dz);if(d<4.5&&(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d>.9){s.shawlSaid=true;later(.6,()=>voice('you_shawl'));}}
 if(F.winArm>s.age&&fxT.win<0){const dx=1.23-s.x,dz=.31-s.z,d=Math.hypot(dx,dz),dot=(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d,el=Math.atan2(4.4-EYE,d);if(dot>.94&&Math.abs(pitch-el)<.3){fxT.win=s.age;F.winArm=0;audio.play('sting',{gain:.3});later(1.1,()=>voice('arr_you_window'));}}
 radioUpdate(dt);loopTick(dt);if(s.phase==='chase')chaseTick(dt);
 /* hiding: the breath meter */
 if(s.hidden){if(breathHeld()){breath-=dt/7;if(breath<=0){breath=0;gasped=s.age+1.6;audio.play('gasp',{x:s.x,z:s.z});HAPTICS.bump();}}else breath=Math.min(1,breath+dt/3);breathEl.querySelector('i').style.setProperty('--b',`${Math.round(breath*100)}%`);}
 /* Hunts */
 wctx.speaking=speaking();wctx.rand=rand;wctx.overlay=overlay;wctx.first=!didEyes;
 const pe=WATCH.update(s,s.w,dt,eyesClosed(),wctx);presenceEvent(pe);if(page!=='game')return;
 const w=s.w,warnOn=w.state==='warn'||w.state==='pass';
 ROAM.update(s.r,dt,roomAt(s.x,s.z,s.lvl),WATCH.active(w)||!!(s.e.type&&s.e.vis),rand,roamEmit);
 ectx.yaw=yaw;ectx.rand=rand;ectx.overlay=!!overlay;ectx.speaking=speaking()||!!seq&&s.ch!==5;ectx.hunting=WATCH.active(w);ectx.jumpscares=settings.jumpscares;
 ENC.update(s,s.e,dt,ectx,encEmit);if(page!=='game')return;
 actx.rand=rand;ALKA.update(s,s.a,dt,actx,ev2=>{if(ev2==='ringstop'&&phoneH){phoneH.stop(.3);phoneH=null;s.landline=false;}});
 if(s.e.type==='reflection')reflectT+=dt;else reflectT=0;
 /* camera / movement */
 const ride=['ride','parked'].includes(s.phase),blind=eyesClosed()||w.state==='caught'||w.state==='black'||respawnFade>.5;
 tyaw+=(Number(keys.has('KeyQ'))-Number(keys.has('KeyR')))*dt*1.35;
 {const k=1-Math.exp(-dt*20);yaw+=(tyaw-yaw)*k;pitch+=(tpitch-pitch)*k;}
 const lock=!!overlay||!!choiceCb||blind;
 const x0=lock?0:jx+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
 const y0=lock?0:jy+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
 {const n=Math.max(1,Math.hypot(x0,y0)),moving=Math.hypot(x0,y0)>.01,k=1-Math.exp(-dt*(moving?9:13));mvx+=(x0/n-mvx)*k;mvy+=(y0/n-mvy)*k;if(!moving&&Math.hypot(mvx,mvy)<.02)mvx=mvy=0;}
 const dark=s.z<DARK[1]&&s.z>DARK[0]&&Math.abs(s.x)<.75;
 const speed=CONFIG.walk.speed*dt*(s.phase==='chase'?(dark?1.2:1.45):1)*(s.phase==='loop'&&dark?.8:1);
 const stepped=move(s,(mvx*Math.cos(yaw)+mvy*Math.sin(yaw))*speed,(-mvx*Math.sin(yaw)+mvy*Math.cos(yaw))*speed);
 if(stepped>.0001){if(!didWalk){didWalk=true;SAVE.set('walk-taught',true);}travel+=stepped;foot+=stepped;if(foot>.77){foot-=.77;audio.play('step_'+surfaceAt(s.x,s.z),{vol:.75});}}
 bob+=((stepped>.0001?Math.sin(travel*8.15)*.029:0)-bob)*dt*13;
 audio.listen(s.x,s.z,yaw);
 const mode=s.phase==='ride'?'drive':s.phase==='parked'?'park':s.lvl===1?'roof':s.z>-.2?'out':s.ch>=5?'dark':s.ch===4&&F.storm>.5?'storm':'inside';
 if(mode!==lastAudio||mode==='drive'&&Math.floor(s.age*5)!==Math.floor((s.age-dt)*5)){audio.bed(mode,s.age);lastAudio=mode;}
 const period=s.ch>=4&&s.ch<=6?7.3:11.4,th=Math.floor((s.age+4.28)/period);if(th&&th!==lastThunder&&s.ch!==0){lastThunder=th;audio.play('thunder',s.z<-.2?{behind:.9,gain:s.ch>=4?.9:.6}:undefined);if(s.ch>=4&&rand()<.5)audio.play('window',{x:s.x+3,z:s.z,vol:.5});}
 if(s.ch!==0&&s.z>-.2&&s.age>windNext){windNext=s.age+18+rand()*24;audio.play('wind');}
 /* loops: car rain + wipers; the rocking chair at midnight */
 if(ride){if(!loops.rain)loops.rain=audio.loop('rain_roof');if(!loops.wipers)loops.wipers=audio.loop('wipers');if(loops.rain)loops.rain.set(1);if(loops.wipers)loops.wipers.set(s.phase==='ride'?1:0);}
 else{if(loops.rain){loops.rain.stop(.6);loops.rain=null;}if(loops.wipers){loops.wipers.stop(.3);loops.wipers=null;}}
 if(s.ch===5){const R=ALKA.SPOT.rocker;if(!loops.rocker)loops.rocker=audio.loop('rocker');if(loops.rocker)loops.rocker.set(s.a.rock*.8,R[0],R[2]);}else if(loops.rocker){loops.rocker.stop(.5);loops.rocker=null;}
 /* warning cues */
 if(warnOn){const k=w.state==='warn'?Math.min(1,w.t/w.warnLen):1;audio.heart(w.state==='warn'?72+70*k:118,.55+.45*k);audio.breath(w.state==='warn'?.6+.4*k:.45,w.x,w.z,vo.buffer('watcher_breath'));}
 else if(heartLevel>0){heartLevel=Math.max(0,heartLevel-dt*(s.ch===2||s.ch===6?.02:.35));audio.heart(heartLevel>.05?60+50*heartLevel:0,heartLevel);audio.breath(s.phase==='chase'?.7:0,F.her?F.her.x:w.x,F.her?F.her.z:w.z,null);}
 else{audio.heart(0);audio.breath(0,w.x,w.z,null);}
 respawnFade=Math.max(0,respawnFade-dt/WATCH.W.FADE);blackT=Math.max(0,blackT-dt);F.torchFlick=Math.max(0,F.torchFlick-dt);if(F.her)F.her.t=(F.her.t||0)+dt;
 if(s.ch===6&&F.cold>0&&s.phase==='chase')F.cold=0;
 /* eyelids */
 {let want=eyesClosed()&&!s.hidden?1:w.state==='black'||(w.state==='caught'&&(!settings.jumpscares||w.t>.92))?1:0;
  if(s.ch===4&&F.sleep>0){const k=s.age-F.sleep;want=Math.max(want,k>0?.5+.45*Math.sin(Math.min(k,3.5)/3.5*Math.PI/2):0);}
  eyelid+=(want-eyelid)*(1-Math.exp(-dt*(want>eyelid?(s.ch===4?2.5:28):10)));eyelid=Math.max(eyelid,respawnFade);if(eyelid<.003)eyelid=0;}
 cinema.style.opacity=String(Math.min(1,blackT/.4));
 refresh();refreshChecks();
}
let reflectT=0;const loops={rain:null,wipers:null,rocker:null};
function quietLoops(){for(const k in loops)if(loops[k]){loops[k].stop(.2);loops[k]=null;}if(phoneH){phoneH.stop(.1);phoneH=null;}}
let lastPulse='',lastHeld=null;
function visuals(){
 const fx=world.fx,w=s.w,age=s.age,warnOn=w.state==='warn'||w.state==='pass';
 let dim=1;
 if(w.state==='warn'){const k=Math.min(1,w.t/w.warnLen);dim=1-.55*k+.22*Math.sin(age*31)*Math.sin(age*7.3)*k;}else if(w.state==='pass')dim=.3+.08*Math.sin(age*23);else if(w.state==='caught'||w.state==='black')dim=.25;
 fx.dim=Math.max(.15,dim);
 fx.shake=age<shakeUntil?shakeAmp*Math.min(1,(shakeUntil-age)*3):0;if(age>=shakeUntil)shakeAmp=0;
 const amp=s.age<speakUntil?vo.amp():0;fx.amp=amp;fx.speaker=s.age<speakUntil?speaker:'';fx.speakerId=CASTOF[fx.speaker]||'';
 fx.w=w;fx.lunge3d=settings.jumpscares&&world.hasWatcher;fx.enc=s.e;fx.reflect=s.e.type==='reflection'?ENC.SURF[s.e.surf][5]:'';fx.reflectT=reflectT;
 fx.crowT=fxT.crow>=0?age-fxT.crow:-1;fx.keyT=fxT.key>=0?Math.max(0,age-fxT.key):-1;fx.winT=fxT.win>=0?age-fxT.win:-1;fx.doorT=fxT.door>=0?age-fxT.door:-1;fx.frostT=-1;fx.runT=-1;fx.rattleT=-1;fx.dustT=-1;
 fx.road=F.rear&&age-F.rear<6?F.rearPos:null;
 /* power + flicker (the porch light, the fuse box, the guttering when she's near) */
 fx.power=F.power;fx.flick=age<F.flickUntil?(Math.sin(age*47)*Math.sin(age*13)>-.1?1:.15):1;if(warnOn&&F.power)fx.flick*=dim;
 fx.torch=torchK();fx.phoneOut=s.torch&&s.ch>=5;fx.phoneLow=!!F.lantern;fx.lighter=F.lighter&&s.ch===4?(world.cast.nodePos('cousin2','cousin2_flame',lighterPos)||lighterPos.set(C().cousin2.x-.3,1.25,C().cousin2.z)):null;
 fx.lantern=F.lantern?lanternPos.set(C().dad.x+.25,1.1,C().dad.z-.2):null;
 /* the ending: Alka's lantern + Mom's and Cousin 2's phone torches */fx.lantern2=F.lantern?lantern2Pos.set(C().alka.x-.22,1.0,C().alka.z+.1):null;fx.phones=F.lantern?[world.cast.bonePos('mom','hand_r',phonePos[0])||handPos(C().mom,phonePos[0]),world.cast.bonePos('cousin2','hand_r',phonePos[1])||handPos(C().cousin2,phonePos[1])]:null;fx.cold=F.cold;fx.tv=s.e.type==='tvstatic'?s.e.tv:0;fx.bolt=F.bolt;
 fx.her=F.her;fx.eye=F.eye;fx.lean=F.lean*Math.sin(age*3)+(F.cold>0?Math.sin(age*1.7)*.01:0);fx.stretch=F.stretch;fx.wy=0;
 lightning=fx.bolt;frostEl.style.opacity=String(F.cold*.9);
 const lv=Math.round(eyelid*100);if(lv!==lidShown){lidShown=lv;lid.style.opacity=String(lv/100);}
 const pv=warnOn?(w.state==='warn'?(.45+.4*Math.sin(age*Math.PI*2*1.6)*Math.sin(age*Math.PI*2*1.6)).toFixed(2):'.3'):s.phase==='chase'?'.35':'0';if(pv!==lastPulse){lastPulse=pv;pulse.style.opacity=pv;}
 const heldNow=eyesClosed();if(heldNow!==lastHeld){lastHeld=heldNow;eyesBox.classList.toggle('tr-held',heldNow);}
}
const lighterPos=new T.Vector3(),lanternPos=new T.Vector3(),lantern2Pos=new T.Vector3(),phonePos=[new T.Vector3(),new T.Vector3()];
/** a phone held out at chest height, a little toward you */
function handPos(c,v){const dx=s.x-c.x,dz=s.z-c.z,d=Math.hypot(dx,dz)||1;return v.set(c.x+dx/d*.32+.12,1.22,c.z+dz/d*.32);}
function marker(){
 const id=guide(s);if(!id||overlay||WATCH.active(s.w)||(targets[id].lvl||0)!==s.lvl){way.hidden=true;return;}
 const a=targets[id],d=Math.hypot(s.x-a.x,s.z-a.z);
 proj.set(a.x,a.y||1,a.z).project(world.camera);
 const dest=Math.atan2(s.x-a.x,s.z-a.z),angle=Math.atan2(Math.sin(dest-yaw),Math.cos(dest-yaw));
 const off=Math.abs(angle)>Math.PI/2||Math.abs(proj.x)>.82||Math.abs(proj.y)>.91||proj.z>=1;
 if(!off&&lastTarget===id){way.hidden=true;return;}
 const left=angle>0;way.hidden=false;way.style.left=`${off?(left?24:76):Math.min(79,Math.max(21,50+proj.x*50))}%`;way.style.top=`${off?45:50-proj.y*50}%`;
 const name=d>3.7?`${a.label} · ${Math.round(d)} m`:a.label;way.querySelector('span').textContent=off?(left?`‹ ${name}`:`${name} ›`):name;
}
function render(){if(world&&page==='game'&&(!loop.paused||needsFrame)&&(!held||needsFrame)){visuals();world.draw(s,yaw+F.glance,pitch,bob,settings.brightness);marker();needsFrame=false;}}
const loop=startLoop({update,render});surface('menu');window.__gameReady=true;
/* back from a lost WebGL context (see bootWorld): straight into the chapter (or checkpoint) we were in, now in LIGHT */
{const lost=SAVE.get('ctxlost',null);if(lost){SAVE.set('ctxlost',null);if(lost.ch>=0&&Date.now()-lost.at<60000){if(lost.ch===5&&lost.cp==='midnight')retryFlag=true;bootMsg=lost.hd?'The phone ran out of graphics memory, so the game switched to Light graphics.':'Graphics were reset.';start(Math.min(7,lost.ch));}}}
PF.on('before-shot',()=>{needsFrame=true;render();});
const alog=[];
if(PF.inDashboard){const p0=audio.play,h0=audio.handle;audio.handle=(n,o)=>{alog.push(['p',+s.age.toFixed(2),n]);return h0(n,o);};audio.play=(n,o)=>{alog.push(['p',+s.age.toFixed(2),n]);p0(n,o);};}
function seeded(n){let x=n>>>0||1;return ()=>{x=(Math.imul(1664525,x)+1013904223)>>>0;return x/4294967296;};}
if(PF.inDashboard)Object.assign(window,{__studio:{
 state:()=>({page,ch:s.ch,phase:s.phase,age:s.age,t:s.t,x:s.x,z:s.z,y:s.y,lvl:s.lvl,yaw,pitch,target:lastTarget,tooltip:knownUse,paused:loop.paused,lives:s.lives,cp:s.cp,objective:objective(s),guide:guide(s),
  key:s.key,gateOpen:s.gateOpen,frontOpen:s.frontOpen,power:F.power,torch:+torchK().toFixed(2),carrying:s.carrying,bags:s.bags,chores:{...s.chores},table:{...s.table},eat:s.eat,seated:s.seated,frozen:s.frozen,hidden:s.hidden,breath:+breath.toFixed(2),
  wake:{...s.wake},searched:{...s.searched},fuses:{...s.fuses},fused:s.fused,radioDone:s.radioDone,loops:s.loops,lockDone:s.lockDone,lockWrong:s.lockWrong,roomOpen:s.roomOpen,overlay,choice:!!choiceCb,seq:seq&&seq.name,card:!card.hidden,
  checklist:checklist(s),her:F.her&&{anim:F.her.anim,x:+F.her.x.toFixed(2),z:+F.her.z.toFixed(2)},chase:s.chase&&{x:s.chase.x,z:s.chase.z},
  presence:s.w&&{state:s.w.state,t:s.w.t,count:s.w.count,survived:s.w.survived,caught:s.w.caught,x:s.w.x,z:s.w.z},eyes:eyesClosed(),eyelid,speaking:speaking(),speaker,
  enc:s.e&&{...ENC.stats(s.e),type:s.e.type,key:s.e.key,vis:s.e.vis,x:s.e.x,z:s.e.z,log:s.e.log.slice(),next:s.e.next},roam:s.r&&{on:s.r.on,x:s.r.x,z:s.r.z,zone:s.r.zone,node:s.r.node,steps:s.r.steps},reached,
  vo:{count:vo.count,loaded:vo.loaded,decoded:vo.decoded,started:vo.started,sfx:audio.samples},world:world?{hasWatcher:world.hasWatcher,hasProps:world.hasProps,anims:world.anims,cast:world.cast.vis(),baked:world.baked,zones:world.zonesWanted,rooms:world.house.placeholderRooms}:null}),
 step(seconds,codes=[]){if(loop.paused||page!=='game')return;for(const code of codes)keys.add(code);needsFrame=true;stepping=true;try{for(let i=0;i<Math.round(seconds*60)&&page==='game';i++)update(1/60);}finally{stepping=false;}keys.clear();},
 hold(v){held=!!v;needsFrame=true;if(world)world.lockQuality(!!v);},alog,vlog,
 aim(y,p=0){if(page!=='game'||loop.paused)return;yaw=tyaw=y;pitch=tpitch=p;refresh();},
 eyes(v){eyesStudio=v===null||v===undefined?null:!!v;},
 /** aim at a target and USE it (moves you next to it first when far); returns the action */
 useId(id,stand=.9){const t=targets[id];if(!t)return 'no-target';const d=Math.hypot(t.x-s.x,t.z-s.z);if(d>CONFIG.walk.reach-.2){const k=(d-stand)/d;s.x+=(t.x-s.x)*k;s.z+=(t.z-s.z)*k;if(t.lvl)s.lvl=t.lvl;s.y=t.lvl?3.3:0;}
  yaw=tyaw=Math.atan2(-(t.x-s.x),-(t.z-s.z));pitch=tpitch=Math.atan2((t.y||1)-(s.y+F.eye),Math.hypot(t.x-s.x,t.z-s.z))*.6;const got=findTarget(s,yaw,CONFIG.walk.reach,pitch);attempt();refresh(true);return got;},
 choose(i){const b=q(`.tr-choice-opts [data-tr-choice="${i}"]`);if(b)b.click();return !!b;},
 chapter(n){start(n);},begin(n){begin(n);},midnight(){retryFlag=true;start(5);},
 enc(type){if(!s.e)return '';ectx.yaw=yaw;ectx.rand=rand;return ENC.startType(s,s.e,ectx,encEmit,type);},
 fake(name){encEmit('fake',{name});},
 encOn(on){if(s.e){s.e.enabled=!!on;if(on)s.e.next=-1;}},tension(v){if(s.e)s.e.tension=v;},
 presence(){if(!s.w||WATCH.active(s.w))return false;presenceEvent(WATCH.start(s,s.w,'hunt',rand,!didEyes,{x:s.r.x,z:s.r.z,zone:s.r.zone}));return WATCH.active(s.w);},
 skipPresence(){if(!s.w)return;WATCH.skip(s,s.w);presenceEvent('end');},
 radio(p){if(s.radio)s.radio.p=Math.max(0,Math.min(1,p));},solveRadio(){if(s.radio)s.radio.p=s.radio.target;},
 lock(code){String(code).padStart(4,'0').slice(0,4).split('').forEach((c,i)=>s.lockDigits[i]=+c);puzzles.drawLock();},lockPull,closeOverlay,
 pause(){if(page==='game')surface('pause');},resume(){if(page==='pause')surface('game');},lives(n){s.lives=n;livesHud();},
 _pose(x,z,lvl=0){s.x=x;s.z=z;s.lvl=lvl;s.y=lvl?3.3:0;},_set(o){Object.assign(s,o);},F:()=>({...F,her:!!F.her}),
 seed(n){rand=seeded(n);},voice(id){return voice(id);},dialog(){return chatter.hidden?'':chatter.textContent;},
 draws(){return world.drawStats();},castPos(bone='head'){const o={},v=new T.Vector3();for(const [k,c] of Object.entries(C()))if(c.vis){const h=world.cast.bonePos(k,bone,v);o[k]=[+c.x.toFixed(2),+c.z.toFixed(2),c.anim,h?h.toArray().map(n=>+n.toFixed(2)):null,world.cast.nodeOf(k).visible];}return o;},pick(){return world.pick();},texMem(){return world.texMem();},
 usage(){return {sound:audio.used,vo:vo.played};},
 fpBox(){const h=world.house.fp;if(!h)return null;const bx=new T.Box3().setFromObject(h.root),cam=world.camera,inv=cam.matrixWorldInverse,a=bx.min.clone().applyMatrix4(inv),b=bx.max.clone().applyMatrix4(inv);return {vis:h.root.visible,scale:h.root.scale.x,pos:h.root.position.toArray().map(v=>+v.toFixed(3)),min:a.toArray().map(v=>+v.toFixed(3)),max:b.toArray().map(v=>+v.toFixed(3)),parent:h.root.parent&&h.root.parent.type};},gl(){const i=world.renderer.info;return {calls:i.render.calls,tris:i.render.triangles,geo:i.memory.geometries,tex:i.memory.textures};},
 fx(){const o={...world.fx};o.w=o.w&&o.w.state;o.enc=o.enc&&o.enc.type;o.her=o.her&&o.her.anim;o.lighter=!!o.lighter;o.lantern=!!o.lantern;return o;},
 jumpscares(v){settings.jumpscares=!!v;},unlockAudio(){audio.unlock();},targets:()=>targets
}});
