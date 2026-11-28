/* Voice lines (STORY.md §6). Loads assets/audio/vo/index.json when the voice pack ships; otherwise every line still
   shows its subtitle (from the script below) and the game times it from the text length.
   play(id,{x,z}) → seconds the line lasts (game time). Voices go through the vo bus (master + effects volume, mute),
   duck the ambience while speaking and expose amp() (0..1) for lip-sync. */
import { readIndex } from './sound.js';
const BASE=new URL('assets/audio/vo/',document.baseURI);
/** the script (fallback subtitles + speakers); sound-only lines have a parenthesised description and show no subtitle */
export const SCRIPT={
 car_mum_1:['MUM','Is this still the right road? We haven’t passed a house in miles.'],
 car_dad_1:['DAD','One more bend. See that light? That’s Alka’s place.'],
 car_mum_2:['MUM','She didn’t answer my calls all week, you know.'],
 car_dad_2:['DAD','She’s old, she forgets her phone. Don’t start, please.'],
 car_radio_hum:['CHILD','(humming a lullaby, 5 s)'],
 car_dad_3:['DAD','Must be the storm.'],
 park_dad:['DAD','We’re here. Alka said to meet her at the door. Come with me.'],
 you_exit:['YOU','The rain is warmer than the air in the car.'],
 gate_dad:['DAD','It’s locked. Alka keeps a spare key in the post box, on the pillar.'],
 you_crow:['YOU','Bloody crow… my heart.'],
 gate_open_dad:['DAD','Good. Over here, beta. Stay under the roof.'],
 call_dad:['DAD','Come on, Alka. Pick up.'],
 you_ring_inside:['YOU','Can you hear that? It’s ringing… inside.'],
 noanswer_dad:['DAD','No answer. Knock, will you? I’ll try her again.'],
 knock_you:['YOU','Three knocks. Then something brushed against the other side.'],
 door_alka:['ALKA','You’re late.'],
 foyer_dad:['DAD','I’ll wait by the car, beta. Find her. And come straight back.'],
 slam_you:['YOU','No, no, no… the door.'],
 photo_you:['YOU','That’s Aunt Alka. But the child beside her… is wearing what I’m wearing now.'],
 radio_static_dad:['DAD','Alka? It’s us. We’re at the farmhouse.'],
 radio_whisper:['ALKA','Don’t open the back room… it remembers the year we came.'],
 ledger_you:['YOU','Sixteen May, twenty sixteen. “The back room is locked. The code is the year this house was born.”'],
 name_whisper:['ALKA','Beta…'],
 lock_wrong:['YOU','Wrong… think. Where did I see a year?'],
 lock_open_you:['YOU','It opened.'],
 mum_call:['MUM','Beta… come here…'],
 room_you:['YOU','Mum? …Mum’s in the car.'],
 window_you:['YOU','I can still see the headlights. There’s nobody in the car.'],
 note_alka:['ALKA','If you come back after dark, don’t let it see you in the glass.'],
 late_behind:['ALKA','You’re late.'],
 watcher_breath:['WATCHER','(wet, ragged breathing, 4 s)'],
 watcher_pass:['WATCHER','(whispering nonsense as she walks past, 4 s)'],
 watcher_scream:['WATCHER','(jumpscare scream, 1.2 s)'],
 child_giggle:['CHILD','(giggle, 1.5 s)'],
 gameover_alka:['ALKA','She found you.'],
};
const SOUND_ONLY_LEN={car_radio_hum:4.6,watcher_breath:4,watcher_pass:4,watcher_scream:1.2,child_giggle:1.5};
export function makeVO(audio,{onLine}={}){
 let index=new Map(),ready=false;
 const raw=new Map(),bufs=new Map(),pending=new Map();
 let analyser=null,data=null,sm=0,cur=null,curUntil=0,fakeUntil=0,duckTimer=0;
 const loaded=(async()=>{try{const r=await fetch(new URL('index.json',BASE));if(r.ok){index=readIndex(await r.json());console.info('[vo] index',index.size,'lines');}}catch(e){/* no voice pack yet */}ready=true;})();
 function entry(id){const e=index.get(id),sc=SCRIPT[id]||['',''];
  const speaker=String((e&&e.speaker)||sc[0]||''),text=String((e&&(e.text??e.line))??sc[1]??'');return {e,speaker,text};}
 function fetchRaw(id){const {e}=entry(id);if(!e||bufs.has(id)||raw.has(id)||pending.has(id))return;
  pending.set(id,fetch(new URL(e.file,BASE)).then(r=>r.ok?r.arrayBuffer():null).then(b=>{pending.delete(id);if(b){raw.set(id,b);decode();}}).catch(()=>pending.delete(id)));}
 function decode(){const a=audio.ctx;if(!a)return;for(const [id,b] of raw){raw.delete(id);a.decodeAudioData(b).then(buf=>bufs.set(id,buf)).catch(e=>console.warn('[vo] decode failed',id,String(e)));}}
 /** start fetching these lines now (decoded once audio is unlocked) */
 async function prefetch(ids){await loaded;for(const id of ids)fetchRaw(id);}
 /** wait (max ms) until the given lines are decoded (or known missing): used before the drive so its timeline is exact */
 async function ready_(ids,ms=4000){await loaded;prefetch(ids);const t0=performance.now();
  while(performance.now()-t0<ms){decode();if(ids.every(id=>bufs.has(id)||!index.has(id)||(!pending.has(id)&&!raw.has(id)&&!index.has(id))))break;
   if(ids.every(id=>bufs.has(id)||!index.has(id)))break;await new Promise(r=>setTimeout(r,60));}}
 /** how long a line lasts (seconds): the recording, the index's duration, or an estimate from the text */
 function length(id){const b=bufs.get(id);if(b)return b.duration;const {e,text}=entry(id);const d=e&&(+e.duration||+e.dur);if(d)return d;
  if(SOUND_ONLY_LEN[id])return SOUND_ONLY_LEN[id];return Math.max(1.1,.45+text.length/17);}
 const silent=id=>{const t=entry(id).text.trim();return !t||/^\(.*\)$/.test(t)||!!SOUND_ONLY_LEN[id];};
 /* lines whose recording opens with a reverse swell: the words start this much later */
 const LEAD={door_alka:.5,late_behind:.5};
 function play(id,o={}){
  const {speaker,text}=entry(id),dur=length(id),a=audio.ctx,buf=bufs.get(id);
  const lead=LEAD[id]||0;
  if(!silent(id)&&onLine)onLine(speaker,text,dur+.35-lead,id,lead);
  if(!bufs.has(id))fetchRaw(id);
  if(a&&buf){
   if(!analyser){analyser=a.createAnalyser();analyser.fftSize=256;data=new Float32Array(analyser.fftSize);}
   const src=a.createBufferSource();src.buffer=buf;const g=a.createGain();g.gain.value=o.gain??1;src.connect(g);
   /* pre-panned stereo recordings (whispers, ghost lines) keep their own image: distance only, no extra pan */
   const ent=index.get(id),stereo=!!(ent&&ent.stereo);
   const node=stereo?(o.x!==undefined?audio.at({gain:audio.rel(o.x,o.z).d>3?.6:1},audio.voBus):audio.voBus):o.x!==undefined||o.pan!==undefined?audio.at(o,audio.voBus):audio.voBus;g.connect(node);g.connect(analyser);src.start();
   if(o.owner!==false){cur=src;curUntil=performance.now()+buf.duration*1000;}
   src.onended=()=>{if(cur===src)cur=null;};
   if(!o.noDuck){audio.duck(.42);clearTimeout(duckTimer);duckTimer=setTimeout(()=>audio.duck(1),buf.duration*1000+150);}
   return {dur,real:true,speaker,lead};
  }
  fakeUntil=performance.now()+dur*1000;
  return {dur,real:false,speaker,lead};
 }
 /** stop the current recording (a cut: caught, pause, restart) */
 function stop(){if(cur){try{cur.stop();}catch(e){}cur=null;}fakeUntil=0;audio.duck(1);}
 /** mouth/head amplitude 0..1 of the line being spoken (synthetic syllable rhythm when the line has no recording) */
 function amp(){const now=performance.now();let v=0;
  if(cur&&analyser&&now<curUntil+80){analyser.getFloatTimeDomainData(data);let e=0;for(let i=0;i<data.length;i++)e+=data[i]*data[i];v=Math.min(1,Math.sqrt(e/data.length)*5.5);}
  else if(now<fakeUntil){const t=now/1000;v=Math.max(0,.55+.45*Math.sin(t*13.1)*Math.sin(t*4.3+1))*.8;}
  sm+=(v-sm)*.35;return sm;}
 return {play,stop,amp,prefetch,ready:ready_,length,entry,has:id=>index.has(id),buffer:id=>bufs.get(id)||null,get loaded(){return ready;},get count(){return index.size;},get decoded(){return bufs.size;}};
}
