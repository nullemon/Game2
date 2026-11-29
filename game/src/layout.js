/* v8 house layout (placeholder until blender/LAYOUT_V8.md lands): rooms, levels, collision walls, doors, interactable
   spots, furniture and the Watcher's waypoint graph. Pure data + small helpers, no three.js.
   Coordinates: game metres, x right, z toward the road (+) / into the house (−), y up. Front door at (0,0).
   Level 0 = ground floor (+ the yard/road outside), level 1 = rooftop terrace (y = ROOF_Y).
   The living room is the old foyer (interior_foyer.glb, unchanged). The END of the long hallway and THE ROOM are the old
   interior_back.glb (corridor stub + back room) shifted by BACK_DZ along z. Everything in between is placeholder geometry
   (house.js) built from this file, so swapping in the real LAYOUT_V8 numbers is a data edit. */
export const ROOF_Y=3.35, BACK_DZ=-15.48, HALL_X=1.41, EYE=1.62;
/* rooms: id → [minX,maxX,minZ,maxZ,level,label,surface] */
export const ROOMS={
  living:[-5.4,5.4,-5.25,-.17,0,'Living room','tile'],
  hall:[-1.41,1.41,-23.1,-5.25,0,'Hallway','floor'],
  kitchen:[-6.3,-1.65,-12.0,-5.6,0,'Kitchen','tile'],
  storage:[-6.3,-1.65,-15.0,-12.2,0,'Storage','floor'],
  parents:[-6.3,-1.65,-20.9,-15.2,0,"Parents' room",'floor'],
  guest:[1.65,6.3,-10.6,-5.6,0,'Guest bedroom','floor'],
  cousin2:[1.65,6.3,-15.0,-10.8,0,"Cousin 2's room",'floor'],
  stairs:[1.65,6.3,-16.9,-15.1,0,'Stairs','floor'],
  room:[-2.35,2.35,-27.97,-23.1,0,'The room','floor'],
  roof:[-6.3,6.3,-21.0,-5.6,1,'Rooftop','roof']
};
/** the dark section of the hallway (no lamp reaches it) */
export const DARK=[-20.9,-15.4];
/* the stairs: run along +x from STAIR_X0 (y 0) to STAIR_X1 (y ROOF_Y) inside the stairwell band */
export const STAIR={x0:2.3,x1:5.7,z0:-16.9,z1:-15.1};
const W=(x0,z0,x1,z1,t=.2)=>{const a=Math.min(x0,x1),b=Math.max(x0,x1),c=Math.min(z0,z1),d=Math.max(z0,z1);return [a-(a===b?t/2:0),c-(c===d?t/2:0),b+(a===b?t/2:0),d+(c===d?t/2:0)];};
/** a wall line along z at x from z0..z1 with door gaps [[za,zb],…] */
function lineZ(x,z0,z1,gaps=[]){const out=[];let a=Math.max(z0,z1),lo=Math.min(z0,z1);const g=gaps.map(p=>[Math.max(p[0],p[1]),Math.min(p[0],p[1])]).sort((p,q)=>q[0]-p[0]);
  for(const [ga,gb] of g){if(ga<a)out.push(W(x,a,x,ga));a=gb;}if(a>lo)out.push(W(x,a,x,lo));return out;}
function lineX(z,x0,x1,gaps=[]){const out=[];let a=Math.min(x0,x1);const hi=Math.max(x0,x1);for(const [ga,gb] of gaps.slice().sort((p,q)=>p[0]-q[0])){if(ga>a)out.push(W(a,z,ga,z));a=gb;}if(a<hi)out.push(W(a,z,hi,z));return out;}
/* door gaps */
export const DOORS={
  hall_living:{x:0,z:-5.35,w:3.2,a:'living',b:'hall'},
  kitchen:{x:-1.53,z:-7.1,w:1.0,a:'hall',b:'kitchen',axis:'z'},
  storage:{x:-1.53,z:-13.5,w:1.0,a:'hall',b:'storage',axis:'z'},
  parents:{x:-1.53,z:-16.3,w:1.0,a:'hall',b:'parents',axis:'z'},
  guest:{x:1.53,z:-6.8,w:1.0,a:'hall',b:'guest',axis:'z'},
  cousin2:{x:1.53,z:-11.9,w:1.0,a:'hall',b:'cousin2',axis:'z'},
  stairs:{x:1.53,z:-16.0,w:1.2,a:'hall',b:'stairs',axis:'z'},
  bath:{x:1.53,z:-18.6,w:1.0,a:'hall',b:'',axis:'z',closed:true},
  room:{x:0,z:-23.1,w:1.55,a:'hall',b:'room'},
  front:{x:0,z:0,w:1.62,a:'living',b:'out'}
};
const gap=d=>[[d.z+d.w/2,d.z-d.w/2]];
/* ground-floor walls of the new part (the living room and the shifted back room bring their own, see rules.js) */
export const WALLS0=[
  ...lineZ(-1.53,-5.35,-20.8,[...gap(DOORS.kitchen),...gap(DOORS.storage),...gap(DOORS.parents)]),
  ...lineZ(1.53,-5.35,-20.8,[...gap(DOORS.guest),...gap(DOORS.cousin2),...gap(DOORS.stairs)]),
  ...lineZ(-6.4,-5.4,-21.0),...lineZ(6.4,-5.4,-21.0),
  ...lineX(-5.5,-6.4,-1.53),...lineX(-5.5,1.53,6.4),
  ...lineX(-12.1,-6.4,-1.53),...lineX(-15.1,-6.4,-1.53),...lineX(-21.0,-6.4,-1.53),
  ...lineX(-10.7,1.53,6.4),...lineX(-15.0,1.53,6.4),...lineX(-17.0,1.53,6.4),...lineX(-21.0,1.53,6.4),
  W(1.53,-17.0,1.53,-20.8),/* bathroom: a shut door, never opens */
];
/* rooftop: parapet, the stair hole railing, water tank, clothes-line posts */
export const WALLS1=[
  ...lineZ(-6.45,-5.45,-21.05),...lineZ(6.45,-5.45,-21.05),...lineX(-5.45,-6.45,6.45),...lineX(-21.05,-6.45,6.45),
  W(2.2,-15.0,5.7,-15.0,.12),W(2.2,-17.0,5.7,-17.0,.12),W(2.2,-15.0,2.2,-17.0,.12),
  [-5.3,-19.6,-3.7,-18.0],/* water tank */
  [-5.9,-9.05,-5.75,-8.9],[5.75,-9.05,5.9,-8.9],[-5.9,-13.05,-5.75,-12.9],[5.75,-13.05,5.9,-12.9]
];
/* furniture: [id, room, x,z, w,d, h, kind]  (collision + placeholder visuals) */
export const FURN=[
  /* kitchen + dining */
  ['dtable','kitchen',-3.9,-7.6,1.6,.95,.76,'table'],['chair1','kitchen',-4.95,-7.6,.45,.45,.9,'chair'],['chair2','kitchen',-2.85,-7.6,.45,.45,.9,'chair'],
  ['chair3','kitchen',-3.9,-8.4,.45,.45,.9,'chair'],['chair4','kitchen',-3.9,-6.8,.45,.45,.9,'chair'],
  ['counter','kitchen',-5.95,-10.0,.65,3.4,.9,'counter'],['stove','kitchen',-4.2,-11.65,1.4,.6,.9,'stove'],['sink','kitchen',-2.6,-11.65,1.1,.6,.9,'sink'],['shelf_k','kitchen',-6.1,-6.4,.35,1.2,1.9,'shelf'],
  /* storage */
  ['sh1','storage',-6.0,-13.6,.5,2.4,2.0,'shelf'],['box1','storage',-4.6,-14.55,.6,.55,.55,'box'],['box2','storage',-3.6,-14.6,.55,.5,.8,'box'],['box3','storage',-2.3,-12.6,.7,.55,.6,'box'],['trunk','storage',-4.4,-12.65,.9,.5,.5,'trunk'],
  /* parents */
  ['pbed','parents',-4.6,-18.9,1.8,2.1,.55,'bed'],['cupboard','parents',-6.0,-16.2,.6,1.4,2.1,'cupboard'],['pdesk','parents',-2.3,-20.4,.9,.5,.8,'table'],
  /* guest bedroom: one bed + two floor mattresses */
  ['gbed','guest',5.25,-8.6,1.9,2.0,.55,'bed'],['mat1','guest',2.95,-9.3,.9,1.9,.18,'mattress'],['mat2','guest',4.0,-6.6,1.9,.9,.18,'mattress'],
  /* cousin 2 */
  ['cbed','cousin2',5.25,-13.4,1.9,2.2,.55,'bed'],['cdesk','cousin2',2.2,-14.55,1.0,.55,.78,'table'],['cposters','cousin2',6.3,-12.0,.05,1.5,1.6,'poster'],
  /* the living room TV on the small cabinet left of the hall opening (on the old box at -2.05,-4.95) */
  ['tv','living',-2.05,-4.95,.74,.5,1.25,'tv']
];
/** collision boxes for a level from FURN (h > .1 blocks) */
export function furnBoxes(){return FURN.filter(f=>f[7]!=='poster'&&f[7]!=='tv').map(f=>[f[2]-f[4]/2,f[3]-f[5]/2,f[2]+f[4]/2,f[3]+f[5]/2]);}
/* where the lamps are (power ON): [x,y,z, radius] — placeholder vertex lighting; none in the dark section */
export const LAMPS=[[-1.2,2.7,-7.0,4.5],[0,2.7,-10.5,4.2],[0,2.7,-14.0,3.6],[-4.0,2.7,-8.6,5.5],[-4.0,2.7,-13.6,3.4],[-4.0,2.7,-18.0,4.4],[4.0,2.7,-8.1,4.8],[4.0,2.7,-12.9,4.4],[4.0,2.7,-16.0,3]];
/* Watcher waypoint graph: id → [x, y, z, zone]  (y>0.5 on level 0 = ceiling-crawl spot) */
export const NODES={
  L1:[-3.6,0,-1.4,'living'],L2:[3.6,0,-1.6,'living'],L3:[-3.9,0,-4.2,'living'],L4:[3.9,0,-3.9,'living'],L5:[0,0,-3.2,'living'],
  H1:[0,0,-6.2,'hall'],H2:[0,0,-9.0,'hall'],H3:[0,0,-12.0,'hall'],H4:[0,0,-15.0,'hall'],H5:[0,0,-18.0,'hall'],H6:[0,0,-21.5,'hall'],
  K1:[-3.4,0,-9.6,'kitchen'],K2:[-2.4,0,-6.4,'kitchen'],S1:[-3.2,0,-13.6,'storage'],P1:[-3.0,0,-17.2,'parents'],P2:[-3.4,0,-20.2,'parents'],
  G1:[3.6,0,-8.0,'guest'],C1:[3.6,0,-12.6,'cousin2'],T1:[3.2,0,-16.0,'stairs'],
  R1:[0,0,-24.6,'room'],R2:[1.4,0,-26.4,'room'],R3:[-1.3,0,-25.6,'room'],
  /* ceiling crawl (upside down on the hallway / living-room ceiling) */
  c1:[0,2.72,-7.6,'hall'],c2:[0,2.72,-11.4,'hall'],c3:[0,2.72,-16.4,'hall'],c4:[0,2.72,-19.8,'hall'],c5:[-1.8,2.72,-3.0,'living'],
  /* roof */
  F1:[-3.0,0,-9.5,'roof'],F2:[3.0,0,-9.0,'roof'],F3:[-3.6,0,-16.8,'roof'],F4:[0,0,-20.0,'roof']
};
const EDGES=[['L1','L5'],['L2','L5'],['L1','L3'],['L2','L4'],['L3','L5'],['L4','L5'],['L5','H1'],['H1','H2'],['H2','H3'],['H3','H4'],['H4','H5'],['H5','H6'],['H6','R1'],['R1','R2'],['R1','R3'],['R2','R3'],
  ['H1','K2'],['K2','K1'],['H3','S1'],['H4','P1'],['P1','P2'],['H1','G1'],['H3','C1'],['H4','T1'],['T1','F2'],['F1','F2'],['F2','F3'],['F3','F4'],['F1','F3'],
  ['H1','c1'],['c1','c2'],['c2','c3'],['c3','c4'],['L5','c5']];
export const ADJ={};for(const k in NODES)ADJ[k]=[];for(const [a,b] of EDGES){ADJ[a].push(b);ADJ[b].push(a);}
/** which room a point is in (level-aware); '' outside every room */
export function roomAt(x,z,lvl=0,m=0){for(const k in ROOMS){const r=ROOMS[k];if(r[4]!==lvl)continue;if(x>r[0]+m&&x<r[1]-m&&z>r[2]+m&&z<r[3]-m)return k;}return '';}
/** inside the stairwell band */
export const onStairs=(x,z)=>x>ROOMS.stairs[0]&&x<6.4&&z>STAIR.z0&&z<STAIR.z1;
/** floor height under (x,z) on a level */
export function floorY(x,z,lvl){if(lvl===1)return ROOF_Y;if(onStairs(x,z))return Math.max(0,Math.min(1,(x-STAIR.x0)/(STAIR.x1-STAIR.x0)))*ROOF_Y;return 0;}
/** level change on the stairs: returns the new level */
export function levelAt(x,z,lvl){if(!onStairs(x,z))return lvl;if(lvl===0&&x>STAIR.x1)return 1;if(lvl===1&&x<STAIR.x1-.05)return 0;return lvl;}
/* the checklist rooms at midnight */
export const SEARCH=['living','parents','kitchen','cousin2','roof'];
