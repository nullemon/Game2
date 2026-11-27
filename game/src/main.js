import * as T from 'three';
import { ASSETS } from '../pixelfork/assets.js';
import { startLoop } from '../pixelfork/loop.js';
import { SAVE } from '../pixelfork/save.js';
import { HAPTICS } from '../pixelfork/haptics.js';
import CONFIG from './config.js';
import { newRun,tick,move,findTarget,use,objectives,guides,targets } from './rules.js';
import { makeWorld } from './world.js';
import { sound } from './sound.js';
import { makeUI } from './ui.js';
import { detectTier } from './quality.js';
import { HD_AVAILABLE } from './baked.js';

document.title='The Room I Never Should Have Entered';
const root=/** @type {HTMLElement} */ (document.getElementById('game'));
await ASSETS.load();
const images={cover:ASSETS.image('menu_farmhouse'),title:ASSETS.image('title'),lantern:ASSETS.image('lantern'),hand:ASSETS.image('use_hand')};
const ui=makeUI(root,images),q=ui.q;
ui.el.style.setProperty('--tr-pause-art',`url("${images.cover.src}")`);
const settings={master:.72,ambience:.61,effects:.73,sensitivity:.55,invert:false,vibration:HAPTICS.enabled,brightness:.60,...SAVE.get('settings',{})};
/* graphics tier: auto-detected on first launch, then whatever the player chose */
const probe=detectTier();if(typeof settings.hd!=='boolean')settings.hd=probe.tier==='hd';if(!HD_AVAILABLE)settings.hd=false;console.info('[quality]',probe.tier,'·',probe.reason);
const audio=sound(settings);
let s=newRun(),world,canvas,yaw=0,pitch=0,bob=0,travel=0,foot=0,page='menu',settingsFrom='menu',dialog=null,lastScore=-1,lastPhase='',lastTarget='',knownUse='',lastThunder=-1,lastWipe=-1,intro=0,endAnim=0,curInput='',didLook=!!SAVE.get('look-taught',false),didWalk=!!SAVE.get('walk-taught',false),aimId=null,stickId=null,lx=0,ly=0,jx=0,jy=0,best=SAVE.get('best',0),lastAudio='',needsFrame=true;
if(!HD_AVAILABLE){const hdRow=ui.el.querySelector('[data-tr-setting=hd]');if(hdRow)hdRow.closest('label').style.display='none';}
const keys=new Set(),hud=q('.tr-hud'),stick=q('.tr-stick'),nub=stick.querySelector('b'),usebox=q('.tr-usebox'),tip=q('.tr-use-tooltip'),way=q('.tr-way'),chatter=q('.tr-dialog'),tiles=q('.tr-ticks'),hint=q('.tr-hint'),cinema=q('.tr-black');
tiles.innerHTML='<i></i>'.repeat(5);
const waypointH={gate:1.03,dad:1.70,front:1.22,photo:1.21,room:1.27,mirror:1.48};
const proj=new T.Vector3();
const say=(speaker,line,d=4.8)=>{dialog={speaker,line,until:s.age+d};chatter.querySelector('b').textContent=speaker;chatter.querySelector('span').textContent=line;chatter.hidden=false;};
function bootWorld(){if(world)return;world=makeWorld(root,CONFIG,settings.hd?'hd':'light');world.onTooSlow=()=>{settings.hd=false;SAVE.set('settings',settings);world.setGraphics('light');syncSettings();say('Graphics','Switched to Light graphics for smoother play.',3.2);};canvas=world.canvas;canvas.setAttribute('aria-label','Drag to look around the 3D farmhouse');canvas.addEventListener('pointerdown',lookDown);canvas.addEventListener('pointermove',lookMove);for(const ev of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(ev,lookUp);}
function resetInput(){keys.clear();aimId=null;stickId=null;jx=jy=0;nub.style.removeProperty('--tr-jx');nub.style.removeProperty('--tr-jy');}
function surface(next){
 page=next;resetInput();
 for(const view of ui.pages)view.hidden=view.dataset.trPage!==next;
 hud.hidden=next!=='game';
 if(next==='game'){loop.resume();needsFrame=true;}else{loop.pause();audio.bed('quiet',s.age);lastAudio='';}
 if(next==='menu'){const rec=q('.tr-menu-record');rec.hidden=!best;rec.textContent=`Best · ${best} / 5 milestones`;}
 if(next==='settings')syncSettings();
}
function syncSettings(){for(const e of ui.settings){const k=e.dataset.trSetting;if(!k)continue;if(e.type==='checkbox')e.checked=!!settings[k];else{e.value=String(settings[k]);e.style.setProperty('--tr-range',`${settings[k]*100}%`);}}}
function score(){if(s.score===lastScore)return;lastScore=s.score;[...tiles.children].forEach((e,i)=>e.classList.toggle('tr-lit',i<s.score));if(s.score)PF.report('score',{score:s.score});}
function start(){
 audio.unlock();audio.play('tap');HAPTICS.tap();
 try{bootWorld();}catch(e){q('.tr-menu-record').hidden=false;q('.tr-menu-record').textContent='This phone can\'t run WebGL 2 graphics. Updating "Android System WebView" in the Play Store may help.';console.warn(String(e));return;}
 if(loading)return;loading=true;
 const btns=[...ui.el.querySelectorAll('[data-tr-action=start]')],labels=btns.map(b=>b.textContent);for(const b of btns){b.textContent='Loading…';b.disabled=true;}
 world.preload(['road','yard']).then(()=>{loading=false;btns.forEach((b,i)=>{b.textContent=labels[i];b.disabled=false;});if(page==='menu'||page==='end')begin();});
}
let loading=false;
function begin(){
 world.reset();s=newRun();yaw=pitch=bob=travel=foot=tyaw=tpitch=mvx=mvy=0;lastScore=-1;lastTarget=lastPhase='';lastThunder=lastWipe=-1;intro=.39;dialog=null;chatter.hidden=true;cinema.style.opacity='1';curInput='';knownUse='';
 surface('game');refresh();score();PF.report('started');
}
function finishChapter(){
 const record=s.score>best;if(record){best=s.score;SAVE.set('best',best);}
 q('.tr-best').textContent=record?'New personal best':`Personal best · ${best} / 5`;
 q('.tr-number').textContent='0 / 5';endAnim=performance.now();
 audio.play('end');HAPTICS.success();PF.report('gameover',{score:s.score});surface('end');
}
function event(e){if(!e)return;
 switch(e){
 case 'parked':say('Dad','We’re here. Alka said to meet her at the door. Come with me.');break;
 case 'exit':yaw=pitch=tyaw=tpitch=0;intro=.30;audio.play('exit');say('You','The rain is warmer than the air in the car.',3.3);break;
 case 'gate':audio.play('gate');say('Dad','Over here, beta. Stay under the roof.',3.6);break;
 case 'call':audio.play('ring');say('Dad','Come on, Alka. Pick up.',4.4);break;
 case 'noanswer':say('Dad','No answer. Knock, will you? I’ll try her again from the car.',5.1);break;
 case 'knock':audio.play('knock');say('You','Three knocks. Then something brushed against the other side.',3.1);break;
 case 'frontopen':audio.play(e);HAPTICS.bump();say('Inside the house','“You’re late.”',2.8);break;
 case 'photo':audio.play(e);say('You','That’s Aunt Alka. But the child beside her is wearing what I’m wearing now.',5.15);break;
 case 'room':audio.play(e);say('You','I can hear the wipers again. The car is outside.',4.2);break;
 case 'note':audio.play(e);say('House ledger','16 May, 2016. “If you come back after dark, don’t let it see you in the glass.”',5.75);break;
 case 'radio':audio.play(e);say('Radio · through static','“Alka? It’s us. We’re at the farmhouse.” That’s Dad’s voice.',5.2);break;
 case 'window':audio.play(e);say('You','I can still see the headlights. There’s nobody behind the wheel.',4);break;
 case 'reveal':dialog=null;chatter.hidden=true;audio.play(e);HAPTICS.heavy();break;
 case 'done':finishChapter();break;
 }
}
function attempt(){
 if(page!=='game'||loop.paused)return;
 const id=findTarget(s,yaw,CONFIG.walk.reach);const act=use(s,id,yaw,CONFIG.walk.reach);
 if(act){HAPTICS.tap();event(act);score();refresh();}
 else if(s.phase!=='ride'&&s.phase!=='reveal'){audio.play('tap');if(!dialog||dialog.until-s.age<.55){const g=guides[s.phase],t=g&&targets[g],far=t&&Math.hypot(t.x-s.x,t.z-s.z)>CONFIG.walk.reach+1;say('You',far?`${objectives[s.phase]}.`:'I need to get closer and face it.',1.6);}}
}
function action(name){
 if(name==='use'){attempt();return;}
 if(name==='start'){start();return;}
 audio.unlock();audio.play('tap');HAPTICS.tap();
 switch(name){case 'settings':settingsFrom=page;surface('settings');break;case 'back':surface(settingsFrom);break;case 'pause':if(page==='game')surface('pause');break;case 'resume':if(page==='pause')surface('game');break;case 'menu':surface('menu');break;}
}
ui.el.addEventListener('click',e=>{if(!(e.target instanceof Element))return;const b=e.target.closest('[data-tr-action]');if(b instanceof HTMLButtonElement)action(b.dataset.trAction);});
ui.el.addEventListener('input',e=>{const t=e.target;if(!(t instanceof HTMLInputElement))return;const k=t.dataset.trSetting;if(!k)return;settings[k]=t.type==='checkbox'?t.checked:Number(t.value);if(k==='vibration')HAPTICS.on(t.checked);if(k==='hd'&&world)world.setGraphics(t.checked?'hd':'light');if(t.type!=='checkbox')t.style.setProperty('--tr-range',`${settings[k]*100}%`);SAVE.set('settings',settings);audio.volume();});
function lookDown(e){if(page!=='game'||s.phase==='reveal'||aimId!==null||(e.pointerType==='mouse'&&e.button!==0))return;aimId=e.pointerId;lx=e.clientX;ly=e.clientY;canvas.setPointerCapture(aimId);}
let tyaw=0,tpitch=0,mvx=0,mvy=0;
function lookMove(e){if(e.pointerId!==aimId||page!=='game')return;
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
addEventListener('keydown',e=>{
 if(e.code==='Escape'&&!e.repeat){if(page==='settings')action('back');else if(page==='pause')action('resume');else if(page==='game')action('pause');return;}
 if(page!=='game')return;
 if(navKeys.includes(e.code)){e.preventDefault();keys.add(e.code);}
 if((e.code==='KeyE'||e.code==='Space')&&!e.repeat){e.preventDefault();attempt();}
});
addEventListener('keyup',e=>keys.delete(e.code));addEventListener('blur',resetInput);
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(page==='game')surface('pause');resetInput();audio.bed('quiet',s.age);lastAudio='';}});
PF.on('restart',start);PF.on('pause',()=>{resetInput();audio.bed('quiet',s.age);lastAudio='';});PF.on('mute',v=>audio.quiet(typeof v==='object'&&v!==null?!!v.muted:!!v));
function refresh(){
 const phase=s.phase;
 if(lastPhase!==phase){lastPhase=phase;q('.tr-clock').textContent=phase==='ride'?'8:28 PM':'8:30 PM';q('.tr-objective').textContent=objectives[phase];q('.tr-obj').hidden=!objectives[phase];stick.hidden=['ride','parked','reveal','done'].includes(phase);usebox.hidden=['ride','reveal','done'].includes(phase);q('.tr-cross').hidden=['ride','parked','reveal','done'].includes(phase);}
 const id=findTarget(s,yaw,CONFIG.walk.reach);if(lastTarget!==id){lastTarget=id;usebox.classList.toggle('tr-ready',!!id);tip.hidden=!id;if(id){tip.textContent=`${targets[id].action} · ${targets[id].label}`;knownUse=tip.textContent;}else knownUse='';usebox.querySelector('button').title=id?knownUse:'Use';}
 stick.classList.toggle('tr-teach',!didWalk&&phase==='gate'&&s.t<6);q('.tr-ride-label').hidden=phase!=='ride'||s.t>.55+3.4;
 if(dialog&&s.age>=dialog.until){dialog=null;chatter.hidden=true;}
 const message=!didLook&&phase==='ride'&&s.t>3.2?'Drag to look':!didWalk&&phase==='gate'&&s.t<4.6?'Push up to walk':'';
 hint.hidden=!message;if(curInput!==message){curInput=message;hint.querySelector('span').textContent=message;hint.querySelector('svg').style.rotate=phase==='gate'?'90deg':'0deg';}
}
let held=false,stepping=false;
function update(dt){
 if(page!=='game'||(held&&!stepping))return;
 const prev=s.phase,eventName=tick(s,dt,CONFIG.story);event(eventName);if(page!=='game')return;
 if(s.phase==='ride'){
   if(s.t>=1.2&&s.t-dt<1.2)say('Mum','Is this still the right road? We haven’t passed a house in miles.',4.0);
   if(s.t>=5.6&&s.t-dt<5.6)say('Dad','One more bend. See that light? That’s Alka’s place.',4.1);
 }
 const ride=['ride','parked'].includes(s.phase),rev=s.phase==='reveal';
 if(rev){
   const goal=Math.atan2(s.x,Math.max(.1,s.z+11.46));let diff=goal-yaw;diff=Math.atan2(Math.sin(diff),Math.cos(diff));yaw+=diff*dt*5.6;pitch+=(Math.atan2(1.64-CONFIG.walk.eye,Math.max(.15,s.z+11.46))-pitch)*dt*5.2;tyaw=yaw;tpitch=pitch;
   if(s.t>=3.40&&s.t-dt<3.40)say('From behind you','“You’re late.”',1.4);
 }else{
   tyaw+=(Number(keys.has('KeyQ'))-Number(keys.has('KeyR')))*dt*1.35;
   {const k=1-Math.exp(-dt*20);yaw+=(tyaw-yaw)*k;pitch+=(tpitch-pitch)*k;}
   const x0=jx+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
   const y0=jy+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
   /* gentle acceleration / braking instead of instant start-stop */
   {const n=Math.max(1,Math.hypot(x0,y0)),moving=Math.hypot(x0,y0)>.01,k=1-Math.exp(-dt*(moving?9:13));mvx+=(x0/n-mvx)*k;mvy+=(y0/n-mvy)*k;if(!moving&&Math.hypot(mvx,mvy)<.02)mvx=mvy=0;}
   const x=mvx,y=mvy;
   const speed=CONFIG.walk.speed*dt;
   const stepped=move(s,(x*Math.cos(yaw)+y*Math.sin(yaw))*speed,(-x*Math.sin(yaw)+y*Math.cos(yaw))*speed);
   if(stepped>.0001){if(!didWalk){didWalk=true;SAVE.set('walk-taught',true);}travel+=stepped;foot+=stepped;if(foot>.77){foot-=.77;audio.play(s.z>2.68?'rainstep':'step');}}
   bob+=( (stepped>.0001?Math.sin(travel*8.15)*.029:0)-bob)*dt*13;
 }
 const mode=rev&&s.t>1.1?'quiet':s.phase==='ride'?'drive':s.phase==='parked'?'park':s.z<-.20?'inside':'out';
 if(mode!==lastAudio||mode==='drive'&&Math.floor(s.age*5)!==Math.floor((s.age-dt)*5)){audio.bed(mode,s.age);lastAudio=mode;}
 const th=Math.floor((s.age+4.28)/11.4);if(th&&th!==lastThunder&&s.phase!=='reveal'){lastThunder=th;audio.play('thunder');}
 if(ride){const w=Math.floor(s.age/.655);if(w!==lastWipe){lastWipe=w;audio.play('wiper');}}
 intro=Math.max(0,intro-dt);cinema.style.opacity=String(Math.max(intro/.40,rev?T.MathUtils.clamp((s.t-3.59)/1.32,0,1):0));
 if(prev!==s.phase)score();refresh();
}
function marker(){
 const id=guides[s.phase];if(!id){way.hidden=true;return;}
 const a=targets[id],d=Math.hypot(s.x-a.x,s.z-a.z);if((id==='room'&&s.z>-4.28)||(id==='photo'&&s.z>.44)||(id==='mirror'&&s.z>-7.27)){way.hidden=true;return;}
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
 if(world&&page==='game'&&(!loop.paused||needsFrame)&&(!held||needsFrame)){world.draw(s,yaw,pitch,bob,settings.brightness);marker();needsFrame=false;}
 if(page==='end'&&endAnim){const v=Math.min(1,(performance.now()-endAnim)/620);q('.tr-number').textContent=`${Math.round((1-(1-v)*(1-v))*s.score)} / 5`;if(v===1)endAnim=0;}
}
const loop=startLoop({update,render});surface('menu');window.__gameReady=true;
PF.on('before-shot',()=>{needsFrame=true;render();});
const alog=[];
if(PF.inDashboard){const p0=audio.play,b0=audio.bed;audio.play=n=>{alog.push(['p',s.age,n]);p0(n);};audio.bed=(m,t)=>{alog.push(['b',s.age,m]);b0(m,t);};}
if(PF.inDashboard)Object.assign(window,{__studio:{
 state:()=>({page,phase:s.phase,age:s.age,t:s.t,score:s.score,x:s.x,z:s.z,yaw,pitch,target:lastTarget,tooltip:knownUse,paused:loop.paused,settings:{...settings}}),
 step(seconds,codes=[]){if(loop.paused||page!=='game')return;for(const code of codes)keys.add(code);needsFrame=true;stepping=true;try{for(let i=0;i<Math.round(seconds*60)&&page==='game';i++)update(1/60);}finally{stepping=false;}keys.clear();},
 hold(v){held=!!v;needsFrame=true;if(world)world.lockQuality(!!v);},alog,
 aim(y,p=0){if(page!=='game'||loop.paused)return;yaw=tyaw=y;pitch=tpitch=p;refresh();}
}});
