/* Voice lines (STORY.md §6). Loads assets/audio/vo/index.json when the voice pack ships; otherwise every line still
   shows its subtitle (from the script below) and the game times it from the text length.
   play(id,{x,z}) → seconds the line lasts (game time). Voices go through the vo bus (master + effects volume, mute),
   duck the ambience while speaking and expose amp() (0..1) for lip-sync. */
import { readIndex } from './sound.js';
const BASE=new URL('assets/audio/vo/',document.baseURI);
/** the script (fallback subtitles + speakers); sound-only lines have a parenthesised description and show no subtitle */
export const SCRIPT={
 /* ---- kept from v6/v7: her sounds and the player's reactions ---- */
 watcher_breath:['WATCHER','(wet, ragged breathing, 4 s)'],watcher_pass:['WATCHER','(whispering nonsense as she walks past, 4 s)'],watcher_scream:['WATCHER','(jumpscare scream, 1.2 s)'],
 child_giggle:['CHILD','(giggle, 1.5 s)'],watcher_hum_close:['WATCHER','(humming, right beside you)'],watcher_laugh_soft:['WATCHER','(a soft laugh)'],name_whisper:['WATCHER','(whisper: Om…)'],
 you_crow:['YOU','Bloody crow… my heart.'],you_who:['YOU','Who’s there?'],you_saw:['YOU','I saw her. I know I saw her.'],you_nothing:['YOU','Nothing. There’s nothing there.'],you_behind:['YOU','There’s something behind me.'],
 /* ---- v8: narrator (YOU, years later) ---- */
 n_journey:['NARRATOR','May 2016. We were going to my aunt’s house for the first time.'],
 n_arrival:['NARRATOR','It was eight thirty when we reached. The house was isolated. Fields, trees, nothing for a kilometre.'],
 n_heavy:['NARRATOR','There was nothing visibly wrong. It was simply a feeling that the atmosphere inside the house was different. Heavy. Uncomfortable.'],
 n_evening:['NARRATOR','That evening was normal. Warm, even.'],
 n_c2:['NARRATOR','After dinner we all went to my cousin’s room.'],
 n_sleep:['NARRATOR','I don’t even remember when I fell asleep.'],
 n_midnight:['NARRATOR','Around midnight, something woke me.'],
 n_room:['NARRATOR','I don’t know why, but I suddenly felt like I shouldn’t go there.'],
 n_after1:['NARRATOR','They told me I was probably half-asleep.'],
 n_after2:['NARRATOR','Maybe the wind had touched my face. Maybe the whisper was just the rain.'],
 n_after3:['NARRATOR','I remember the whisper. And I remember being absolutely certain that I wasn’t alone.'],
 n_end1:['NARRATOR','If everyone was really on the rooftop… then who was inside that room with me?'],
 n_end2:['NARRATOR','I still don’t know if I was afraid of entering that room… or if something inside that room was waiting for me to enter.'],
 /* ---- 0 the journey ---- */
 car_dad_flash:['DAD','Sure, we’ll come to meet you, sis.'],
 car_mom_snacks:['MOM','Who wants chakli? There’s chivda also.'],
 car_cousin_sing:['COUSIN','Chal chaiyya chaiyya chaiyya…'],
 car_sister_groan:['SISTER','Please. Not again.'],
 car_cousin_shayari:['COUSIN','Arz kiya hai… the road is long, the snacks are few, and Didi ate them all, it’s true.'],
 car_sister_shayari:['SISTER','That doesn’t even rhyme properly.'],
 car_dad_almost:['DAD','Almost there now. One more turn.'],
 /* ---- 1 arrival ---- */
 dad_call_1:['DAD','Alka, open the gate. We’re here already!'],
 dad_call_2:['DAD','Alka! It’s us!'],
 cousin_haunted:['COUSIN','Bro, this looks exactly like that haunted house from the horror movie we watched yesterday.'],
 sister_real:['SISTER','Stop being silly. This is real life. Ghosts don’t exist.'],
 dad_postbox:['DAD','Check the post box, she keeps a spare.'],
 alka_come_in:['ALKA','Come in already!'],
 alka_welcome:['ALKA','Look at you all! Come, come, keep the bags inside. You must be so tired.'],
 mom_alka:['MOM','Alka! It’s been so long.'],
 /* ---- 2 the evening ---- */
 alka_chores:['ALKA','Beta, take the bags to the guest room, and help me set the table. Dinner in a few minutes.'],
 cousin_charger:['COUSIN','Bro, my charger’s gone. Aunty put a box of our stuff in the storage room. Help me look?'],
 cousin_tv:['COUSIN','Tomorrow, full day of games. I’m not losing to you again.'],
 sister_evening:['SISTER','This house is nice. So quiet.'],
 mom_evening:['MOM','Help your aunty, beta.'],
 dad_evening:['DAD','Long drive. My back is finished.'],
 cousin2_evening:['COUSIN2','Come to my room after dinner. I’ll show you my new phone.'],
 alka_evening:['ALKA','Almost ready! The plates are on the counter.'],
 you_photo:['YOU','The whole family, standing outside this house. Seven of them. One in the back is turned away… blurred.'],
 you_photo_again:['YOU','Seven of them, outside this house.'],
 you_calendar:['YOU','May 2016. The nineteenth is circled. That’s today.'],
 you_box_1:['YOU','An old cricket bat. Signed by… nobody.'],you_box_2:['YOU','A cassette. Bollywood Hits, 1994.'],you_box_3:['YOU','A broken alarm clock. Stuck at three.'],
 you_box_4:['YOU','Somebody’s wedding turban. Nice.'],you_box_5:['YOU','Found it!'],
 cousin_thanks:['COUSIN','My hero. My phone was at four percent.'],
 you_table:['YOU','Four plates. Four spoons. Four glasses.'],
 you_chai:['YOU','Aunty’s chai. Still hot.'],you_rocker:['YOU','Her rocking chair.'],you_chappals:['YOU','Wet chappals. It hasn’t even rained yet.'],you_tv:['YOU','An old TV. Cousin will want to play games on it.'],
 alka_dinner:['ALKA','Dinner is ready! Children first, come sit.'],
 /* ---- 3 dinner ---- */
 d_cousin_road:['COUSIN','That road trip broke my back.'],
 d_sister_road:['SISTER','Eleven hours. I can still feel the potholes.'],
 d_cousin_haunt:['COUSIN','I still say this place is haunted. Did you see that hallway? Pitch dark at the end.'],
 d_sister_nonsense:['SISTER','Stop talking nonsense.'],
 d_laugh:['ALL','(everyone laughs)'],
 d_alka_more:['ALKA','Eat properly, there’s more.'],
 d_cousin_go:['COUSIN','Let’s go to Cousin 2’s room.'],
 /* ---- 4 cousin 2's room ---- */
 c2_hi:['COUSIN2','Come in, come in. Sit anywhere.'],
 c2_games_1:['COUSIN','You still play that cricket game?'],c2_games_2:['COUSIN2','Every night. Level forty.'],c2_games_3:['YOU','No way.'],
 c2_cars_1:['COUSIN','Best car in India? Obviously the Scorpio.'],c2_cars_2:['COUSIN2','Scorpio? The Swift handles better.'],c2_cars_3:['COUSIN','Handles? It’s a tin can!'],
 c2_phones_1:['COUSIN2','New phone. Thirteen megapixels.'],c2_phones_2:['SISTER','Mine takes better photos at night.'],c2_phones_3:['COUSIN','Nothing takes good photos at night.'],
 c2_movies_1:['COUSIN','We watched a horror movie yesterday.'],c2_movies_2:['COUSIN2','Which one?'],c2_movies_3:['SISTER','A stupid one. He screamed.'],
 c2_rain:['COUSIN2','Oh no. It’s raining heavily now. I’m not sure they’ll restore the power tonight.'],
 c2_perfect:['COUSIN','Guys, this is the perfect atmosphere for horror stories.'],
 c2_start:['COUSIN2','Alright then. Who wants to start?'],
 st_cousin:['COUSIN','So there was this ghost… who was scared of chickens. Every night, bawk! He ran away.'],
 st_you_1:['YOU','There’s a woman who knocks three times on your door. You never answer the third.'],
 st_you_2:['YOU','A friend’s grandfather saw someone on his roof every night. Nobody lived upstairs.'],
 st_you_3:['YOU','If you hear your name whispered at night, don’t answer. It isn’t who you think.'],
 st_c2:['COUSIN2','This house is old. Before us, a woman lived here alone. They say she never left. Some nights you can hear her walking… barefoot.'],
 st_prank:['COUSIN','BOO!'],st_sister_idiot:['SISTER','Idiot! My heart!'],
 c2_knock:['COUSIN2','…Who was that?'],c2_wind:['COUSIN','The wind, bro. Relax.'],
 you_sleepy:['YOU','My eyes are so heavy…'],
 /* ---- 5 midnight ---- */
 you_wake_cousin_1:['YOU','Hey… wake up.'],you_wake_cousin_2:['YOU','Bro. Bro! Get up.'],you_wake_cousin_3:['YOU','The alarm… come on. Wake up!'],
 you_wake_sister_1:['YOU','Didi? Wake up.'],you_wake_sister_2:['YOU','Please. Please wake up…'],you_wake_sister_3:['YOU','Why won’t you wake up?'],
 you_window:['YOU','It’s closed. No wind at all.'],
 you_phone:['YOU','A missed call from Mom… at three A.M.?'],
 sister_kitchen:['SISTER','Om? Come here… in the kitchen.'],you_sister_but:['YOU','But she’s… right here. Asleep.'],
 you_mom:['YOU','Mom?'],you_dad:['YOU','Dad? …Anyone?'],you_empty:['YOU','Empty.'],you_nobody:['YOU','Nobody.'],
 you_fuses:['YOU','Three fuses missing. They have to be somewhere.'],you_fuse:['YOU','A fuse.'],
 radio_mom:['MOM','We’re on the roof, beta. Come up.'],you_radio:['YOU','Mom? Mom!'],
 you_roof_empty:['YOU','Nobody’s here. Nobody.'],
 you_lights:['YOU','The lights—'],
 you_loop:['YOU','This hallway… it’s longer.'],you_dontlook:['YOU','Don’t look at her. Just follow the footprints.'],
 you_code:['YOU','A code. The day we came… the people in the photo… the plates.'],
 lock_wrong:['YOU','Wrong… think.'],
 you_photo_night:['YOU','Eight. There are eight now. And the one in the back… is closer.'],
 you_hide:['YOU','Don’t breathe. Don’t breathe.'],
 /* ---- 6 the room ---- */
 her_whisper_1:['HER','(an unintelligible whisper, across the room)'],her_whisper_2:['HER','(the whisper again, right beside you)'],
 you_scream:['YOU','(screams)'],you_run:['YOU','Run. RUN!'],
 /* ---- 7 the explanation ---- */
 end_mom_what:['MOM','Beta! What happened? You screamed!'],
 end_dad_where:['DAD','Where did you think we were?'],
 end_you_looking:['YOU','I was looking everywhere for you.'],
 end_dad_roof:['DAD','We were on the rooftop. All of us. The whole time.'],
 end_you_checked:['YOU','But I checked the rooftop.'],
 gameover_her:['HER','(she found you)']
};
const SOUND_ONLY_LEN={watcher_hum_close:3,watcher_laugh_soft:1.5,watcher_breath:4,watcher_pass:4,watcher_scream:1.2,child_giggle:1.5,d_laugh:2.2,her_whisper_1:2.4,her_whisper_2:2.2,you_scream:1.6,gameover_her:1.5,name_whisper:1.2};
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
 const KEEP=new Set(['watcher_breath','watcher_pass','watcher_scream','name_whisper','child_giggle','you_who','you_saw','you_nothing','you_behind','lock_wrong','watcher_laugh_soft','watcher_hum_close']);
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
 const LEAD={};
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
