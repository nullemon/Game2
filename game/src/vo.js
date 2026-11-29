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
 /* v7 */
 letter_1:['ALKA','Karanj Wadi. 1938. 1964. 1991. 2016. Every year I write to you, and every year it is the same hand.'],
 letter_2:['ALKA','I keep her company, so she doesn\u2019t go looking.'],
 letter_3:['ALKA','If you\u2019re reading this, I couldn\u2019t keep her waiting. Don\u2019t let her see you in the glass.'],
 alka_hum:['ALKA','(humming the lullaby, far away)'],
 alka_call_far:['ALKA','Beta\u2026?'],
 you_who:['YOU','Who\u2019s there?'],
 you_saw:['YOU','I saw her. I know I saw her.'],
 you_aunt:['YOU','Aunt Alka\u2026?'],
 you_nothing:['YOU','Nothing. There\u2019s nothing there.'],
 you_chai:['YOU','It\u2019s still hot. Someone just poured this.'],
 you_shawl:['YOU','Her shawl. It\u2019s still warm.'],
 you_letters:['YOU','All in the same handwriting\u2026 every single year.'],
 you_behind:['YOU','There\u2019s something behind me.'],
 watcher_hum_close:['WATCHER','(humming, right beside you)'],
 watcher_laugh_soft:['WATCHER','(a soft laugh)'],
 ending_letters:['ALKA','Every year, one more letter. Next year, it will be in your hand.'],
};
const SOUND_ONLY_LEN={alka_hum:6,watcher_hum_close:3,watcher_laugh_soft:1.5,car_radio_hum:4.6,watcher_breath:4,watcher_pass:4,watcher_scream:1.2,child_giggle:1.5};
export function makeVO(audio,{onLine}={}){
 let index=new Map(),ready=false;
 const raw=new Map(),bufs=new Map(),pending=new Map();
 let analyser=null,data=null,sm=0,cur=null,curUntil=0,fakeUntil=0,duckTimer=0;
 const loaded=(async()=>{try{const r=await fetch(new URL('index.json',BASE));if(r.ok){index=readIndex(await r.json());console.info('[vo] index',index.size,'lines');}}catch(e){/* no voice pack yet */}ready=true;})();
 function entry(id){const e=index.get(id),sc=SCRIPT[id]||['',''];
  const speaker=String((e&&e.speaker)||sc[0]||''),text=String((e&&(e.text??e.line))??sc[1]??'');return {e,speaker,text};}
 /* compressed files are fetched up front (small); PCM is decoded on demand and released after one-shot lines,
    so a cheap phone never holds every line decoded at once */
 let started=0;const decoding=new Set(),wanted=new Set(),late=new Map(),live=new Set();
 const KEEP=new Set(['watcher_breath','watcher_pass','watcher_scream','name_whisper','child_giggle','late_behind','lock_wrong','ledger_you','window_you','note_alka']);
 function fetchRaw(id){const {e}=entry(id);if(!e||raw.has(id)||pending.has(id))return;
  pending.set(id,fetch(new URL(e.file,BASE)).then(r=>r.ok?r.arrayBuffer():null).then(b=>{pending.delete(id);if(b){raw.set(id,b);if(wanted.has(id)||late.has(id))decodeOne(id);}}).catch(()=>pending.delete(id)));}
 function decodeOne(id){const a=audio.ctx,b=raw.get(id);if(!a||!b||bufs.has(id)||decoding.has(id))return;decoding.add(id);
  a.decodeAudioData(b.slice(0)).then(buf=>{decoding.delete(id);bufs.set(id,buf);
    /* asked for while still decoding: start now (from where it should be) if it's still within a second */
    const L=late.get(id);if(L){late.delete(id);const el=(performance.now()-L.t0)/1000;if(el<1.0)start(id,buf,L.o,el);}})
   .catch(e=>{decoding.delete(id);late.delete(id);console.warn('[vo] decode failed',id,String(e));});}
 function decode(){for(const id of wanted)decodeOne(id);}
 /** fetch every line's file now (compressed); nothing is decoded yet */
 async function fetchAll(){await loaded;for(const id of index.keys())fetchRaw(id);}
 /** fetch + decode these lines now (decoded once audio is unlocked) */
 async function prefetch(ids){await loaded;for(const id of ids){wanted.add(id);fetchRaw(id);decodeOne(id);}}
 /** wait (max ms) until the given lines are decoded (or known missing): used before the drive so its timeline is exact */
 async function ready_(ids,ms=4000){await loaded;prefetch(ids);const t0=performance.now();
  while(performance.now()-t0<ms){decode();if(ids.every(id=>bufs.has(id)||!index.has(id)))break;await new Promise(r=>setTimeout(r,60));}}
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
  if(a&&buf){start(id,buf,o,0);return {dur,real:true,speaker,lead};}
  /* not decoded yet: decode now and start late (≤1 s) instead of dropping it */
  if(index.has(id)){late.set(id,{o,t0:performance.now()});if(raw.has(id))decodeOne(id);else fetchRaw(id);}
  fakeUntil=performance.now()+dur*1000;
  return {dur,real:false,speaker,lead};
 }
 function start(id,buf,o,offset){
  const a=audio.ctx;if(!a||offset>=buf.duration)return;
  if(!analyser){analyser=a.createAnalyser();analyser.fftSize=256;data=new Float32Array(analyser.fftSize);}
  const src=a.createBufferSource();src.buffer=buf;const g=a.createGain();g.gain.value=o.gain??1;src.connect(g);
  /* pre-panned stereo recordings (whispers, ghost lines) keep their own image: distance only, no extra pan */
  const ent=index.get(id),stereo=!!(ent&&ent.stereo),bus=o.bus||audio.voBus;
  const node=stereo?(o.x!==undefined?audio.at({gain:audio.rel(o.x,o.z).d>3?.6:1},bus):bus):o.x!==undefined||o.pan!==undefined?audio.at(o,bus):bus;g.connect(node);g.connect(analyser);src.start(0,offset);
  started++;live.add(src);if(o.owner!==false){cur=src;curUntil=performance.now()+(buf.duration-offset)*1000;fakeUntil=0;}
  src.onended=()=>{live.delete(src);if(cur===src)cur=null;if(!KEEP.has(id)&&!wanted.has(id))bufs.delete(id);};
  if(!o.noDuck){audio.duck(.42);clearTimeout(duckTimer);duckTimer=setTimeout(()=>audio.duck(1),(buf.duration-offset)*1000+150);}
 }
 /** stop the current recording (a cut: caught, pause, restart) */
 function stop(){for(const src of live){try{src.stop();}catch(e){}}live.clear();cur=null;late.clear();fakeUntil=0;audio.duck(1);}
 /** mouth/head amplitude 0..1 of the line being spoken (synthetic syllable rhythm when the line has no recording) */
 function amp(){const now=performance.now();let v=0;
  if(cur&&analyser&&now<curUntil+80){analyser.getFloatTimeDomainData(data);let e=0;for(let i=0;i<data.length;i++)e+=data[i]*data[i];v=Math.min(1,Math.sqrt(e/data.length)*5.5);}
  else if(now<fakeUntil){const t=now/1000;v=Math.max(0,.55+.45*Math.sin(t*13.1)*Math.sin(t*4.3+1))*.8;}
  sm+=(v-sm)*.35;return sm;}
 return {play,stop,amp,prefetch,fetchAll,release(ids){for(const id of ids){wanted.delete(id);if(!KEEP.has(id))bufs.delete(id);}},ready:ready_,length,entry,has:id=>index.has(id),buffer:id=>bufs.get(id)||null,get loaded(){return ready;},get count(){return index.size;},get decoded(){return bufs.size;},get started(){return started;}};
}
