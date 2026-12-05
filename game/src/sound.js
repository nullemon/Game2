/* Procedural audio (Web Audio) + optional recorded SFX (assets/audio/sfx/index.json) + positional helpers.
   Buses: master ← amb (rain, night, engine; ducked under voices) · fx (effects) · vo (voices, follows the effects volume).
   Positional: listen(x,z,yaw) once a frame; play(name,{x,z}) pans with a StereoPanner and muffles sounds behind you.
   Loops driven every frame with cheap AudioParam ramps: radio(level,clear), breath(level,x,z), heart(rate). */
import { AUDIO } from '../pixelfork/audio.js';
const SFX_BASE=new URL('assets/audio/sfx/',document.baseURI);
/** tolerant index reader: [{id,file}], {lines:[...]}, {id:{file}}, {id:"file.mp3"} → Map id → {file, ...entry} */
export function readIndex(j){
  const out=new Map();if(!j)return out;
  const list=Array.isArray(j)?j:Array.isArray(j.lines)?j.lines:Array.isArray(j.sfx)?j.sfx:Array.isArray(j.items)?j.items:null;
  const add=(id,e)=>{if(!id)return;if(typeof e==='string')e={file:e};e=e||{};out.set(String(id),{...e,file:e.file||e.path||e.src||e.mp3||`${id}.mp3`});};
  if(list)for(const e of list){if(e&&typeof e==='object')add(e.id||e.name,e);}
  else for(const [k,v] of Object.entries(j))if(v&&(typeof v==='string'||typeof v==='object'))add(k,v);
  return out;
}
export function sound(settings){
 let a,master,amb,fx,vo,rainFilter,rainGain,engine,engineGain,noise,night,nightFilter,nightTimer=0,mode='quiet',nextAt={};let muted=false,duck=1;
 let lx=0,lz=0,lyaw=0,silT=0;const usedNames=new Set();
 const samples=new Map(),raw=new Map();let sfxIndex=new Map();
 /* recorded sfx, if the sound designer shipped any (same names as the procedural sounds win over them) */
 (async()=>{try{const r=await fetch(new URL('index.json',SFX_BASE));if(!r.ok)return;sfxIndex=readIndex(await r.json());
   for(const [id,e] of sfxIndex){if(!wantedSfx(id))continue;fetch(new URL(e.file,SFX_BASE)).then(r=>r.ok?r.arrayBuffer():null).then(b=>{if(b){raw.set(id,b);decodeAll();}}).catch(()=>{});}
   console.info('[sfx] index',sfxIndex.size);}catch(e){/* no recorded sfx in this build */}})();
 function decodeAll(){if(!a)return;for(const [id,b] of raw){raw.delete(id);a.decodeAudioData(b).then(buf=>samples.set(id,buf)).catch(()=>{});}}
 const cut=(f,q=1)=>{const b=a.createBiquadFilter();b.type=f==='band'?'bandpass':f==='high'?'highpass':'lowpass';b.Q.value=q;return b;};
 function volume(){if(a){const t=a.currentTime;master.gain.setTargetAtTime(AUDIO.muted||muted?0:settings.master*.79,t,.10);amb.gain.setTargetAtTime(settings.ambience*duck,t,.12);fx.gain.setTargetAtTime(settings.effects,t,.1);vo.gain.setTargetAtTime(Math.min(1,.45+settings.effects*.75),t,.1);}}
 AUDIO.onChange(volume);
 /* persistent loops */
 let tb=null,radioNoise=null,radioLoop=null,heartUntil=0,radioGain,radioBand,whistle,whistleGain,breathGain,bufGain,breathFilter,breathPan,breathSrc=null,breathBuf=null,heartNext=0,heartRate=0,breathPhase=0;
 function unlock(){
  if(!a){
   try{a=new AudioContext();}catch{return;}
   noise=a.createBuffer(1,a.sampleRate*3,a.sampleRate);const b=noise.getChannelData(0);let n=0;
   for(let i=0;i<b.length;i++){const white=Math.random()*2-1;n=(n+.023*white)/1.023;b[i]=white*.69+n*3.9;}
   master=a.createGain();amb=a.createGain();fx=a.createGain();vo=a.createGain();amb.connect(master);fx.connect(master);vo.connect(master);
   /* a gentle limiter so stacked stings, screams and voices never clip */
   const lim=a.createDynamicsCompressor();lim.threshold.value=-9;lim.knee.value=6;lim.ratio.value=10;lim.attack.value=.003;lim.release.value=.22;master.connect(lim).connect(a.destination);master.gain.value=0;
   rainFilter=cut('low',.29);rainGain=a.createGain();rainGain.gain.value=0;const src=a.createBufferSource();src.buffer=noise;src.loop=true;src.connect(rainFilter).connect(rainGain).connect(amb);src.start();
   /* night life: crickets, monsoon frogs, house gecko — synthesised, scheduled a little ahead */
   nightFilter=cut('low',.4);nightFilter.frequency.value=9000;night=a.createGain();night.gain.value=0;night.connect(nightFilter).connect(amb);
   nightTimer=setInterval(nightTick,120);
   engine=a.createOscillator();engine.type='triangle';engine.frequency.value=50;engineGain=a.createGain();engineGain.gain.value=0;engine.connect(engineGain).connect(amb);engine.start();
   /* radio static + heterodyne whistle (puzzle 2) */
   radioBand=cut('band',.7);radioBand.frequency.value=1900;radioGain=a.createGain();radioGain.gain.value=0;
   radioNoise=a.createBufferSource();radioNoise.buffer=noise;radioNoise.loop=true;radioNoise.playbackRate.value=1.7;radioNoise.connect(radioBand).connect(radioGain).connect(fx);radioNoise.start();
   whistle=a.createOscillator();whistle.type='sine';whistle.frequency.value=900;whistleGain=a.createGain();whistleGain.gain.value=0;whistle.connect(whistleGain).connect(fx);whistle.start();
   /* the Watcher's breathing: noise through a moving band-pass, gain shaped per breath, panned to her side */
   breathFilter=cut('band',1.3);breathFilter.frequency.value=900;breathGain=a.createGain();breathGain.gain.value=0;
   breathPan=a.createStereoPanner?a.createStereoPanner():a.createGain();
   const bs=a.createBufferSource();bs.buffer=noise;bs.loop=true;bs.connect(breathFilter).connect(breathGain).connect(breathPan).connect(fx);bs.start();bufGain=a.createGain();bufGain.gain.value=0;bufGain.connect(breathPan);
   tb=a.createGain();tb.connect(fx);
   decodeAll();
  }
  if(a.state==='suspended')void a.resume().catch(()=>{});volume();
 }
 const NIGHT={out:[1,9000],park:[.6,2400],drive:[.4,2000],inside:[.4,2200],storm:[.1,1600],dark:[.05,1400],roof:[.2,5000],quiet:[0,600]};
 function pan(x){const p=a.createStereoPanner?a.createStereoPanner():null;if(p){p.pan.value=x;p.connect(night);return p;}return night;}
 function cricket(at,f,v,x){const o=a.createOscillator(),g=a.createGain();o.type='sine';o.frequency.value=f;o.connect(g).connect(pan(x));g.gain.setValueAtTime(0,at);
  const n=3+Math.floor(Math.random()*2);for(let i=0;i<n;i++){const t=at+i*.034;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(v,t+.007);g.gain.linearRampToValueAtTime(0,t+.026);}
  o.start(at);o.stop(at+n*.034+.03);}
 function frog(at,f,v,x){const o=a.createOscillator(),g=a.createGain(),lp=cut('low',2);lp.frequency.value=f*3;o.type='sawtooth';o.frequency.setValueAtTime(f,at);o.frequency.linearRampToValueAtTime(f*.82,at+.26);
  const am=a.createOscillator(),ag=a.createGain();am.frequency.value=18+Math.random()*8;ag.gain.value=v*.5;am.connect(ag).connect(g.gain);
  o.connect(lp).connect(g).connect(pan(x));g.gain.setValueAtTime(0,at);g.gain.linearRampToValueAtTime(v*.5,at+.03);g.gain.linearRampToValueAtTime(0,at+.28);
  o.start(at);am.start(at);o.stop(at+.3);am.stop(at+.3);}
 function gecko(at,v){const n=5+Math.floor(Math.random()*4);let t=at;for(let i=0;i<n;i++){tone(2350,1700,.035,v,t-a.currentTime,'square',night);t+=.11+i*.018;}}
 function nightTick(){if(!a||a.state!=='running')return;const now=a.currentTime,ahead=now+.3;
  for(const [k,f,pn] of [['c1',4300,-.6],['c2',4750,.45],['c3',5100,.05],['c4',4520,.85]]){
   nextAt[k]=Math.max(nextAt[k]||0,now);while(nextAt[k]<ahead){cricket(nextAt[k],f+Math.random()*60,.09+.05*Math.random(),pn);nextAt[k]+=.42+Math.random()*.5+(Math.random()<.12?2.5*Math.random():0);}}
  nextAt.f=Math.max(nextAt.f||now+2,now);if(nextAt.f<ahead){const x=Math.random()*1.6-.8,f=180+Math.random()*140,n=2+Math.floor(Math.random()*4);for(let i=0;i<n;i++)frog(nextAt.f+i*(.33+Math.random()*.08),f,.13+.06*Math.random(),x);nextAt.f+=4+Math.random()*7;}
  nextAt.g=Math.max(nextAt.g||now+9,now);if(nextAt.g<ahead){if(mode==='inside')gecko(nextAt.g,.07);nextAt.g+=14+Math.random()*16;}}
 function bed(m,t){if(!a)return;mode=m;const time=a.currentTime,[nv,nf]=NIGHT[m]||NIGHT.quiet;night.gain.setTargetAtTime(nv,time,m==='quiet'?.05:.6);nightFilter.frequency.setTargetAtTime(nf,time,.3);rainGain.gain.setTargetAtTime(({drive:.25,inside:.105,storm:.2,dark:.24,roof:.62,out:.40,quiet:.0,park:.27})[m]||0,time,.165);rainFilter.frequency.setTargetAtTime(m==='drive'||m==='park'?850:m==='inside'?440:m==='storm'||m==='dark'?560:m==='roof'?3600:2900,time,.24);engineGain.gain.setTargetAtTime(m==='drive'?.078:m==='park'?.033:0,time,.22);engine.frequency.setTargetAtTime(39+(m==='drive'?11+3*Math.sin(t*1.19):0),time,.1);
  if(m==='quiet')hush();}
 /* ---------- positional helpers ---------- */
 /** relative placement of a world point: pan -1..1, behind 0..1, distance */
 function rel(x,z){const dx=x-lx,dz=z-lz,d=Math.hypot(dx,dz)||1e-3,fx_=-Math.sin(lyaw),fz=-Math.cos(lyaw),rx=Math.cos(lyaw),rz=-Math.sin(lyaw);
  return {pan:Math.max(-1,Math.min(1,(dx*rx+dz*rz)/d)),behind:Math.max(0,-(dx*fx_+dz*fz)/d),d};}
 /** a node chain for one sound at a world point (or a fixed pan): gain → (low-pass when behind) → panner → out */
 function at(o,out=tb){
  if(!o)return out;
  let p=o.pan??0,behind=o.behind??0,g=o.gain??1;
  if(o.x!==undefined){const r=rel(o.x,o.z);p=r.pan;behind=r.behind;g*=1/(1+Math.max(0,r.d-1)*(o.falloff??.32));}
  const gn=a.createGain();gn.gain.value=g;let tail=gn;
  if(behind>.25){const lp=cut('low',.6);lp.frequency.value=5200-3600*behind;tail.connect(lp);tail=lp;}
  if(a.createStereoPanner){const pn=a.createStereoPanner();pn.pan.value=p;tail.connect(pn);tail=pn;}
  tail.connect(out);return gn;
 }
 /* recorded sfx may use more descriptive ids than the procedural names: accept the obvious ones */
 const ALIAS={crow:['crow_burst','crow_caw'],slam:['door_slam','front_door_slam','slam_door'],creak:['door_creak','floor_creak'],wallknock:['wall_knock','knock_wall'],above:['footsteps_above','steps_above'],
  giggle:['child_giggle'],dust:['ceiling_dust','dust_puff'],gutter:['lantern_gutter'],
  lockrattle:['lock_rattle'],lockopen:['lock_open'],wheel:['lock_wheel','wheel_click'],sting:['jumpscare_sting','scare_sting'],scream:['watcher_scream'],
  unlock:['chain_unlock','padlock_unlock'],chain:['chain_rattle'],radio_on:['radio_static','static_burst'],key:['key_drop','key_pickup'],runner:['footsteps_run','running_steps'],pass:['watcher_pass'],coldbreath:['cold_breath'],frontopen:['door_open'],gate:['gate_creak','gate_open']};
 function has(name){if(samples.has(name))return true;if(ALIAS[name])for(const n of ALIAS[name])if(samples.has(n))return true;return false;}
 function sample(name,o,out=tb,rate=1){usedNames.add('sample:'+name);let buf=samples.get(name);if(!buf&&ALIAS[name])for(const n of ALIAS[name])if((buf=samples.get(n)))break;if(!buf)return false;const s=a.createBufferSource();s.buffer=buf;s.playbackRate.value=rate;const g=a.createGain();s.connect(g).connect(at(o,out));s.start();last={src:s,g};return true;}
 let last=null;
 /** play a recorded sound and get a handle to fade it out ({stop(fade)}), or null when only the procedural one exists */
 function handle(name,o){last=null;if(!a)return null;
  const fb=FOLEY[name]&&foley(name);if(fb){const src=a.createBufferSource();src.buffer=fb;src.loop=!!(o&&o.loop);const g=a.createGain();src.connect(g).connect(at(o,tb));src.start();last={src,g};}else if(!sample(name,o))return null;const h=last;return {stop(f=.3){try{const t=a.currentTime;h.g.gain.setTargetAtTime(0,t,f/3);h.src.stop(t+f+.05);}catch(e){}}};}
 function hiss(d,v,f,from=0,to=f/2,kind='low',out=fx){if(!a||!noise)return;const at_=a.currentTime+from,g=a.createGain(),s=a.createBufferSource(),filter=cut(kind,kind==='band'?.87:.55);s.buffer=noise;s.loop=true;s.connect(filter).connect(g).connect(out);filter.frequency.setValueAtTime(f,at_);filter.frequency.exponentialRampToValueAtTime(Math.max(30,to),at_+d);g.gain.setValueAtTime(.0001,at_);g.gain.exponentialRampToValueAtTime(Math.max(.0002,v),at_+Math.min(.19,d*.15));g.gain.exponentialRampToValueAtTime(.0001,at_+d);s.start(at_,Math.random()*2.2);s.stop(at_+d+.02);}
 function tone(f,end,d,v,delay=0,type='sine',out=fx){if(!a)return;const at_=a.currentTime+delay,g=a.createGain(),o=a.createOscillator();o.type=type;o.frequency.setValueAtTime(f,at_);o.frequency.exponentialRampToValueAtTime(Math.max(17,end),at_+d);o.connect(g).connect(out);g.gain.setValueAtTime(.0001,at_);g.gain.exponentialRampToValueAtTime(Math.max(.0002,v),at_+Math.min(.14,d*.12));g.gain.exponentialRampToValueAtTime(.0001,at_+d);o.start(at_);o.stop(at_+d+.02);}
 /* a breathy whispered syllable: noise through two moving formants */
 function syllable(t0,d,v,f1,f2,out){const g=a.createGain(),s=a.createBufferSource(),b1=cut('band',5),b2=cut('band',7);s.buffer=noise;s.loop=true;s.playbackRate.value=1.4;
  s.connect(b1);s.connect(b2);b1.connect(g);b2.connect(g);g.connect(out);const at_=a.currentTime+t0;
  b1.frequency.setValueAtTime(f1,at_);b1.frequency.linearRampToValueAtTime(f1*1.25,at_+d);b2.frequency.setValueAtTime(f2,at_);b2.frequency.linearRampToValueAtTime(f2*.85,at_+d);
  g.gain.setValueAtTime(.0001,at_);g.gain.exponentialRampToValueAtTime(v,at_+d*.3);g.gain.exponentialRampToValueAtTime(.0001,at_+d);s.start(at_,Math.random()*2);s.stop(at_+d+.05);}
 function bell(f,delay,v,out){for(const [m,k] of [[1,1],[2.4,.45],[3.01,.3],[4.53,.18],[.5,.5]])tone(f*m,f*m*.995,2.6/m+.4,v*k,delay,'sine',out);}
 function thump(delay,v,out=fx,f=62){tone(f,f*.6,.17,v,delay,'sine',out);hiss(.09,v*.35,300,delay,80,'low',out);}
 /** play a named sound; o = {x,z} world point or {pan,behind,gain} */
 /* v7 foley: logical name → every recorded file whose id matches (variations); picked at random, never the same twice
    in a row, with a little pitch spread. Unknown/missing → the procedural sound below. */
 /* exact ids from assets/audio/sfx (blender/vo/sfx_v7.md): logical name → [id or id prefix of numbered variants…, gain] */
 const FOLEY={
  knock_answer:[['door_knock_inside'],1],knock:[['door_knock'],1],knock2:[['door_knock_hesitant'],1],handle_front:[['door_handle_rattle'],.9],
  step_road:[['step_road_'],.42],step_gravel:[['step_gravel_'],.42],step_grass:[['step_grass_mud_'],.45],step_stone:[['step_stone_'],.42],step_wood:[['step_wood_veranda_'],.45],
  step_tile:[['step_tile_'],.38],step_floor:[['step_wood_floor_'],.42],bare_step:[['bhootni_step_'],.6],breath:[['bhootni_breath'],.8],
  wallknock:[['wall_knock','bhootni_knock_wall_'],.9],floorcreak:[['floor_creak_'],.75],creak:[['floor_creak_'],.75],cloth_rustle:[['cloth_rustle_'],.7],
  car_door:[['car_door_close'],.9],car_door_open:[['car_door_open'],.9],engine:[['car_engine_stop'],.8],chain:[['chain_rattle'],.9],unlock:[['padlock_unlock'],.95],gate:[['gate_creak'],.9],
  postbox:[['postbox_lid_open'],.9],postbox_close:[['postbox_lid_close'],.9],key:[['key_pickup'],.9],key_jingle:[['key_jingle'],.8],photo:[['photo_pickup'],.9],photo_down:[['photo_setdown'],.9],
  radio_knob:[['radio_knob'],.6],radio_power:[['radio_power_on'],.9],radio_off:[['radio_power_off'],.9],page:[['ledger_page_'],.9],wheel:[['lock_wheel','lock_wheel_2','lock_wheel_3'],.9],
  lockopen:[['lock_wheel_open'],1],lockrattle:[['lock_rattle'],1],handle:[['backroom_door_handle'],.9],room:[['backroom_door_creak'],.9],frontopen:[['door_creak'],.9],
  window:[['window_rattle_'],.8],thunder:[['thunder_'],.8],wind:[['wind_gust_'],.7],rocker:[['rocking_chair_loop'],.6],cup:[['chai_cup_clink'],.8],
  landline:[['landline_ring'],.9],rain_roof:[['car_rain_roof_loop'],.6],wipers:[['car_wiper_loop'],.5]};
 const fcache=new Map(),flast=new Map();let fsize=-1;
 function foley(name){const f=FOLEY[name];if(!f)return null;usedNames.add('foley:'+name);if(fsize!==samples.size){fcache.clear();fsize=samples.size;}
  let list=fcache.get(name);if(!list){list=[];for(const [id,b] of samples)for(const k of f[0])if(id===k||(k.endsWith('_')&&id.startsWith(k)&&/^\d+$/.test(id.slice(k.length))))list.push(b);fcache.set(name,list);}
  if(!list.length)return null;let i=Math.floor(Math.random()*list.length);if(list.length>1&&list[i]===flast.get(name))i=(i+1)%list.length;flast.set(name,list[i]);return list[i];}
 function hasFoley(name){return !!foley(name);}
 /* only the recorded sfx the v8 game can play are fetched (FOLEY groups, ALIAS ids, a few direct ones) */
 function wantedSfx(id){for(const k in FOLEY)for(const p of FOLEY[k][0])if(id===p||(p.endsWith('_')&&id.startsWith(p)&&/^\d+$/.test(id.slice(p.length))))return true;
  for(const k in ALIAS)if(ALIAS[k].includes(id))return true;return ['radio_static_loop','heartbeat'].includes(id);}
 /** a positional loop (rocking chair, chai steam, car rain/wipers): set(level,x,z) every frame, stop() to end; null if not recorded */
 function loop(name){if(!a)return null;const b=foley(name);if(!b)return null;const src=a.createBufferSource();src.buffer=b;src.loop=true;src.loopStart=.03;src.loopEnd=Math.max(.06,b.duration-.03);
  const g=a.createGain();g.gain.value=0;const pn=a.createStereoPanner?a.createStereoPanner():null,lp=cut('low',.6);lp.frequency.value=12000;src.connect(g).connect(lp);(pn?lp.connect(pn):lp).connect(tb2());src.start(0,Math.random()*b.duration*.8);
  const base=FOLEY[name][1];let dead=false;
  return {set(level,x,z){if(dead)return;const t=a.currentTime;let v=level*base,p=0,beh=0;if(x!==undefined){const r=rel(x,z);p=r.pan;beh=r.behind;v*=1/(1+Math.max(0,r.d-1)*.35);}
    g.gain.setTargetAtTime(v,t,.12);if(pn)pn.pan.setTargetAtTime(p,t,.1);lp.frequency.setTargetAtTime(beh>.25?5200-3600*beh:12000,t,.1);},
   stop(f=.3){if(dead)return;dead=true;const t=a.currentTime;g.gain.setTargetAtTime(0,t,f/3);try{src.stop(t+f+.1);}catch(e){}}};}
 const tb2=()=>fx;
 function play(name,o){if(!a)return;
 {const fb=FOLEY[name]&&foley(name);if(fb){const src=a.createBufferSource();src.buffer=fb;src.playbackRate.value=(o&&o.rate)||(.93+Math.random()*.14);const g=a.createGain();g.gain.value=((o&&o.vol)??1)*FOLEY[name][1];src.connect(g).connect(at(o,tb));src.start();return;}}
 if(sample(name,o))return;
 /* procedural stand-ins for the v7 foley names */
 const FALL={knock2:'knock',knock_answer:'knockin',step_road:'rainstep',step_gravel:'rainstep',step_grass:'rainstep',step_stone:'rainstep',step_wood:'step',step_tile:'step',dad_step:'dadstep',
  bare_step:'barestep',car_door:'exit',engine:'exit',postbox:'lid',page:'note',handle:'lockopen',cloth:'window',window:'window',wind:'windgust',breath:'coldbreath',rocker:'rockcreak',cup:'cupclink',landline:'ringinside',floorcreak:'creak',radio_knob:'wheel',radio_power:'radio_off',photo:'photo',step_floor:'step',cloth_rustle:'window',car_door_open:'exit',postbox_close:'lid',key_jingle:'key',photo_down:'photo',stir:'cupclink',handle_front:'lockrattle',door_slam_far:'door_slam_far'};
 if(FALL[name]&&FALL[name]!==name){if(sample(FALL[name],o))return;name=FALL[name];}
 const out=o?at(o):tb;
 switch(name){
 case 'tap': tone(280,159,.071,.041);break;
 case 'thunder': hiss(1.86,.78,207,0,51,'low',amb);hiss(.38,.25,916,.04,161,'low',amb);tone(59,33,1.51,.145,.09,'sine',amb);break;
 case 'rainstep': hiss(.202,.30,2600,0,440,'band');tone(96,40,.14,.095);break;
 case 'step': hiss(.139,.23,431,0,96);tone(117,56,.118,.13);hiss(.09,.061,1380,.018,750,'band');break;
 case 'wiper': hiss(.23,.10,1090,0,395,'band',amb);break;
 case 'exit': hiss(.32,.37,680,0,148);tone(118,44,.27,.22);break;
 case 'gate': hiss(.51,.32,990,0,348,'band',out);tone(408,368,.25,.075,0,'sine',out);tone(611,288,.19,.074,.11,'triangle',out);break;
 case 'chain': for(const t of [0,.07,.15,.26,.33])tone(1900+Math.random()*900,1500,.09,.05,t,'triangle',out);hiss(.4,.12,3200,0,1800,'band',out);break;
 case 'unlock': tone(1300,1200,.05,.09,0,'square',out);tone(700,500,.08,.08,.06,'triangle',out);for(const t of [.25,.31,.4,.52,.6])tone(1700+Math.random()*800,1300,.1,.06,t,'triangle',out);hiss(.5,.18,2400,.22,900,'band',out);thump(.62,.12,out,140);break;
 case 'key': for(const t of [0,.09,.2])tone(2600+Math.random()*400,2400,.12,.05,t,'triangle',out);break;
 case 'crow': /* wings + caw, right at the box */
  for(let i=0;i<9;i++)hiss(.07,.34-.02*i,1500,i*.085,500,'low',out);
  for(const t of [.05,.34]){tone(560,360,.24,.16,t,'sawtooth',out);tone(1150,760,.2,.05,t,'square',out);}hiss(.3,.25,2800,.02,900,'band',out);
  tone(150,40,.5,.2,0,'sine',out);break;
 case 'ring': for(const t of [0,.24,1.69,1.93]){tone(416,408,.19,.064,t,'sine',out);tone(481,475,.19,.038,t,'sine',out);}break;
 case 'ringinside': { /* an old phone bell, muffled behind the door */
  const lp=cut('low',.7);lp.frequency.value=900;lp.connect(out);
  for(let i=0;i<14;i++){const t=i*.045+(i>=7?.38:0);tone(880,870,.04,.06,t,'square',lp);tone(1320,1300,.04,.03,t,'square',lp);}break;}
 case 'knock': for(const t of [0,.23,.47]){hiss(.17,.33,495,t,190);tone(147,66,.145,.19,t);}break;
 case 'frontopen': case 'room': tone(88,152,.48,.12,0,'triangle',out);tone(205,104,.92,.081,.14,'triangle',out);hiss(1.07,.22,500,.02,176,'band',out);break;
 case 'creak': {const o2=a.createOscillator(),g=a.createGain(),bp=cut('band',7);o2.type='sawtooth';const t=a.currentTime;o2.frequency.setValueAtTime(70,t);
  for(let i=1;i<9;i++)o2.frequency.linearRampToValueAtTime(55+Math.random()*45,t+i*.16);bp.frequency.value=720;o2.connect(bp).connect(g).connect(out);
  g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.22,t+.2);g.gain.exponentialRampToValueAtTime(.0001,t+1.45);o2.start(t);o2.stop(t+1.5);break;}
 case 'slam': hiss(1.3,.95,900,0,70,'low',out);tone(58,28,.7,.55,0,'sine',out);hiss(.25,.4,2600,0,600,'band',out);for(const t of [.12,.2,.31])tone(2100,1600,.06,.04,t,'triangle',out);break;
 case 'wallknock': {const lp=cut('low',.7);lp.frequency.value=260;lp.connect(out);for(const t of [0,.52,1.04])thump(t,.32,lp,90);break;}
 case 'above': {/* footsteps crossing the ceiling */const lp=cut('low',.7);lp.frequency.value=320;lp.connect(tb);
  for(let i=0;i<7;i++){const p=a.createStereoPanner?a.createStereoPanner():a.createGain();if(p.pan)p.pan.value=-.7+i*.23;p.connect(lp);thump(i*.58,.3,p,70);}
  play('creak',{pan:.2,gain:.4});break;}
 case 'giggle': {const lp=cut('low',.7);lp.frequency.value=2400;lp.connect(out);
  for(let i=0;i<5;i++){tone(1050-i*40,880-i*40,.11,.06-.007*i,i*.15,'triangle',lp);syllable(i*.15,.1,.05,1600,2900,lp);}break;}
 case 'whisper': /* "be-ta…" */ syllable(0,.24,.32,900,2300,out);syllable(.27,.5,.26,700,1900,out);break;
 case 'clock': for(let i=0;i<13;i++)bell(196,i*1.15,.07,out);break;
 case 'gutter': for(let i=0;i<6;i++)hiss(.12,.08,700,i*.13+Math.random()*.05,300,'band',out);break;
 case 'dust': hiss(1.6,.06,4000,0,1200,'band',out);play('creak',{pan:0,gain:.35});break;
 case 'runner': for(let i=0;i<4;i++)thump(i*.09,.16,out,95);hiss(.35,.08,1600,0,600,'band',out);break;
 case 'photo': case 'note': hiss(.33,.23,1450,0,410,'band');tone(262,193,.16,.07);break;
 case 'window': hiss(.59,.15,1490,0,450,'band');break;
 case 'radio': hiss(.89,.37,1280,0,690,'band',out);tone(668,110,.31,.079,.11,'triangle',out);hiss(.27,.21,1980,.96,370,'band',out);break;
 case 'radio_on': hiss(.8,.35,2000,0,1400,'band',out);tone(900,1400,.4,.05,0,'sine',out);break;
 case 'radio_off': tone(120,60,.05,.12,0,'square',out);break;
 case 'hum': {/* a child humming a lullaby through the car radio (fallback for car_radio_hum) */
  const bp=cut('band',1.2);bp.frequency.value=1200;bp.connect(out);const notes=[523,587,523,440,392,440,523,0,523,587,659,587,523];
  notes.forEach((f,i)=>{if(f){tone(f,f*.99,.36,.07,.2+i*.34,'triangle',bp);}});hiss(4.8,.05,2200,0,1800,'band',bp);break;}
 case 'lockrattle': for(const t of [0,.06,.13,.2,.27])tone(1500+Math.random()*900,1100,.07,.07,t,'triangle',out);thump(.02,.1,out,180);hiss(.35,.12,3000,0,1500,'band',out);break;
 case 'wheel': tone(2300,2100,.03,.14,0,'triangle',out);hiss(.04,.08,4200,0,2500,'band',out);break;
 case 'lockopen': tone(1500,1400,.05,.1,0,'square',out);thump(.04,.18,out,160);tone(800,600,.18,.06,.1,'triangle',out);break;
 case 'sting': for(const f of [220,233,311,466,494])tone(f*1.01,f*.92,1.1,.09,0,'sawtooth',out);hiss(.6,.5,3200,0,700,'band',out);tone(55,30,.9,.4,0,'sine',out);break;
 case 'scream': {const o2=a.createOscillator(),g=a.createGain(),bp=cut('band',2.2),t=a.currentTime;o2.type='sawtooth';o2.frequency.setValueAtTime(700,t);o2.frequency.linearRampToValueAtTime(1350,t+.25);o2.frequency.linearRampToValueAtTime(900,t+1.1);
  const vib=a.createOscillator(),vg=a.createGain();vib.frequency.value=11;vg.gain.value=60;vib.connect(vg).connect(o2.frequency);bp.frequency.value=2100;o2.connect(bp).connect(g).connect(out);
  g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.45,t+.05);g.gain.exponentialRampToValueAtTime(.0001,t+1.2);o2.start(t);vib.start(t);o2.stop(t+1.25);vib.stop(t+1.25);
  hiss(1.1,.55,3500,0,900,'band',out);play('sting',{gain:.9});break;}
 case 'pass': {/* she walks past while your eyes are closed: wet steps left → right, whispers, a cold breath at the close point */
  for(let i=0;i<7;i++){const p=a.createStereoPanner?a.createStereoPanner():a.createGain();if(p.pan)p.pan.value=-.9+i*.3;p.connect(tb);const g=1-Math.abs(i-3.5)/5;hiss(.16,.22*g,1100,i*.5,250,'band',p);thump(i*.5,.12*g,p,85);}
  for(let i=0;i<8;i++){const p=a.createStereoPanner?a.createStereoPanner():a.createGain();if(p.pan)p.pan.value=-.8+i*.22;p.connect(tb);syllable(.2+i*.4,.3,.07+.05*(1-Math.abs(i-4)/4),800+Math.random()*500,2100+Math.random()*600,p);}
  hiss(1.0,.32,700,1.55,200,'low',tb);break;}
 case 'coldbreath': hiss(1.0,.32,700,0,200,'low',out);break;
 case 'snuff': hiss(.5,.18,1200,0,300,'band',out);tone(180,90,.4,.05,0,'sine',out);break;
 case 'reveal': hiss(.68,.56,1450,0,260,'band');tone(71,38,1.56,.28,.24);tone(208,151,.79,.085,1.05,'triangle');tone(71,34,.39,.24,2.2);tone(70,37,.41,.30,2.66);hiss(1.3,.32,445,2.65,74);break;
 case 'end': tone(65,36,.81,.16);break;
 case 'knockin': {const lp=cut('low',.7);lp.frequency.value=380;lp.connect(out);for(const t of [0,.31,.62])thump(t,.3,lp,110);break;}
 case 'dadstep': hiss(.16,.16,900,0,200,'band',out);tone(100,50,.12,.08,0,'sine',out);break;
 case 'barestep': hiss(.12,.1,700,0,250,'band',out);tone(80,45,.1,.06,0,'sine',out);break;
 case 'lid': tone(900,700,.12,.08,0,'triangle',out);tone(260,180,.2,.12,.06,'square',out);hiss(.2,.12,2600,0,900,'band',out);break;
 case 'windgust': hiss(2.6,.28,500,0,180,'band',amb);break;
 case 'rockcreak': {const o2=a.createOscillator(),g=a.createGain(),bp=cut('band',8);o2.type='sawtooth';const t=a.currentTime;o2.frequency.setValueAtTime(95,t);o2.frequency.linearRampToValueAtTime(70,t+.5);bp.frequency.value=900;o2.connect(bp).connect(g).connect(out);g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(.14,t+.12);g.gain.exponentialRampToValueAtTime(.0001,t+.6);o2.start(t);o2.stop(t+.65);break;}
 case 'stepabove': {const lp=cut('low',.7);lp.frequency.value=260;lp.connect(out);thump(0,.22,lp,68);break;}
 case 'creakabove': {const lp=cut('low',.7);lp.frequency.value=700;lp.connect(out);play('creak',{pan:0,gain:.35});break;}
 case 'heartbeat_one': thump(0,.18,tb,55);thump(.16,.12,tb,48);break;
 case 'cupclink': tone(2900,2850,.25,.06,0,'sine',out);tone(4100,4000,.18,.03,0,'sine',out);break;
 case 'over': tone(55,27,2.2,.25);hiss(2.2,.2,500,0,60);break;
 /* ---- v8 ---- */
 case 'sting_big': {/* the big one: a screech cluster, a sub drop and a noise slam (after silence) */
  for(const f of [233,247,349,370,523,554,740])tone(f*1.02,f*.86,1.4,.075,0,'sawtooth',out);hiss(.9,.7,4200,0,600,'band',out);tone(48,22,1.4,.6,0,'sine',out);
  {const o2=a.createOscillator(),g=a.createGain(),bp=cut('band',3),t0=a.currentTime;o2.type='sawtooth';o2.frequency.setValueAtTime(900,t0);o2.frequency.exponentialRampToValueAtTime(2400,t0+.35);bp.frequency.value=2600;o2.connect(bp).connect(g).connect(out);g.gain.setValueAtTime(.0001,t0);g.gain.exponentialRampToValueAtTime(.28,t0+.03);g.gain.exponentialRampToValueAtTime(.0001,t0+.9);o2.start(t0);o2.stop(t0+.95);}break;}
 case 'click': tone(1800,1200,.02,.25,0,'square',out);thump(.01,.35,out,120);break;
 case 'pressure': tone(41,39,7,.16,0,'sine',out);tone(62,60,6,.05,.4,'sine',out);hiss(6,.03,180,0,120,'low',out);break;
 case 'blowout': hiss(.25,.6,5000,0,1200,'band',out);tone(120,60,.5,.3,0,'square',out);for(const t of [.05,.12,.3])tone(3000,800,.05,.12,t,'square',out);thump(.02,.4,out,80);break;
 case 'hum_mains': tone(100,100,1.6,.05,0,'sawtooth',out);tone(50,50,1.6,.06,0,'sine',out);break;
 case 'lighter': for(const t of [0,.18])tone(4200,2600,.03,.08,t,'square',out);hiss(.5,.12,2200,.2,900,'band',out);break;
 case 'touch': hiss(1.2,.09,1800,0,900,'band',out);hiss(.8,.05,700,.3,300,'low',out);break;
 case 'gasp': hiss(.55,.3,1500,0,500,'band',out);tone(520,300,.4,.04,0,'triangle',out);break;
 case 'hiss_back': hiss(.5,.35,2600,0,1800,'band',out);syllable(0,.45,.2,1800,3200,out);break;
 case 'scratch': for(let i=0;i<6;i++)hiss(.06,.12,3400,i*.07+Math.random()*.03,1800,'band',out);break;
 case 'snap': tone(900,200,.04,.35,0,'square',out);hiss(.05,.4,3000,0,1500,'band',out);tone(1300,300,.03,.25,.09,'square',out);break;
 case 'alarm': for(let i=0;i<8;i++)tone(2050,2050,.09,.09,i*.18,'square',out);break;
 case 'ringtone': {/* a 2016 phone ringtone, tinny, from somewhere else in the house */const lp=cut('low',.7);lp.frequency.value=1400;lp.connect(out);
  const N=[784,988,1175,988,784,659,784,988];for(let r=0;r<2;r++)N.forEach((f,i)=>tone(f,f,.16,.07,r*1.9+i*.2,'square',lp));break;}
 case 'fuse_in': thump(0,.3,out,180);tone(1400,1200,.04,.1,.02,'square',out);break;
 case 'drip': tone(1800,600,.08,.05,0,'sine',out);break;
 case 'laugh_all': for(let i=0;i<6;i++){syllable(i*.22,.18,.09,700+Math.random()*300,1800+Math.random()*500,out);tone(260+Math.random()*80,200,.15,.03,i*.22,'triangle',out);}break;
 case 'boo': syllable(0,.4,.35,500,1400,out);thump(0,.25,out,90);break;
 case 'static_burst': hiss(1.2,.4,3000,0,2600,'band',out);break;
 case 'door_slam_far': {const lp=cut('low',.7);lp.frequency.value=900;lp.connect(out);hiss(.6,.7,700,0,60,'low',lp);tone(60,30,.5,.45,0,'sine',lp);break;}
 }}
 /* ---------- loops (call every frame; only AudioParam ramps, no allocations) ---------- */
 function radio(level,clear){if(!a)return;const t=a.currentTime;
  /* the recorded static loop replaces the synthetic hiss once it is decoded */
  if(!radioLoop&&level>0&&samples.has('radio_static_loop')){radioLoop=a.createBufferSource();radioLoop.buffer=samples.get('radio_static_loop');radioLoop.loop=true;radioLoop.connect(radioGain);radioLoop.start();try{radioNoise.disconnect();}catch(e){}}radioGain.gain.setTargetAtTime(1.0*level*(1-.92*clear),t,.06);radioBand.frequency.setTargetAtTime(1500+900*clear,t,.1);
  whistleGain.gain.setTargetAtTime(level*.08*(clear>.05&&clear<.97?1:0),t,.06);whistle.frequency.setTargetAtTime(220+2600*(1-clear),t,.05);}
 /** breathing at a world point (level 0 = silent); buf = a recorded loop (watcher_breath) when the voice pack ships one */
 function breath(level,x,z,buf){if(!a)return;const t=a.currentTime;
  if(buf&&buf!==breathBuf){if(breathSrc){try{breathSrc.stop();}catch(e){}}breathBuf=buf;breathSrc=a.createBufferSource();breathSrc.buffer=buf;breathSrc.loop=true;breathSrc.connect(bufGain);breathSrc.start();}
  const r=rel(x,z);if(breathPan.pan)breathPan.pan.setTargetAtTime(r.pan,t,.08);
  const near=1/(1+Math.max(0,r.d-1)*.25);
  if(breathBuf){breathGain.gain.setTargetAtTime(0,t,.05);bufGain.gain.setTargetAtTime(level*near*1.8,t,.08);return;}
  /* ragged procedural breath: ~2.4 s cycle (inhale .9, exhale 1.3), a wet rattle on the exhale */
  breathPhase=(t%2.4)/2.4;const inh=breathPhase<.38,k=inh?Math.sin(breathPhase/.38*Math.PI):Math.sin((breathPhase-.38)/.62*Math.PI);
  breathGain.gain.setTargetAtTime(level*near*(inh?.20:.32)*k*(1+.35*Math.sin(t*41)),t,.03);breathFilter.frequency.setTargetAtTime(inh?1300:750,t,.1);}
 /** heartbeat: rate in beats per minute (0 = off) */
 function heart(rate,v=.5){if(!a)return;const now=a.currentTime;
  /* a recorded heartbeat (if shipped) plays once when the beat starts; the synthetic one carries on after it */
  if(rate&&!heartRate&&samples.has('heartbeat')){const b=samples.get('heartbeat');sample('heartbeat',{gain:.55*v+.2});heartUntil=now+b.duration-.2;}
  heartRate=rate;if(!rate){heartNext=0;return;}if(now<heartUntil){heartNext=heartUntil;return;}if(heartNext<now)heartNext=now+.05;
  while(heartNext<now+.15){const d=heartNext-now;thump(d,.19*v,tb,55);thump(d+.13,.13*v,tb,48);heartNext+=60/rate;}}
 function hush(){if(!a)return;const t=a.currentTime;
  /* every scheduled one-shot (procedural pass-by, heartbeat thumps, recorded scare sfx) dies with the old transient bus */
  try{tb.gain.setTargetAtTime(0,t,.02);const old=tb;setTimeout(()=>{try{old.disconnect();}catch(e){}},120);}catch(e){}tb=a.createGain();tb.connect(fx);radioGain.gain.setTargetAtTime(0,t,.05);whistleGain.gain.setTargetAtTime(0,t,.05);breathGain.gain.setTargetAtTime(0,t,.05);bufGain.gain.setTargetAtTime(0,t,.05);heartRate=0;heartNext=0;
  if(breathSrc){try{breathSrc.stop();}catch(e){}breathSrc=null;breathBuf=null;}}
 return {unlock,bed,play,volume,has,handle,hasFoley,loop,suspend(){if(a&&a.state==='running')void a.suspend().catch(()=>{});},get tBus(){return tb;},radio,breath,heart,hush,at,rel,
  quiet(v){muted=v;volume();},
  listen(x,z,yaw){lx=x;lz=z;lyaw=yaw;},
  duck(v){if(v!==duck){duck=v;volume();}},
  /** the silence before a stinger: ambience and effects drop to almost nothing for sec, then come back */
  silence(sec){if(!a)return;const t0=a.currentTime;amb.gain.cancelScheduledValues(t0);amb.gain.setTargetAtTime(.02,t0,.15);fx.gain.setTargetAtTime(settings.effects*.12,t0,.15);
   clearTimeout(silT);silT=setTimeout(()=>{volume();},sec*1000);},
  get used(){return [...usedNames];},wantedSfx:id=>wantedSfx(id),get ctx(){return a;},get samples(){return samples.size;},get voBus(){return vo;},get fxBus(){return fx;}};
}
