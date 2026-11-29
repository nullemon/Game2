/* Aunt Alka: present, but never seen (HORROR_V7 §2). Pure state on s.a; main.js plays the sounds/lines, world/props draw.
   Traces: steaming chai · the shawl that moves chair → rail while you aren't looking · the rocking chair that stops when
   you look · wet chappals · a shadow behind the frosted upstairs glass (outside, ring/knock) · humming from a room you
   can't reach · the landline ringing with no caller (answer: silence + breath). Letters: 3 pages, one near each puzzle. */
/* placeholder spots (replaced by alka_props node positions when that scene loads) */
import { TRACES, on } from './systems.js';
export const SPOT={chai:[3.36,.968,-3.17],shawl_chair:[-4.62,0,-.8],shawl_rail:[4.32,.58,-1.825],rocker:[-3.75,1.1,-3.45],chappals:[-.55,0,-.62],phone:[1.9,.757,-4.98],
  letter_1:[2.7,.971,-3.11],letter_2:[-3.32,1.071,-4.27],letter_3:[.32,.067,-7.42],hum:[-3.6,1.6,-6.9],frost:[1.23,4.45,.2]};
export const LETTER_TEXT=[
  'Karanj Wadi. 1938. 1964. 1991. 2016. Every year I write to you, and every year it is the same hand.',
  'I keep her company, so she doesn’t go looking.',
  'If you’re reading this, I couldn’t keep her waiting. Don’t let her see you in the glass.'];
export function newAlka(){return {shawl:'chair',shawlArm:-1,rock:1,rockSeen:0,phone:'idle',phoneAt:-1,phoneRang:0,humNext:-1,frostNext:-1,frostT:-1,letters:[false,false,false],chaiSeen:false};}
/** ctx: {see(x,y,z)→angle|-1, speaking, rand, overlay}; emit(event,data) */
export function update(s,a,dt,ctx,emit){
  const inside=!['reveal','done'].includes(s.phase),T=TRACES,ok=n=>inside&&on(T[n].when,s),rnd=([a,b])=>a+ctx.rand()*(b-a);
  /* rocking chair: rocks while you aren't looking at it, settles within ~0.7 s when you do */
  {const p=SPOT.rocker,sa=ok('rocker')?ctx.see(p[0],.7,p[2]):-1,seen=sa>=0&&sa<.5;a.rock+=((seen?0:1)-a.rock)*Math.min(1,dt*(seen?3.5:.6));}
  /* the shawl moves to the rail once you've tuned the radio, the first time neither spot is in view */
  if(a.shawl==='chair'&&ok('shawlMove')){const c=SPOT.shawl_chair,r=SPOT.shawl_rail;if(ctx.see(c[0],.6,c[2])<0&&ctx.see(r[0],r[1],r[2])<0){a.shawl='rail';emit('shawl',{});}}
  /* frosted glass upstairs: a shadow passes behind it while you wait at the door */
  if(ok('frost')){if(a.frostNext<0)a.frostNext=s.age+2+ctx.rand()*3;
    if(s.age>=a.frostNext){a.frostT=s.age;a.frostNext=s.age+7+ctx.rand()*5;emit('frost',{});}}
  /* humming from a room you can't reach */
  if(ok('hum')&&!ctx.speaking&&!ctx.overlay){if(a.humNext<0)a.humNext=s.age+rnd(T.hum.first);if(s.age>=a.humNext){a.humNext=s.age+rnd(T.hum.every);emit('hum',{});}}
  /* the landline: rings once after the ledger, nobody there */
  if(ok('phone')&&a.phone==='idle'&&!ctx.speaking&&a.phoneAt<0)a.phoneAt=s.age+rnd(T.phone.delay);
  if(a.phone==='idle'&&a.phoneAt>0&&s.age>=a.phoneAt&&!ctx.overlay){a.phone='ringing';a.phoneRang=s.age;emit('ring',{});}
  if(a.phone==='ringing'&&s.age-a.phoneRang>T.phone.ringFor){a.phone='done';emit('ringstop',{});}
}
export const lettersFound=a=>a.letters.filter(Boolean).length;
