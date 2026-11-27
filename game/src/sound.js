import { AUDIO } from '../pixelfork/audio.js';
export function sound(settings){
 let a,master,amb,fx,rainFilter,rainGain,engine,engineGain,noise,night,nightFilter,nightTimer=0,mode='quiet',nextAt={};let muted=false;
 const cut=(f,q=1)=>{const b=a.createBiquadFilter();b.type=f==='band'?'bandpass':'lowpass';b.Q.value=q;return b;};
 function volume(){if(a){master.gain.setTargetAtTime(AUDIO.muted||muted?0:settings.master*.79,a.currentTime,.10);amb.gain.setTargetAtTime(settings.ambience,a.currentTime,.1);fx.gain.setTargetAtTime(settings.effects,a.currentTime,.1);}}
 AUDIO.onChange(volume);
 function unlock(){
  if(!a){
   try{a=new AudioContext();}catch{return;}
   noise=a.createBuffer(1,a.sampleRate*3,a.sampleRate);const b=noise.getChannelData(0);let n=0;
   for(let i=0;i<b.length;i++){const white=Math.random()*2-1;n=(n+.023*white)/1.023;b[i]=white*.69+n*3.9;}
   master=a.createGain();amb=a.createGain();fx=a.createGain();amb.connect(master);fx.connect(master);master.connect(a.destination);master.gain.value=0;
   rainFilter=cut('low',.29);rainGain=a.createGain();rainGain.gain.value=0;const src=a.createBufferSource();src.buffer=noise;src.loop=true;src.connect(rainFilter).connect(rainGain).connect(amb);src.start();
   /* night life: crickets, monsoon frogs, house gecko — synthesised, scheduled a little ahead */
   nightFilter=cut('low',.4);nightFilter.frequency.value=9000;night=a.createGain();night.gain.value=0;night.connect(nightFilter).connect(amb);
   nightTimer=setInterval(nightTick,120);
   engine=a.createOscillator();engine.type='triangle';engine.frequency.value=50;engineGain=a.createGain();engineGain.gain.value=0;engine.connect(engineGain).connect(amb);engine.start();
  }
  if(a.state==='suspended')void a.resume().catch(()=>{});volume();
 }
 const NIGHT={out:[1,9000],park:[.6,2400],drive:[.4,2000],inside:[.4,2200],quiet:[0,600]};
 function pan(x){const p=a.createStereoPanner?a.createStereoPanner():null;if(p){p.pan.value=x;p.connect(night);return p;}return night;}
 function cricket(at,f,v,x){const o=a.createOscillator(),g=a.createGain();o.type='sine';o.frequency.value=f;o.connect(g).connect(pan(x));g.gain.setValueAtTime(0,at);
  const n=3+Math.floor(Math.random()*2);for(let i=0;i<n;i++){const t=at+i*.034;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(v,t+.007);g.gain.linearRampToValueAtTime(0,t+.026);}
  o.start(at);o.stop(at+n*.034+.03);}
 function frog(at,f,v,x){const o=a.createOscillator(),g=a.createGain(),lp=cut('low',2);lp.frequency.value=f*3;o.type='sawtooth';o.frequency.setValueAtTime(f,at);o.frequency.linearRampToValueAtTime(f*.82,at+.26);
  const am=a.createOscillator(),ag=a.createGain();am.frequency.value=18+Math.random()*8;ag.gain.value=v*.5;am.connect(ag).connect(g.gain);
  o.connect(lp).connect(g).connect(pan(x));g.gain.setValueAtTime(0,at);g.gain.linearRampToValueAtTime(v*.5,at+.03);g.gain.linearRampToValueAtTime(0,at+.28);
  o.start(at);am.start(at);o.stop(at+.3);am.stop(at+.3);}
 function gecko(at,v){const n=5+Math.floor(Math.random()*4);let t=at;for(let i=0;i<n;i++){tone(2350,1700,.035,v,t-a.currentTime,'square',night);t+=.11+i*.018;}}
 function nightTick(){if(!a||a.state!=='running')return;const now=a.currentTime,ahead=now+.3;
  for(const [k,f,pn] of [['c1',4300,-.6],['c2',4750,.45],['c3',5100,.05],['c4',4520,.85]]){
   nextAt[k]=Math.max(nextAt[k]||0,now);while(nextAt[k]<ahead){cricket(nextAt[k],f+Math.random()*60,.09+.05*Math.random(),pn);nextAt[k]+=.42+Math.random()*.5+(Math.random()<.12?2.5*Math.random():0);}}
  nextAt.f=Math.max(nextAt.f||now+2,now);if(nextAt.f<ahead){const x=Math.random()*1.6-.8,f=180+Math.random()*140,n=2+Math.floor(Math.random()*4);for(let i=0;i<n;i++)frog(nextAt.f+i*(.33+Math.random()*.08),f,.13+.06*Math.random(),x);nextAt.f+=4+Math.random()*7;}
  nextAt.g=Math.max(nextAt.g||now+9,now);if(nextAt.g<ahead){if(mode==='inside')gecko(nextAt.g,.07);nextAt.g+=14+Math.random()*16;}}
 function bed(m,t){if(!a)return;mode=m;const time=a.currentTime,[nv,nf]=NIGHT[m]||NIGHT.quiet;night.gain.setTargetAtTime(nv,time,m==='quiet'?.05:.6);nightFilter.frequency.setTargetAtTime(nf,time,.3);rainGain.gain.setTargetAtTime(({drive:.25,inside:.105,out:.40,quiet:.0,park:.27})[m]||0,time,.165);rainFilter.frequency.setTargetAtTime(m==='drive'||m==='park'?850:m==='inside'?440:2900,time,.24);engineGain.gain.setTargetAtTime(m==='drive'?.078:m==='park'?.033:0,time,.22);engine.frequency.setTargetAtTime(39+(m==='drive'?11+3*Math.sin(t*1.19):0),time,.1);}
 function hiss(d,v,f,from=0,to=f/2,kind='low',out=fx){if(!a||!noise)return;const at=a.currentTime+from,g=a.createGain(),s=a.createBufferSource(),filter=cut(kind,kind==='band'?.87:.55);s.buffer=noise;s.loop=true;s.connect(filter).connect(g).connect(out);filter.frequency.setValueAtTime(f,at);filter.frequency.exponentialRampToValueAtTime(Math.max(30,to),at+d);g.gain.setValueAtTime(.0001,at);g.gain.exponentialRampToValueAtTime(Math.max(.0002,v),at+Math.min(.19,d*.15));g.gain.exponentialRampToValueAtTime(.0001,at+d);s.start(at,Math.random()*2.2);s.stop(at+d+.02);}
 function tone(f,end,d,v,delay=0,type='sine',out=fx){if(!a)return;const at=a.currentTime+delay,g=a.createGain(),o=a.createOscillator();o.type=type;o.frequency.setValueAtTime(f,at);o.frequency.exponentialRampToValueAtTime(Math.max(17,end),at+d);o.connect(g).connect(out);g.gain.setValueAtTime(.0001,at);g.gain.exponentialRampToValueAtTime(Math.max(.0002,v),at+Math.min(.14,d*.12));g.gain.exponentialRampToValueAtTime(.0001,at+d);o.start(at);o.stop(at+d+.02);}
 function play(name){if(!a)return;switch(name){
 case 'tap': tone(280,159,.071,.041);break;
 case 'thunder': hiss(1.86,.78,207,0,51,'low',amb);hiss(.38,.25,916,.04,161,'low',amb);tone(59,33,1.51,.145,.09,'sine',amb);break;
 case 'rainstep': hiss(.202,.30,2600,0,440,'band');tone(96,40,.14,.095);break;
 case 'step': hiss(.139,.23,431,0,96);tone(117,56,.118,.13);hiss(.09,.061,1380,.018,750,'band');break;
 case 'wiper': hiss(.23,.10,1090,0,395,'band',amb);break;
 case 'exit': hiss(.32,.37,680,0,148);tone(118,44,.27,.22);break;
 case 'gate': hiss(.51,.32,990,0,348,'band');tone(408,368,.25,.075);tone(611,288,.19,.074,.11,'triangle');break;
 case 'ring': for(const t of [0,.24,1.69,1.93]){tone(416,408,.19,.064,t,'sine');tone(481,475,.19,.038,t,'sine');}break;
 case 'knock': for(const t of [0,.23,.47]){hiss(.17,.33,495,t,190);tone(147,66,.145,.19,t);}break;
 case 'frontopen': case 'room': tone(88,152,.48,.12,0,'triangle');tone(205,104,.92,.081,.14,'triangle');hiss(1.07,.22,500,.02,176,'band');break;
 case 'photo': case 'note': hiss(.33,.23,1450,0,410,'band');tone(262,193,.16,.07);break;
 case 'window': hiss(.59,.15,1490,0,450,'band');break;
 case 'radio': hiss(.89,.37,1280,0,690,'band');tone(668,110,.31,.079,.11,'triangle');hiss(.27,.21,1980,.96,370,'band');break;
 case 'reveal': hiss(.68,.56,1450,0,260,'band');tone(71,38,1.56,.28,.24);tone(208,151,.79,.085,1.05,'triangle');tone(71,34,.39,.24,2.2);tone(70,37,.41,.30,2.66);hiss(1.3,.32,445,2.65,74);break;
 case 'end': tone(65,36,.81,.16);break;
 }}
 return {unlock,bed,play,volume,quiet(v){muted=v;volume();}};
}
