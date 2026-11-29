/* The bhootni roams (v8): she always has a real position on the layout.js waypoint graph — every room, the long hallway,
   its ceiling (crawl spots: no footsteps, only scratching) and the rooftop. She walks node to node, pauses, and keeps to
   rooms you are not in unless an encounter brings her. main.js plays her steps/creaks in 3D at her real spot.
   Only active at midnight (chapters 5–6); in the evening she is "nowhere" (r.on false). Pure state on s.r. */
import { NODES, ADJ } from './layout.js';
export { NODES };
export const R={SPEED:.6,STEP:.78,PAUSE_MIN:3,PAUSE_MAX:10};
export function newRoam(){return {on:false,node:'H5',to:'',x:NODES.H5[0],y:0,z:NODES.H5[2],zone:'hall',t:0,wait:3,stepAcc:0,creakAt:8,moved:0,steps:0};}
const lvlOf=n=>NODES[n][3]==='roof'?1:0;
export const nodeY=n=>NODES[n][1];
export function goInside(r,node='H5'){r.on=true;r.node=node;r.to='';r.x=NODES[node][0];r.y=nodeY(node);r.z=NODES[node][2];r.zone=NODES[node][3];r.wait=4;}
/** put her at the nearest node (after an encounter she stays where she was seen) */
export function setAt(r,x,z,zone){let best='',bd=1e9;for(const k in NODES){const n=NODES[k];if(n[1]>.5&&n[3]!=='roof')continue;if(zone&&n[3]!==zone)continue;const d=Math.hypot(n[0]-x,n[2]-z);if(d<bd){bd=d;best=k;}}
  if(!best)return;r.node=best;r.to='';r.x=NODES[best][0];r.y=nodeY(best);r.z=NODES[best][2];r.zone=NODES[best][3];r.wait=3+Math.random()*4;}
/** advance; playerZone = the room you're in; emit(kind,x,z,zone,lvl): 'step' | 'creak' | 'knock' | 'scratch' */
export function update(r,dt,playerZone,busy,rand,emit){
  if(!r.on||busy)return;
  r.t+=dt;
  if(!r.to){
    r.wait-=dt;
    if(r.wait<=0){const opts=ADJ[r.node],away=opts.filter(n=>NODES[n][3]!==playerZone),pool=away.length?away:opts;r.to=pool[Math.floor(rand()*pool.length)]||'';}
    else if(r.t>r.creakAt){r.creakAt=r.t+7+rand()*12;emit(r.y>.5&&r.zone!=='roof'?'scratch':rand()<.3?'knock':'creak',r.x,r.z,r.zone,lvlOf(r.node));}
    return;
  }
  const [tx,ty,tz,tzone]=NODES[r.to],dx=tx-r.x,dz=tz-r.z,d=Math.hypot(dx,dz),st=R.SPEED*dt;
  if(d<=st){r.x=tx;r.z=tz;r.y=nodeY(r.to);r.node=r.to;r.zone=tzone;r.to='';r.wait=R.PAUSE_MIN+rand()*(R.PAUSE_MAX-R.PAUSE_MIN);}
  else{r.x+=dx/d*st;r.z+=dz/d*st;r.y+=(nodeY(r.to)-r.y)*Math.min(1,dt*1.5);if(d<1.2)r.zone=tzone;}
  r.moved+=st;r.stepAcc+=st;
  if(r.stepAcc>=R.STEP){r.stepAcc-=R.STEP;r.steps++;emit(r.y>.5&&r.zone!=='roof'?'scratch':'step',r.x,r.z,r.zone,lvlOf(r.node));}
}
