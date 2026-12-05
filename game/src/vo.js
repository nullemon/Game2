/* Voice lines (STORY.md §6). Loads assets/audio/vo/index.json when the voice pack ships; otherwise every line still
   shows its subtitle (from the script below) and the game times it from the text length.
   play(id,{x,z}) → seconds the line lasts (game time). Voices go through the vo bus (master + effects volume, mute),
   duck the ambience while speaking and expose amp() (0..1) for lip-sync. */
import { readIndex } from './sound.js';
const BASE=new URL('assets/audio/vo/',document.baseURI);
/** the script (fallback subtitles + speakers); sound-only lines have a parenthesised description and show no subtitle */
export const SCRIPT={
 /* v8 voice lines (ids + texts = blender/vo/lines_v8.json; sound-only lines show no subtitle) */
 n_ch0:["NARRATOR","May 2016. We left home at eleven in the morning. My parents, my sister, my cousin and me, all in one car, on our way to my aunt's house."],
 car_flash_dad:["DAD","Sure, we'll come to meet you, sis."],
 car_snack_cousin:["COUSIN","Who finished the chips? Bro, there were two packets!"],
 car_snack_sister:["SISTER","You finished them. Both. I watched you."],
 car_snack_mom:["MOM","There are bananas in the bag. Eat something proper, all of you."],
 car_sing_cousin:["COUSIN","Okay, antakshari! Last letter was 'na'. Chhoti, your turn. Go, go, go!"],
 car_sing_sister:["SISTER","Fine. But if you sing again, I'm getting out of the car."],
 car_shayari_cousin:["COUSIN","Arz kiya hai… the road is long, the night is near… my sister's face is the scariest thing here!"],
 car_shayari_dad:["DAD","Wah, wah! Wah, wah!"],
 car_shayari_sister:["SISTER","Ugh. Please. Never again."],
 car_mum_1:["MOM","Is this still the right road? We haven't passed a house in miles."],
 car_dad_late:["DAD","Almost there. Another half an hour, that's all."],
 n_ch1:["NARRATOR","We reached my aunt's house at around eight thirty at night. It stood alone, with fields and trees all around, and nothing else for almost a kilometre."],
 arr_dad_call1:["DAD","Alka, open the gate. We're here already!"],
 arr_dad_call2:["DAD","Alka! Alka? Open the gate!"],
 arr_cousin_joke:["COUSIN","Bro, this looks exactly like that haunted house from the horror movie we watched yesterday."],
 arr_sister_reply:["SISTER","Stop being silly. This is real life. Ghosts don't exist."],
 arr_dad_postbox:["DAD","Check the post box, she keeps a spare."],
 you_crow:["YOU","Bloody crow… my heart."],
 arr_you_window:["YOU","Was someone… up there?"],
 arr_alka_come:["ALKA","Come in already!"],
 arr_alka_welcome:["ALKA","Arre, look at you all! Come, come, before the rain starts."],
 n_enter:["NARRATOR","There was nothing visibly wrong… It was simply a feeling that the atmosphere inside the house was different. Heavy. Uncomfortable."],
 n_ch2:["NARRATOR","Inside, everything seemed normal. The lights were on, the kitchen smelled of dinner, and my aunt had a job for everyone."],
 eve_alka_bags:["ALKA","Keep the bags in the guest room, beta. The one on the left, na."],
 eve_alka_table:["ALKA","Beta, set the table, please. Four plates, four spoons, four glasses. Chalo, quickly!"],
 eve_alka_storage:["ALKA","Charger? Check the storage room. Everything in this house ends up there."],
 eve_alka_cooking:["ALKA","Dinner in ten minutes! Bas, almost ready."],
 eve_alka_photo:["ALKA","That photo? That's the whole family, outside this house. So many years ago."],
 eve_mom_help:["MOM","Help your aunt, beta. Don't just stand there."],
 eve_cousin_tv:["COUSIN","Bro, the TV works! Tomorrow we're playing games all day. Full day, no breaks."],
 eve_cousin_tv2:["COUSIN","Bhaiya better have the PlayStation set up. I'm not losing to you again."],
 eve_cousin_charger:["COUSIN","Bro, I lost my charger. My phone's on four percent. Help me find it, please!"],
 eve_cousin_box1:["COUSIN","A cassette? Who even uses these?"],
 eve_cousin_box2:["COUSIN","Old newspapers… nineteen ninety-eight. Bro, this is history."],
 eve_cousin_box3:["COUSIN","Not here either. Who packs a cricket bat with the spoons?"],
 eve_cousin_box4:["COUSIN","Why is there a doll in here? Okay, no. Put it back."],
 eve_cousin_found:["COUSIN","Yes! Found it! My phone lives!"],
 eve_you_photo:["YOU","Who's that at the back? I can't see the face."],
 eve_you_dark:["YOU","Why is this part of the hallway so dark?"],
 eve_you_chappals:["YOU","Wet chappals… but it hasn't even rained yet."],
 n_ch3:["NARRATOR","We were tired from the journey, so the three of us sat down to eat first."],
 din_alka_serve:["ALKA","Eat properly, all of you. There's more dal and rotis, okay? Don't be shy."],
 din_sister_trip:["SISTER","Nine hours in the car. My back is completely broken."],
 din_cousin_trip:["COUSIN","And Uncle refused to stop for vada pav. Twice!"],
 din_you_trip:["YOU","That last road just never ended."],
 din_cousin_joke:["COUSIN","But seriously, guys, this house… same as the movie. Any minute now, the lights go off, and then…"],
 din_sister_nonsense:["SISTER","Stop talking nonsense."],
 din_laugh:["COUSIN","(din laugh)"],
 din_alka_plate:["ALKA","Done? Put your plates in the sink, beta. Shabash."],
 din_cousin_go:["COUSIN","Let's go to Bhaiya's room."],
 n_ch4:["NARRATOR","After dinner, we went to my older cousin's room. Outside, the wind was getting stronger."],
 r_c2_welcome:["COUSIN2","Come in, come in. Sit anywhere. Just don't touch my speakers."],
 r_games_1:["COUSIN","Bhaiya, what are you playing these days?"],
 r_games_2:["COUSIN2","GTA Five. Finished it twice."],
 r_games_3:["COUSIN","Twice? Teach me the cheat codes!"],
 r_cars_1:["COUSIN2","Best car in India? Easy. Fortuner. End of discussion."],
 r_cars_2:["COUSIN","Fortuner? Bro, a Thar will beat it anywhere. Mountains, mud, anything!"],
 r_cars_3:["COUSIN2","A Thar on the highway? You'll fly off the road, bro."],
 r_phones_1:["COUSIN","Is that a new phone? How much battery does it get?"],
 r_phones_2:["COUSIN2","Two full days. Unlike yours."],
 r_phones_3:["SISTER","Four percent, remember?"],
 r_movies_1:["SISTER","Seen any good movies lately?"],
 r_movies_2:["COUSIN2","Only horror. The old ones are the best. The really scary ones."],
 r_movies_3:["COUSIN","See? Even Bhaiya agrees. Horror is life."],
 r_c2_power:["COUSIN2","Oh no. It's raining heavily now. I'm not sure they'll restore the power tonight."],
 r_cousin_perfect:["COUSIN","Guys, this is the perfect atmosphere for horror stories."],
 r_c2_start:["COUSIN2","Alright then. Who wants to start?"],
 r_cousin_story:["COUSIN","Okay, listen. There was a ghost on our school bus. Every morning she sat in the last seat, and stole everybody's tiffin. Nobody ever saw her. But the parathas… were always gone!"],
 r_laugh:["COUSIN2","(r laugh)"],
 r_you_story_a:["YOU","My grandfather used to tell this one. About a well behind his village, where you could hear someone counting at night."],
 r_you_story_b:["YOU","There's this highway where trucks stop in the middle of the night. The drivers say a woman waves them down… and then she's gone."],
 r_you_story_c:["YOU","A boy wakes up in the middle of the night… and his whole family is gone."],
 r_c2_story:["COUSIN2","When I was small, there was a woman near these fields. People said she walked at night, calling children by their names. If you answered… you were never the same again. And on nights like this… she still calls."],
 r_prank_shout:["COUSIN","Bhaaa!"],
 r_prank_got:["COUSIN","Got you! Your faces, bro!"],
 r_prank_sister:["SISTER","Idiot! You scared me!"],
 r_knock_c2:["COUSIN2","Relax. Old house. It does that."],
 r_sister_sleep:["SISTER","I'm going to sleep. Wake me up when the power's back."],
 n_sleep:["NARRATOR","I don't even remember when I fell asleep."],
 n_ch5:["NARRATOR","It was around midnight when I woke up. The rain hadn't stopped. And something had touched my face."],
 mid_you_hey:["YOU","Hey… hey, wake up."],
 mid_you_getup:["YOU","Come on… get up."],
 mid_you_wakeup:["YOU","Wake up! Please…"],
 mid_you_heygetup:["YOU","Hey, get up! Please…"],
 mid_you_window:["YOU","The window's closed. There's no wind."],
 mid_you_mom:["YOU","Mom?"],
 mid_you_momdad:["YOU","Mom? Dad?"],
 mid_you_nobody:["YOU","Nobody…"],
 mid_you_empty:["YOU","Empty. This one's empty too."],
 mid_you_kitchen:["YOU","Not in the kitchen either."],
 mid_you_c2room:["YOU","Bhaiya? He's gone too."],
 mid_you_where:["YOU","Where is everyone?"],
 mid_you_roof_call:["YOU","Mom? Dad? Are you up here?"],
 mid_you_roof_empty:["YOU","Nobody… just the rain."],
 mid_you_photo:["YOU","It's closer. That one… it's closer."],
 mid_you_fuse:["YOU","A fuse…"],
 mid_you_comeon:["YOU","Come on, come on…"],
 mid_you_notsister:["YOU","That's not her. She's asleep right here."],
 mid_you_3am:["YOU","Three in the morning?"],
 mid_you_photo2:["YOU","The photo… it's different."],
 mid_you_hide:["YOU","Hide. Hide."],
 mid_you_nobreathe:["YOU","Don't breathe."],
 mid_you_footprints:["YOU","These footprints… they're wet."],
 mid_mom_radio:["MOM","Beta? We're on the roof… come up."],
 mid_sister_kitchen:["SISTER","Bhaiya? Come to the kitchen…"],
 mid_sister_awake:["SISTER","Bhaiya… why are you awake?"],
 mid_child_tank:["CHILD","(mid child tank)"],
 n_room_feel:["NARRATOR","I don't know why, but I suddenly felt like I shouldn't go there."],
 you_who:["YOU","Who's there?"],
 you_saw:["YOU","Did something just… move?"],
 you_aunt:["YOU","Aunt Alka?"],
 you_nothing:["YOU","…Nothing. There's nothing there."],
 you_behind:["YOU","Don't turn around. Don't turn around."],
 you_shawl:["YOU","Wasn't that on the chair?"],
 watcher_breath:["WATCHER","(watcher breath)"],
 watcher_pass:["WATCHER","(watcher pass)"],
 watcher_hum_close:["WATCHER","(watcher hum close)"],
 watcher_laugh_soft:["WATCHER","(watcher laugh soft)"],
 watcher_scream:["WATCHER","(watcher scream)"],
 car_radio_hum:["CHILD","(car radio hum)"],
 n_ch6:["NARRATOR","At the far end of the hallway, there was one room I hadn't checked. Its door was slightly open."],
 room_you_breath:["YOU","(room you breath)"],
 room_you_whimper:["YOU","No… no, no, no…"],
 room_you_scream:["YOU","(room you scream)"],
 room_you_help:["YOU","Mom! Dad! Help!"],
 g_whisper_1:["WATCHER","(g whisper 1)"],
 g_whisper_2:["WATCHER","(g whisper 2)"],
 g_laugh:["WATCHER","(g laugh)"],
 g_hiss:["WATCHER","(g hiss)"],
 g_scream_lunge:["WATCHER","(g scream lunge)"],
 n_ch7:["NARRATOR","My scream woke the whole house. Within seconds, everyone came running."],
 end_mom_what:["MOM","Beta! What happened? Why are you screaming?"],
 end_c2_nobody:["COUSIN2","There's nobody in here. Look. Nothing."],
 end_alka_beta:["ALKA","Beta… what happened? Are you alright?"],
 end_dad_where:["DAD","Where did you think we were?"],
 end_you_looking:["YOU","I was looking everywhere for you."],
 end_dad_roof:["DAD","We were on the rooftop. All of us. The whole time."],
 end_you_checked:["YOU","But I checked the rooftop."],
 n_after_1:["NARRATOR","They told me I was probably half-asleep…"],
 n_after_2:["NARRATOR","Maybe the wind had touched my face. Maybe the whisper was just the rain…"],
 n_after_3:["NARRATOR","I remember the whisper. And I remember being absolutely certain that I wasn't alone."],
 n_end_1:["NARRATOR","If everyone was really on the rooftop… then who was inside that room with me?"],
 n_end_2:["NARRATOR","I still don't know if I was afraid of entering that room… or if something inside that room was waiting for me to enter."],
 n_gameover:["NARRATOR","She found you."],
 /* subtitle-only lines (no recording planned) */
 you_wrong_code:['YOU','Wrong\u2026 think. The calendar, the photo, the table.'],
 mom_alka:['MOM','Alka! It’s been so long.'],
 sister_evening:['SISTER','This house is nice. So quiet.'],
 dad_evening:['DAD','Long drive. My back is finished.'],
 cousin2_evening:['COUSIN2','Come to my room after dinner. I’ll show you my new phone.'],
 you_photo:['YOU','The whole family, standing outside this house. Seven of them. One in the back is turned away… blurred.'],
 you_photo_again:['YOU','Seven of them, outside this house.'],
 you_calendar:['YOU','May 2016. The nineteenth is circled. That’s today.'],
 you_table:['YOU','Four plates. Four spoons. Four glasses.'],
 you_chai8:['YOU','Aunty’s chai. Still hot.'],
 alka_dinner:['ALKA','Dinner is ready! Children first, come sit.'],
 you_sleepy:['YOU','My eyes are so heavy…'],
 you_fuses:['YOU','Three fuses missing. They have to be somewhere.'],
 you_lights:['YOU','The lights—'],
 you_loop:['YOU','This hallway… it’s longer.'],
 you_code:['YOU','A code. The day we came… the people in the photo… the plates.'],
 gameover_her:['HER','(she found you)'],
 you_box_5:['YOU','Found it!'],
 you_rocker:['YOU','Her rocking chair.'],
 you_tv:['YOU','An old TV. Cousin will want to play games on it.'],
 c2_wind:['COUSIN','The wind, bro. Relax.'],
 you_dad:['YOU','Dad? …Anyone?'],
 you_radio:['YOU','Mom? Mom!'],
 you_dontlook:['YOU','Don’t look at her. Just follow the footprints.']
};
const SOUND_ONLY_LEN={din_laugh:2.2,r_laugh:2.2,mid_child_tank:2,g_whisper_1:2.4,g_whisper_2:2.2,g_laugh:2,g_hiss:1.2,g_scream_lunge:1.4,room_you_breath:3,room_you_scream:1.8,car_radio_hum:4.6,watcher_hum_close:3,watcher_laugh_soft:1.5,watcher_breath:4,watcher_pass:4,watcher_scream:1.2,child_giggle:1.5,d_laugh:2.2,her_whisper_1:2.4,her_whisper_2:2.2,you_scream:1.6,gameover_her:1.5,name_whisper:1.2};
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
 const KEEP=new Set(['watcher_breath','watcher_pass','watcher_scream','g_whisper_2','mid_child_tank','you_who','you_saw','you_nothing','you_behind','lock_wrong','watcher_laugh_soft','watcher_hum_close']);
 function fetchRaw(id){const {e}=entry(id);if(!e||raw.has(id)||pending.has(id))return;
  pending.set(id,fetch(new URL(e.file,BASE)).then(r=>r.ok?r.arrayBuffer():null).then(b=>{pending.delete(id);if(b){raw.set(id,b);if(wanted.has(id)||late.has(id))decodeOne(id);}}).catch(()=>pending.delete(id)));}
 function decodeOne(id){const a=audio.ctx,b=raw.get(id);if(!a||!b||bufs.has(id)||decoding.has(id))return;decoding.add(id);
  a.decodeAudioData(b.slice(0)).then(buf=>{decoding.delete(id);bufs.set(id,buf);
    /* asked for while still decoding: start now (from where it should be) if it's still within a second */
    const L=late.get(id);if(L){late.delete(id);const el=(performance.now()-L.t0)/1000;if(el<1.0)start(id,buf,L.o,el);}})
   .catch(e=>{decoding.delete(id);late.delete(id);console.warn('[vo] decode failed',id,String(e));});}
 function decode(){for(const id of wanted)decodeOne(id);}
 /** fetch every line's file now (compressed); nothing is decoded yet */
 /* only lines this game's script knows (lines_v8 obsolete ids are never fetched) */
 async function fetchAll(){await loaded;for(const id of index.keys())if(SCRIPT[id])fetchRaw(id);}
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
 const playedIds=new Set();
 function play(id,o={}){playedIds.add(id);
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
 return {get played(){return [...playedIds];},play,stop,amp,prefetch,fetchAll,release(ids){for(const id of ids){wanted.delete(id);if(!KEEP.has(id))bufs.delete(id);}},ready:ready_,length,entry,has:id=>index.has(id),buffer:id=>bufs.get(id)||null,get loaded(){return ready;},get count(){return index.size;},get decoded(){return bufs.size;},get started(){return started;}};
}
