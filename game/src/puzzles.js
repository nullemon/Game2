/* Puzzle overlays: the radio tuner (puzzle 2) and the 4-wheel combination lock (puzzle 3).
   They only edit s.radio / s.lockDigits and call back; main.js runs the timing (lock-in, rattle, presence). */
export const RADIO={MIN:530,MAX:1600,WINDOW:.03,CLEAR:.13,LOCK:1.2,SPEED:.16,NUDGE:.006};
export const CODE=[1,9,3,8];
export function newRadio(rand){return {p:.1,target:.62+rand()*.22,hold:0,locked:false,dir:0,time:0,clear:0};}
/** how clean the signal is at the needle (0 static … 1 clear) */
export function clarity(r){const d=Math.abs(r.p-r.target);return d>=RADIO.CLEAR?0:Math.pow(1-d/RADIO.CLEAR,1.6);}
const html=`
<div class="tr-puzzle tr-pz-radio" hidden role="dialog" aria-label="Tune the radio">
 <div class="tr-pz-card">
  <header><b>Old valve radio</b><span>Medium wave · kHz</span></header>
  <div class="tr-dial" aria-label="Tuning dial: drag or use the arrow buttons" role="slider" tabindex="0" aria-valuemin="530" aria-valuemax="1600">
   <div class="tr-dial-scale">${[600,800,1000,1200,1400].map(v=>`<span style="left:${((v-530)/1070*100).toFixed(2)}%">${v}</span>`).join('')}</div>
   <div class="tr-dial-ticks"></div><i class="tr-needle"></i><i class="tr-dial-glow"></i>
  </div>
  <div class="tr-pz-row">
   <button type="button" class="tr-pz-btn tr-pz-arrow" data-tr-radio="-1" aria-label="Tune down">‹</button>
   <div class="tr-signal" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div><output class="tr-freq">640</output>
   <button type="button" class="tr-pz-btn tr-pz-arrow" data-tr-radio="1" aria-label="Tune up">›</button>
  </div>
  <p class="tr-pz-hint">Find the voice in the static and hold it there.</p>
  <button type="button" class="tr-pz-btn tr-pz-close" data-tr-pz="close">Step back</button>
 </div>
</div>
<div class="tr-puzzle tr-pz-lock" hidden role="dialog" aria-label="Combination lock">
 <div class="tr-pz-card">
  <header><b>Brass combination lock</b><span>Four wheels</span></header>
  <div class="tr-wheels">${[0,1,2,3].map(i=>`<div class="tr-wheel"><button type="button" class="tr-pz-btn" data-tr-wheel="${i}" data-tr-d="1" aria-label="Wheel ${i+1} up">▲</button><output>0</output><button type="button" class="tr-pz-btn" data-tr-wheel="${i}" data-tr-d="-1" aria-label="Wheel ${i+1} down">▼</button></div>`).join('')}</div>
  <div class="tr-pz-row tr-pz-actions"><button type="button" class="tr-pz-btn tr-pz-pull" data-tr-pz="pull">Pull the shackle</button><button type="button" class="tr-pz-btn tr-pz-close" data-tr-pz="close">Step back</button></div>
 </div>
</div>`;
export function makePuzzles(hud,get,cb){
 hud.insertAdjacentHTML('beforeend',html);
 const radioEl=hud.querySelector('.tr-pz-radio'),lockEl=hud.querySelector('.tr-pz-lock'),dial=radioEl.querySelector('.tr-dial'),needle=radioEl.querySelector('.tr-needle'),glow=radioEl.querySelector('.tr-dial-glow'),
  bars=[...radioEl.querySelectorAll('.tr-signal i')],freq=radioEl.querySelector('.tr-freq'),hint=radioEl.querySelector('.tr-pz-hint'),wheels=[...lockEl.querySelectorAll('.tr-wheel output')],card=lockEl.querySelector('.tr-pz-card');
 const arrows=new Map();let open='',dragId=null,lastBars=-1,lastP=-1;
 function show(which){open=which;radioEl.hidden=which!=='radio';lockEl.hidden=which!=='lock';if(which==='lock')drawLock();if(which==='radio'){lastP=-1;draw();}}
 function draw(){const s=get(),r=s.radio;if(!r)return;
  if(r.p!==lastP){lastP=r.p;needle.style.left=`${(r.p*100).toFixed(2)}%`;const f=Math.round(RADIO.MIN+r.p*(RADIO.MAX-RADIO.MIN));freq.textContent=String(f);dial.setAttribute('aria-valuenow',String(f));}
  const c=r.locked?1:r.clear,n=Math.round(c*6);if(n!==lastBars){lastBars=n;bars.forEach((b,i)=>b.classList.toggle('tr-on',i<n));}
  glow.style.opacity=String(c);radioEl.classList.toggle('tr-locked',r.locked);
  hint.textContent=r.locked?'Signal locked.':c>.55?'A voice… hold it there.':'Find the voice in the static and hold it there.';}
 function drawLock(){const d=get().lockDigits;wheels.forEach((o,i)=>o.textContent=String(d[i]));}
 function setFromX(x){const b=dial.getBoundingClientRect(),s=get();if(!s.radio||s.radio.locked)return;s.radio.p=Math.max(0,Math.min(1,(x-b.left)/b.width));cb.tuned&&cb.tuned();}
 dial.addEventListener('pointerdown',e=>{if(cb.blocked())return;e.preventDefault();dragId=e.pointerId;try{dial.setPointerCapture(e.pointerId);}catch(x){}setFromX(e.clientX);});
 dial.addEventListener('pointermove',e=>{if(e.pointerId===dragId&&!cb.blocked())setFromX(e.clientX);});
 for(const ev of ['pointerup','pointercancel','lostpointercapture'])dial.addEventListener(ev,e=>{if(e.pointerId===dragId)dragId=null;});
 dial.addEventListener('keydown',e=>{const s=get();if(!s.radio||cb.blocked())return;if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();s.radio.p=Math.max(0,Math.min(1,s.radio.p+(e.code==='ArrowRight'?1:-1)*RADIO.NUDGE));}});
 for(const b of radioEl.querySelectorAll('[data-tr-radio]')){const dir=+(/** @type {HTMLElement} */(b).dataset.trRadio);
  b.addEventListener('pointerdown',e=>{e.preventDefault();if(cb.blocked())return;const s=get();if(!s.radio||s.radio.locked)return;arrows.set(e.pointerId,dir);s.radio.dir=dir;s.radio.p=Math.max(0,Math.min(1,s.radio.p+dir*RADIO.NUDGE));try{b.setPointerCapture(e.pointerId);}catch(x){}});
  /* each finger keeps its own arrow: lifting one leaves the other one tuning */
  for(const ev of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(ev,e=>{if(!arrows.delete(e.pointerId))return;const s=get();if(s.radio){let d=0;for(const v of arrows.values())d=v;s.radio.dir=d;}});}
 lockEl.addEventListener('click',e=>{const t=/** @type {HTMLElement} */(e.target).closest('[data-tr-wheel]');if(!t||cb.blocked())return;const i=+t.dataset.trWheel,d=+t.dataset.trD,s=get();s.lockDigits[i]=(s.lockDigits[i]+d+10)%10;drawLock();cb.wheel&&cb.wheel(i);});
 hud.addEventListener('click',e=>{const t=/** @type {HTMLElement} */(e.target).closest('[data-tr-pz]');if(!t||!open)return;if(t.dataset.trPz==='close')cb.close();else if(t.dataset.trPz==='pull'&&!cb.blocked())cb.pull();});
 function rattle(){card.classList.remove('tr-rattle');void card.offsetWidth;card.classList.add('tr-rattle');}
 return {show,draw,drawLock,rattle,get open(){return open;},el:[radioEl,lockEl]};
}
