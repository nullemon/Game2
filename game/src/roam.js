/* The bhootni roams (HORROR_V7 §1): she always has a real position on a waypoint graph — foyer, hall, back room,
   upstairs (never walkable, only heard) and outside (garden, tree line). She walks between nodes on her own, pauses,
   and avoids the room you're in unless an encounter brings her there. main.js turns the emitted events into 3D sound
   (bare steps, creaks, steps above when she's upstairs). Pure state on s.r. */
export const NODES={
  /* inside (y 0) */
  f1:[-3.6,-1.4,'foyer'],f2:[3.6,-1.5,'foyer'],f3:[-3.9,-4.3,'foyer'],f4:[3.9,-3.9,'foyer'],f5:[0,-3.2,'foyer'],fd:[0,-5.2,'foyer'],
  h1:[0,-6.4,'hall'],hd:[0,-7.5,'hall'],b1:[-1.4,-8.9,'back'],b2:[1.4,-10.3,'back'],b3:[0,-11.0,'back'],
  /* upstairs (heard through the ceiling) */
  u1:[-3.2,-1.8,'up'],u2:[2.8,-2.2,'up'],u3:[0,-4.4,'up'],u4:[-1.5,-3.4,'up'],
  /* outside: garden + tree line by the gate */
  g1:[-6.2,11.6,'out'],g2:[-3.6,12.2,'out'],g3:[4.4,11.8,'out'],g4:[7.6,6.2,'out'],g5:[-7.4,5.4,'out'],g6:[-6.6,2.6,'out']
};
const EDGES=[['f1','f5'],['f2','f5'],['f1','f3'],['f2','f4'],['f3','f5'],['f4','f5'],['f5','fd'],['fd','h1'],['h1','hd'],['hd','b1'],['hd','b2'],['b1','b3'],['b2','b3'],['b1','b2'],
  ['f3','u4'],['u4','u1'],['u4','u3'],['u3','u2'],['u1','u2'],
  ['g1','g2'],['g2','g3'],['g3','g4'],['g1','g5'],['g5','g6'],['g4','g6']];
export const ADJ={};for(const k in NODES)ADJ[k]=[];for(const [a,b] of EDGES){ADJ[a].push(b);ADJ[b].push(a);}
export const R={SPEED:.55,STEP:.78,PAUSE_MIN:4,PAUSE_MAX:12};
export function newRoam(){return {node:'g2',to:'',x:NODES.g2[0],z:NODES.g2[1],zone:'out',t:0,wait:3,stepAcc:0,creakAt:8,inside:false,moved:0,steps:0};}
export function nodeY(n){return NODES[n][2]==='up'?3.25:0;}
/** move her into the house (and upstairs) when the front door slams */
export function goInside(r){r.inside=true;r.node='u1';r.to='';r.x=NODES.u1[0];r.z=NODES.u1[1];r.zone='up';r.wait=4;}
/** put her at a node (e.g. after an encounter she stays where she was seen) */
export function setAt(r,x,z,zone){let best='',bd=1e9;for(const k in NODES){const n=NODES[k];if((zone&&n[2]!==zone)||(r.inside&&n[2]==='out')||(!r.inside&&n[2]!=='out'))continue;const d=Math.hypot(n[0]-x,n[1]-z);if(d<bd){bd=d;best=k;}}
  if(!best)return;r.node=best;r.to='';r.x=NODES[best][0];r.z=NODES[best][1];r.zone=NODES[best][2];r.wait=3+Math.random()*4;}
/**
 * advance; playerZone = the room you're in ('foyer'|'hall'|'back'|'out'); busy = an encounter owns her right now.
 * emit(kind, x, z, zone): 'step' | 'creak' | 'knock'.
 */
export function update(r,dt,playerZone,busy,rand,emit){
  if(busy)return;
  r.t+=dt;
  if(!r.to){
    r.wait-=dt;
    if(r.wait<=0){
      /* next node: a neighbour, preferring rooms you're not in (she keeps to the edges until she means it) */
      const opts=ADJ[r.node].filter(n=>(r.inside?NODES[n][2]!=='out':NODES[n][2]==='out'));
      const away=opts.filter(n=>NODES[n][2]!==playerZone);const pool=away.length?away:opts;
      r.to=pool[Math.floor(rand()*pool.length)]||'';r.wait=0;
    }else if(r.t>r.creakAt){r.creakAt=r.t+8+rand()*14;emit(rand()<.25&&r.zone!=='out'?'knock':'creak',r.x,r.z,r.zone);}
    return;
  }
  const [tx,tz,tzone]=NODES[r.to],dx=tx-r.x,dz=tz-r.z,d=Math.hypot(dx,dz),st=R.SPEED*dt;
  if(d<=st){r.x=tx;r.z=tz;r.node=r.to;r.zone=tzone;r.to='';r.wait=R.PAUSE_MIN+rand()*(R.PAUSE_MAX-R.PAUSE_MIN);}
  else{r.x+=dx/d*st;r.z+=dz/d*st;if(d<1.2)r.zone=tzone;}
  r.moved+=st;r.stepAcc+=st;
  if(r.stepAcc>=R.STEP){r.stepAcc-=R.STEP;r.steps++;emit('step',r.x,r.z,r.zone);}
}
