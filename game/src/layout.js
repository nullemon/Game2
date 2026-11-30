/* v8 house layout — the numbers of blender/LAYOUT_V8.md (the env-art contract). Pure data + helpers, no three.js.
   Game metres, x right, +z toward the road, y up; front door at (0,0). Level 0 = ground floor (+ yard/road),
   level 1 = rooftop terrace (y ROOF_Y). Until the v8 scenes stream in, house.js builds placeholder geometry from this. */
export const ROOF_Y=3.30, BACK_DZ=-10.5, EYE=1.62, CEIL=2.95;
const wall=(x,z,w,d)=>[x-w/2,z-d/2,x+w/2,z+d/2];
/* rooms (inner faces): id → [minX,maxX,minZ,maxZ,level,label,footstep surface] */
export const ROOMS={
  living:[-5.425,5.425,-5.2,-.2,0,'Living room','tile'],
  hall:[-.7,.7,-18.0,-5.2,0,'Hallway','floor'],
  kitchen:[-5.425,-.85,-9.6,-5.5,0,'Kitchen','tile'],
  storage:[-5.425,-.85,-12.55,-9.75,0,'Storage','floor'],
  guest:[.85,5.425,-9.3,-5.5,0,'Guest bedroom','floor'],
  cousin2:[.85,5.425,-12.55,-9.45,0,"Cousin 2's room",'floor'],
  stairfoot:[-3.05,-.7,-13.9,-12.9,0,'Stairs','floor'],
  stairs:[-3.05,-1.85,-18.5,-13.9,0,'Stairs','floor'],
  parents:[.85,3.05,-18.0,-12.9,0,"Parents' room",'floor'],
  room:[-2.35,2.35,-22.83,-18.26,0,'The room','floor'],
  roof:[-3.05,3.05,-22.83,-13.0,1,'Rooftop','roof']
};
/** the dark section of the hallway (dead bulb) */
export const DARK=[-18.0,-14.1];
/* the flight: x -3.05..-1.85, rising toward −z, y = ROOF_Y·clamp((−13.9−z)/4.1) */
export const STAIR={x0:-3.05,x1:-1.85,zb:-13.9,zt:-18.0,zl:-18.5};
/* doors (LAYOUT §4): hinge pivot + closed collider; open = no collider */
export const DOORS={
  storage:{x:-.775,z:-10.75,w:.9,axis:'z',a:'hall',b:'storage',col:wall(-.775,-10.75,.12,.9)},
  guest:{x:.775,z:-8.65,w:.9,axis:'z',a:'hall',b:'guest',col:wall(.775,-8.65,.12,.9)},
  cousin2:{x:.775,z:-10.2,w:.9,axis:'z',a:'hall',b:'cousin2',col:wall(.775,-10.2,.12,.9)},
  parents:{x:.775,z:-13.65,w:.9,axis:'z',a:'hall',b:'parents',col:wall(.775,-13.65,.12,.9)},
  dining:{x:-.775,z:-6.7,w:1.6,axis:'z',a:'hall',b:'kitchen'},
  stairfoot:{x:-.775,z:-13.4,w:1.0,axis:'z',a:'hall',b:'stairfoot'},
  arch:{x:0,z:-5.35,w:1.4,a:'living',b:'hall'},
  room:{x:0,z:-18.12,w:1.34,a:'hall',b:'room',col:wall(0,-18.12,1.55,.28)},
  front:{x:0,z:0,w:1.62,a:'living',b:'out'}
};
/* ground-floor walls of the new house (LAYOUT §3.3) */
export const WALLS0=[
  wall(-3.17,-5.35,4.94,.30),wall(3.17,-5.35,4.94,.30),
  wall(-5.58,-9.05,.34,7.4),wall(5.58,-9.05,.34,7.4),wall(-3.16,-12.72,4.92,.36),wall(3.16,-12.72,4.92,.36),
  wall(-.775,-5.70,.15,.40),wall(-.775,-8.55,.15,2.10),wall(-.775,-9.925,.15,.75),wall(-.775,-11.875,.15,1.35),
  wall(.775,-6.85,.15,2.70),wall(.775,-9.425,.15,.65),wall(.775,-11.60,.15,1.90),
  wall(-3.14,-9.675,4.58,.15),wall(3.14,-9.375,4.58,.15),
  wall(-3.125,-15.51,.15,5.30),wall(3.125,-15.51,.15,5.30),wall(-2.91,-18.12,.58,.28),wall(2.91,-18.12,.58,.28),
  wall(-.775,-15.96,.15,4.12),wall(-1.775,-15.96,.15,4.12),wall(.775,-13.05,.15,.30),wall(.775,-16.06,.15,3.92),
  wall(-1.59,-18.12,1.85,.28),wall(1.59,-18.12,1.85,.28),wall(-1.11,-18.12,.79,.28),wall(1.11,-18.12,.79,.28),
  wall(-2.49,-20.54,.28,5.1),wall(2.49,-20.54,.28,5.1),wall(0,-22.97,5,.29),
  /* the stair foot's back (the flight's low end is open to the landing) */
  wall(-1.3,-13.97,1.0,.12)
];
/* furniture colliders + placeholder visuals: [id,x,z,w,d,h,kind] (LAYOUT §6) */
export const FURN=[
  ['room_mirror',0,-21.95,1.58,.39,1.9,'dresser'],['room_alm1',-2.05,-21.04,.65,2.7,2.0,'almirah'],['room_alm2',1.93,-21.68,.67,1.93,1.9,'almirah'],['room_trunk',-2.06,-18.82,.50,.88,.6,'trunk'],['room_charpai',2.03,-19.36,.62,.84,.5,'bed'],
  ['tv',5.15,-3.55,.6,1.2,.9,'tv'],
  ['dining_table',-2.30,-6.75,2.4,1.9,.76,'table'],
  ['counter_l',-5.125,-8.30,.60,2.6,.9,'counter'],['counter_b',-3.85,-9.30,3.25,.60,.9,'counter'],['grocery',-1.55,-9.42,1.1,.36,1.9,'shelf'],
  ['box1',-1.45,-12.2,.6,.6,.9,'box'],['box2',-2.7,-12.25,.9,.55,.55,'trunk'],['box3',-3.95,-12.3,1.0,.45,1.9,'shelf'],['box4',-5.1,-11.2,.6,1.4,1.5,'shelf'],['box5',-4.9,-10.2,.6,.6,.6,'box'],
  ['cupboard_hide',3.5,-9.0,1.3,.55,2.0,'almirah'],
  ['bed_cousin2',4.33,-11.88,1.95,1.15,.5,'bed'],['desk_cousin2',1.7,-9.85,1.1,.55,.76,'table'],
  ['bed_parents',2.30,-15.9,1.5,1.95,.5,'bed'],['almirah_parents',1.40,-17.68,.9,.55,2.0,'almirah']
];
/* the guest-room cots: soft colliders (you can crawl under them to hide) */
export const BEDS=[['bed_you',1.70,-6.55],['bed_cousin',2.95,-6.55],['bed_sister',4.20,-6.55]];
export function furnBoxes(){return [...FURN.map(f=>wall(f[1],f[2],f[3],f[4])),...BEDS.map(b=>wall(b[1],b[2],.9,1.95))];}
/* rooftop walls (LAYOUT §3.4) */
export const WALLS1=[
  wall(0,-12.85,6.4,.12),wall(-3.125,-15.51,.15,5.3),wall(3.125,-15.51,.15,5.3),
  wall(-2.555,-20.55,.15,4.85),wall(2.555,-20.55,.15,4.85),wall(0,-22.97,5.26,.15),wall(-2.84,-18.12,.72,.15),wall(2.84,-18.12,.72,.15),
  wall(-1.70,-16.75,.15,3.5),wall(-2.40,-15.05,1.55,.15),wall(1.45,-21.55,1.30,1.30),wall(-1.875,-18.55,.35,.12),
  wall(-3.2,-16.0,.12,5.2)
];
/* placeholder lamps (power ON): [x,y,z,radius] — none in the dark section */
export const LAMPS=[[0,2.8,-7.0,4.2],[0,2.8,-11.2,3.6],[-3.1,2.8,-7.5,4.6],[-3.1,2.8,-11.1,3.4],[3.1,2.8,-7.4,4.2],[3.1,2.8,-11.0,3.8],[1.95,2.8,-15.4,3.2]];
/* waypoint graph (LAYOUT §8): id → [x,y,z,zone]  (ceiling crawl spots y 2.9; roof nodes y ROOF_Y) */
export const NODES={
  L0:[0,0,-1.2,'living'],L1:[-3,0,-2,'living'],L2:[2.9,0,-2.1,'living'],L4:[4.2,0,-3.4,'living'],L3:[0,0,-4.6,'living'],
  H0:[0,0,-5.8,'hall'],D0:[-1.4,0,-6.7,'kitchen'],D1:[-2.3,0,-8.0,'kitchen'],D2:[-3.8,0,-6.2,'kitchen'],K0:[-3.7,0,-8.6,'kitchen'],K1:[-4.5,0,-7.7,'kitchen'],
  H1:[0,0,-8.65,'hall'],G0:[1.6,0,-8.3,'guest'],G1:[2.3,0,-7.75,'guest'],G2:[3.9,0,-7.9,'guest'],
  H2:[0,0,-10.4,'hall'],S0:[-1.6,0,-10.75,'storage'],S1:[-3.4,0,-11.2,'storage'],C0:[1.6,0,-10.2,'cousin2'],C1:[3.2,0,-10.6,'cousin2'],
  H3:[0,0,-12.7,'hall'],SF0:[-1.8,0,-13.4,'stairfoot'],P0:[1.6,0,-13.65,'parents'],P1:[1.4,0,-15.9,'parents'],
  H4:[0,0,-15.8,'hall'],H5:[0,0,-17.6,'hall'],RM0:[0,0,-19,'room'],RM1:[0,0,-20.6,'room'],
  R0:[-2.55,3.3,-19.1,'roof'],R1:[.5,3.3,-20.4,'roof'],R2:[.8,3.3,-14.4,'roof'],
  /* ceiling crawl (belly to the ceiling) */
  c1:[0,2.95,-7.6,'hall'],c2:[0,2.95,-9.9,'hall'],c3:[0,2.95,-12.2,'hall'],c4:[0,2.95,-14.6,'hall'],c5:[0,2.95,-16.9,'hall'],
  c6:[-5.2,2.9,-.4,'living'],c7:[5.2,2.9,-5.0,'living'],c8:[5.2,2.9,-5.7,'guest'],c9:[.95,2.9,-12.4,'cousin2'],c10:[2.2,2.9,-22.7,'room']
};
const EDGES=[['L0','L1'],['L0','L2'],['L0','L3'],['L1','L2'],['L2','L4'],['L4','L3'],['L3','H0'],['H0','H1'],['H0','D0'],['D0','D1'],['D0','D2'],['D1','D2'],['D1','K0'],['K0','K1'],
  ['H1','G0'],['G0','G1'],['G0','G2'],['G1','G2'],['H1','H2'],['H2','S0'],['S0','S1'],['H2','C0'],['C0','C1'],['H2','H3'],['H3','SF0'],['H3','P0'],['P0','P1'],['H3','H4'],['H4','H5'],['H5','RM0'],['RM0','RM1'],
  ['R0','R1'],['R0','R2'],['R1','R2'],['SF0','R0'],
  ['H0','c1'],['c1','c2'],['c2','c3'],['c3','c4'],['c4','c5'],['L1','c6'],['L4','c7'],['G2','c8'],['C1','c9'],['RM1','c10']];
export const ADJ={};for(const k in NODES)ADJ[k]=[];for(const [a,b] of EDGES){ADJ[a].push(b);ADJ[b].push(a);}
/* peek jambs (LAYOUT §8): [jamb x, jamb z, her yaw (faces the opening), zone you must be in, dark-only] — she stands
   0.14 m beside the jamb (away from the opening) and 0.12 m behind the wall face and leans out past it */
export const PEEKS=[[-.85,-7.45,-Math.PI/2,'hall'],[-.85,-11.2,-Math.PI/2,'hall'],[.85,-8.2,Math.PI/2,'hall'],[.85,-9.75,Math.PI/2,'hall'],[.85,-13.2,Math.PI/2,'hall',1],[-.85,-12.95,-Math.PI/2,'hall',1],[.67,-18.2,Math.PI,'hall',1]];
/* dark-section stand spots, reflections */
export const STANDS=[[0,-17.4],[.3,-16.2]];
export const MIRRORS=[[4.80,1.0,-3.55,-1,0,'tv'],[5.40,1.5,-8.1,-1,0,'gwindow'],[-1.10,1.23,-3.30,0,1,'photo']];
/** room at a point (level-aware) */
export function roomAt(x,z,lvl=0,m=0){for(const k in ROOMS){const r=ROOMS[k];if(r[4]!==lvl)continue;if(x>r[0]+m&&x<r[1]-m&&z>r[2]+m&&z<r[3]-m)return k==='stairfoot'?'stairs':k;}return '';}
export const onFlight=(x,z)=>x>STAIR.x0-.1&&x<STAIR.x1+.05&&z<STAIR.zb&&z>STAIR.zl;
const ramp=z=>ROOF_Y*Math.max(0,Math.min(1,(STAIR.zb-z)/(STAIR.zb-STAIR.zt)));
export function floorY(x,z,lvl){if(onFlight(x,z))return ramp(z);return lvl===1?ROOF_Y:0;}
export function levelAt(x,z,lvl){if(onFlight(x,z))return ramp(z)>1.7?1:0;return lvl;}
export const SEARCH=['living','parents','kitchen','cousin2','roof'];
