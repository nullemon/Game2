/* v8 story state (pure game state: no DOM, no audio, no three.js). The chapters follow STORY_V8.md:
   0 journey (ride) → 1 arrival (parked, gate, walk, door, enter) → 2 evening chores → 3 dinner (dinner, clear, toC2) →
   4 Cousin 2's room (c2, scripted in main.js) → 5 midnight (wake, siblings, search, fused, loop, lock) → 6 the room (room,
   chase) → 7 explanation (ending) → done.
   This file owns: targets + what USE does, collision (two levels: ground floor and the rooftop), checklists, checkpoints.
   main.js owns the voiced/scripted sequences and moves the phases on through setPhase(). */
import { ROOMS, WALLS0, WALLS1, furnBoxes, roomAt, floorY, levelAt, BACK_DZ, SEARCH, EYE } from './layout.js';
export const CHAPTERS=[
  {id:'journey',name:'The Journey',time:'May 2016 · 11:00 AM'},
  {id:'arrival',name:'Arrival',time:'8:30 PM'},
  {id:'evening',name:'The Evening',time:'9:00 PM'},
  {id:'dinner',name:'Dinner',time:'9:45 PM'},
  {id:'cousin2',name:"Cousin 2's Room",time:'10:30 PM'},
  {id:'midnight',name:'Around Midnight',time:'3:00 AM'},
  {id:'room',name:'The Room',time:'3:20 AM'},
  {id:'explanation',name:'The Explanation',time:'3:25 AM'}];
export const MILESTONES=CHAPTERS.length;
/* the lock on the room's door: the day we came (16) · people in the evening photo (7) · plates on the table (4) */
export const CODE=[1,6,7,4];
export const BAGS=3,BOXES=5,SEATS=4,FUSES=3;
/* interactables: x,z (and y for the marker), label, verb; lvl 1 = rooftop */
export const targets={
  exit:{x:0,z:0,y:1,label:'Car door',action:'Step outside'},
  postbox:{x:-1.40,z:8.56,y:.97,label:'Post box',action:'Search'},
  key:{x:-1.35,z:8.75,y:.1,label:'Spare key',action:'Pick up'},
  gate:{x:0,z:8.12,y:1.03,label:'Iron gate',action:'Open'},
  sign:{x:0,z:.26,y:2.95,label:'House sign',action:'Read',high:true},
  /* evening chores */
  bag_1:{x:-1.0,z:1.0,y:.25,label:'Bag',action:'Pick up'},bag_2:{x:-.45,z:1.35,y:.25,label:'Bag',action:'Pick up'},bag_3:{x:-1.5,z:1.55,y:.25,label:'Suitcase',action:'Pick up'},
  gbed:{x:4.45,z:-8.6,y:.6,label:'Guest bed',action:'Put the bag down'},
  photo:{x:-1.06,z:-3.12,y:1.21,label:'Family photograph',action:'Look'},
  box_1:{x:-4.6,z:-14.3,y:.6,label:'Cardboard box',action:'Search'},box_2:{x:-3.6,z:-14.35,y:.85,label:'Box of old things',action:'Search'},
  box_3:{x:-2.3,z:-12.85,y:.65,label:'Crate',action:'Search'},box_4:{x:-4.4,z:-12.9,y:.55,label:'Tin trunk',action:'Search'},box_5:{x:-5.75,z:-13.6,y:1.2,label:'Shelf',action:'Search'},
  stack_plates:{x:-5.6,z:-9.4,y:.95,label:'Steel plates',action:'Take 4'},stack_spoons:{x:-5.6,z:-10.0,y:.95,label:'Spoons',action:'Take 4'},stack_glasses:{x:-5.6,z:-10.6,y:.95,label:'Glasses',action:'Take 4'},
  seat_1:{x:-4.45,z:-7.6,y:.8,label:'Place',action:'Set'},seat_2:{x:-3.35,z:-7.6,y:.8,label:'Place',action:'Set'},seat_3:{x:-3.9,z:-7.95,y:.8,label:'Place',action:'Set'},seat_4:{x:-3.9,z:-7.25,y:.8,label:'Place',action:'Set'},
  calendar:{x:-6.28,z:-8.6,y:1.5,label:'Calendar',action:'Look'},
  tv:{x:-2.05,z:-4.85,y:1.0,label:'Television',action:'Look'},
  chai:{x:3.36,z:-3.17,y:1,label:'Cup of chai',action:'Look'},rocker:{x:-3.75,z:-3.45,y:.8,label:'Rocking chair',action:'Look'},chappals:{x:-.55,z:-.62,y:.1,label:'Wet chappals',action:'Look'},
  /* people (positions follow the cast every frame) */
  dad:{x:0,z:0,y:1.6,label:'Dad',action:'Talk'},mom:{x:0,z:0,y:1.6,label:'Mom',action:'Talk'},cousin:{x:0,z:0,y:1.5,label:'Cousin',action:'Talk'},
  sister:{x:0,z:0,y:1.5,label:'Sister',action:'Talk'},alka:{x:0,z:0,y:1.6,label:'Aunt Alka',action:'Talk'},cousin2:{x:0,z:0,y:1.0,label:'Cousin 2',action:'Talk'},
  /* dinner */
  plate:{x:-3.35,z:-7.6,y:.8,label:'Your plate',action:'Eat'},sink:{x:-2.6,z:-11.3,y:.95,label:'Kitchen sink',action:'Put the plate in'},
  /* midnight */
  window:{x:6.28,z:-7.6,y:1.4,label:'Window',action:'Check'},phone:{x:5.95,z:-9.85,y:.62,label:'Your phone',action:'Take'},
  fusebox:{x:-1.42,z:-10.9,y:1.6,label:'Fuse box',action:'Open'},
  fuse_k:{x:-5.6,z:-11.0,y:.95,label:'Kitchen drawer',action:'Search'},fuse_p:{x:-2.3,z:-20.15,y:.85,label:'Desk drawer',action:'Search'},fuse_r:{x:-3.5,z:-17.85,y:.8,label:'Behind the water tank',action:'Search',lvl:1},
  radio:{x:2.82,z:-3.2,y:1.2,label:'Old radio',action:'Tune the dial'},
  landline:{x:1.9,z:-4.98,y:.8,label:'Ringing telephone',action:'Answer'},
  hide_bed:{x:4.45,z:-8.6,y:.4,label:'Under the bed',action:'Hide'},hide_cup:{x:-5.6,z:-16.2,y:1.0,label:'Cupboard',action:'Hide'},
  lock:{x:.55,z:-22.95,y:1.05,label:'Brass lock',action:'Try the code'},roomdoor:{x:0,z:-23.0,y:1.1,label:'The door',action:'Push'}
};
export function actionFor(s,id){
  if(id==='gate')return s.key===2?'Unlock':s.gateTried?'Rattle':'Open';
  if(id==='gbed')return s.carrying==='bag'?'Put the bag down':'Look';
  if(id.startsWith('seat_'))return `Set the ${s.carrying}`;
  if(id==='cousin'||id==='sister')return s.ch===5?(s.wake[id]===0?'Wake':s.wake[id]===1?'Shake':'Phone alarm'):'Talk';
  if(id==='plate')return s.eat<3?'Eat':'Pick up';
  return targets[id].action;
}
/* collision: the old foyer/yard walls stay; the old corridor + back room walls move to the end of the long hallway */
const wall=(x,z,w,d)=>[x-w/2,z-d/2,x+w/2,z+d/2];
const OLD=[wall(-3.19,0,4.82,.33),wall(3.19,0,4.82,.33),wall(-5.58,-2.68,.34,5.45),wall(5.58,-2.68,.34,5.45),wall(-3.64,-5.35,3.99,.3),wall(3.64,-5.35,3.99,.3),wall(-1.53,-6.48,.24,2.32),wall(1.53,-6.48,.24,2.32),wall(-1.11,-7.62,.79,.28),wall(1.11,-7.62,.79,.28),wall(-2.49,-10.04,.28,5.1),wall(2.49,-10.04,.28,5.1),wall(0,-12.47,5,.29),wall(-1.59,-7.62,1.85,.28),wall(1.59,-7.62,1.85,.28),wall(-5.16,8.13,8.34,.40),wall(5.16,8.13,8.34,.40),wall(-9.25,4.3,.38,8.1),wall(9.25,4.3,.38,8.1),wall(-7.43,.43,3.55,.35),wall(7.43,.43,3.55,.35),wall(-1.34,-3.34,.72,.40),wall(2.99,-3.35,1,.60),wall(-3.02,-4.41,1.05,.52),wall(0,-11.45,1.58,.39),wall(3.30,-4.50,1.91,.65),wall(-4.75,-2.75,.70,2.5),wall(-2.05,-10.54,.65,2.7),wall(1.93,-11.18,.67,1.93),wall(4.62,-1.83,.66,1.3),wall(-4.62,-.80,.55,.55),wall(-2.05,-4.95,.74,.5),wall(-2.06,-8.32,.50,.88),wall(2.03,-8.86,.62,.84),wall(-4.5,11.4,.8,.8),wall(5.5,10.3,.8,.8),wall(-7.45,2.1,0.58,0.58),wall(-6.4,7.0,0.51,0.51),wall(8.25,1.35,0.34,0.34),wall(7.65,0.95,0.34,0.34),wall(8.55,2.15,0.34,0.34),wall(7.85,1.9,0.34,0.34),wall(-2.3,7.05,0.44,0.44),wall(2.3,7.05,0.44,0.44),wall(-5.4,7.2,0.53,0.53),wall(5.4,7.25,0.39,0.39),wall(8.6,2.9,0.48,0.48),wall(-2.4,3.05,0.41,0.41),
  wall(-5.17,2.39,.42,.28),wall(-2.63,2.39,.42,.28),wall(2.63,2.39,.42,.28),wall(5.17,2.39,.42,.28),wall(-3.9,2.42,2.14,.16),wall(3.9,2.42,2.14,.16),
  wall(-5.49,2.12,.40,.37),wall(-2.94,2.12,.40,.37),wall(2.95,2.12,.40,.37),wall(5.5,2.12,.40,.37),wall(-4.47,.77,1.34,.46),wall(4.47,.70,1.34,.60),
  wall(-4.3,5.4,.94,.92),wall(6.05,4.0,2.9,.14),wall(2.43,13.57,1.7,1.5),wall(2.87,14.95,1.8,1.5),wall(3.31,16.33,1.7,1.5),
  wall(-3.75,-3.45,.95,.6),wall(1.90,-4.98,.45,.45)];
/* the corridor stub's own side walls are replaced by the long hallway's (layout WALLS0) */
const isCorridor=b=>Math.abs((b[0]+b[2])/2)>1.4&&Math.abs((b[0]+b[2])/2)<1.7&&(b[1]+b[3])/2<-5.6&&(b[1]+b[3])/2>-7.4;
export const walls=[...OLD.filter(b=>(b[1]+b[3])/2>-5.4),...OLD.filter(b=>(b[1]+b[3])/2<=-5.4&&!isCorridor(b)).map(b=>[b[0],b[1]+BACK_DZ,b[2],b[3]+BACK_DZ]),
  wall(-1.53,-21.98,.24,2.3),wall(1.53,-21.98,.24,2.3),...WALLS0,...furnBoxes()];
const gateWall=wall(0,8.12,2.14,.21),frontWall=wall(0,0,1.62,.22),roomWall=wall(0,-23.1,1.55,.28),veranda=wall(0,2.75,1.2,.15);
/* chapters' checkpoints: where a chapter (re)starts and where a lost life puts you back */
export const checkpoints={drive:{x:0,z:14.25,yaw:0},arrival:{x:0,z:12.6,yaw:0},evening:{x:0,z:-1.2,yaw:0},dinner:{x:-2.85,z:-7.6,yaw:Math.PI/2},cousin2:{x:3.0,z:-12.4,yaw:-Math.PI/2},
  midnight:{x:4.4,z:-7.9,yaw:Math.PI/2},hall:{x:0,z:-14.6,yaw:0},room:{x:0,z:-22.2,yaw:0},chase:{x:0,z:-24.4,yaw:Math.PI}};
export const DAD_PATH=[[1.6,12.4],[0.85,9.3],[0.8,7.4],[0.85,4.4],[1.25,2.7],[1.45,1.95]];
export function newRun(){
  return {ch:0,phase:'ride',t:0,age:0,score:0,x:0,z:14.25,lvl:0,y:0,lives:3,cp:'drive',rideLen:14,frozen:false,seated:false,power:1,porch:0,
    gateOpen:false,gateTried:false,key:0,keyReady:false,frontOpen:false,entered:false,slammed:false,roomOpen:false,roomAjar:false,
    /* evening */ bags:0,carrying:'',boxes:[0,0,0,0,0],charger:false,table:{plates:0,spoons:0,glasses:0},seats:[[],[],[],[]],photoSeen:false,calendarSeen:false,tvSeen:false,chores:{bags:false,photo:false,charger:false,table:false},
    /* dinner */ eat:0,plateClear:false,
    /* midnight */ torch:false,wake:{cousin:0,sister:0},windowSeen:false,searched:{},dwell:0,dwellRoom:'',fuses:{k:false,p:false,r:false},fuseboxSeen:false,fused:false,radioDone:false,loops:0,lockDone:false,lockWrong:0,hidden:'',photoMoved:false,
    dad:{x:DAD_PATH[0][0],z:DAD_PATH[0][1],yaw:.25,anim:'idle',vis:false,mode:'car',seg:0,arrived:false}};
}
export function setPhase(s,p){s.phase=p;s.t=0;}
export const fusesFound=s=>Object.values(s.fuses).filter(Boolean).length;
export const searchedCount=s=>SEARCH.filter(r=>s.searched[r]).length;
export const choresDone=s=>s.chores.bags&&s.chores.photo&&s.chores.charger&&s.chores.table;
/** checklist rows for the HUD (null = none) */
export function checklist(s){
  if(s.ch===2&&(s.phase==='chores'))return {title:'Help out',rows:[[`Carry the luggage to the guest room (${s.bags}/${BAGS})`,s.chores.bags],['Look at the family photo',s.chores.photo],["Find Cousin's phone charger in the storage room",s.chores.charger],[`Set the dining table (${s.table.plates+s.table.spoons+s.table.glasses}/12)`,s.chores.table]]};
  if(s.ch===5&&['search','fused','loop','lock'].includes(s.phase))return {title:'Find them',rows:[...SEARCH.map(r=>[ROOMS[r][5],!!s.searched[r]]),[`Fuses (${fusesFound(s)}/${FUSES})`,s.fused],['The old radio',s.radioDone]]};
  return null;
}
export function objective(s){
  switch(s.phase){
    case 'ride':return 'The road to Aunt Alka’s';case 'parked':return 'Step out of the car';
    case 'gate':return s.key===2?'Unlock the gate':s.key===1?'Pick up the key':s.gateTried?'Check the post box on the pillar':'Go to the gate';
    case 'walk':return 'Walk up to the house';case 'door':return '';case 'enter':return 'Go inside';
    case 'chores':return s.carrying==='bag'?'Take the bag to the guest bedroom':s.carrying?`Set the ${s.carrying} on the table`:'Help out before dinner';
    case 'dinnercall':return 'Dinner is ready';case 'dinner':return s.eat<3?'Eat':'Clear your plate';case 'clear':return 'Take your plate to the kitchen sink';
    case 'toC2':return 'Go to Cousin 2’s room';case 'c2':return '';
    case 'wake':return '';case 'siblings':return !s.torch?(s.wake.cousin+s.wake.sister<2?'Wake them':s.windowSeen?'Take your phone':'Check the window'):'Find Mom and Dad';
    case 'search':return s.hidden?'Hold your breath':searchedCount(s)<SEARCH.length||fusesFound(s)<FUSES||!s.radioDone?'Search the house':'Put the fuses back';
    case 'fused':return 'The room at the end of the hall';case 'loop':return 'The room at the end of the hall';case 'lock':return 'Open the lock';
    case 'room':return '';case 'chase':return 'RUN';default:return '';
  }
}
/** where the waypoint marker points */
export function guide(s){
  switch(s.phase){
    case 'gate':return s.key===1?'key':s.key===0&&s.gateTried?'postbox':'gate';
    case 'chores':{if(s.carrying==='bag')return 'gbed';if(s.carrying){for(let i=0;i<SEATS;i++)if(!s.seats[i].includes(s.carrying))return 'seat_'+(i+1);}return '';}
    case 'dinner':return s.eat<3?'plate':'';case 'clear':return 'sink';
    case 'siblings':return !s.torch&&s.wake.cousin+s.wake.sister>=2?(s.windowSeen?'phone':'window'):'';
    case 'search':return searchedCount(s)===SEARCH.length&&fusesFound(s)===FUSES&&s.radioDone?'fusebox':'';
    case 'lock':return 'lock';
    default:return '';
  }
}
export function barriers(s){
  if(s.lvl===1)return WALLS1;
  const all=walls.slice();if(!s.gateOpen)all.push(gateWall);if(!s.frontOpen)all.push(frontWall);if(!s.roomOpen)all.push(roomWall);
  if(s.ch===1&&s.phase!=='enter'&&s.phase!=='door')all.push(veranda);
  return all;
}
const R=.235;
export function freeAt(s,x,z,bs=barriers(s),r=R){return Math.abs(x)<9.05&&z<15.3&&z>-28.2&&!bs.some(b=>x>b[0]-r&&x<b[2]+r&&z>b[1]-r&&z<b[3]+r);}
const STILL=['ride','parked','door','dinner','c2','wake','ending','done'];
export function move(s,dx,dz){
  if(s.frozen||s.seated||STILL.includes(s.phase))return 0;
  const oldX=s.x,oldZ=s.z,bs=barriers(s),n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.15));
  for(let i=0;i<n;i++){if(freeAt(s,s.x+dx/n,s.z,bs))s.x+=dx/n;if(freeAt(s,s.x,s.z+dz/n,bs))s.z+=dz/n;}
  const lv=levelAt(s.x,s.z,s.lvl);if(lv!==s.lvl)s.lvl=lv;s.y=floorY(s.x,s.z,s.lvl);
  return Math.hypot(s.x-oldX,s.z-oldZ);
}
export const eyeY=s=>s.y+EYE;
/** what can be used right now */
export function available(s){
  const L=[];
  switch(s.phase){
    case 'parked':return ['exit'];
    case 'gate':L.push('gate','dad','cousin','sister','mom');if(s.key===0)L.push('postbox');if(s.key===1&&s.keyReady)L.push('key');return L;
    case 'walk':case 'enter':return ['sign','dad','cousin','sister','mom'];
    case 'chores':{
      if(s.carrying==='bag')L.push('gbed');
      else if(!s.carrying){for(let i=1;i<=BAGS;i++)if(!(s.bagTaken&&s.bagTaken[i]))L.push('bag_'+i);
        for(let i=0;i<BOXES;i++)if(!s.boxes[i])L.push('box_'+(i+1));
        for(const k of ['plates','spoons','glasses'])if(s.table[k]<SEATS)L.push('stack_'+k);}
      else for(let i=0;i<SEATS;i++)if(!s.seats[i].includes(s.carrying))L.push('seat_'+(i+1));
      L.push('photo','calendar','tv','chai','rocker','chappals','cousin','sister','alka','mom','dad','cousin2');return L;}
    case 'dinnercall':return ['cousin','sister','alka'];
    case 'dinner':return s.eat<3?['plate']:[];
    case 'clear':return ['sink','cousin','sister','alka'];
    case 'toC2':return ['cousin','sister','cousin2'];
    case 'siblings':L.push('cousin','sister');if(s.wake.cousin+s.wake.sister>=2)L.push('window');if(s.windowSeen&&!s.torch)L.push('phone');return L;
    case 'search':case 'fused':case 'loop':case 'lock':{
      if(s.hidden)return [];
      L.push('photo','calendar','tv','cousin','sister','window');
      if(!s.fuses.k)L.push('fuse_k');if(!s.fuses.p)L.push('fuse_p');if(!s.fuses.r)L.push('fuse_r');
      if(!s.fused)L.push('fusebox');if(!s.radioDone)L.push('radio');if(s.landline)L.push('landline');
      L.push('hide_bed','hide_cup');if(s.phase==='lock'&&!s.lockDone)L.push('lock');if(s.lockDone&&s.phase==='lock')L.push('roomdoor');return L;}
  }
  return L;
}
/** line of sight from the player to a target (walls only; targets against their own prop stay reachable) */
function sight(s,x,z,id){
  if((targets[id].lvl||0)!==s.lvl)return false;
  const bs=barriers(s),d=Math.hypot(x-s.x,z-s.z),n=Math.ceil(d/.11);
  for(let i=1;i<n;i++){const f=i/n,px=s.x+(x-s.x)*f,pz=s.z+(z-s.z)*f;
    if(bs.some(b=>px>b[0]&&px<b[2]&&pz>b[1]&&pz<b[3]&&!(d*(1-f)<.75&&x>=b[0]-.35&&x<=b[2]+.35&&z>=b[1]-.35&&z<=b[3]+.35)))return false;}
  if(id==='sign'&&(s.z<.3||s.z>5))return false;
  if((id==='postbox'||id==='key'||id==='gate')&&s.z<8.15)return false;
  if(id==='photo'&&s.z<-3.3)return false;
  if(id==='lock'||id==='roomdoor')return s.z>-23.05;
  return true;
}
export function findTarget(s,yaw,reach,pitch=0){
  if(s.phase==='parked')return 'exit';
  let best='',value=99;const g=guide(s);
  for(const id of available(s)){
    if(id==='sign'?pitch<.28:false)continue;
    const r=id==='sign'?reach+2.2:reach,a=targets[id],dx=a.x-s.x,dz=a.z-s.z,d=Math.hypot(dx,dz),dot=d<.001?1:(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d;
    const quality=d*.5-2*dot-(id===g?.14:0);
    if(d<=r&&dot>(d<.75?-.62:.55)&&quality<value&&sight(s,a.x,a.z,id)){best=id;value=quality;}
  }
  return best;
}
/** USE: returns an action name for main.js ('' = nothing). Simple state changes happen here. */
export function use(s,id,yaw,reach,pitch=0){
  if(!id||id!==findTarget(s,yaw,reach,pitch))return '';
  if(/^(dad|mom|cousin|sister|alka|cousin2)$/.test(id)){
    if(s.ch===5&&(id==='cousin'||id==='sister')){const n=s.wake[id];if(n<3)s.wake[id]=n+1;return `wake_${id}_${Math.min(3,n+1)}`;}
    return 'talk_'+id;}
  switch(id){
    case 'exit':setPhase(s,'gate');s.score=Math.max(s.score,2);s.ch=1;s.dad.vis=true;s.dad.mode='stand';return 'exit';
    case 'postbox':s.key=1;s.gateTried=true;return 'crow';
    case 'key':s.key=2;return 'key';
    case 'gate':if(s.key<2){const first=!s.gateTried;s.gateTried=true;return first?'gatelocked':'gatelocked2';}s.gateOpen=true;setPhase(s,'walk');s.dad.mode='in';s.dad.seg=0;return 'gate';
    case 'bag_1':case 'bag_2':case 'bag_3':s.carrying='bag';s.bagTaken=s.bagTaken||{};s.bagTaken[+id.slice(-1)]=true;return 'bag_up';
    case 'gbed':if(s.carrying!=='bag')return '';s.carrying='';s.bags++;if(s.bags>=BAGS)s.chores.bags=true;return 'bag_down';
    case 'photo':if(s.ch===2){const first=!s.chores.photo;s.chores.photo=true;s.photoSeen=true;return first?'photo':'photo_again';}return s.ch===5?'photo_night':'photo_again';
    case 'box_1':case 'box_2':case 'box_3':case 'box_4':case 'box_5':{const i=+id.slice(-1)-1;s.boxes[i]=1;const left=s.boxes.filter(b=>!b).length;if(!left){s.charger=true;s.chores.charger=true;return 'charger';}return 'box_'+(i+1);}
    case 'stack_plates':case 'stack_spoons':case 'stack_glasses':s.carrying=id.slice(6);return 'take_'+s.carrying;
    case 'seat_1':case 'seat_2':case 'seat_3':case 'seat_4':{const i=+id.slice(-1)-1,k=s.carrying;if(!k||s.seats[i].includes(k))return '';s.seats[i].push(k);s.table[k]++;
      if(s.table[k]>=SEATS)s.carrying='';if(s.table.plates+s.table.spoons+s.table.glasses>=SEATS*3)s.chores.table=true;return 'set_'+k;}
    case 'calendar':s.calendarSeen=true;return 'calendar';
    case 'tv':s.tvSeen=true;return s.ch===5?'tv_night':'tv';
    case 'plate':if(s.eat<3){s.eat++;return 'eat';}return '';
    case 'sink':if(s.phase!=='clear')return '';s.plateClear=true;s.carrying='';return 'sink';
    case 'window':s.windowSeen=true;return 'window';
    case 'phone':s.torch=true;return 'phone';
    case 'fuse_k':s.fuses.k=true;return 'fuse';case 'fuse_p':s.fuses.p=true;return 'fuse';case 'fuse_r':s.fuses.r=true;return 'fuse';
    case 'fusebox':return fusesFound(s)<FUSES||searchedCount(s)<SEARCH.length||!s.radioDone?'fusebox_short':'fusebox';
    case 'radio':return 'radio_open';
    case 'landline':return 'landline';
    case 'hide_bed':case 'hide_cup':s.hidden=id==='hide_bed'?'bed':'cupboard';return 'hide';
    case 'lock':return 'lock_open';
    case 'roomdoor':return 'roomdoor';
    default:return id;
  }
}
/** the midnight search: a room counts once you've stood in it for 1.2 s with the torch on */
export function searchTick(s,dt){
  if(s.ch!==5||!s.torch||!['search','fused','loop','lock'].includes(s.phase))return '';
  const r=roomAt(s.x,s.z,s.lvl);if(r!==s.dwellRoom){s.dwellRoom=r;s.dwell=0;}
  if(!r||s.searched[r]||!SEARCH.includes(r))return '';
  s.dwell+=dt;if(s.dwell>=1.2){s.searched[r]=true;return 'searched_'+r;}return '';
}
export function tick(s,dt,c){
  s.t+=dt;s.age+=dt;
  dadTick(s,dt);
  if(s.phase==='ride'&&s.t>=s.rideLen){setPhase(s,'parked');return 'parked';}
  if(s.phase==='walk'&&s.z<3.2){setPhase(s,'door');return 'door';}
  if(s.phase==='enter'&&s.z<-1.3){return 'inside';}
  if(s.phase==='chores'&&choresDone(s)&&!s.carrying){setPhase(s,'dinnercall');return 'dinnercall';}
  if(s.phase==='toC2'&&roomAt(s.x,s.z,0)==='cousin2'){return 'c2';}
  const sr=searchTick(s,dt);if(sr)return sr;
  return '';
}
/** Dad walks from the car through the gate to the veranda once it opens (then the cast takes over) */
function dadTick(s,dt){
  const d=s.dad;d.vis=s.ch===1;
  if(d.mode!=='in')return;
  const P=DAD_PATH,i=d.seg+1;if(i>=P.length){d.mode='stand';d.arrived=true;d.anim='idle';return;}
  const [tx,tz]=P[i],dx=tx-d.x,dz=tz-d.z,len=Math.hypot(dx,dz),stp=1.3*dt;d.yaw=Math.atan2(-dx,-dz);d.anim='walk';
  if(len<=stp){d.x=tx;d.z=tz;d.seg++;}else{d.x+=dx/len*stp;d.z+=dz/len*stp;}
}
/** a lost life: back to the chapter's checkpoint, progress kept */
export function respawn(s){const c=checkpoints[s.cp]||checkpoints.midnight;s.x=c.x;s.z=c.z;s.lvl=0;s.y=0;s.hidden='';return c.yaw;}
export function place(s,cp){const c=checkpoints[cp];s.x=c.x;s.z=c.z;s.lvl=0;s.y=0;return c.yaw;}
