export const targets = {
  exit: {x:0,z:0,label:'Car door',action:'Step outside'},
  gate:{x:0,z:8.12,label:'Iron gate',action:'Unlatch'},
  dad:{x:1.23,z:1.98,label:'Dad',action:'Talk'},
  front:{x:0,z:.12,label:'Front door',action:'Knock'},
  photo:{x:-1.06,z:-3.12,label:'Framed photograph',action:'Examine'},
  room:{x:0,z:-7.52,label:'The back room',action:'Open'},
  mirror:{x:0,z:-10.9,label:'Covered mirror',action:'Lift the cloth'},
  radio:{x:2.82,z:-3.2,label:'Old radio',action:'Turn the dial'},
  note:{x:-2.85,z:-4.23,label:'House ledger',action:'Read'},
  window:{x:3.05,z:-.32,label:'Window',action:'Look out'}
};
const wall=(x,z,w,d)=>[x-w/2,z-d/2,x+w/2,z+d/2];
export const walls=[wall(-3.19,0,4.82,.33),wall(3.19,0,4.82,.33),wall(-5.58,-2.68,.34,5.45),wall(5.58,-2.68,.34,5.45),wall(-3.64,-5.35,3.99,.3),wall(3.64,-5.35,3.99,.3),wall(-1.53,-6.48,.24,2.32),wall(1.53,-6.48,.24,2.32),wall(-1.11,-7.62,.79,.28),wall(1.11,-7.62,.79,.28),wall(-2.49,-10.04,.28,5.1),wall(2.49,-10.04,.28,5.1),wall(0,-12.47,5,.29),wall(-1.59,-7.62,1.85,.28),wall(1.59,-7.62,1.85,.28),wall(-5.16,8.13,8.34,.40),wall(5.16,8.13,8.34,.40),wall(-9.25,4.3,.38,8.1),wall(9.25,4.3,.38,8.1),wall(-7.43,.43,3.55,.35),wall(7.43,.43,3.55,.35),wall(-1.34,-3.34,.72,.40),wall(2.99,-3.35,1,.60),wall(-3.02,-4.41,1.05,.52),wall(0,-11.45,1.58,.39),wall(3.30,-4.50,1.91,.65),wall(-4.75,-2.75,.70,2.5),wall(-2.05,-10.54,.65,2.7),wall(1.93,-11.18,.67,1.93),wall(4.62,-1.83,.66,1.3),wall(-4.62,-.80,.55,.55),wall(-2.05,-4.95,.74,.5),wall(-2.06,-8.32,.50,.88),wall(2.03,-8.86,.62,.84),wall(-4.5,11.4,.8,.8),wall(5.5,10.3,.8,.8),wall(-7.45,2.1,0.58,0.58),wall(-6.4,7.0,0.51,0.51),wall(8.25,1.35,0.34,0.34),wall(7.65,0.95,0.34,0.34),wall(8.55,2.15,0.34,0.34),wall(7.85,1.9,0.34,0.34),wall(-2.3,7.05,0.44,0.44),wall(2.3,7.05,0.44,0.44),wall(-5.4,7.45,0.53,0.53),wall(5.4,7.45,0.39,0.39),wall(8.6,2.9,0.48,0.48),wall(-2.4,3.05,0.41,0.41),
  wall(-5.17,2.39,.42,.28),wall(-2.63,2.39,.42,.28),wall(2.63,2.39,.42,.28),wall(5.17,2.39,.42,.28),wall(-3.9,2.42,2.14,.16),wall(3.9,2.42,2.14,.16),
  wall(-5.49,2.12,.40,.37),wall(-2.94,2.12,.40,.37),wall(2.95,2.12,.40,.37),wall(5.5,2.12,.40,.37),wall(-4.47,.77,1.34,.46),wall(4.47,.70,1.34,.60),
  wall(-4.3,5.4,.94,.92),wall(6.05,4.0,2.9,.14),wall(2.43,13.57,1.7,1.5),wall(2.87,14.95,1.8,1.5),wall(3.31,16.33,1.7,1.5)];
const dadWall=wall(1.45,1.84,.43,.49);
const gateWall=wall(0,8.12,2.14,.21), frontWall=wall(0,0,1.62,.22), roomWall=wall(0,-7.62,1.55,.28);
export const objectives={ride:'Watch the road', parked:'Step out of the car', gate:'Unlatch the iron gate', call:'Find Dad on the veranda', ring:'Wait for Aunt Alka to answer', knock:'Knock on the front door', waiting:'Listen at the door', photo:'Follow the light inside', room:'Find the door at the end of the hall', mirror:'Look under the cloth', reveal:'', done:''};
export const guides={gate:'gate',call:'dad',knock:'front',photo:'photo',room:'room',mirror:'mirror'};
export function newRun(){return {phase:'ride',t:0,age:0,score:0,x:0,z:14.25,gateOpen:false,frontOpen:false,roomOpen:false,photo:false};}
function phase(s,p){s.phase=p;s.t=0;}
export function tick(s,dt,c){
  s.t+=dt;s.age+=dt;
  if(s.phase==='ride'&&s.t>=c.drive){phase(s,'parked');return 'parked';}
  if(s.phase==='ring'&&s.t>=c.ring){phase(s,'knock');return 'noanswer';}
  if(s.phase==='waiting'&&s.t>=c.wait){s.frontOpen=true;phase(s,'photo');return 'frontopen';}
  if(s.phase==='reveal'&&s.t>=5.2){phase(s,'done');return 'done';}
  return '';
}
export function barriers(s){const all=walls.slice();if(!s.gateOpen)all.push(gateWall);if(!s.frontOpen)all.push(frontWall);if(!s.roomOpen)all.push(roomWall);if(!s.frontOpen)all.push(dadWall);return all;}
export function move(s,dx,dz){
  if(['ride','parked','reveal','done'].includes(s.phase))return 0;
  const oldX=s.x,oldZ=s.z, r=.235;
  const bs=barriers(s),n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.15));
  const free=(x,z)=>Math.abs(x)<9.05&&z<15.3&&z>-12.2&&!bs.some(b=>x>b[0]-r&&x<b[2]+r&&z>b[1]-r&&z<b[3]+r);
  for(let i=0;i<n;i++){
    if(free(s.x+dx/n,s.z))s.x+=dx/n;
    if(free(s.x,s.z+dz/n))s.z+=dz/n;
  }
  return Math.hypot(s.x-oldX,s.z-oldZ);
}
export function available(s){
  if(s.phase==='parked')return ['exit'];
  if(!s.frontOpen)return guides[s.phase]?[guides[s.phase]]:[];
  if(['reveal','done'].includes(s.phase))return [];
  return [guides[s.phase],'radio','note','window'].filter(Boolean);
}
function sight(s,x,z,id){
  const bs=barriers(s),d=Math.hypot(x-s.x,z-s.z),n=Math.ceil(d/.11);
  // Targets lying against their own prop or door remain reachable on the near side.
  for(let i=1;i<n;i++){
    const f=i/n,px=s.x+(x-s.x)*f,pz=s.z+(z-s.z)*f;
    if(bs.some(b=>px>b[0]&&px<b[2]&&pz>b[1]&&pz<b[3]&&!(d*(1-f)<.63&&x>=b[0]-.3&&x<=b[2]+.3&&z>=b[1]-.3&&z<=b[3]+.3)))return false;
  }
  if(id==='room'&&s.z>-5.3)return false;
  if(id==='mirror'&&(Math.abs(s.x)>.7||s.z<-10.5))return false;
  if(id==='photo'&&s.z<-3.3)return false;
  if(['photo','radio','note','window'].includes(id)&&s.z>.10)return false;
  return true;
}
export function findTarget(s,yaw,reach){
  if(s.phase==='parked')return 'exit';
  let best='',value=99;
  for(const id of available(s)){
    const a=targets[id], dx=a.x-s.x,dz=a.z-s.z,d=Math.hypot(dx,dz),dot=d<.001?1:(-Math.sin(yaw)*dx-Math.cos(yaw)*dz)/d;
    const quality=d-.92*dot-(id===guides[s.phase]?.14:0);
    if(d<=reach&&dot>(d<.75?-.62:.52)&&quality<value&&sight(s,a.x,a.z,id)){best=id;value=quality;}
  }
  return best;
}
export function use(s,id,yaw,reach){
  if(!id||id!==findTarget(s,yaw,reach))return '';
  switch(id){
    case 'exit': phase(s,'gate');s.score=1;return 'exit';
    case 'gate': s.gateOpen=true;phase(s,'call');return 'gate';
    case 'dad': phase(s,'ring');s.score=2;return 'call';
    case 'front': phase(s,'waiting');return 'knock';
    case 'photo': s.photo=true;phase(s,'room');s.score=3;return 'photo';
    case 'room': s.roomOpen=true;phase(s,'mirror');s.score=4;return 'room';
    case 'mirror': phase(s,'reveal');s.score=5;return 'reveal';
    default:return id;
  }
}
