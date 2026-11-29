/* Aunt Alka's things (v8): ordinary set dressing — chai steaming on the console, her rocking chair, wet chappals, the
   landline. No mystery and no letters (STORY_V8 decisions). At midnight the ghost uses two of them: the rocker rocks on its
   own while you aren't looking (and settles when you look), and the landline rings with only breath on the line.
   Pure state on s.a; positions follow alka_props.glb nodes when it loads (main.js syncs SPOT). */
export const SPOT={chai:[3.36,.968,-3.17],shawl_chair:[-4.62,0,-.8],shawl_rail:[4.32,.58,-1.825],rocker:[-3.75,1.1,-3.45],chappals:[-.55,0,-.62],phone:[1.9,.757,-4.98],
  letter_1:[2.7,.971,-3.11],letter_2:[-3.32,1.071,-4.27],letter_3:[.32,.067,-7.42],hum:[-3.6,1.6,-6.9],frost:[1.23,4.45,.2]};
export function newAlka(){return {shawl:'chair',rock:0,phone:'idle',phoneAt:-1,phoneRang:0,frostT:-1,letters:[true,true,true]};}
/** ctx: {see(x,y,z)→angle|-1, rand}; emit(event) */
export function update(s,a,dt,ctx,emit){
  /* evening: it creaks gently now and then (someone just got up); midnight: rocks by itself, settles when you look */
  const p=SPOT.rocker,ghost=s.ch===5,sa=ctx.see(p[0],.7,p[2]),seen=sa>=0&&sa<.5;
  const want=ghost?(seen?0:1):0;a.rock+=(want-a.rock)*Math.min(1,dt*(seen?3.5:.5));
  if(a.phone==='ringing'&&s.age-a.phoneRang>20){a.phone='done';emit('ringstop');}
}
export function ring(s,a){if(a.phone!=='idle')return false;a.phone='ringing';a.phoneRang=s.age;s.landline=true;return true;}
