import * as T from 'three';
import {group,mat,unlit,box,orb,cyl,rod,quad,surf,mesh,bake,tex,halo,label,person,rng} from './scenery.js';
const rnd=rng(116);
const low=(a,b)=>a+(b-a)*rnd();
export function lantern(world,geo,m,gl,x,y,z,sz=1){
  const g=group(geo,x,y,z);g.scale.setScalar(sz);
  box(g,m.iron,0,-.18,0,.23,.068,.23);box(g,m.iron,0,.135,0,.22,.044,.22);orb(g,m.iron,0,.19,0,.164,.084,.164,true);rod(g,m.iron,0,.22,0,0,.34,0,.021);for(const i of [-1,1])for(const j of [-1,1])rod(g,m.iron,i*.088,-.17,j*.088,i*.088,.14,j*.088,.012);
  box(g,unlit(0xf4a557,{transparent:true,opacity:.58}),0,-.025,0,.17,.268,.17);orb(g,unlit(0xffdb9c),0,-.045,0,.047,.088,.047);box(g,m.iron,0,.33,-.12,.04,.04,.25);
  return halo(world,gl,x,y,z,1.5*sz,.65);
}
export function manor(scene,m,gl){
 const g=group();
 const roofing=(p,x,y,z,w,d,rise)=>{
  const h=w/2,f=z+d/2,b=z-d/2;
  quad(p,m.roof,[x-h,y,b],[x-h,y,f],[x,y+rise,f],[x,y+rise,b]);
  quad(p,m.roof,[x,y+rise,b],[x,y+rise,f],[x+h,y,f],[x+h,y,b]);
  const gable=m.limed;surf(p,gable,[[x-h+.23,y-.08,f-.35],[x+h-.23,y-.08,f-.35],[x,y+rise-.1,f-.35]],[0,0,1,0,.5,1]);
  for(const end of [b,f]){rod(p,m.wood,x-h,y-.02,end,x,y+rise,end,.073);rod(p,m.wood,x,y+rise,end,x+h,y-.02,end,.073);}
  rod(p,m.roof,x,y+rise+.045,b,x,y+rise+.045,f,.099);
 };
 const win=(x,y,z,w,h,on=false)=>{
   box(g,m.stone,x,y,z,w+.19,h+.20,.13);box(g,m.dark,x,y,z+.075,w,h,.065);
   box(g,on?m.lightGlass:m.glass,x,y,z+.12,w-.11,h-.13,.023);
   if(on){const curtain=unlit(0x9d5735);for(let i=0;i<5;i++) box(g,curtain,x-w*.37+i*w*.185,y,z+.139,.024+Math.abs(i-2)*.014,h-.13,.012);}
   for(const u of [-1,0,1])box(g,m.wood,x+u*(w/2-.035),y,z+.15,.050,h,.044);
   for(const v of [-1,0,1])box(g,m.wood,x,y+v*(h/2-.038),z+.16,w,.061,.044);
   box(g,m.stone,x,y-h/2-.073,z+.15,w+.28,.105,.33);
   if(on)halo(scene,gl,x,y,z+.19,1.85,.36);
 };
 box(g,m.limed,-3.2,1.9,0,4.8,3.8,.33);box(g,m.limed,3.2,1.9,0,4.8,3.8,.33);box(g,m.limed,0,3.28,0,1.62,1.05,.33);
 box(g,m.limed,0,4.60,-1.58,10.95,1.90,3.37);box(g,m.stone,0,3.81,.07,11.28,.18,.58);box(g,m.stone,0,5.45,-1.57,11.44,.16,3.8);
 roofing(g,0,5.54,-1.49,11.94,4.37,2.09);
 for(const x of [-3.7,-1.23,1.23,3.7])win(x,4.60,.12,.86,1.13,x===1.23);
 for(const x of [-3.29,3.29])win(x,1.61,.18,1.35,1.53,x<0);
 box(g,m.dark,0,5.9,.707,.66,.44,.09);for(let i=0;i<5;i++)box(g,m.wood,(i-2)*.126,5.9,.763,.045,.45,.035);
 for(const x of [-6.9,6.9]){box(g,m.damp,x,1.34,-1.26,2.72,2.70,2.8);roofing(g,x,2.71,-1.18,3.14,3.30,.87);win(x,1.45,.16,.74,.91);}
 for(const x of [-3.24,3.24])box(g,m.damp,x,.16,.22,4.89,.32,.28);
 box(g,m.stone,0,.084,.30,1.61,.12,.45);
 const ledge=mat(0x4d524c);
 for(const x of [-5.49,5.49]){rod(g,m.iron,x,3.07,.285,x,.195,.285,.035);rod(g,m.iron,x,3.07,.285,x,3.20,.666,.036);for(const y of [.42,1.75,2.83])cyl(g,ledge,x,y,.285,.045,.056);}
 for(const x of [-4.68,-2.15,2.14,4.67])box(g,m.stone,x,3.81,.384,.071,.073,.124);
 box(g,m.stone,0,.049,1.31,11.5,.10,2.68);box(g,m.damp,0,.012,2.67,10.96,.082,.16);box(g,m.stone,0,.018,2.83,4.4,.051,.23);
 const canopy=group(g,0,3.23,1.30);box(canopy,m.roof,0,0,0,11.78,.15,2.9,.13);box(g,m.wood,0,3.01,2.69,11.75,.16,.14);box(g,m.wood,0,2.91,2.725,11.67,.052,.12);
 for(const x of [-5.17,-2.63,2.63,5.17]){
  box(g,m.stone,x,.18,2.382,.43,.26,.42);box(g,m.limed,x,1.62,2.382,.238,2.82,.23);box(g,m.stone,x,2.86,2.382,.34,.16,.34);
  for(const k of [-1,1])rod(g,m.wood,x,2.53,2.394,x+k*.46,2.94,2.394,.047);
 }
 for(const x of [-4.47,4.47]){box(g,m.wood,x,.52,.74,1.17,.1,.48);for(const s of [-1,1])box(g,m.wood,x+s*.46,.27,.74,.10,.48,.41);orb(g,m.damp,x+.55,.24,2.15,.23,.22,.22);}
 const frontGlow=lantern(scene,g,m,gl,-1.07,2.24,.484,.90);lantern(scene,g,m,gl,4.2,2.35,.46,.73);
 label(g,.02,2.68,.247,1.16,.35,(c,w,h)=>{c.fillStyle='#433925';c.fillRect(0,0,w,h);c.strokeStyle='#827454';c.lineWidth=9;c.strokeRect(12,15,w-24,h-30);c.fillStyle='#d8ba81';c.font='600 52px Georgia';c.textAlign='center';c.fillText('KARANJ WADI',w/2,123);c.font='26px Georgia';c.fillText('EST. 1938',w/2,181);});
 const shell=bake(g,scene);
 const d=person(null,0x8a8670,0x211e1c,0x987053);d.position.set(1.45,.1,1.84);d.rotation.y=2.63;const dad=bake(d,scene);
 const arm=group(dad,-.235,1.232,0);rod(arm,m.faded,0,0,0,-.06,-.23,-.13,.076,true);rod(arm,mat(0x987053),-.06,-.23,-.13,-.09,-.43,-.20,.048,true);box(arm,m.dark,-.10,-.43,-.215,.086,.137,.031);arm.visible=false;
 return {dad,arm,frontGlow,shell};
}
function foliage(p,m,x,y,z,scale,seed){
 const r=rng(seed),tr=m[0],gn=m.slice(1);
 const h=(3.3+r()*2.1)*scale,lean=(r()-.5)*.8*scale;
 rod(p,tr,x,y,z,x+lean*.45,y+h*.49,z-.2*scale,.247*scale,true);
 rod(p,tr,x+lean*.45,y+h*.46,z-.2*scale,x+lean,y+h,z-.43*scale,.138*scale,true);
 for(let j=0;j<7;j++){
  const a=j*2.399+r(),dy=.56+j*.058,rr=(.7+r()*1.52)*scale,ex=x+Math.cos(a)*rr,ez=z+Math.sin(a)*rr;
  rod(p,tr,x+lean*.4,y+h*dy,z-.27*scale,ex,y+h*dy+scale*.94,ez,.085*scale,true);
  for(let k=0;k<4;k++){
   const u=orb(p,gn[(j+k)%gn.length],ex+(r()-.5)*1.98*scale,y+h*dy+scale*(.76+r()*.97),ez+(r()-.5)*1.95*scale,scale*(.69+r()*.75),scale*(.4+r()*.62),scale*(.66+r()*.71),true);u.rotation.y=r()*6;
  }
 }
 if(scale>1.3)for(let i=0;i<8;i++){const dx=(r()-.5)*scale*2;const dz=(r()-.5)*scale*2;rod(p,tr,x+dx,y+.13,z+dz,x+dx*.9,y+h*.57,z+dz*.92,.018*scale);}
}
export function landscape(scene,m,gl){
 const g=group(), gravel=[mat(0x79786c),mat(0x686c63),mat(0x858575)], greens=[mat(0x30362b),mat(0x20382e,{side:T.DoubleSide}),mat(0x304139,{side:T.DoubleSide}),mat(0x3e4c3b,{side:T.DoubleSide}),mat(0x435244,{side:T.DoubleSide})];
 box(g,m.earth,0,-.125,2,120,.22,113);box(g,m.path,0,-.012,20.0,3.82,.032,45);
 const wet=tex(128,128,(c)=>{const r=rng(941);c.clearRect(0,0,128,128);for(let i=0;i<28;i++){const x=18+r()*92,y=18+r()*92,sz=5+r()*18;const fade=c.createRadialGradient(x,y,0,x,y,sz);fade.addColorStop(0,'rgba(255,255,255,.64)');fade.addColorStop(.65,'rgba(255,255,255,.43)');fade.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=fade;c.fillRect(x-sz,y-sz,sz*2,sz*2);}});
 const puddle=unlit(0x5f7a89,{map:wet,transparent:true,opacity:.58,depthWrite:false});
 const sheen=unlit(0x9babaf,{map:wet,transparent:true,opacity:.34,depthWrite:false});
 const refl=unlit(0xde9b57,{map:wet,transparent:true,opacity:.59,depthWrite:false});
 const spot=new T.PlaneGeometry(2,2);
 for(let i=0;i<107;i++){
   const x=low(-4,4),z=low(2.88,38),w=low(.09,.95),d=low(.21,1.32);if(Math.abs(x)>1.78&&rnd()<.70)continue;
   const p=mesh(g,spot,i%5===0?sheen:puddle,x,.010+(i%9)*.00045,z,-Math.PI/2,0,low(-.25,.25));p.scale.set(w,d,1);
 }
 for(let i=0;i<40;i++){const p=mesh(g,spot,refl,-.76+Math.cos(i*25)*.36,.019,2.91+i*.157,-Math.PI/2);p.scale.set(low(.045,.275),low(.065,.23),1);}
 const shadow=unlit(0x141716,{map:wet,transparent:true,opacity:.70,depthWrite:false});
 for(const [x,z,w,d] of [[-1.24,8.06,.66,.89],[1.24,8.06,.66,.89],[-2.61,2.52,.43,.33],[2.61,2.52,.43,.33],[1.45,1.84,.59,.63],[-4.52,11.41,1.02,1.42],[5.5,10.28,1.12,1.46]]){const p=mesh(g,spot,shadow,x,z<3?.102:.013,z,-Math.PI/2);p.scale.set(w,d,1);}
 for(let i=0;i<176;i++){const x=low(-4.5,4.5),z=low(2.6,33),s=low(.018,.103);orb(g,gravel[i%3],x,.02,z,s,s*.44,s*.8,true);}
 for(const x of [-1.24,1.24]){
   box(g,m.damp,x,.90,8.12,.43,1.80,.52);box(g,m.stone,x,1.75,8.12,.57,.14,.61);box(g,m.stone,x,1.86,8.12,.49,.1,.52);orb(g,m.stone,x,1.99,8.12,.113,.141,.12,true);
 }
 const gateParts=[];
 const ironSpan=(p,x,x2,z,base=.27,h=1.28)=>{
  box(p,m.iron,(x+x2)/2,base+.15,z,Math.abs(x2-x),.044,.053);box(p,m.iron,(x+x2)/2,base+h-.18,z,Math.abs(x2-x),.044,.053);
  const n=Math.ceil(Math.abs(x2-x)/.153);
  for(let i=0;i<=n;i++){const k=x+(x2-x)*i/n;box(p,m.iron,k,base+h/2,z,.029,h,.034);orb(p,m.iron,k,base+h+.027,z,.047,.092,.045,true);}
 };
 for(const sign of [-1,1]){
  box(g,m.damp,sign*5.21,.19,8.12,8.02,.38,.46);box(g,m.stone,sign*5.21,.41,8.12,8.02,.10,.51);ironSpan(g,sign*1.46,sign*9.10,8.12,.47,1.04);
  for(const k of [3.46,6.4,9.15]){box(g,m.damp,sign*k,.76,8.12,.27,1.52,.39);box(g,m.stone,sign*k,1.53,8.12,.38,.10,.47);}
  box(g,m.damp,sign*9.23,.34,4.22,.35,.70,7.86);box(g,m.damp,sign*7.48,.34,.42,3.55,.70,.32);
  const wing=group(null,sign*1.02,0,8.12);ironSpan(wing,0,-sign*1.009,0,.11,1.39);rod(wing,m.iron,0,.28,0,-sign,.99,0,.020);box(wing,m.brass,-sign*.93,1.00,.055,.136,.087,.10);
  gateParts.push(bake(wing,scene));
 }
 label(g,-1.255,1.29,8.389,.336,.25,(c,w,h)=>{c.fillStyle='#606353';c.fillRect(0,0,w,h);c.strokeStyle='#a1a187';c.lineWidth=11;c.strokeRect(14,14,w-28,h-28);c.fillStyle='#d3ccb0';c.font='bold 122px Georgia';c.textAlign='center';c.fillText('16',w/2,169);});
 for(const side of [-1,1])for(let i=0;i<22;i++){const x=side*(4.1+i*.46);box(g,m.damp,x,-.022,23,.20,.061,25,0,side*.10);}
 for(let i=0;i<860;i++){
   const x=low(-23,23),z=low(-6,45);if((Math.abs(x)<2.25&&z>2)||(Math.abs(x)<6.3&&z<3))continue;
   const hh=low(.13,.68),w=low(.035,.16);
   for(let j=0;j<3;j++){const a=j*2.094+i*2.4;surf(g,greens[1+(i+j)%4],[[x-w*Math.cos(a),.002,z-w*Math.sin(a)],[x+w*Math.cos(a),.002,z+w*Math.sin(a)],[x+Math.sin(a)*hh*.61,hh,z-Math.cos(a)*hh*.61]],[0,0,1,0,.5,1]);}
 }
 let seed=572;const trees=[[-4.5,11.4,1.63],[5.5,10.3,1.34],[-8.7,3.8,1.46],[9.6,4.8,1.55],[-10.5,-1.2,1.78],[10.6,-1.7,1.72],[-5.5,22.5,1.32],[5.2,25.5,1.43],[-3.9,34.6,1.35],[4.7,39,1.47],[-5,45,1.45]];
 for(let i=0;i<34;i++)trees.push([low(-32,32),low(-33,-10),low(.81,1.7)]);
 for(let i=0;i<23;i++)trees.push([(i%2===0?-1:1)*low(9.5,33),low(6,47),low(.91,1.62)]);
 for(const [x,z,s] of trees)foliage(g,greens,x,0,z,s,seed+=349);
 for(const [x,z,h] of [[-12,-1,7],[10,-5,7.7],[-17,14,7.9],[14,14,6.1],[8,-10,9.4]]){
   rod(g,greens[0],x,0,z,x-.57,h,z+.15,.17,true);
   for(let i=0;i<8;i++){const a=i*.786;for(let j=0;j<4;j++){
    const d=j*.60,ed=d+.63,py=h+Math.sin(d*1.20)*.56-d*.24,ey=h+Math.sin(ed*1.20)*.56-ed*.24,k=.29-j*.05;
    quad(g,greens[1+i%4],[x-.57+Math.cos(a)*d-Math.sin(a)*k,py,z+.15+Math.sin(a)*d+Math.cos(a)*k],[x-.57+Math.cos(a)*d+Math.sin(a)*k,py,z+.15+Math.sin(a)*d-Math.cos(a)*k],[x-.57+Math.cos(a)*ed+Math.sin(a)*k,ey,z+.15+Math.sin(a)*ed-Math.cos(a)*k],[x-.57+Math.cos(a)*ed-Math.sin(a)*k,ey,z+.15+Math.sin(a)*ed+Math.cos(a)*k]);
   }}
 }
 for(const z of [44,29,14]){const x=-3.1;rod(g,m.wood,x,0,z,x-.14,5.23,z,.076);box(g,m.iron,x,4.89,z,.85,.055,.062);if(z>14)for(const off of [-.37,.37])for(let i=0;i<8;i++){let q=i/8,v=(i+1)/8;rod(g,m.iron,x+off,4.98-Math.sin(q*Math.PI)*.60,z-q*15,x+off,4.98-Math.sin(v*Math.PI)*.60,z-v*15,.012);}}
 lantern(scene,g,m,gl,-2.86,3.48,14,.72);
 const shell=bake(g,scene);
 return {gateParts,shell};
}
