import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
export function rng(seed){return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296;};}
const r=rng(1676);
export const group=(parent,x=0,y=0,z=0)=>{const g=new T.Group();g.position.set(x,y,z);if(parent)parent.add(g);return g;};
const boxGeo=new T.BoxGeometry(1,1,1), orbGeo=new T.IcosahedronGeometry(1,1), rockGeo=new T.IcosahedronGeometry(1,0), tubeGeo=new T.CylinderGeometry(1,1,1,8), taperedGeo=new T.CylinderGeometry(.54,1,1,7);
/* Physically based surfaces: roughness and metalness let wet stone, glass and brass catch the lamps. */
export const mat=(color,opt={})=>new T.MeshStandardMaterial({color,roughness:.86,metalness:0,...opt});
export const unlit=(color,opt={})=>new T.MeshBasicMaterial({color,...opt});
export function mesh(p,g,m,x,y,z,rx=0,ry=0,rz=0){const o=new T.Mesh(g,m);o.position.set(x,y,z);o.rotation.set(rx,ry,rz);p.add(o);return o;}
export function box(p,m,x,y,z,w,h,d,rx=0,ry=0,rz=0){const o=mesh(p,boxGeo,m,x,y,z,rx,ry,rz);o.scale.set(w,h,d);return o;}
export function orb(p,m,x,y,z,w,h,d,rough=false){const o=mesh(p,rough?rockGeo:orbGeo,m,x,y,z);o.scale.set(w,h,d);return o;}
export function cyl(p,m,x,y,z,rad,h,ry=0){const o=mesh(p,tubeGeo,m,x,y,z,0,ry);o.scale.set(rad,h,rad);return o;}
export function rod(p,m,x,y,z,a,b,c,w,taper=false){const o=mesh(p,taper?taperedGeo:tubeGeo,m,(x+a)/2,(y+b)/2,(z+c)/2);const v=new T.Vector3(a-x,b-y,c-z);o.scale.set(w,v.length(),w);o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());return o;}
export function surf(p,m,pts,uv=[0,0,1,0,1,1,0,0,1,1,0,1]){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts.flat(),3));g.setAttribute('uv',new T.Float32BufferAttribute(uv.slice(0,pts.length*2),2));g.computeVertexNormals();return mesh(p,g,m,0,0,0);}
export function quad(p,m,a,b,c,d){return surf(p,m,[a,b,c,a,c,d]);}
export function bake(source,parent){
  const buckets=new Map();source.updateMatrixWorld(true);
  const inverse=new T.Matrix4().copy(source.matrixWorld).invert();
  source.traverse(o=>{if(!o.isMesh)return;let g=o.geometry.index?o.geometry.toNonIndexed():o.geometry.clone();g.applyMatrix4(new T.Matrix4().multiplyMatrices(inverse,o.matrixWorld));if(!buckets.has(o.material))buckets.set(o.material,[]);buckets.get(o.material).push(g);});
  const result=group(parent,source.position.x,source.position.y,source.position.z);
  result.rotation.copy(source.rotation);
  for(const [m,list] of buckets){if(list.length)mesh(result,mergeGeometries(list,false),m,0,0,0);for(const g of list)g.dispose();}
  return result;
}
export function tex(w,h,paint,repeatX=1,repeatY=1){const cv=document.createElement('canvas');cv.width=w;cv.height=h;const cx=cv.getContext('2d');if(cx)paint(cx,w,h);const tx=new T.CanvasTexture(cv);tx.colorSpace=T.SRGBColorSpace;tx.wrapS=tx.wrapT=T.RepeatWrapping;tx.repeat.set(repeatX,repeatY);tx.anisotropy=8;return tx;}
/* Paints a 256px design onto a 512px canvas, then adds a native-resolution grain layer for close-up detail. */
const hd=(paint,grain=.10)=>(c,w,h)=>{c.save();c.scale(w/256,h/256);paint(c,256,256);c.restore();for(let i=0;i<w*h/9;i++)gray(c,r()<.5?30:250,r()*w,r()*h,1,1+r()*1.5,r()*grain);};
function gray(c,v,x,y,w,h,a=1){c.fillStyle=`rgba(${v},${v},${v},${a})`;c.fillRect(x,y,w,h);}
function mottled(c,w,h,base=174){gray(c,base,0,0,w,h);for(let i=0;i<2300;i++)gray(c,r()<.53?65:240,r()*w,r()*h,1+r()*19,1+r()*25,.045+r()*.14);for(let i=0;i<12000;i++)gray(c,r()<.5?42:255,r()*w,r()*h,1+r()*2,1+r()*2,.12+r()*.23);}
function plaster(c,w,h){
 gray(c,204,0,0,w,h);
 for(let i=0;i<340;i++){const x=r()*w,y=r()*h,sz=3+r()*25;const g=c.createRadialGradient(x,y,0,x,y,sz);g.addColorStop(0,r()<.7?'rgba(58,65,49,.115)':'rgba(250,240,218,.18)');g.addColorStop(1,'rgba(112,106,87,0)');c.fillStyle=g;c.fillRect(x-sz,y-sz,sz*2,sz*2);}
 const bottom=c.createLinearGradient(0,h*.66,0,h);bottom.addColorStop(0,'rgba(79,86,67,0)');bottom.addColorStop(.68,'rgba(85,94,75,.28)');bottom.addColorStop(1,'rgba(70,78,61,.48)');c.fillStyle=bottom;c.fillRect(0,h*.65,w,h*.35);
 for(let i=0;i<4200;i++)gray(c,r()<.52?65:240,r()*w,r()*h,1+r()*2,1+r()*3,r()*.17);
 for(let i=0;i<130;i++){const x=r()*w,y=r()*h;gray(c,54,x,y,1+r()*4,6+r()*43,.025+r()*.09);}
 for(let i=0;i<13;i++){let x=r()*w,y=r()*h;c.beginPath();c.moveTo(x,y);for(let j=0;j<6;j++){x+=(r()-.5)*11;y+=r()*11;c.lineTo(x,y);}c.strokeStyle='rgba(44,41,35,.36)';c.lineWidth=.53;c.stroke();}
}
function timber(c,w,h){gray(c,199,0,0,w,h);for(let i=0;i<3800;i++)gray(c,r()<.6?53:253,r()*w,r()*h,.5+r()*2,4+r()*52,.02+r()*.16);for(let i=0;i<7;i++){const x=i*w/7;gray(c,25,x,0,1,h,.75);gray(c,249,x+1,0,1,h,.49);}for(let i=0;i<20;i++){const x=r()*w,y=r()*h;for(let j=0;j<4;j++){c.beginPath();c.ellipse(x,y,1.5+j*1.35,3.5+j*4,.04,0,Math.PI*2);c.strokeStyle='rgba(50,39,31,.34)';c.stroke();}}}
function tiles(c,w,h){mottled(c,w,h,206);const s=w/4;for(let i=0;i<4;i++)for(let j=0;j<4;j++){const x=i*s,y=j*s;gray(c,44,x,y,s,1,.72);gray(c,44,x,y,1,s,.72);gray(c,245,x+2,y+2,s-3,1,.45);c.beginPath();c.moveTo(x+s*.5,y+s*.12);c.lineTo(x+s*.87,y+s*.5);c.lineTo(x+s*.5,y+s*.87);c.lineTo(x+s*.13,y+s*.5);c.closePath();c.strokeStyle='rgba(75,52,34,.5)';c.stroke();for(let k=0;k<4;k++){c.save();c.translate(x+s/2,y+s/2);c.rotate(k*Math.PI/2);c.beginPath();c.ellipse(0,-s*.17,s*.09,s*.17,0,0,7);c.fillStyle='rgba(111,58,43,.52)';c.fill();c.restore();}}}
function roof(c,w,h){gray(c,158,0,0,w,h);for(let j=0;j<8;j++)for(let i=-1;i<8;i++){const x=(i+(j%2)*.5)*w/8,y=j*h/8,b=110+Math.floor(r()*92);const g=c.createLinearGradient(x,y,x+w/8,y);g.addColorStop(0,`rgb(${b/2|0},${b/2|0},${b/2|0})`);g.addColorStop(.54,`rgb(${b},${b},${b})`);g.addColorStop(1,`rgb(${b*.58|0},${b*.58|0},${b*.58|0})`);c.fillStyle=g;c.fillRect(x,y,w/8,h/8);gray(c,44,x,y+h/8-2,w/8,2,.74);}for(let i=0;i<5000;i++)gray(c,r()<.5?25:243,r()*w,r()*h,1+r()*2,1+r()*2,.18);}
export function surfaces(){
  const p=tex(512,512,hd(plaster)),w=tex(512,512,hd(timber,.06),1,1),f=tex(512,512,hd(tiles,.05),4,3), rt=tex(512,512,hd(roof),4,2); const ground=tex(512,512,hd((c,w,h)=>mottled(c,w,h,164),.16),20,22), mud=tex(512,512,hd((c,w,h)=>mottled(c,w,h,178),.14),2,10), stone=tex(512,512,hd((c,w,h)=>mottled(c,w,h,209)));
  /* every textured surface reuses its picture as a bump map, so grout, grain and pitting catch the light */
  const B=(map,bumpScale=1)=>({map,bumpMap:map,bumpScale});
  return {
   limed:mat(0x939183,{...B(p,1.1),roughness:.93}), damp:mat(0x5a665b,{...B(p,1.3),roughness:1.25,roughnessMap:p}),
   stone:mat(0x666760,{...B(stone,1.6),roughness:1.15,roughnessMap:stone}), wall:mat(0x9c866b,{...B(p,.8),roughness:.92}),
   skirting:mat(0x4c4638,{...B(p,.8),roughness:.8}), roof:mat(0x78534b,{...B(rt,2.4),roughness:.42,side:T.DoubleSide}),
   wood:mat(0x533a2b,{...B(w,1.5),roughness:.66}), faded:mat(0x77533b,{...B(w,1.2),roughness:.74}), door:mat(0x614639,{...B(w,1.8),roughness:.52}),
   seal:mat(0x232b29,{roughness:.6}), brass:mat(0xaf7c42,{metalness:.86,roughness:.30}), iron:mat(0x363c3e,{metalness:.62,roughness:.40}),
   glass:mat(0x3d4f58,{metalness:.3,roughness:.05}), earth:mat(0x4a5146,{...B(ground,1.8),roughness:1.3,roughnessMap:ground}),
   path:mat(0x696662,{...B(mud,1.2),roughness:.95,roughnessMap:mud}), tile:mat(0xa99580,{...B(f,1.1),roughness:.30}),
   rug:mat(0x7d352a,{...B(tex(256,256,tiles,2,2),.7),roughness:.97}), dark:mat(0x131714,{roughness:.7}), lightGlass:unlit(0xe8a450),
   paper:mat(0xd5bd96,{roughness:.9}), cloth:mat(0x949185,{...B(p,.6),roughness:.95,side:T.DoubleSide}),
   blackGlass:mat(0x10171a,{metalness:.92,roughness:.035})
  };
}
export const glowTex=()=>tex(64,64,(c)=>{const g=c.createRadialGradient(32,32,0,32,32,31);g.addColorStop(0,'rgba(255,236,204,.84)');g.addColorStop(.22,'rgba(255,191,119,.3)');g.addColorStop(.53,'rgba(255,160,75,.11)');g.addColorStop(1,'rgba(255,130,50,0)');c.fillStyle=g;c.fillRect(0,0,64,64);});
export function halo(p,t,x,y,z,size,opacity=.6){const o=new T.Sprite(new T.SpriteMaterial({map:t,transparent:true,depthWrite:false,blending:T.AdditiveBlending,opacity}));o.raycast=()=>{};o.position.set(x,y,z);o.scale.set(size,size,1);p.add(o);return o;}
export function label(p,x,y,z,w,h,paint){return mesh(p,new T.PlaneGeometry(w,h),unlit(0xffffff,{map:tex(512,256,paint)}),x,y,z);}
export function person(p,clothes,hair=0x191817,skin=0x906747,seated=false){
  const g=group(p),m=mat(clothes),s=mat(skin),headHair=mat(hair),shoe=mat(0x22201d),tr=mat(0x403f3b);const y=seated?.68:1.13;
  orb(g,m,0,y,0,.26,.34,.16);orb(g,m,0,y+.16,0,.29,.15,.16);cyl(g,s,0,y+.275,0,.064,.13);
  orb(g,s,0,y+.43,-.013,.133,.178,.116);orb(g,headHair,0,y+.502,.018,.141,.108,.122);orb(g,s,-.126,y+.416,0,.028,.049,.025);orb(g,s,.126,y+.416,0,.028,.049,.025);orb(g,s,0,y+.421,-.121,.038,.041,.042);
  orb(g,headHair,0,y+.374,-.109,.051,.013,.014);for(const x of [-.05,.05])orb(g,headHair,x,y+.451,-.104,.021,.011,.013);
  for(const sign of [-1,1]){const x=sign*.105;rod(g,tr,x,y-.20,0,x,seated?.24:.465,seated?-.24:.015,.101,true);rod(g,tr,x,seated?.26:.47,seated?-.24:.015,x,seated?.07:.073,seated?-.36:.028,.077,true);orb(g,shoe,x,seated?.047:.064,seated?-.40:-.053,.09,.055,.154);const a=sign*.238;rod(g,m,a,y+.13,0,sign*.30,y-.13,seated?-.17:.015,.079,true);rod(g,s,sign*.30,y-.13,seated?-.17:.015,sign*.245,y+(seated?-.07:.08),-.24,.048,true);orb(g,s,sign*.245,y+(seated?-.07:.08),-.245,.045,.062,.036);}
  return g;
}
