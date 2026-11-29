import * as T from 'three';
import { ASSETS } from '../pixelfork/assets.js';
import { startLoop } from '../pixelfork/loop.js';
import { SAVE } from '../pixelfork/save.js';
import { HAPTICS } from '../pixelfork/haptics.js';
import CONFIG from './config.js';
import { newRun,tick,move,findTarget,use,objective,guide,targets,actionFor,solveRadio,openLock,respawn,MILESTONES,barriers as barriersOf } from './rules.js';
import { makeWorld } from './world.js';
import { sound } from './sound.js';
import { makeVO } from './vo.js';
import * as WATCH from './watcher.js';
import * as DIR from './director.js';
import * as ROAM from './roam.js';
import * as ENC from './encounters.js';
import * as ALKA from './alka.js';
import { LETTERS } from './systems.js';
import { makePuzzles,newRadio,clarity,RADIO,CODE } from './puzzles.js';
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
/* graphics tier: auto-detected on first launch, then whatever the player chose */
const probe=detectTier();if(typeof settings.hd!=='boolean')settings.hd=probe.tier==='hd';if(!HD_AVAILABLE)settings.hd=false;console.info('[quality]',probe.tier,'·',probe.reason);
const audio=sound(settings);
const NAMES={DAD:'Dad',MUM:'Mum',YOU:'You',ALKA:'Aunt Alka',WATCHER:'',CHILD:''};
const vlog=[];
const vo=makeVO(audio,{onLine:(sp,text,d,id,lead)=>{vlog.push([+s.age.toFixed(2),id]);if(lead)later(lead,()=>say(NAMES[sp]??sp,text,d));else say(NAMES[sp]??sp,text,d);}});
let rand=Math.random;
let s=newRun(),world,canvas,yaw=0,pitch=0,bob=0,travel=0,foot=0,page='menu',settingsFrom='menu',dialog=null,lastScore=-1,lastLives=-1,lastPhase='',lastTarget='',lastObj='',knownUse='',lastThunder=-1,lastWipe=-1,intro=0,endAnim=0,curInput='',didLook=!!SAVE.get('look-taught',false),didWalk=!!SAVE.get('walk-taught',false),didEyes=!!SAVE.get('eyes-taught',false),aimId=null,stickId=null,lx=0,ly=0,jx=0,jy=0,best=SAVE.get('best',0),lastAudio='',needsFrame=true;
/* story/horror runtime (reset by begin) */
let clockH=null,clockEnd=0,ringH=null,phoneH=null,letterOpen=0,stepAcc=0,dadStep=0,windNext=0,knobNext=0,roadT=-1,lettersShown=false,voiceGen=0,queued=new Set(),pullReady=0,winArmUntil=0,dadSeated=false,speakUntil=0,speaker='',timers=[],rideCues=[],rideIx=0,overlay='',eyesPointer=false,eyesKey=false,eyesStudio=null,eyelid=0,lidShown=-1,respawnFade=0,shakeUntil=0,shakeAmp=0,gutterUntil=0,heartLevel=0,ringNext=0,saidGate=false,waved=false,photoSeen=false,lockCursor=0,rideHum=false;
const eyesIds=new Set();const fxT={crow:-1,key:-1,win:-1,run:-1,rattle:-1,dust:-1,door:-1};
if(!HD_AVAILABLE){const hdRow=ui.el.querySelector('[data-tr-setting=hd]');if(hdRow)hdRow.closest('label').style.display='none';}
const keys=new Set(),hud=q('.tr-hud'),stick=q('.tr-stick'),nub=stick.querySelector('b'),usebox=q('.tr-usebox'),tip=q('.tr-use-tooltip'),way=q('.tr-way'),chatter=q('.tr-dialog'),tiles=q('.tr-ticks'),hint=q('.tr-hint'),cinema=q('.tr-black'),
 lives=[...q('.tr-lives').children],eyesBox=q('.tr-eyes'),eyesBtn=q('.tr-eyes-btn'),lid=q('.tr-eyelid'),pulse=q('.tr-pulse'),scare=q('.tr-scare'),scareFace=q('.tr-scare-face'),dust=q('.tr-dust');
tiles.innerHTML='<i></i>'.repeat(MILESTONES);
const puzzles=makePuzzles(hud,()=>s,{blocked:()=>eyesClosed()||WATCH.active(s.w),close:()=>closeOverlay(),pull:lockPull,wheel:()=>audio.play('wheel',{x:.6,z:-7.5})});
const waypointH={gate:1.03,postbox:.97,key:.1,dad:2.05,front:1.22,sign:2.95,housephoto:1.7,photo:1.21,radio:1.2,note:1.0,room:1.1,mirror:1.48};
const proj=new T.Vector3();
const say=(speaker,line,d=4.8)=>{dialog={speaker,line,until:s.age+d};chatter.querySelector('b').textContent=speaker;chatter.querySelector('span').textContent=line;chatter.hidden=false;};
/** a voiced line by id (subtitle + recording if shipped); o = {x,z} to place it in the world */
function voice(id,o={}){
 /* one line at a time: a line asked for while another is playing waits for it (subtitles stay in sync) */
 if(!o.cut&&speaking()){if(queued.has(id))return speakUntil-s.age;queued.add(id);const g=voiceGen,wait=speakUntil-s.age+.2;later(wait,()=>{queued.delete(id);if(g===voiceGen)voice(id,o);});return wait+vo.length(id);}
 const r=vo.play(id,o);speakUntil=s.age+r.dur;speaker=r.speaker;return r.dur;}
/** cut every voice now (caught, reveal, pause, restart): queued lines are dropped too */
function hushVoice(){vo.stop();voiceGen++;queued.clear();speakUntil=s.age;}
/** a sound-only line: the recording if the voice pack has it, else the procedural stand-in */
function soundLine(id,fallback,o){if(vo.buffer(id)){if(vo.entry(id).text.trim()==='')vlog.push([+s.age.toFixed(2),id]);vo.play(id,{...o,noDuck:true,owner:false,bus:audio.tBus});return true;}audio.play(fallback,o);return false;}
const later=(sec,fn)=>timers.push({at:s.age+sec,fn});
const speaking=()=>s.age<speakUntil;
const eyesClosed=()=>eyesStudio!==null?eyesStudio:(eyesPointer||eyesKey);
function bootWorld(){if(world)return;world=makeWorld(root,CONFIG,settings.hd?'hd':'light');world.onTooSlow=()=>{settings.hd=false;SAVE.set('settings',settings);world.setGraphics('light');syncSettings();say('Graphics','Switched to Light graphics for smoother play.',3.2);};canvas=world.canvas;canvas.setAttribute('aria-label','Drag to look around the 3D farmhouse');canvas.addEventListener('pointerdown',lookDown);canvas.addEventListener('pointermove',lookMove);for(const ev of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(ev,lookUp);}
function resetInput(){keys.clear();aimId=null;stickId=null;jx=jy=0;eyesPointer=eyesKey=false;eyesIds.clear();if(s.radio)s.radio.dir=0;nub.style.removeProperty('--tr-jx');nub.style.removeProperty('--tr-jy');}
function surface(next){
 const from=page;page=next;resetInput();
 if(from==='game'&&next!=='game'){/* pausing: every voice, loop and scheduled scare sound stops; subtitles go */
  hushVoice();quietLoops();if(phoneH){phoneH.stop(.1);phoneH=null;if(s.a&&s.a.phone==='ringing'){s.a.phone='idle';s.a.phoneAt=s.age+2;}}if(clockH){clockH.stop(.1);clockH=null;}if(ringH){ringH.stop(.1);ringH=null;}audio.hush();dialog=null;chatter.hidden=true;}
 if(next==='game'&&from!=='game'&&s.w){audio.unlock();WATCH.resumed(s.w);}
 for(const view of ui.pages)view.hidden=view.dataset.trPage!==next;
 hud.hidden=next!=='game';
 if(next==='game'){loop.resume();needsFrame=true;}else{loop.pause();audio.bed('quiet',s.age);lastAudio='';}
 if(next==='menu'){const rec=q('.tr-menu-record');rec.hidden=!best;rec.textContent=`Best · ${best} / ${MILESTONES} milestones`;}
 if(next==='settings')syncSettings();
}
function syncSettings(){for(const e of ui.settings){const k=e.dataset.trSetting;if(!k)continue;if(e.type==='checkbox')e.checked=!!settings[k];else{e.value=String(settings[k]);e.style.setProperty('--tr-range',`${settings[k]*100}%`);}}}
function score(){if(s.score===lastScore)return;lastScore=s.score;[...tiles.children].forEach((e,i)=>e.classList.toggle('tr-lit',i<s.score));if(s.score)PF.report('score',{score:s.score});}
function livesHud(){if(s.lives===lastLives)return;const was=lastLives;lastLives=s.lives;lives.forEach((e,i)=>{e.classList.toggle('tr-out',i>=s.lives);e.classList.toggle('tr-snuff',was>s.lives&&i===s.lives);});q('.tr-lives').setAttribute('aria-label',`${s.lives} of 3 lives`);}
const KEEP_IDS=['watcher_breath','watcher_pass','watcher_scream','late_behind','name_whisper','child_giggle'];
const OUT_IDS=['call_dad','you_ring_inside','noanswer_dad','knock_you','door_alka','foyer_dad','slam_you'],IN_IDS=['photo_you','radio_static_dad','radio_whisper','ledger_you','lock_wrong','lock_open_you','mum_call','room_you','window_you','note_alka'];
const RIDE_IDS=['car_mum_1','car_dad_1','car_radio_hum','car_dad_3','car_mum_2','car_dad_2','park_dad','you_exit','gate_dad','you_crow','gate_open_dad'];
function start(){
 audio.unlock();audio.play('tap');HAPTICS.tap();
 try{bootWorld();}catch(e){q('.tr-menu-record').hidden=false;q('.tr-menu-record').textContent='This phone can\'t run WebGL 2 graphics. Updating "Android System WebView" in the Play Store may help.';console.warn(String(e));return;}
 if(loading)return;loading=true;
 const btns=[...ui.el.querySelectorAll('[data-tr-action=start],[data-tr-action=retry]')],labels=btns.map(b=>b.textContent);for(const b of btns){b.textContent='Loading…';b.disabled=true;}
 Promise.all([world.preload(['road','yard']),vo.ready(RIDE_IDS.slice(0,6),4000)]).then(()=>{loading=false;btns.forEach((b,i)=>{b.textContent=labels[i];b.disabled=false;});if(page==='menu'||page==='end'||page==='over')begin();});
}
let loading=false;
function begin(){
 world.reset();s=newRun();s.w=WATCH.newWatcher();s.d=DIR.newDirector();s.r=ROAM.newRoam();s.e=ENC.newEncounters();s.a=ALKA.newAlka();s.radio=newRadio(rand);s.lockDigits=[0,0,0,0];
 yaw=pitch=bob=travel=foot=tyaw=tpitch=mvx=mvy=0;lastScore=lastLives=-1;lastTarget=lastPhase=lastObj='';lastThunder=lastWipe=-1;intro=.39;dialog=null;chatter.hidden=true;cinema.style.opacity='1';curInput='';knownUse='';
 hushVoice();speakUntil=0;speaker='';timers=[];pullReady=0;winArmUntil=0;dadSeated=false;rideIx=0;overlay='';eyesStudio=null;eyelid=0;lidShown=-1;respawnFade=0;shakeUntil=shakeAmp=0;gutterUntil=0;heartLevel=0;ringNext=0;saidGate=waved=photoSeen=rideHum=false;lockCursor=0;
 hud.classList.remove('tr-scared');closeLetter();quietLoops();if(phoneH){phoneH.stop(.1);phoneH=null;}stepAcc=dadStep=0;windNext=0;roadT=-1;lettersShown=false;q('.tr-letters').hidden=true;q('.tr-end-hidden').hidden=true;
 syncAlkaSpots();if(clockH)clockH.stop(.2);if(ringH)ringH.stop(.2);clockH=ringH=null;
 for(const k in fxT)fxT[k]=-1;vo.stop();puzzles.show('');eyesBox.hidden=true;scare.hidden=true;vlog.length=0;
 /* the drive: Mum and Dad talk; the radio switches itself on; Dad switches it off. Timed from the real line lengths. */
 const L=id=>vo.length(id);let t=.8;rideCues=[];const cue=(id,gap)=>{rideCues.push([t,id]);t+=L(id)+gap;};
 t=.5;cue('car_mum_1',.25);cue('car_dad_1',.3);rideCues.push([t,'radio_on']);t+=.5;rideCues.push([t,'car_radio_hum']);t+=Math.min(L('car_radio_hum'),3.2)+.15;cue('car_dad_3',.4);
 /* the rest of the parents' talk happens once parked (skipped if you step out): keeps the drive ~18 s with the real lines */
 s.rideLen=Math.max(CONFIG.story.drive,t+.3);
 vo.fetchAll();vo.prefetch(RIDE_IDS);vo.prefetch(KEEP_IDS);
 surface('game');refresh();score();livesHud();PF.report('started');
}
function finishChapter(){
 const record=s.score>best;if(record){best=s.score;SAVE.set('best',best);}
 q('.tr-best').textContent=record?'New personal best':`Personal best · ${best} / ${MILESTONES}`;
 q('.tr-end-lives').textContent=`Lamps still lit · ${s.lives} / 3`;
 q('.tr-number').textContent=`0 / ${MILESTONES}`;endAnim=performance.now();
 /* all three letters: the hidden last line */
 const all=ALKA.lettersFound(s.a)===LETTERS.length,hid=q('.tr-end-hidden');hid.hidden=!all;if(all){hid.textContent=`\u201c${vo.entry('ending_letters').text}\u201d`;setTimeout(()=>{if(page==='end')vo.play('ending_letters');},1300);}
 audio.play('end');HAPTICS.success();PF.report('gameover',{score:s.score});surface('end');
}
function gameOver(){
 const record=s.score>best;if(record){best=s.score;SAVE.set('best',best);}
 q('.tr-over-number').textContent=`${s.score} / ${MILESTONES}`;
 closeOverlay();surface('over');audio.play('over');vo.play('gameover_alka');HAPTICS.fail();PF.report('gameover',{score:s.score});
}
const dadAt=()=>({x:s.dad.x,z:s.dad.z});
/** a point behind the player (120–180° from the view), for whispers */
function behind(dist=1.4){const a=Math.PI*(2/3+rand()/3)*(rand()<.5?-1:1),fx=-Math.sin(yaw),fz=-Math.cos(yaw),c=Math.cos(a),sn=Math.sin(a);return {x:s.x+(fx*c-fz*sn)*dist,z:s.z+(fx*sn+fz*c)*dist};}
function shake(amp,sec){if(!settings.jumpscares)return;shakeAmp=Math.max(shakeAmp,amp);shakeUntil=Math.max(shakeUntil,s.age+sec);}
function event(e){if(!e)return;
 switch(e){
 case 'parked':audio.play('engine',{pan:.2});{/* Mum and Dad finish their talk, then Dad: "We're here… come with me." (stepping out cuts it short) */
  const d=voice('car_mum_2');later(d+.3,()=>{if(s.phase!=='parked')return;const d2=voice('car_dad_2');later(d2+.4,()=>{if(s.phase==='parked')voice('park_dad');});});}break;
 case 'exit':hushVoice();vo.release(RIDE_IDS.slice(0,7));vo.prefetch(OUT_IDS);yaw=pitch=tyaw=tpitch=0;intro=.30;audio.play('car_door_open');later(.9,()=>audio.play('car_door',{x:1.4,z:13.6}));later(.5,()=>voice('you_exit'));later(1.6,()=>audio.play('thunder'));break;
 case 'gatelocked':audio.play('chain',{x:0,z:8.2});if(!saidGate){saidGate=true;voice('gate_dad',dadAt());}break;
 case 'gatelocked2':audio.play('chain',{x:0,z:8.2});say('You','Chained shut. The key must be in the post box.',2.6);break;
 case 'crow':saidGate=true;audio.play('postbox',{x:-1.4,z:8.5});later(.8,()=>audio.play('postbox_close',{x:-1.4,z:8.5}));audio.play('crow',{x:-1.4,z:8.4});fxT.crow=s.age;fxT.key=s.age+.12;shake(.035,.45);HAPTICS.heavy();s.keyReady=false;
  later(.5,()=>{s.keyReady=true;});later(1.0,()=>voice('you_crow'));winArmUntil=s.age+20;break;
 case 'key':audio.play('key');HAPTICS.tap();break;
 case 'gate':audio.play('key_jingle',{x:0,z:8.3,vol:.7});audio.play('unlock',{x:0,z:8.2});later(.35,()=>audio.play('chain',{x:0,z:8.2}));later(.65,()=>audio.play('gate',{x:0,z:8.1}));later(1.3,()=>{s.dad.mode='in';s.dad.seg=0;});break;
 case 'call':voice('call_dad',dadAt());ringNext=2.4;break;
 case 'noanswer':if(ringH){ringH.stop(.3);ringH=null;}voice('noanswer_dad',dadAt());break;
 case 'knock':vo.prefetch(IN_IDS);audio.play('knock',{x:0,z:.05});
  /* …and something knocks back, from inside, before the door opens */
  later(1.7,()=>audio.play('knock_answer',{x:0,z:-1.3}));later(2.9,()=>{s.waitLen=2.9+voice('knock_you')+.6;});s.waitLen=2.9+vo.length('knock_you')+.6;break;
 case 'frontopen':audio.play(e,{x:0,z:0});HAPTICS.bump();{const d=voice('door_alka',{x:0,z:-1.4});
  /* Dad reacts, then leaves for the car; the door can only slam once he has said it */
  later(d+.5,()=>{if(!s.slammed)say('Dad','Alka? …She must be upstairs.',2.2);});
  later(d+2.8,()=>{if(s.slammed)return;const d2=voice('foyer_dad',dadAt());later(d2+.2,()=>{if(!s.slammed){s.dad.mode='out';s.dad.seg=0;}});});
  s.slamAfter=d+2.8+vo.length('foyer_dad')-.6;}break;
 case 'slam':vo.release(OUT_IDS);ROAM.goInside(s.r);audio.play('slam',{x:0,z:0});shake(.03,.5);HAPTICS.heavy();later(.75,()=>voice('slam_you'));later(3.6,()=>audio.play('above'));WATCH.arm(s,s.w,rand);s.d.last=s.age;break;
 case 'photo':audio.play(e);later(2.6,()=>audio.play('photo_down',{x:-1.1,z:-3.3}));voice('photo_you');ENC.bump(s.e,.1);break;
 case 'photo_again':audio.play('photo');say('You','Aunt Alka… and the child, wearing my clothes.',3);break;
 case 'photo_alt':audio.play('photo');say('You','The child is gone from the photo.',3);break;
 case 'sign':say('You','Karanj Wadi… established 1938.',3.2);break;
 case 'housephoto':audio.play('photo');say('You','The farmhouse, new. Underneath: "Karanj Wadi, 1938".',3.6);break;
 case 'radio_open':openOverlay('radio');audio.play('radio_power',{x:2.82,z:-3.2});audio.play('radio',{x:2.82,z:-3.2});break;
 case 'radio_hiss':audio.play('radio',{x:2.82,z:-3.2});say('You','Only static. It’s on, but nobody’s touched it.',3);break;
 case 'radio_dead':audio.play('radio_off',{x:2.82,z:-3.2});say('You','It’s gone quiet now.',2.2);break;
 case 'ledger':audio.play('page');ENC.bump(s.e,.1);{const d=voice('ledger_you');later(d+.9,()=>{if(!WATCH.active(s.w)){const p=behind();if(!soundLine('name_whisper','whisper',p))say(NAMES.ALKA,'Beta…',1.6);DIR.fire(s,s.d,'whisper');}});}break;
 case 'ledger_again':audio.play('page');voice('ledger_you');break;
 case 'note':audio.play(e);voice('note_alka');break;
 case 'lock_open':openOverlay('lock');break;
 case 'room_locked':audio.play('lockrattle',{x:.6,z:-7.5});say('You','Padlocked. A brass lock with four number wheels.',3);break;
 case 'window':audio.play('window',{x:3.05,z:-.3});voice('window_you');break;
 case 'chai':audio.play('cup',{x:targets.chai.x,z:targets.chai.z});voice('you_chai');s.a.chaiSeen=true;break;
 case 'shawl':voice('you_shawl');break;
 case 'chappals':say('You','Wet. Someone just came in from the rain\u2026 barefoot.',3);break;
 case 'phone':answerPhone();break;
 case 'letter_1':case 'letter_2':case 'letter_3':openLetter(+e.slice(-1));break;
 case 'backroom':later(Math.max(.2,speakUntil-s.age+.3),()=>voice('room_you'));break;
 case 'reveal':dialog=null;chatter.hidden=true;hushVoice();closeOverlay();closeLetter();audio.play('cloth',{x:0,z:-11});audio.play(e);HAPTICS.heavy();break;
 case 'done':finishChapter();break;
 }
}
/* ---------- puzzle overlays ---------- */
function openOverlay(which){overlay=which;s.radio.time=0;s.radio.dir=0;lockCursor=0;puzzles.show(which);resetInput();refresh(true);}
function closeOverlay(){if(!overlay)return;overlay='';s.radio.dir=0;puzzles.show('');refresh(true);}
function lockPull(){
 if(overlay!=='lock'||s.lockDone||eyesClosed()||WATCH.active(s.w)||s.age<pullReady)return;
 pullReady=s.age+.6;
 const ok=s.lockDigits.every((d,i)=>d===CODE[i]);
 if(ok){audio.play('lockopen',{x:.6,z:-7.5});HAPTICS.success();openLock(s);s.roomOpen=false;later(.65,()=>{s.roomOpen=true;});score();later(.45,closeOverlay);later(.5,()=>audio.play('handle',{x:0,z:-7.6}));later(.6,()=>{audio.play('room',{x:0,z:-7.6});voice('lock_open_you');});
  later(2.6,()=>voice('mum_call',{x:0,z:-10.3}));s.photoArm=true;return;}
 s.lockWrong++;ENC.bump(s.e,.08);audio.play('lockrattle',{x:.6,z:-7.5});puzzles.rattle();fxT.rattle=s.age;HAPTICS.fail();
 if(s.lockWrong===1)voice('lock_wrong');else if(s.lockWrong===2)say('You','The sign over the door… it said a year.',3);
}
function radioUpdate(dt){
 const r=s.radio;if(!r)return;
 if(overlay==='radio'&&!r.locked){
  r.time+=dt;
  const frozen=eyesClosed()||(WATCH.active(s.w)&&s.w.state!=='warn');
  if(!frozen&&r.dir)r.p=Math.max(0,Math.min(1,r.p+r.dir*RADIO.SPEED*dt));
  r.clear=clarity(r);
  if(!frozen&&s.w.forcedRadio&&!WATCH.active(s.w)&&Math.abs(r.p-r.target)<RADIO.WINDOW)r.hold+=dt;else r.hold=Math.max(0,r.hold-dt*2);
  if(r.hold>=RADIO.LOCK){r.locked=true;r.clear=1;solveRadio(s);score();audio.play('radio_on',{x:2.82,z:-3.2});HAPTICS.success();
   const d=voice('radio_static_dad',{x:2.82,z:-3.2});later(d+.5,()=>voice('radio_whisper',{x:2.82,z:-3.2}));later(1.6,closeOverlay);}
  puzzles.draw();
 }
 /* the radio hisses from the table; in the close-up the static clears near the station */
 const near=Math.max(0,1-Math.hypot(s.x-2.82,s.z+3.2)/5);
 const level=overlay==='radio'?1:(s.phase==='radio'&&s.slammed?.35*near:r.locked&&s.age<speakUntil?.5:0);
 audio.radio(level,r.locked?1:r.clear);
}
/* ---------- the Watcher ---------- */
function presenceEvent(e){
 if(!e)return;const w=s.w;
 switch(e){
 case 'warn':eyesBox.hidden=false;eyesBox.classList.remove('tr-held');if(!didEyes){didEyes=true;SAVE.set('eyes-taught',true);}heartLevel=1;break;
 case 'pass':soundLine('watcher_pass','pass',{pan:-.5});HAPTICS.bump();break;
 case 'survived':heartLevel=.6;s.d.last=s.age;break;
 case 'end':eyesBox.hidden=true;heartLevel=0;ENC.huntOver(s,s.e,false);ROAM.setAt(s.r,s.w.x,s.w.z,'');break;
 case 'cancel':eyesBox.hidden=true;heartLevel=0;scare.hidden=true;hud.classList.remove('tr-scared');audio.breath(0,0,0,null);audio.heart(0);break;
 case 'caught':
  hushVoice();closeOverlay();eyesBox.hidden=true;hud.classList.add('tr-scared');eyesStudio=eyesStudio===null?null:false;eyesPointer=eyesKey=false;HAPTICS.heavy();
  /* the scream lands with her clearest face (0.35 s into the lunge); without the 3D lunge it hits at once */
  {const g=voiceGen,scream=()=>{if(g===voiceGen&&s.w.state==='caught'&&soundLine('watcher_scream','scream',{gain:1.6}))audio.play('sting',{gain:.8});};if(settings.jumpscares&&world.hasWatcher)later(.35,scream);else scream();}
  if(settings.jumpscares){shake(.06,1.0);
   if(!world.hasWatcher){scareFace.style.backgroundImage=`url("${faceURL()}")`;scare.hidden=false;scare.classList.remove('tr-go','tr-blink');void scare.offsetWidth;scare.classList.add('tr-go');}}
  break;
 case 'black':scare.hidden=true;scare.classList.remove('tr-go');heartLevel=0;audio.hush();if(!soundLine('late_behind','whisper',{pan:.3}))say(NAMES.ALKA,vo.entry('late_behind').text,1.7);break;
 case 'lost':
  hud.classList.remove('tr-scared');s.lives=Math.max(0,s.lives-1);livesHud();audio.play('snuff');
  if(s.lives<=0){gameOver();return;}
  ENC.huntOver(s,s.e,true);ROAM.setAt(s.r,s.w.x,s.w.z,'');yaw=tyaw=respawn(s);pitch=tpitch=0;mvx=mvy=0;respawnFade=1;s.d.last=s.age;if(s.radio){s.radio.hold=0;s.radio.dir=0;}
  if(s.lockWrong>=3)s.photoArm=true;
  break;
 }
 void w;
}
let faceSrc='',faceFrom=null,facePng='';
/* the Watcher's face for 2D scares (flash, no-model fallback): assets/scares/watcher_face.png, preloaded */
{const im=new Image();im.onload=()=>{facePng=im.src;};im.onerror=()=>{};im.src=new URL('assets/scares/watcher_face.png',document.baseURI).href;}
function faceURL(){if(facePng)return facePng;const img=world.apparitionImage();if(faceSrc&&faceFrom===img)return faceSrc;faceFrom=img;
 try{let cv;if(img){cv=document.createElement('canvas');cv.width=img.width;cv.height=img.height;const c=cv.getContext('2d');c.drawImage(img,0,0);}else cv=faceCanvas();faceSrc=cv.toDataURL('image/jpeg',.86);}catch(e){faceSrc=faceCanvas().toDataURL('image/jpeg',.86);}
 return faceSrc;}
function directorEvent(e){
 if(!e)return;
 switch(e){
 case 'creak':{const p=behind(2.6+rand()*1.5);audio.play(rand()<.5?'floorcreak':'creak',p);break;}
 case 'wallknock':{/* her knuckles inside the wall: where she really is if she's near, else a wall beside you */const r=s.r,d=Math.hypot(r.x-s.x,r.z-s.z);audio.play('wallknock',r.zone!=='up'&&d<7?{x:r.x,z:r.z}:{x:s.x+(rand()<.5?-2.6:2.6),z:s.z});break;}
 case 'door':fxT.door=s.age;audio.play('room',{x:0,z:s.roomOpen?-7.6:-5.3,gain:.55});break;
 case 'wind':audio.play('wind');break;
 case 'branch':audio.play('wind');audio.play('creak',{x:s.x+(rand()-.5)*10,z:s.z+4+rand()*4,gain:.6});break;
 case 'above':{const r=s.r;if(r.zone==='up')audio.play('stepabove',{x:r.x,z:r.z});else audio.play('above');break;}
 case 'whisper':{const p=behind();soundLine('name_whisper','whisper',p);break;}
 case 'giggle':soundLine('child_giggle','giggle',{x:s.x+(rand()-.5)*6,z:s.z-3.5});break;
 case 'clock':clockH=audio.handle('clock',{x:-4.9,z:-1.0,falloff:.12});if(clockH){clockEnd=s.age+21;}else audio.play('clock',{x:-4.9,z:-1.0,falloff:.12});break;
 case 'dust':audio.play('dust');fxT.dust=s.age;dust.hidden=false;dust.style.animation='none';void dust.offsetWidth;dust.style.animation='';setTimeout(()=>{dust.hidden=true;},1900);break;
 case 'gutter':gutterUntil=s.age+1.4;audio.play('gutter',{x:-1.37,z:-3.25});break;
 case 'runner':fxT.run=s.age;audio.play('runner',{x:0,z:-7.2});break;
 case 'flash':audio.play('sting',{gain:settings.jumpscares?1:.6});
  if(settings.jumpscares){scareFace.style.backgroundImage=`url("${faceURL()}")`;scare.hidden=false;scare.classList.remove('tr-go','tr-blink');void scare.offsetWidth;scare.classList.add('tr-blink');setTimeout(()=>{if(s.w.state!=='caught')scare.hidden=true;},260);shake(.03,.3);}
  break;
 }
}
/* ---------- v7: view test, roaming sounds, encounters, Alka ---------- */
let reflectT=0,alkaSynced=false,rockNext=0;const loops={rain:null,wipers:null,rocker:null,steam:null};
function quietLoops(){for(const k in loops)if(loops[k]){loops[k].stop(.2);loops[k]=null;}}const road={x:-3.3,z:0};
/** angle (rad) of a world point off the centre of your view, or -1 when it's outside the view or behind a wall */
function see(x,y,z,los=true,skip=.35){
 const cam=world.camera,dx=x-s.x,dy=y-CONFIG.walk.eye,dz=z-s.z,d=Math.hypot(dx,dz)||1e-3,cp=Math.cos(pitch);
 const fx=-Math.sin(yaw)*cp,fy=Math.sin(pitch),fz=-Math.cos(yaw)*cp,dl=Math.hypot(dx,dy,dz)||1e-3,c=(fx*dx+fy*dy+fz*dz)/dl,a=Math.acos(Math.max(-1,Math.min(1,c)));
 /* horizontal / vertical half-angles of the camera */
 const vh=T.MathUtils.degToRad(cam.fov)/2,hh=Math.atan(Math.tan(vh)*cam.aspect);
 const yawTo=Math.atan2(-dx,-dz);let dyaw=Math.abs(Math.atan2(Math.sin(yawTo-yaw),Math.cos(yawTo-yaw)));const el=Math.abs(Math.atan2(dy,d)-pitch);
 if(dyaw>hh||el>vh)return -1;
 if(los&&s.slammed&&!WATCH.clear(barriersNow(),s.x,s.z,x,z,skip))return -1;
 return a;}
let bsCache=null,bsAt=-1;function barriersNow(){if(bsAt!==s.age){bsAt=s.age;bsCache=barriersOf(s);}return bsCache;}
const ectx={yaw:0,rand,overlay:false,speaking:false,hunting:false,jumpscares:true,see:(x,y,z)=>see(x,y,z,s.slammed)},actx={rand,speaking:false,overlay:false,see:(x,y,z)=>see(x,y,z,true,.75)};
/** player footsteps by surface */
function surfaceAt(x,z){if(z<.2)return z<-7.62?'floor':'tile';if(z<2.7)return 'wood';if(z<8.13)return Math.abs(x)<1.1?'stone':'grass';if(z<12.6)return 'gravel';return 'road';}
function roamEmit(kind,x,z,zone){
 if(zone==='up'){audio.play(kind==='step'?'stepabove':'creakabove',{x,z,falloff:.25});return;}
 if(zone==='out'&&s.slammed)return;
 const o={x,z,falloff:.45,vol:.55};
 if(kind==='step')audio.play('bare_step',o);else if(kind==='knock')audio.play('wallknock',o);else audio.play('floorcreak',o);
}
const REACT={glimpse:['you_who','you_saw'],peek:['you_saw','you_who'],lookaway:['you_saw','you_aunt'],behind:['you_behind','you_nothing'],reflection:['you_behind','you_saw'],outside:['you_saw','you_aunt']};
function encEmit(ev,d){
 switch(ev){
 case 'hunt':case 'escalate':{const r=s.r,o=ev==='escalate'?{x:d.x,z:d.z,zone:WATCH.zoneOf(d.z)}:{x:r.x,z:r.z,zone:r.zone};
  const res=WATCH.start(s,s.w,'hunt',rand,!didEyes,o);presenceEvent(res);if(res)soundLine('watcher_hum_close','breath',{x:s.w.x,z:s.w.z});break;}
 case 'behind':audio.play('bare_step',{x:d.x,z:d.z,vol:.8});later(.45,()=>audio.play('bare_step',{x:d.x,z:d.z,vol:.9}));later(.8,()=>{if(!soundLine('watcher_breath','coldbreath',{x:d.x,z:d.z,gain:.8}))0;});break;
 case 'face':audio.play('sting',{gain:.45});shake(.02,.15);break;
 case 'seen':if(s.e.type==='lookaway')audio.play('heartbeat_one');break;
 case 'move':audio.play('bare_step',{x:s.e.x,z:s.e.z,vol:.6});break;
 case 'fake':directorEvent(d.name);break;
 case 'start':if(d.type==='glimpse')audio.play('bare_step',{x:s.e.x,z:s.e.z,vol:.5});break;
 case 'end':{const t=d.type;if(t&&t!=='hunt'){if(s.e.x!==undefined&&s.slammed&&t!=='behind'&&t!=='reflection')ROAM.setAt(s.r,s.e.x,s.e.z,'');
   if(d.react&&REACT[t]&&rand()<.45&&!speaking())later(.5+rand()*.6,()=>{if(!WATCH.active(s.w)&&!speaking())voice(REACT[t][rand()<.5?0:1]);});
   if(t==='lookaway'&&rand()<.3)soundLine('watcher_laugh_soft','giggle',{x:s.e.x,z:s.e.z});}break;}
 }
}
function alkaEmit(ev){
 const A=ALKA.SPOT;
 switch(ev){
 case 'hum':if(rand()<.3)voice('alka_call_far',{x:A.hum[0],z:A.hum[2]});else soundLine('alka_hum','hum',{x:A.hum[0],z:A.hum[2],gain:.6});break;
 case 'ring':phoneH=audio.handle('landline',{x:targets.phone.x,z:targets.phone.z,loop:true});if(!phoneH)ringPhone();break;
 case 'ringstop':if(phoneH){phoneH.stop(.3);phoneH=null;}break;
 case 'shawl':targets.shawl.x=A.shawl_rail[0];targets.shawl.z=A.shawl_rail[2];break;
 }
}
/* procedural ring (no recording): repeats while the phone is ringing */
function ringPhone(){if(s.a.phone!=='ringing'||page!=='game')return;audio.play('landline',{x:targets.phone.x,z:targets.phone.z});later(3,ringPhone);}
function answerPhone(){
 if(s.a.phone!=='ringing')return;s.a.phone='done';if(phoneH){phoneH.stop(.05);phoneH=null;}audio.play('handle',{x:targets.phone.x,z:targets.phone.z,vol:.6});
 /* nobody there: silence… then breathing, right at your ear */
 later(1.6,()=>{if(!soundLine('watcher_breath','coldbreath',{pan:.25,gain:.9}))0;});later(5.2,()=>{if(!speaking())voice('you_nothing');});ENC.bump(s.e,.12);
}
function roadside(){
 if(s.phase!=='ride'){roadT=-1;return;}
 const f=Math.min(1,s.t/(s.rideLen||14)),cc=14.45+35*(1-f*f*(3-2*f)),camZ=cc+1.78;
 if(roadT<0&&s.t>7.5&&s.t<8){roadT=s.t;road.z=camZ-11;road.x=-3.3;}
 if(roadT>=0&&(camZ<road.z-3||s.t-roadT>6))roadT=-2;
}
/* ---------- Aunt Alka's letters ---------- */
const letterEl=q('.tr-letter'),letterImg=q('.tr-letter-img'),letterOk=[false,false,false];
LETTERS.forEach((L,i)=>{const im=new Image();im.onload=()=>{letterOk[i]=im.src;};im.onerror=()=>{};im.src=new URL(L.img,document.baseURI).href;});
function openLetter(i){
 if(s.a.letters[i-1])return;s.a.letters[i-1]=true;letterOpen=i;audio.play('page');HAPTICS.tap();resetInput();
 if(letterOk[i-1]){letterImg.src=letterOk[i-1];letterImg.hidden=false;}else letterImg.hidden=true;
 const L=LETTERS[i-1];q('.tr-letter-head').textContent=`Letter ${i} of ${LETTERS.length}`;q('.tr-letter-text').textContent=vo.entry(L.vo).text||ALKA.LETTER_TEXT[i-1]||'';
 letterEl.hidden=false;voice(L.vo,{cut:true});
 const n=ALKA.lettersFound(s.a),lc=q('.tr-letters');lc.hidden=false;lc.querySelector('span').textContent=`${n} / ${LETTERS.length}`;lc.classList.remove('tr-new');void lc.offsetWidth;lc.classList.add('tr-new');
 if(n===LETTERS.length)later(vo.length(L.vo)+.8,()=>voice('you_letters'));
 refresh(true);
}
function closeLetter(){if(!letterOpen)return;letterOpen=0;letterEl.hidden=true;audio.play('page',{vol:.5});refresh(true);}
letterEl.addEventListener('click',e=>{const t=/** @type {HTMLElement} */(e.target);if(t.closest('[data-tr-letter=close]')||t===letterEl)closeLetter();});
/** Alka's props scene: her things are where the art put them */
function syncAlkaSpots(){if(!world||!world.hasAlka)return;const v=new T.Vector3(),A=ALKA.SPOT;
 for(const [n,key] of [['chai','chai'],['shawl_chair','shawl_chair'],['shawl_rail','shawl_rail'],['rocker','rocker'],['chappals','chappals'],['phone','phone'],['letter_1','letter_1'],['letter_2','letter_2'],['letter_3','letter_3']])
  if(world.alkaSpot(n,v)){A[key][0]=v.x;A[key][1]=v.y;A[key][2]=v.z;}
 for(const k of ['chai','chappals','phone','letter_1','letter_2','letter_3']){targets[k].x=A[k][0];targets[k].z=A[k][2];}
 const sh=s.a&&s.a.shawl==='rail'?A.shawl_rail:A.shawl_chair;targets.shawl.x=sh[0];targets.shawl.z=sh[2];}
function attempt(){
 if(page!=='game'||loop.paused||overlay||letterOpen||eyesClosed()||WATCH.active(s.w)&&s.w.state!=='warn')return;
 const id=findTarget(s,yaw,CONFIG.walk.reach,pitch);const act=use(s,id,yaw,CONFIG.walk.reach,pitch);
 if(act){HAPTICS.tap();event(act);score();refresh();}
 else if(s.phase!=='ride'&&s.phase!=='reveal'){audio.play('tap');if(!dialog||dialog.until-s.age<.55){const g=guide(s),t=g&&(g==='dad'?s.dad:targets[g]),far=t&&Math.hypot(t.x-s.x,t.z-s.z)>CONFIG.walk.reach+1;say('You',far?`${objective(s)}.`:'I need to get closer and face it.',1.6);}}
}
function action(name){
 if(name==='use'){attempt();return;}
 if(name==='start'||name==='retry'){start();return;}
 audio.unlock();audio.play('tap');HAPTICS.tap();
 switch(name){case 'settings':settingsFrom=page;surface('settings');break;case 'back':surface(settingsFrom);break;case 'pause':if(page==='game')surface('pause');break;case 'resume':if(page==='pause')surface('game');break;case 'menu':vo.stop();surface('menu');break;}
}
ui.el.addEventListener('click',e=>{if(!(e.target instanceof Element))return;const b=e.target.closest('[data-tr-action]');if(b instanceof HTMLButtonElement)action(b.dataset.trAction);});
ui.el.addEventListener('input',e=>{const t=e.target;if(!(t instanceof HTMLInputElement))return;const k=t.dataset.trSetting;if(!k)return;settings[k]=t.type==='checkbox'?t.checked:Number(t.value);if(k==='vibration')HAPTICS.on(t.checked);if(k==='hd'&&world)world.setGraphics(t.checked?'hd':'light');if(t.type!=='checkbox')t.style.setProperty('--tr-range',`${settings[k]*100}%`);SAVE.set('settings',settings);audio.volume();});
/* close-your-eyes: hold the big eye button (touch), or hold C / Space */
eyesBtn.addEventListener('pointerdown',e=>{e.preventDefault();if(page!=='game')return;eyesIds.add(e.pointerId);eyesPointer=true;try{eyesBtn.setPointerCapture(e.pointerId);}catch(x){}});
for(const ev of ['pointerup','pointercancel','lostpointercapture'])eyesBtn.addEventListener(ev,e=>{eyesIds.delete(e.pointerId);eyesPointer=eyesIds.size>0;});
eyesBtn.addEventListener('contextmenu',e=>e.preventDefault());
function lookDown(e){if(page!=='game'||s.phase==='reveal'||overlay||aimId!==null||(e.pointerType==='mouse'&&e.button!==0))return;aimId=e.pointerId;lx=e.clientX;ly=e.clientY;canvas.setPointerCapture(aimId);}
let tyaw=0,tpitch=0,mvx=0,mvy=0;
function lookMove(e){if(e.pointerId!==aimId||page!=='game'||overlay)return;
 const dx=e.clientX-lx,dy=e.clientY-ly;lx=e.clientX;ly=e.clientY;
 if(!didLook&&Math.abs(dx)+Math.abs(dy)>2){didLook=true;SAVE.set('look-taught',true);}
 const rate=.0026+settings.sensitivity*.0060;
 /* drags move a look TARGET; the camera eases toward it every tick (smooth on jittery touch input) */
 tyaw-=dx*rate;tpitch+=dy*rate*(settings.invert?1:-1);
 if(['ride','parked'].includes(s.phase)){tyaw=T.MathUtils.clamp(tyaw,-1.68,1.68);tpitch=T.MathUtils.clamp(tpitch,-.54,.58);}else{tpitch=T.MathUtils.clamp(tpitch,-1.15,1.20);}
}
function lookUp(e){if(e.pointerId===aimId)aimId=null;}
function setStick(e){
 const b=stick.getBoundingClientRect(),dx=e.clientX-(b.left+b.width/2),dy=e.clientY-(b.top+b.height/2),rad=b.width*.32,n=Math.max(rad,Math.hypot(dx,dy));
 jx=dx/n;jy=dy/n;nub.style.setProperty('--tr-jx',`${jx*rad}px`);nub.style.setProperty('--tr-jy',`${jy*rad}px`);
}
stick.addEventListener('pointerdown',e=>{if(page!=='game'||stickId!==null)return;e.preventDefault();stickId=e.pointerId;stick.setPointerCapture(e.pointerId);setStick(e);});
stick.addEventListener('pointermove',e=>{if(e.pointerId===stickId)setStick(e);});
for(const ev of ['pointerup','pointercancel','lostpointercapture'])stick.addEventListener(ev,e=>{if(e.pointerId!==stickId)return;stickId=null;jx=jy=0;nub.style.removeProperty('--tr-jx');nub.style.removeProperty('--tr-jy');});
const navKeys=['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowLeft','ArrowDown','ArrowRight','KeyQ','KeyR'];
const presenceOn=()=>WATCH.active(s.w)&&(s.w.state==='warn'||s.w.state==='pass');
addEventListener('keydown',e=>{
 if(e.code==='Escape'&&!e.repeat){if(page==='game'&&letterOpen){closeLetter();return;}if(page==='game'&&overlay){closeOverlay();return;}if(page==='settings')action('back');else if(page==='pause')action('resume');else if(page==='game')action('pause');return;}
 if(page!=='game')return;
 if(e.code==='KeyC'||(e.code==='Space'&&presenceOn())){e.preventDefault();eyesKey=true;return;}
 if(overlay==='radio'){if(['KeyA','ArrowLeft','KeyD','ArrowRight'].includes(e.code)){e.preventDefault();if(!e.repeat&&!s.radio.locked&&!eyesClosed()){s.radio.dir=e.code==='KeyD'||e.code==='ArrowRight'?1:-1;s.radio.p=Math.max(0,Math.min(1,s.radio.p+s.radio.dir*RADIO.NUDGE));}}return;}
 if(overlay==='lock'){if(/^(Digit|Numpad)\d$/.test(e.code)&&!eyesClosed()){s.lockDigits[lockCursor]=+e.code.slice(-1);lockCursor=(lockCursor+1)%4;puzzles.drawLock();audio.play('wheel',{x:.55,z:-7.5});}
  else if((e.code==='Enter'||e.code==='KeyE')&&!e.repeat){e.preventDefault();lockPull();}return;}
 if(navKeys.includes(e.code)){e.preventDefault();keys.add(e.code);}
 if((e.code==='KeyE'||e.code==='Space')&&!e.repeat){e.preventDefault();attempt();}
});
addEventListener('keyup',e=>{keys.delete(e.code);if(e.code==='KeyC'||e.code==='Space')eyesKey=false;if(overlay==='radio'&&['KeyA','ArrowLeft','KeyD','ArrowRight'].includes(e.code))s.radio.dir=0;});addEventListener('blur',resetInput);
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(page==='game')surface('pause');resetInput();audio.bed('quiet',s.age);lastAudio='';audio.suspend();}else if(page==='game')audio.unlock();});
PF.on('restart',start);PF.on('pause',()=>{resetInput();audio.bed('quiet',s.age);lastAudio='';});PF.on('mute',v=>audio.quiet(typeof v==='object'&&v!==null?!!v.muted:!!v));
function refresh(force=false){
 const phase=s.phase;
 if(lastPhase!==phase||force){lastPhase=phase;q('.tr-clock').textContent=phase==='ride'?'8:28 PM':'8:30 PM';const still=['ride','parked','reveal','done'].includes(phase)||!!overlay;stick.hidden=still;usebox.hidden=['ride','reveal','done'].includes(phase)||!!overlay;q('.tr-cross').hidden=still;}
 const ob=objective(s);if(ob!==lastObj){lastObj=ob;q('.tr-objective').textContent=ob;q('.tr-obj').hidden=!ob;}
 const id=overlay?'':findTarget(s,yaw,CONFIG.walk.reach,pitch);
 const eyesUp=!eyesBox.hidden;hud.classList.toggle('tr-presence',eyesUp);hud.classList.toggle('tr-pz',!!overlay);if(eyesUp&&!tip.hidden)tip.hidden=true;
 if(lastTarget!==id||id&&s.age-lastLabelAt>.3){const label=id?`${actionFor(s,id)} · ${targets[id].label}`:'';lastLabelAt=s.age;if(label===knownUse&&lastTarget===id)return tail();lastTarget=id;usebox.classList.toggle('tr-ready',!!id);tip.hidden=!id||eyesUp;if(id){tip.textContent=label;knownUse=label;}else knownUse='';usebox.querySelector('button').title=id?knownUse:'Use';}
 tail();
}
function tail(){const phase=s.phase;
 stick.classList.toggle('tr-teach',!didWalk&&phase==='gate'&&s.t<6);q('.tr-ride-label').hidden=phase!=='ride'||s.t>.55+3.4;
 if(dialog&&s.age>=dialog.until){dialog=null;chatter.hidden=true;}
 const message=!didLook&&phase==='ride'&&s.t>3.2?'Drag to look':!didWalk&&phase==='gate'&&s.t<4.6?'Push up to walk':'';
 hint.hidden=!message;if(curInput!==message){curInput=message;hint.querySelector('span').textContent=message;hint.querySelector('svg').style.rotate=phase==='gate'?'90deg':'0deg';}
}
let held=false,stepping=false,lastLabelAt=-1;
const wctx={speaking:false,rand,overlay:'',radioTime:0,first:false},dctx={inside:false,speaking:false,presence:false,overlay:'',rand,lookingDownHall:false};
function update(dt){
 if(page!=='game'||(held&&!stepping))return;
 s.yawNow=yaw;
 const prev=s.phase,eventName=tick(s,dt,CONFIG.story);event(eventName);if(page!=='game')return;
 /* timers (game time, so __studio.step stays deterministic) */
 for(let i=0;i<timers.length;i++){const tm=timers[i];if(s.age>=tm.at){timers.splice(i--,1);tm.fn();if(page!=='game')return;}}
 if(s.phase==='ride'){
  while(rideIx<rideCues.length&&s.t>=rideCues[rideIx][0]){const id=rideCues[rideIx++][1];
   if(id==='radio_on')audio.play('radio_on',{pan:.15});
   else if(id==='car_radio_hum'){rideHum=soundLine('car_radio_hum','hum',{pan:.15});}
   else if(id==='car_dad_3'){if(rideHum)vo.stop();audio.play('radio_off',{pan:.15});voice(id);}
   else voice(id);}
 }
 /* puzzle 1: Dad tells you about the key when you reach the gate */
 if(s.phase==='gate'&&!saidGate&&s.key===0&&Math.hypot(s.x,s.z-8.3)<2.7){saidGate=true;s.gateTried=true;voice('gate_dad',dadAt());}
 if(s.phase==='walk'&&s.dad.arrived&&!waved){waved=true;s.dad.anim='wave';voice('gate_open_dad',dadAt());}
 /* Dad back at the car: the door shuts and he sits behind the wheel (no pop) */
 if(s.dad.mode==='gone'&&!dadSeated){dadSeated=true;if(!s.slammed)audio.play('car_door',{x:3.75,z:13.9});}
 /* Dad's footsteps while he walks */
 if(s.dad.anim==='walk'&&s.dad.vis){dadStep+=dt*1.3;if(dadStep>.62){dadStep-=.62;audio.play('dad_step',{x:s.dad.x,z:s.dad.z,vol:.7});}}
 /* wind gusts outside; the radio knob clicks while you turn it */
 if(!s.slammed&&s.phase!=='ride'&&s.age>windNext){windNext=s.age+18+rand()*24;if(windNext-s.age<40)audio.play('wind');}
 if(overlay==='radio'&&s.radio.dir&&s.age>knobNext){knobNext=s.age+.16;audio.play('radio_knob',{x:2.82,z:-3.2,vol:.5});}
 /* outside, during the drive: a pale figure at the roadside as the car passes */
 roadside();
 if(world.hasAlka!==alkaSynced){alkaSynced=world.hasAlka;syncAlkaSpots();}
 /* the pale figure in the upstairs window: the first time you actually look up at it within 20 s of the crow */
 if(winArmUntil>s.age&&fxT.win<0){const dx=1.23-s.x,dz=.31-s.z,d=Math.hypot(dx,dz),dot=(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d,el=Math.atan2(4.4-CONFIG.walk.eye,d);if(dot>.94&&Math.abs(pitch-el)<.3){fxT.win=s.age;winArmUntil=0;}}
 /* Dad's call: the ringtone is heard faintly from inside the house */
 if(clockH&&(s.age>clockEnd||s.z<-5.35)){clockH.stop(1.2);clockH=null;}
 if(s.phase==='ring'){if(ringNext&&s.t>=ringNext){ringH=audio.handle('ringinside',{x:0,z:-1.6,falloff:.2});if(!ringH)audio.play('ringinside',{x:0,z:-1.6,falloff:.2});ringNext=ringH?0:ringNext+2.6;if(ringNext>CONFIG.story.ring-.8)ringNext=0;}
  if(s.t>=4.5&&s.t-dt<4.5)voice('you_ring_inside');}
 /* the photo changes once you come back to the foyer (while you're not looking at it) */
 if(s.photoArm&&!s.photoAlt&&s.z>-5.2&&s.z<-.3){const dx=-1.06-s.x,dz=-3.12-s.z,d=Math.hypot(dx,dz),dot=(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d;if(dot<.2)s.photoAlt=true;}
 if(s.photoAlt&&!photoSeen){const dx=-1.06-s.x,dz=-3.12-s.z,d=Math.hypot(dx,dz),dot=(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d;if(d<3.2&&dot>.93){photoSeen=true;audio.play('sting',{gain:.35});gutterUntil=s.age+.9;}}
 radioUpdate(dt);
 /* the Watcher */
 wctx.speaking=speaking();wctx.rand=rand;wctx.overlay=overlay;wctx.radioTime=s.radio.time;wctx.radioClear=s.radio.clear;wctx.first=!didEyes;
 const pe=WATCH.update(s,s.w,dt,eyesClosed(),wctx);presenceEvent(pe);if(page!=='game')return;
 const w=s.w,warnOn=w.state==='warn'||w.state==='pass';
 /* the scare director */
 /* the bhootni roams (audible), the encounter director, Aunt Alka's traces */
 ROAM.update(s.r,dt,s.slammed?WATCH.zoneOf(s.z):'out',WATCH.active(w)||!!(s.e.type&&s.e.vis),rand,roamEmit);
 ectx.yaw=yaw;ectx.rand=rand;ectx.overlay=!!overlay||!!letterOpen;ectx.speaking=speaking();ectx.hunting=WATCH.active(w);ectx.jumpscares=settings.jumpscares;
 ENC.update(s,s.e,dt,ectx,encEmit);if(page!=='game')return;
 actx.rand=rand;actx.speaking=speaking();actx.overlay=!!overlay;ALKA.update(s,s.a,dt,actx,alkaEmit);
 if(s.e.type==='reflection')reflectT+=dt;else reflectT=0;
 dctx.inside=s.slammed;dctx.speaking=speaking();dctx.presence=WATCH.active(w);dctx.overlay=overlay;dctx.rand=rand;dctx.lookingDownHall=Math.abs(s.x)<1.4&&s.z<-1&&s.z>-6.9&&Math.cos(yaw)>.86;
 const ride=['ride','parked'].includes(s.phase),rev=s.phase==='reveal',blind=eyesClosed()||w.state==='caught'||w.state==='black'||respawnFade>.5;
 if(rev){
   const goal=Math.atan2(s.x,Math.max(.1,s.z+11.46));let diff=goal-yaw;diff=Math.atan2(Math.sin(diff),Math.cos(diff));yaw+=diff*dt*5.6;pitch+=(Math.atan2(1.64-CONFIG.walk.eye,Math.max(.15,s.z+11.46))-pitch)*dt*5.2;tyaw=yaw;tpitch=pitch;
   /* the recording opens with a 0.5 s reverse swell: start it early so the words land with the sting at 3.4 s */
   if(s.t>=2.90&&s.t-dt<2.90)voice('late_behind',{pan:.2,behind:.9,cut:true});
   if(s.t>=3.40&&s.t-dt<3.40){audio.play('sting',{gain:1.3});shake(.04,.6);}
 }else{
   tyaw+=(Number(keys.has('KeyQ'))-Number(keys.has('KeyR')))*dt*1.35;
   {const k=1-Math.exp(-dt*20);yaw+=(tyaw-yaw)*k;pitch+=(tpitch-pitch)*k;}
   const lock=!!overlay||!!letterOpen||blind;
   const x0=lock?0:jx+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
   const y0=lock?0:jy+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
   /* gentle acceleration / braking instead of instant start-stop */
   {const n=Math.max(1,Math.hypot(x0,y0)),moving=Math.hypot(x0,y0)>.01,k=1-Math.exp(-dt*(moving?9:13));mvx+=(x0/n-mvx)*k;mvy+=(y0/n-mvy)*k;if(!moving&&Math.hypot(mvx,mvy)<.02)mvx=mvy=0;}
   const x=mvx,y=mvy;
   const speed=CONFIG.walk.speed*dt;
   const stepped=move(s,(x*Math.cos(yaw)+y*Math.sin(yaw))*speed,(-x*Math.sin(yaw)+y*Math.cos(yaw))*speed);
   if(stepped>.0001){if(!didWalk){didWalk=true;SAVE.set('walk-taught',true);}travel+=stepped;foot+=stepped;if(foot>.77){foot-=.77;audio.play('step_'+surfaceAt(s.x,s.z),{vol:.75});}}
   bob+=( (stepped>.0001?Math.sin(travel*8.15)*.029:0)-bob)*dt*13;
 }
 audio.listen(s.x,s.z,yaw);
 const mode=rev&&s.t>1.1?'quiet':s.phase==='ride'?'drive':s.phase==='parked'?'park':s.z<-.20?'inside':'out';
 if(mode!==lastAudio||mode==='drive'&&Math.floor(s.age*5)!==Math.floor((s.age-dt)*5)){audio.bed(mode,s.age);lastAudio=mode;}
 const th=Math.floor((s.age+4.28)/11.4);if(th&&th!==lastThunder&&s.phase!=='reveal'){lastThunder=th;audio.play('thunder',s.z<-.2?{behind:.9,gain:.7}:undefined);}
 /* loops: rain on the car roof + wipers while in the car; the rocking chair and the steaming chai inside */
 if(ride){if(!loops.rain)loops.rain=audio.loop('rain_roof');if(!loops.wipers)loops.wipers=audio.loop('wipers');if(loops.rain)loops.rain.set(1);
  if(loops.wipers)loops.wipers.set(s.phase==='ride'?1:.0);else{const wp=Math.floor(s.age/.655);if(wp!==lastWipe){lastWipe=wp;audio.play('wiper');}}}
 else{if(loops.rain){loops.rain.stop(.6);loops.rain=null;}if(loops.wipers){loops.wipers.stop(.3);loops.wipers=null;}}
 if(s.slammed&&s.phase!=='reveal'&&s.phase!=='done'){const R=ALKA.SPOT.rocker,C=ALKA.SPOT.chai;if(!loops.rocker)loops.rocker=audio.loop('rocker');if(!loops.steam)loops.steam=audio.loop('steam');
  if(loops.rocker)loops.rocker.set(s.a.rock,R[0],R[2]);else if(s.a.rock>.4&&s.age>rockNext){rockNext=s.age+1.7;audio.play('rockcreak',{x:R[0],z:R[2],gain:s.a.rock});}
  if(loops.steam)loops.steam.set(Math.max(0,1-Math.hypot(s.x-C[0],s.z-C[2])/2.5),C[0],C[2]);}
 else{for(const k of ['rocker','steam'])if(loops[k]){loops[k].stop(.5);loops[k]=null;}}
 /* warning cues: heartbeat, breathing from her side, guttering lanterns, a pulsing vignette */
 if(warnOn){const k=w.state==='warn'?Math.min(1,w.t/w.warnLen):1;audio.heart(w.state==='warn'?72+70*k:118,.55+.45*k);audio.breath(w.state==='warn'?.6+.4*k:.45,w.x,w.z,vo.buffer('watcher_breath'));}
 else if(heartLevel>0){heartLevel=Math.max(0,heartLevel-dt*.35);audio.heart(heartLevel>.05?60+50*heartLevel:0,heartLevel);audio.breath(0,w.x,w.z,null);}
 else{audio.heart(0);audio.breath(0,w.x,w.z,null);}
 intro=Math.max(0,intro-dt);respawnFade=Math.max(0,respawnFade-dt/WATCH.W.FADE);
 /* eyelids: close fast (~0.1 s), open slower; black while caught (no jumpscare) and after it, fade back in on respawn */
 {const want=eyesClosed()?1:w.state==='black'||(w.state==='caught'&&(!settings.jumpscares||w.t>.92))?1:0;
  eyelid+=(want-eyelid)*(1-Math.exp(-dt*(want>eyelid?28:10)));eyelid=Math.max(eyelid,respawnFade);if(eyelid<.003)eyelid=0;}
 cinema.style.opacity=String(Math.max(intro/.40,rev?T.MathUtils.clamp((s.t-3.59)/1.32,0,1):0));
 if(prev!==s.phase)score();refresh();
}
/* per-frame visual state for the renderer and the HUD layers (real time) */
let lastPulse='',lastHeld=null;
function visuals(){
 const fx=world.fx,w=s.w,age=s.age,warnOn=w.state==='warn'||w.state==='pass';
 let dim=1;
 if(w.state==='warn'){const k=Math.min(1,w.t/w.warnLen);dim=1-.55*k+.22*Math.sin(age*31)*Math.sin(age*7.3)*k;}
 else if(w.state==='pass')dim=.3+.08*Math.sin(age*23);
 else if(w.state==='caught'||w.state==='black')dim=.25;
 if(age<gutterUntil)dim=Math.min(dim,.55+.4*Math.abs(Math.sin(age*29)*Math.sin(age*11)));
 fx.dim=Math.max(.15,dim);
 fx.shake=age<shakeUntil?shakeAmp*Math.min(1,(shakeUntil-age)*3):0;if(age>=shakeUntil)shakeAmp=0;
 fx.amp=s.age<speakUntil?vo.amp():0;fx.speaker=s.age<speakUntil?speaker:'';
 fx.w=w;fx.lunge3d=settings.jumpscares&&world.hasWatcher;
 fx.enc=s.e;fx.reflect=s.e.type==='reflection'?ENC.SURF[s.e.surf][5]:'';fx.reflectT=reflectT;fx.frostT=s.a.frostT>=0?age-s.a.frostT:-1;fx.road=roadT>=0?road:null;fx.doorT=fxT.door>=0?age-fxT.door:-1;
 fx.dustT=fxT.dust>=0?age-fxT.dust:-1;fx.crowT=fxT.crow>=0?age-fxT.crow:-1;fx.keyT=fxT.key>=0?Math.max(0,age-fxT.key):-1;fx.winT=fxT.win>=0?age-fxT.win:-1;fx.runT=fxT.run>=0?age-fxT.run:-1;fx.rattleT=fxT.rattle>=0?age-fxT.rattle:-1;
 const lv=Math.round(eyelid*100);if(lv!==lidShown){lidShown=lv;lid.style.opacity=String(lv/100);}
 const pv=warnOn?(w.state==='warn'?(.45+.4*Math.sin(age*Math.PI*2*1.6)*Math.sin(age*Math.PI*2*1.6)).toFixed(2):'.3'):'0';if(pv!==lastPulse){lastPulse=pv;pulse.style.opacity=pv;}
 const heldNow=eyesClosed();if(heldNow!==lastHeld){lastHeld=heldNow;eyesBox.classList.toggle('tr-held',heldNow);}
}
function marker(){
 const id=guide(s);if(!id||overlay||WATCH.active(s.w)){way.hidden=true;return;}
 const a=id==='dad'?s.dad:targets[id],d=Math.hypot(s.x-a.x,s.z-a.z);
 if((id==='room'&&s.z>-4.28)||((id==='photo'||id==='radio'||id==='note')&&s.z>.44)||(id==='mirror'&&s.z>-7.27)){way.hidden=true;return;}
 proj.set(a.x,waypointH[id],a.z).project(world.camera);
 const dest=Math.atan2(s.x-a.x,s.z-a.z),angle=Math.atan2(Math.sin(dest-yaw),Math.cos(dest-yaw));
 const off=Math.abs(angle)>Math.PI/2||Math.abs(proj.x)>.82||Math.abs(proj.y)>.91||proj.z>=1;
 if(!off&&lastTarget===id){way.hidden=true;return;}
 const left=angle>0;
 way.hidden=false;way.style.left=`${off?(left?24:76):Math.min(79,Math.max(21,50+proj.x*50))}%`;way.style.top=`${off?45:50-proj.y*50}%`;
 const name=d>3.7?`${targets[id].label} · ${Math.round(d)} m`:targets[id].label;
 way.querySelector('span').textContent=off?(left?`‹ ${name}`:`${name} ›`):name;
}
function render(){
 if(world&&page==='game'&&(!loop.paused||needsFrame)&&(!held||needsFrame)){visuals();world.draw(s,yaw,pitch,bob,settings.brightness);marker();needsFrame=false;}
 if(page==='end'&&endAnim){const v=Math.min(1,(performance.now()-endAnim)/620);q('.tr-number').textContent=`${Math.round((1-(1-v)*(1-v))*s.score)} / ${MILESTONES}`;if(v===1)endAnim=0;}
}
const loop=startLoop({update,render});surface('menu');window.__gameReady=true;
PF.on('before-shot',()=>{needsFrame=true;render();});
const alog=[];
if(PF.inDashboard){const p0=audio.play,b0=audio.bed,h0=audio.handle;audio.handle=(n,o)=>{alog.push(['p',+s.age.toFixed(2),n]);return h0(n,o);};audio.play=(n,o)=>{alog.push(['p',+s.age.toFixed(2),n]);p0(n,o);};audio.bed=(m,t)=>{alog.push(['b',+s.age.toFixed(2),m]);b0(m,t);};}
/* seeded random for reproducible automated runs */
function seeded(n){let x=n>>>0||1;return ()=>{x=(Math.imul(1664525,x)+1013904223)>>>0;return x/4294967296;};}
if(PF.inDashboard)Object.assign(window,{__studio:{
 state:()=>({page,phase:s.phase,age:s.age,t:s.t,score:s.score,x:s.x,z:s.z,yaw,pitch,target:lastTarget,tooltip:knownUse,paused:loop.paused,settings:{...settings},
  lives:s.lives,cp:s.cp,objective:objective(s),guide:guide(s),key:s.key,gateOpen:s.gateOpen,entered:s.entered,slammed:s.slammed,frontOpen:s.frontOpen,roomOpen:s.roomOpen,
  radioDone:s.radioDone,ledger:s.ledger,lockDone:s.lockDone,lockWrong:s.lockWrong,lockDigits:s.lockDigits&&s.lockDigits.slice(),photoAlt:!!s.photoAlt,
  radio:s.radio&&{p:s.radio.p,target:s.radio.target,hold:s.radio.hold,locked:s.radio.locked,clear:s.radio.clear,time:s.radio.time},overlay,
  presence:s.w&&{state:s.w.state,t:s.w.t,kind:s.w.kind,count:s.w.count,survived:s.w.survived,caught:s.w.caught,randomLeft:s.w.randomLeft,nextRandom:s.w.nextRandom,x:s.w.x,z:s.w.z},
  eyes:eyesClosed(),eyelid,speaking:speaking(),speaker,dad:{...s.dad},director:s.d&&{last:s.d.last,budget:s.d.budget,log:s.d.log.slice(),enabled:s.d.enabled},
  enc:s.e&&{...ENC.stats(s.e),type:s.e.type,vis:s.e.vis,x:s.e.x,z:s.e.z,log:s.e.log.slice(),next:s.e.next},roam:s.r&&{x:s.r.x,z:s.r.z,zone:s.r.zone,node:s.r.node,steps:s.r.steps},
  alka:s.a&&{shawl:s.a.shawl,rock:+s.a.rock.toFixed(2),phone:s.a.phone,letters:s.a.letters.slice(),frost:s.a.frostT},letterOpen,
    vo:{count:vo.count,loaded:vo.loaded,decoded:vo.decoded,started:vo.started,sfx:audio.samples},world:world?{hasWatcher:world.hasWatcher,hasProps:world.hasProps,anims:world.anims}:null,rideLen:s.rideLen}),
 step(seconds,codes=[]){if(loop.paused||page!=='game')return;for(const code of codes)keys.add(code);needsFrame=true;stepping=true;try{for(let i=0;i<Math.round(seconds*60)&&page==='game';i++)update(1/60);}finally{stepping=false;}keys.clear();},
 hold(v){held=!!v;needsFrame=true;if(world)world.lockQuality(!!v);},alog,vlog,
 aim(y,p=0){if(page!=='game'||loop.paused)return;yaw=tyaw=y;pitch=tpitch=p;refresh();},
 /** hold the eyes closed (true), open (false) or give control back to the real inputs (null) */
 eyes(v){eyesStudio=v===null||v===undefined?null:!!v;},
 /** start a Watcher presence now ('random' | 'radio' | 'lock'), ignoring the schedule */
 presence(kind='random'){if(!s.w||WATCH.active(s.w))return false;presenceEvent(WATCH.start(s,s.w,kind,rand,!didEyes));return true;},
 skipPresence(){if(!s.w)return;WATCH.skip(s,s.w);presenceEvent('end');},
 /** random presences + director scares on/off (scripted presences still happen) */
 auto(on){if(s.d)s.d.enabled=!!on;if(s.e){s.e.enabled=!!on;s.e.next=-1;}if(s.w){s.w.nextRandom=on?s.age+WATCH.W.RANDOM_MIN:-1;s.w.afterPhoto=on?s.w.afterPhoto:-1;s.w.randomLeft=on?WATCH.W.RANDOM_CAP:0;}},
 scare(name){if(!s.d)return;directorEvent(DIR.fire(s,s.d,name));},
 radio(p){if(s.radio)s.radio.p=Math.max(0,Math.min(1,p));},
 solveRadio(){if(s.radio)s.radio.p=s.radio.target;},
 lock(code){if(!s.lockDigits)return;String(code).padStart(4,'0').slice(0,4).split('').forEach((c,i)=>s.lockDigits[i]=+c);puzzles.drawLock();},
 lockPull,closeOverlay,openOverlay,pause(){if(page==='game')surface('pause');},resume(){if(page==='pause')surface('game');},
 lives(n){s.lives=n;livesHud();},
 /** force an encounter now (glimpse|lookaway|behind|reflection|peek|hunt|outside) or a fake-out ('fake'); returns what started */
 enc(type){if(!s.e)return '';if(type==='fake')return ENC.beat(s,s.e,{...ectx,rand:()=>0},encEmit);ectx.yaw=yaw;ectx.rand=rand;return ENC.startType(s,s.e,ectx,encEmit,type);},
 encOn(on){if(s.e){s.e.enabled=!!on;if(on)s.e.next=-1;}},
 tension(v){if(s.e)s.e.tension=v;},
 _pose(x,z){s.x=x;s.z=z;},_set(o){Object.assign(s,o);},
 closeLetter,openLetter(i){if(!s.a.letters[i-1])openLetter(i);},
 alkaRing(){if(s.a){s.a.phoneAt=s.age;s.a.phone='idle';}},
 /** jump straight to the foyer after the slam (phase 'photo'): for tests of the inside mechanics */
 warpInside(to='photo'){if(page!=='game')return;Object.assign(s,{phase:'photo',t:0,score:3,key:2,keyReady:true,gateOpen:true,gateTried:true,entered:true,slammed:true,frontOpen:false,cp:'foyer',x:0,z:-1.7});
  if(to==='mirror'){Object.assign(s,{phase:'mirror',score:7,photo:true,radioDone:true,ledger:true,lockDone:true,roomOpen:true,cp:'back',x:0,z:-9.5});s.w.forcedRadio=s.w.forcedLock=true;}s.dad.mode='gone';s.dad.vis=false;rideIx=rideCues.length;timers=[];vo.stop();speakUntil=0;WATCH.arm(s,s.w,rand);yaw=tyaw=0;pitch=tpitch=0;refresh(true);},
 seed(n){rand=seeded(n);},
 /** play a voice line through the normal queue */
 voice(id){return voice(id);},vis(){return world.vis();},dialog(){return chatter.hidden?'':chatter.textContent;},
 gl(){const i=world.renderer.info;return {calls:i.render.calls,tris:i.render.triangles,geo:i.memory.geometries,tex:i.memory.textures};},
 fx(){const o={...world.fx};o.w=o.w&&o.w.state;return o;},
 jumpscares(v){settings.jumpscares=!!v;},
 unlockAudio(){audio.unlock();}
}});
