import * as T from 'three';
import {group,mat,unlit,box,orb,cyl,rod,quad,surf,mesh,bake,tex,halo,label,rng} from './scenery.js';
import {lantern} from './outdoors.js';
export function door(scene,m,x,y,z,w,h,marked=false){
 const pivot=group(null,x,y,z);const s=w/2;
 box(pivot,m.door,s,h/2,0,w,h,.106);for(const offset of [-.068,.068]){
 for(const c of [.27,.73])for(const yy of [.30,.722]){
   const cx=w*c,my=h*yy;box(pivot,m.wood,cx,my,offset,w*.387,h*.364,.038);box(pivot,m.faded,cx,my,offset*1.29,w*.288,h*.281,.024);
 }
 for(const dy of [.21,h-.25])box(pivot,m.iron,.067,dy,offset,.125,.115,.056);
 box(pivot,m.iron,w*.86,h*.452,offset,.106,.24,.057);orb(pivot,m.brass,w*.86,h*.470,offset*1.78,.062,.052,.050);orb(pivot,m.dark,w*.86,h*.407,offset*1.6,.013,.018,.012);
 }
 if(marked){for(let i=0;i<3;i++)rod(pivot,m.wood,.51+i*.047,h*.69, .104,.44+i*.048,h*.80,.104,.009);}
 return bake(pivot,scene);
}
const ran=rng(520);
function oldPortrait(c,w,h){
 const g=c.createRadialGradient(w*.6,h*.32,10,w*.55,h*.52,w*.68);g.addColorStop(0,'#ab987a');g.addColorStop(.8,'#423d32');g.addColorStop(1,'#292622');c.fillStyle=g;c.fillRect(0,0,w,h);
 function ellipse(x,y,rx,ry,v){c.beginPath();c.ellipse(x*w,y*h,rx*w,ry*h,0,0,Math.PI*2);c.fillStyle=v;c.fill();}
 ellipse(.68,.84,.26,.43,'#2e2b27');ellipse(.65,.35,.117,.235,'#2b2420');ellipse(.65,.37,.081,.152,'#987d61');ellipse(.645,.225,.097,.081,'#302722');ellipse(.625,.365,.017,.012,'#2a2824');ellipse(.676,.365,.017,.012,'#2a2824');ellipse(.655,.443,.022,.008,'#4b3d34');ellipse(.65,.329,.011,.018,'#663b32');
 ellipse(.31,.84,.27,.395,'#5b5546');ellipse(.32,.42,.112,.161,'#2f2924');ellipse(.32,.454,.084,.135,'#8e7256');ellipse(.297,.448,.019,.011,'#2f2b25');ellipse(.348,.447,.017,.011,'#2f2b25');ellipse(.32,.502,.033,.012,'#352d26');
 c.fillStyle='#b3a385';c.fillRect(9,h-25,w-18,13);
 for(let i=0;i<8600;i++){const a=ran();c.fillStyle=a>.5?'rgba(232,222,194,.13)':'rgba(16,16,12,.18)';c.fillRect(ran()*w,ran()*h,1+ran()*3,1+ran()*3);}
}
function consoleTable(g,m,x,z,w,d,height){
 box(g,m.faded,x,height,z,w,.096,d);box(g,m.wood,x,height-.13,z,w*.96,.19,d*.87);for(const a of [-1,1])for(const b of [-1,1])box(g,m.wood,x+a*(w/2-.066),(height-.09)/2,z+b*(d/2-.057),.084,height-.09,.079);orb(g,m.brass,x,height-.127,z+d*.47,.032,.028,.027);
}
export function interior(scene,m,gl){
 const g=group(),wl=(x,z,w,d)=>{box(g,m.wall,x,1.50,z,w,3.0,d);box(g,m.skirting,x,.23,z,w+.045,.44,d+.045);box(g,m.wood,x,.45,z,w+.057,.044,d+.057);box(g,m.skirting,x,2.82,z,w+.04,.15,d+.04);};
 box(g,m.tile,0,.028,-2.72,11.14,.08,5.5);box(g,m.tile,0,.023,-6.48,3.18,.08,2.35);box(g,m.tile,0,.022,-10.04,4.99,.08,5.01);
 for(const [x,z,w,d] of [[0,-2.72,11.15,5.49],[0,-6.54,3.20,2.36],[0,-10.1,5.14,5.3]]){
   box(g,m.wood,x,3.02,z,w,.14,d);for(let i=-2;i<=2;i++)box(g,m.faded,x,2.90,z+i*d/5,w,.14,.12);
 }
 for(const x of [-1,1]){
  wl(x*5.57,-2.70,.29,5.5);wl(x*3.53,-5.38,4.0,.27);wl(x*1.53,-6.49,.24,2.23);wl(x*1.58,-7.63,1.81,.28);wl(x*2.50,-10.09,.29,4.90);
  box(g,m.skirting,x*.652,.26,-.20,1.27,.50,.06);box(g,m.skirting,x*4.46,.26,-.20,2.17,.50,.06);
  box(g,m.wall,x*.652,1.55,-.198,1.26,2.13,.055);box(g,m.wall,x*4.45,1.60,-.198,2.16,2.51,.055);
  box(g,m.wall,x*3.22,2.61,-.20,1.80,.55,.05);box(g,m.wall,x*3.22,.65,-.20,1.80,.48,.05);
  box(g,m.wood,x*3.22,1.63,-.245,1.60,1.56,.050);box(g,m.glass,x*3.22,1.63,-.274,1.41,1.35,.026);
  for(const i of [-1,0,1]){box(g,m.faded,x*3.22+i*.684,1.63,-.299,.045,1.36,.031);box(g,m.wood,x*3.22,1.63+i*.658,-.299,1.48,.045,.039);}
  for(let i=0;i<8;i++){const cl=mat(i%2===0?0x565949:0x41493c);box(g,cl,x*3.22+x*(.49+i*.037),1.65,-.389+Math.sin(i*2.3)*.045,.072,1.65,.058);}
  box(g,m.wood,x*.825,1.19,.003,.165,2.38,.51);box(g,m.faded,x*.715,1.17,.055,.087,2.35,.22);
  box(g,m.wood,x*.745,1.17,-7.63,.180,2.34,.44);box(g,m.faded,x*.648,1.15,-7.62,.065,2.30,.36);
 }
 wl(0,-12.49,5.10,.28);box(g,m.wood,0,2.39,.015,1.82,.22,.49);box(g,m.wood,0,2.35,-7.62,1.57,.22,.48);box(g,m.wall,0,2.73,-7.63,1.52,.52,.28);
 box(g,m.skirting,0,.058,-7.65,1.36,.095,.47);box(g,m.skirting,0,.057,.03,1.51,.098,.46);
 box(g,m.rug,0,.078,-2.53,1.14,.009,3.63);box(g,m.rug,0,.076,-10.03,1.91,.009,2.70);
 // Foyer console and photograph, placed in the spill of the first lamp.
 consoleTable(g,m,-1.34,-3.34,.72,.42,.94);box(g,m.faded,-1.10,1.219,-3.31,.43,.48,.084,-.16);box(g,m.dark,-1.10,1.222,-3.261,.379,.426,.034,-.16);const portrait=label(g,-1.10,1.222,-3.238,.332,.384,oldPortrait);portrait.rotation.x=-.16;
 orb(g,m.iron,-1.56,1.006,-3.39,.12,.026,.104);orb(g,m.brass,-1.53,1.033,-3.39,.039,.017,.043);
 const foyerGlow=lantern(scene,g,m,gl,-1.37,1.88,-3.25,.79);
 const hallGlow=lantern(scene,g,m,gl,-1.285,2.06,-6.21,.72);
 const roomGlow=lantern(scene,g,m,gl,-1.80,1.74,-9.46,.63);
 consoleTable(g,m,2.99,-3.35,1.0,.60,.92);box(g,m.faded,2.90,1.122,-3.32,.64,.31,.31);box(g,m.iron,2.89,1.12,-3.153,.59,.24,.027);
 for(let i=0;i<10;i++)box(g,m.dark,2.66+i*.031,1.113,-3.133,.013,.159,.017);
 orb(g,m.brass,3.07,1.143,-3.126,.049,.049,.025);box(g,m.lightGlass,2.97,1.200,-3.127,.17,.025,.010);rod(g,m.iron,2.70,1.25,-3.35,2.24,1.61,-3.36,.012);
 consoleTable(g,m,-3.02,-4.42,1.0,.53,1.02);box(g,m.wood,-2.89,1.10,-4.27,.45,.073,.33,0,-.16);box(g,m.paper,-2.89,1.14,-4.27,.402,.026,.29,0,-.16);
 for(let i=0;i<5;i++)box(g,m.faded,-2.91,1.156,-4.36+i*.036,.33-i*.023,.002,.008,0,-.16);
 const fabric=mat(0x5a4938), red=mat(0x715446), stripe=mat(0x93816c);
 box(g,m.wood,3.29,.34,-4.54,1.96,.23,.66);box(g,fabric,3.29,.57,-4.55,1.94,.27,.66);box(g,fabric,3.29,.87,-4.80,1.94,.64,.22,-.10);
 for(const x of [2.10,4.48]){box(g,m.faded,x,.61,-4.52,.13,.12,.71);box(g,m.wood,x,.31,-4.50,.13,.58,.57);}
 for(const x of [2.71,3.58]){orb(g,red,x,.76,-4.62,.29,.23,.116,true);orb(g,stripe,x,.76,-4.52,.14,.14,.034,true);}
 box(g,m.wood,-4.75,.97,-2.68,.55,1.89,2.46);box(g,m.dark,-4.443,1.04,-2.68,.065,1.52,2.24);
 for(let i=0;i<4;i++){let y=.38+i*.421;box(g,m.faded,-4.38,y,-2.68,.44,.076,2.28);for(let j=0;j<13;j++)if(ran()>.18)box(g,[red,fabric,stripe,m.damp,m.faded][(j+i)%5],-4.36,y+.16,-3.53+j*.151,.19,.20+ran()*.12,.117,ran()*.28,0,0);}
 consoleTable(g,m,0,-11.46,1.59,.38,.85);box(g,m.faded,0,1.55,-11.61,1.15,1.49,.14);box(g,m.iron,0,1.55,-11.518,1.01,1.35,.065);box(g,m.blackGlass,0,1.55,-11.474,.892,1.23,.023);
 for(const [x,z,w] of [[-2.05,-10.54,.64],[1.93,-11.18,.65]]){
  box(g,m.wood,x,.65,z,w,1.19,x<0?2.7:1.9);box(g,m.faded,x,1.27,z,w+.06,.13,x<0?2.74:1.98);
 }
 const subdued=unlit(0x766b4d);box(g,subdued,.348,1.552,-11.458,.034,1.07,.005,0,0,.11);box(g,subdued,0,2.102,-11.458,.78,.027,.005,0,0,.02);
 const shell=bake(g,scene);
 const cloth=group(null,0,0,-11.45);
 const N=13;
 for(let i=0;i<N;i++){
  const fold=(j,bt)=>[(j/N-.5)*(bt?1.35:1.20),bt?.79+.05*Math.cos(j*1.85):2.329-.03*Math.cos(j*.7),.10+.069*Math.sin(j*1.66)+(bt?.088:0)];
  quad(cloth,m.cloth,fold(i,true),fold(i+1,true),fold(i+1,false),fold(i,false));
 }
 const sheet=bake(cloth,scene);
 // A figure exists only in the mirror plane. The doorway behind the player stays empty.
 const vision=group(null,0,0,-11.456);
 label(vision,0,1.553,.010,.880,1.218,(c,w,h)=>{
   const gr=c.createLinearGradient(0,0,w,h);gr.addColorStop(0,'#504a40');gr.addColorStop(.49,'#333834');gr.addColorStop(1,'#191e20');c.fillStyle=gr;c.fillRect(0,0,w,h);
   function path(col,fn){c.beginPath();fn(c);c.closePath();c.fillStyle=col;c.fill();}
   const el=(x,y,a,b,col,angle=0)=>path(col,p=>p.ellipse(x*w,y*h,a*w,b*h,angle,0,Math.PI*2));
   const shaded=(x,y,s,t,light,dark)=>{const g=c.createRadialGradient(x*w,y*h,s*w,x*w,y*h,t*w);g.addColorStop(0,light);g.addColorStop(1,dark);return g;};
   path('#242724',p=>{p.moveTo(w*.10,h*.05);p.lineTo(w*.57,h*.15);p.lineTo(w*.58,h*.98);p.lineTo(w*.11,h);});
   path('#756953',p=>{p.moveTo(w*.53,h*.20);p.lineTo(w*.56,h*.19);p.lineTo(w*.56,h*.88);p.lineTo(w*.55,h*.95);});
   const shape=shaded(.53,.58,.025,.64,'#433e34','#171c1a');
   path(shape,p=>{p.moveTo(w*.17,h);p.bezierCurveTo(w*.22,h*.70,w*.28,h*.67,w*.39,h*.64);p.bezierCurveTo(w*.49,h*.60,w*.45,h*.50,w*.52,h*.50);p.bezierCurveTo(w*.62,h*.53,w*.61,h*.61,w*.65,h*.64);p.bezierCurveTo(w*.79,h*.66,w*.80,h*.79,w*.82,h);});
   el(.514,.45,.133,.216,'#20221e',-.10);el(.48,.453,.026,.065,'#655d4f',-.08);el(.618,.451,.022,.068,'#4e473b',.1);
   const face=shaded(.515,.429,.013,.142,'#9c8a6d','#4b463c');
   path(face,p=>{p.moveTo(w*.406,h*.389);p.bezierCurveTo(w*.42,h*.332,w*.45,h*.296,w*.501,h*.299);p.bezierCurveTo(w*.55,h*.334,w*.608,h*.298,w*.62,h*.391);p.bezierCurveTo(w*.621,h*.496,w*.598,h*.580,w*.551,h*.602);p.bezierCurveTo(w*.474,h*.604,w*.423,h*.553,w*.406,h*.389);});
   el(.467,.434,.038,.019,'#332e28',-.07);el(.565,.433,.040,.019,'#302c25',.09);el(.470,.435,.015,.022,'#141715');el(.569,.435,.015,.022,'#141715');el(.466,.431,.006,.007,'#c9b797');el(.563,.432,.006,.007,'#c6b698');
   el(.518,.473,.018,.039,'#92816a',-.08);el(.52,.501,.022,.010,'#635746');
   path('#382b27',p=>{p.moveTo(w*.462,h*.528);p.bezierCurveTo(w*.492,h*.551,w*.538,h*.553,w*.579,h*.509);p.bezierCurveTo(w*.569,h*.559,w*.494,h*.582,w*.462,h*.528);});
   path('#ad9c81',p=>{p.moveTo(w*.482,h*.542);p.bezierCurveTo(w*.517,h*.551,w*.544,h*.539,w*.565,h*.525);p.bezierCurveTo(w*.549,h*.551,w*.510,h*.559,w*.482,h*.542);});
   const sr=rng(192);for(let i=0;i<700;i++){const x=sr(),y=sr(),r=sr();el(x,y,r*.046,r*.042,`rgba(140,143,131,${.01+sr()*.044})`);}for(let i=0;i<9400;i++){c.fillStyle=sr()<.50?'rgba(207,201,173,.07)':'rgba(18,17,16,.12)';c.fillRect(sr()*w,sr()*h,1+sr()*3,1+sr()*2);}
   const fog=c.createRadialGradient(w*.50,h*.50,w*.10,w*.50,h*.50,w*.63);fog.addColorStop(0,'rgba(10,12,13,0)');fog.addColorStop(1,'rgba(10,12,13,.79)');c.fillStyle=fog;c.fillRect(0,0,w,h);
 });
 const apparition=bake(vision,scene);apparition.visible=false;
 const front=door(scene,m,-.75,.08,.015,1.50,2.28),room=door(scene,m,-.671,.09,-7.62,1.342,2.21,true);
 return {front,room,sheet,apparition,foyerGlow,hallGlow,roomGlow,shell};
}
