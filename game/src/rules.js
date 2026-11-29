/* Chapter 1 story state machine, targets, collision (pure game state: no DOM, no audio, no three.js).
   Flow (STORY.md §1, checkpoints ◆): ride ◆ → parked → gate (puzzle 1: post box → key → chain) → walk ◆ (Dad walks to the
   veranda) → ring → knock → waiting → foyer ◆ (door opens, Dad walks back) → photo (after the slam) → radio (puzzle 2) →
   ledger → lock (puzzle 3) → mirror (back room ◆) → reveal → done. */
export const targets = {
  exit: {x:0,z:0,label:'Car door',action:'Step outside'},
  postbox:{x:-1.40,z:8.56,label:'Post box',action:'Search'},
  key:{x:-1.35,z:8.75,label:'Iron key',action:'Pick up'},
  gate:{x:0,z:8.12,label:'Iron gate',action:'Unlatch'},
  dad:{x:1.45,z:1.95,label:'Dad',action:'Talk'},
  front:{x:0,z:.12,label:'Front door',action:'Knock'},
  photo:{x:-1.06,z:-3.12,label:'Framed photograph',action:'Examine'},
  room:{x:0,z:-7.52,label:'The back room',action:'Try the lock'},
  mirror:{x:0,z:-10.9,label:'Covered mirror',action:'Lift the cloth'},
  radio:{x:2.82,z:-3.2,label:'Old radio',action:'Tune the dial'},
  note:{x:-2.85,z:-4.23,label:'House ledger',action:'Read'},
  window:{x:3.05,z:-.32,label:'Window',action:'Look out'},
  sign:{x:0,z:.26,label:'House sign',action:'Read',high:true},
  housephoto:{x:3.30,z:-5.245,label:'Old photo of the house',action:'Examine'},
  /* Aunt Alka's traces + letters (positions follow alka_props when it loads) */
  chai:{x:-1.56,z:-3.2,label:'Cup of chai',action:'Look'},
  shawl:{x:-4.5,z:-2.3,label:'Shawl',action:'Look'},
  chappals:{x:.6,z:-.62,label:'Wet chappals',action:'Look'},
  phone:{x:-3.4,z:-4.3,label:'Ringing telephone',action:'Answer'},
  letter_1:{x:-1.7,z:8.95,label:'Folded letter',action:'Read'},
  letter_2:{x:2.48,z:-3.12,label:'Letter',action:'Read'},
  letter_3:{x:-.92,z:-7.12,label:'Letter',action:'Read'}
};
/** the tooltip verb can depend on the puzzle state */
export function actionFor(s,id){
  if(id==='gate')return s.key===2?'Unlock the chain':s.gateTried?'Rattle the chain':'Unlatch';
  if(id==='room')return s.roomOpen?'Enter':s.phase==='lock'?'Try the lock':'Try the door';
  if(id==='radio')return s.radioDone?'Listen':'Tune the dial';
  return targets[id].action;
}
const wall=(x,z,w,d)=>[x-w/2,z-d/2,x+w/2,z+d/2];
export const walls=[wall(-3.19,0,4.82,.33),wall(3.19,0,4.82,.33),wall(-5.58,-2.68,.34,5.45),wall(5.58,-2.68,.34,5.45),wall(-3.64,-5.35,3.99,.3),wall(3.64,-5.35,3.99,.3),wall(-1.53,-6.48,.24,2.32),wall(1.53,-6.48,.24,2.32),wall(-1.11,-7.62,.79,.28),wall(1.11,-7.62,.79,.28),wall(-2.49,-10.04,.28,5.1),wall(2.49,-10.04,.28,5.1),wall(0,-12.47,5,.29),wall(-1.59,-7.62,1.85,.28),wall(1.59,-7.62,1.85,.28),wall(-5.16,8.13,8.34,.40),wall(5.16,8.13,8.34,.40),wall(-9.25,4.3,.38,8.1),wall(9.25,4.3,.38,8.1),wall(-7.43,.43,3.55,.35),wall(7.43,.43,3.55,.35),wall(-1.34,-3.34,.72,.40),wall(2.99,-3.35,1,.60),wall(-3.02,-4.41,1.05,.52),wall(0,-11.45,1.58,.39),wall(3.30,-4.50,1.91,.65),wall(-4.75,-2.75,.70,2.5),wall(-2.05,-10.54,.65,2.7),wall(1.93,-11.18,.67,1.93),wall(4.62,-1.83,.66,1.3),wall(-4.62,-.80,.55,.55),wall(-2.05,-4.95,.74,.5),wall(-2.06,-8.32,.50,.88),wall(2.03,-8.86,.62,.84),wall(-4.5,11.4,.8,.8),wall(5.5,10.3,.8,.8),wall(-7.45,2.1,0.58,0.58),wall(-6.4,7.0,0.51,0.51),wall(8.25,1.35,0.34,0.34),wall(7.65,0.95,0.34,0.34),wall(8.55,2.15,0.34,0.34),wall(7.85,1.9,0.34,0.34),wall(-2.3,7.05,0.44,0.44),wall(2.3,7.05,0.44,0.44),wall(-5.4,7.2,0.53,0.53),wall(5.4,7.25,0.39,0.39),wall(8.6,2.9,0.48,0.48),wall(-2.4,3.05,0.41,0.41),
  wall(-5.17,2.39,.42,.28),wall(-2.63,2.39,.42,.28),wall(2.63,2.39,.42,.28),wall(5.17,2.39,.42,.28),wall(-3.9,2.42,2.14,.16),wall(3.9,2.42,2.14,.16),
  wall(-5.49,2.12,.40,.37),wall(-2.94,2.12,.40,.37),wall(2.95,2.12,.40,.37),wall(5.5,2.12,.40,.37),wall(-4.47,.77,1.34,.46),wall(4.47,.70,1.34,.60),
  wall(-4.3,5.4,.94,.92),wall(6.05,4.0,2.9,.14),wall(2.43,13.57,1.7,1.5),wall(2.87,14.95,1.8,1.5),wall(3.31,16.33,1.7,1.5)];
/* Aunt Alka's rocking chair (foyer corner) */
walls.push(wall(-4.35,-4.55,.62,.8));
const gateWall=wall(0,8.12,2.14,.21), frontWall=wall(0,0,1.62,.22), roomWall=wall(0,-7.62,1.55,.28);
const dadBox=[0,0,0,0];
export const objectives={ride:'Watch the road', parked:'Step out of the car', gate:'Get through the iron gate', walk:'Follow Dad to the veranda', ring:'Wait for Aunt Alka to answer', knock:'Knock on the front door', waiting:'Listen at the door', foyer:'Go inside and find Aunt Alka', photo:'Look at the photograph', radio:'Tune the hissing radio', ledger:'Read the house ledger', lock:'Open the lock on the back-room door', mirror:'Look under the cloth', reveal:'', done:''};
/** objective text, refined by puzzle state */
export function objective(s){
  if(s.phase==='gate')return s.key===2?'Unlock the gate chain':s.key===1?'Pick up the key':s.gateTried?'Search the post box on the left pillar':objectives.gate;
  if(s.phase==='walk'&&s.dad.arrived)return 'Go to Dad on the veranda';
  if(s.phase==='mirror'&&s.z>-7.7)return 'Enter the back room';
  return objectives[s.phase]||'';
}
/** the target the waypoint marker points at */
export function guide(s){
  switch(s.phase){
    case 'gate':return s.key===1?'key':s.key===0&&s.gateTried?'postbox':'gate';
    case 'walk':return s.dad.arrived?'dad':'';
    case 'knock':return 'front';
    case 'photo':return 'photo';
    case 'radio':return 'radio';
    case 'ledger':return 'note';
    case 'lock':return 'room';
    case 'mirror':return 'mirror';
    default:return '';
  }
}
/* checkpoints ◆: where a lost life puts you back (puzzle state is kept) */
export const checkpoints={drive:{x:0,z:14.25,yaw:0},walk:{x:0,z:7.2,yaw:0},foyer:{x:0,z:-1.7,yaw:0},back:{x:0,z:-8.35,yaw:0}};
/* Dad's walk: from beside the car, through the gate, to the veranda (and back the same way) */
export const DAD_PATH=[[1.6,12.4],[0.85,9.3],[0.8,7.4],[0.85,4.4],[1.25,2.7],[1.45,1.95]];
/* the walk back ends at the driver's door (car parked at 2.87,14.95, turned .31) */
export const DAD_BACK=[[1.45,1.95],[1.25,2.7],[0.85,4.4],[0.8,7.4],[0.85,9.3],[2.4,12.3],[3.75,13.85]];
const DAD_SPEED=1.3;
export const MILESTONES=8;
export function newRun(){
  return {phase:'ride',t:0,age:0,score:0,x:0,z:14.25,lives:3,cp:'drive',rideLen:14,waitLen:0,
    gateOpen:false,gateTried:false,key:0,frontOpen:false,entered:false,slammed:false,roomOpen:false,photo:false,photoAlt:false,
    keyReady:false,radioDone:false,ledger:false,lockDone:false,lockWrong:0,
    dad:{x:DAD_PATH[0][0],z:DAD_PATH[0][1],yaw:.25,anim:'idle',vis:false,mode:'car',seg:0,arrived:false}};
}
function phase(s,p){s.phase=p;s.t=0;}
export function tick(s,dt,c){
  s.t+=dt;s.age+=dt;
  dadTick(s,dt);
  if(s.phase==='ride'&&s.t>=s.rideLen){phase(s,'parked');return 'parked';}
  if(s.phase==='walk'&&s.dad.arrived&&Math.hypot(s.x-s.dad.x,s.z-s.dad.z)<3.3){phase(s,'ring');s.dad.mode='phone';return 'call';}
  if(s.phase==='ring'&&s.t>=c.ring){phase(s,'knock');s.dad.mode='stand';return 'noanswer';}
  if(s.phase==='waiting'&&s.t>=Math.max(c.wait,s.waitLen)){s.frontOpen=s.entered=true;s.score=Math.max(s.score,3);s.cp='foyer';phase(s,'foyer');return 'frontopen';}
  if(s.phase==='foyer'&&s.t>Math.max(2.4,s.slamAfter||0)&&s.z<-1.7){s.frontOpen=false;s.slammed=true;phase(s,'photo');return 'slam';}
  if(s.roomOpen&&s.z<-7.95&&s.cp!=='back'){s.cp='back';return 'backroom';}
  if(s.phase==='reveal'&&s.t>=5.2){phase(s,'done');return 'done';}
  return '';
}
/** Dad: stands by the car, walks to the veranda after the gate opens, walks back after the door opens, gone after the slam */
function dadTick(s,dt){
  const d=s.dad;
  d.vis=!['ride','parked'].includes(s.phase)&&!s.slammed&&d.mode!=='gone';
  if(d.mode==='in'||d.mode==='out'){
    const back=d.mode==='out',P=back?DAD_BACK:DAD_PATH,i=d.seg+1;
    if(i>=P.length){d.mode=back?'gone':'stand';d.arrived=!back;d.anim='idle';return;}
    /* never walk into the player: wait while they're in the way */
    {const px=s.x-d.x,pz=s.z-d.z,ahead=(px*(P[i][0]-d.x)+pz*(P[i][1]-d.z))>0;
     if(ahead&&Math.hypot(px,pz)<.8&&(d.wait=(d.wait||0)+dt)<2.5){d.anim='idle';return;}
     if(Math.hypot(px,pz)>=1.2)d.wait=0;}  /* after 2.5 s he steps past you anyway */
    const [tx,tz]=P[i],dx=tx-d.x,dz=tz-d.z,len=Math.hypot(dx,dz),stp=DAD_SPEED*dt;
    const goal=Math.atan2(-dx,-dz);let dy=goal-d.yaw;dy=Math.atan2(Math.sin(dy),Math.cos(dy));d.yaw+=dy*Math.min(1,dt*6);
    d.anim='walk';
    if(len<=stp){d.x=tx;d.z=tz;d.seg++;}else{d.x+=dx/len*stp;d.z+=dz/len*stp;}
    return;
  }
  if(d.mode==='phone')d.anim='phone';
  else if(d.anim!=='wave'||s.phase!=='walk')d.anim='idle';
  /* standing: turn to face the player, slowly */
  if(d.vis){const goal=Math.atan2(-(s.x-d.x),-(s.z-d.z));let dy=goal-d.yaw;dy=Math.atan2(Math.sin(dy),Math.cos(dy));d.yaw+=dy*Math.min(1,dt*(d.mode==='phone'?.6:1.8));}
}
export function barriers(s){
  const all=walls.slice();if(!s.gateOpen)all.push(gateWall);if(!s.frontOpen)all.push(frontWall);if(!s.roomOpen)all.push(roomWall);
  const d=s.dad;
  if(d.vis&&(d.mode==='stand'||d.mode==='phone')&&Math.hypot(s.x-d.x,s.z-d.z)>.55){dadBox[0]=d.x-.22;dadBox[1]=d.z-.22;dadBox[2]=d.x+.22;dadBox[3]=d.z+.22;all.push(dadBox);}
  return all;
}
const R=.235;
export function freeAt(s,x,z,bs=barriers(s),r=R){return Math.abs(x)<9.05&&z<15.3&&z>-12.2&&!bs.some(b=>x>b[0]-r&&x<b[2]+r&&z>b[1]-r&&z<b[3]+r);}
export function move(s,dx,dz){
  if(['ride','parked','reveal','done'].includes(s.phase))return 0;
  const oldX=s.x,oldZ=s.z;
  const bs=barriers(s),n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.15));
  for(let i=0;i<n;i++){
    if(freeAt(s,s.x+dx/n,s.z,bs))s.x+=dx/n;
    if(freeAt(s,s.x,s.z+dz/n,bs))s.z+=dz/n;
  }
  return Math.hypot(s.x-oldX,s.z-oldZ);
}
export function available(s){
  switch(s.phase){
    case 'parked':return ['exit'];
    case 'gate':return ['gate',s.key===0?'postbox':'',s.key===1&&s.keyReady?'key':'',s.key>=1&&s.a&&!s.a.letters[0]?'letter_1':''].filter(Boolean);
    case 'walk':return (s.dad.arrived?['dad','sign']:['sign']).concat(s.a&&!s.a.letters[0]?['letter_1']:[]);
    case 'knock':return ['front','sign'];
    case 'ring':case 'waiting':return ['sign'];
    case 'ride':case 'reveal':case 'done':return [];
  }
  const list=['radio','note','window','photo','housephoto','chai','shawl','chappals'];
  if(s.a){if(!s.a.letters[0]&&s.key>=1)list.push('letter_1');if(!s.a.letters[1])list.push('letter_2');if(!s.a.letters[2])list.push('letter_3');if(s.a.phone==='ringing')list.push('phone');}
  if(s.slammed&&!s.roomOpen)list.push('room');
  if(s.phase==='mirror'&&!(s.w&&s.w.state!=='idle'))list.push('mirror');
  return list;
}
function sight(s,x,z,id){
  /* the house photo hangs on the wall above the sofa: seen over it */
  if(id==='housephoto')return s.z<-.4&&s.z>-5.1&&s.x>.6;
  const bs=barriers(s),d=Math.hypot(x-s.x,z-s.z),n=Math.ceil(d/.11);
  // Targets lying against their own prop or door remain reachable on the near side.
  for(let i=1;i<n;i++){
    const f=i/n,px=s.x+(x-s.x)*f,pz=s.z+(z-s.z)*f;
    if(bs.some(b=>b!==dadBox&&px>b[0]&&px<b[2]&&pz>b[1]&&pz<b[3]&&!(d*(1-f)<.63&&x>=b[0]-.3&&x<=b[2]+.3&&z>=b[1]-.3&&z<=b[3]+.3)))return false;
  }
  if(id==='room'&&(s.z>-5.3||s.z<-7.7))return false;
  if(id==='mirror'&&(Math.abs(s.x)>.7||s.z<-10.5||s.z>-7.7))return false;
  if(id==='photo'&&s.z<-3.3)return false;
  if(['photo','radio','note','window','housephoto'].includes(id)&&(s.z>.10||s.z<-5.3))return false;
  if(id==='sign'&&(s.z<.3||s.z>5))return false;
  if((id==='postbox'||id==='key'||id==='gate'||id==='letter_1')&&s.z<8.15)return false;
  if(['chai','chappals','phone','letter_2'].includes(id)&&(s.z>.10||s.z<-5.3))return false;
  return true;
}
export function findTarget(s,yaw,reach,pitch=0){
  if(s.phase==='parked')return 'exit';
  let best='',value=99;const g=guide(s);
  for(const id of available(s)){
    /* the sign over the door is looked UP at; the door itself is not */
    if(id==='sign'?pitch<.28:(id==='front'&&pitch>.4))continue;
    const r=id==='sign'?reach+2.2:reach;
    const a=id==='dad'?s.dad:targets[id], dx=a.x-s.x,dz=a.z-s.z,d=Math.hypot(dx,dz),dot=d<.001?1:(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d;
    /* what you aim at wins over what's merely nearer (several of Alka's things sit close to the puzzles) */
    const quality=d*.5-2*dot-(id===g?.14:0);
    if(d<=r&&dot>(d<.75?-.62:.52)&&quality<value&&sight(s,a.x,a.z,id)){best=id;value=quality;}
  }
  return best;
}
/** USE on a target; returns the story action ('' = nothing happened). Puzzle overlays report back via solveRadio / openLock. */
export function use(s,id,yaw,reach,pitch=0){
  if(!id||id!==findTarget(s,yaw,reach,pitch))return '';
  switch(id){
    case 'exit': phase(s,'gate');s.score=1;s.dad.vis=true;s.dad.mode='stand';return 'exit';
    case 'postbox': s.key=1;s.gateTried=true;return 'crow';
    case 'key': s.key=2;return 'key';
    case 'gate':
      if(s.key<2){const first=!s.gateTried;s.gateTried=true;return first?'gatelocked':'gatelocked2';}
      s.gateOpen=true;s.score=2;s.cp='walk';phase(s,'walk');return 'gate';
    case 'dad': phase(s,'ring');s.dad.mode='phone';return 'call';
    case 'front': phase(s,'waiting');return 'knock';
    case 'photo':
      if(s.phase==='photo'){s.photo=true;s.score=4;phase(s,'radio');return 'photo';}
      return s.photoAlt?'photo_alt':'photo_again';
    case 'radio':
      if(s.phase==='radio')return 'radio_open';
      return s.radioDone?'radio_dead':'radio_hiss';
    case 'note':
      if(s.phase==='ledger'){s.ledger=true;s.score=6;phase(s,'lock');return 'ledger';}
      return s.ledger?'ledger_again':'note';
    case 'room':
      if(s.roomOpen)return '';
      return s.phase==='lock'?'lock_open':'room_locked';
    case 'mirror': phase(s,'reveal');s.score=8;return 'reveal';
    default:return id;
  }
}
export function solveRadio(s){if(s.radioDone)return false;s.radioDone=true;s.score=5;phase(s,'ledger');return true;}
export function openLock(s){if(s.lockDone)return false;s.lockDone=s.roomOpen=true;s.score=7;phase(s,'mirror');return true;}
/** a lost life: back to the last ◆ checkpoint, puzzle state kept */
export function respawn(s){const c=checkpoints[s.cp]||checkpoints.foyer;s.x=c.x;s.z=c.z;return c.yaw;}
