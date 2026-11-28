/* Scare director (STORY.md §3): unexpected sounds and micro-events, not tied to the player's input.
   Rules: ≥12 s between scares · never during voiced lines or a Watcher presence · a puzzle UI raises the chance ·
   the visual jumpscare budget (3 a run) is spent mostly while solving puzzles. Returns the name of a scare to stage. */
export const D={COOLDOWN:12,BASE:1/26,PUZZLE:1/5,BUDGET:3};
const CATALOG=[
  // name, weight, max per run, needs (where), visual jumpscare?
  ['creak',3,3,'in'],['wallknock',2,2,'in'],['above',2,2,'in'],['whisper',2,2,'in'],['giggle',2,2,'in'],['clock',1,1,'foyer'],
  ['dust',2,2,'in'],['gutter',3,3,'in'],['runner',2,2,'view',true],['flash',0,3,'puzzle',true],
];
export function newDirector(){return {last:-99,used:{},budget:D.BUDGET,enabled:true,log:[]};}
/** call every tick; ctx: {inside, speaking, presence, overlay ('radio'|'lock'|''), lookingDownHall, rand} */
export function update(s,d,dt,ctx){
  if(!d.enabled||!ctx.inside||ctx.speaking||ctx.presence||['reveal','done'].includes(s.phase))return '';
  if(s.age-d.last<D.COOLDOWN)return '';
  const p=(ctx.overlay?D.PUZZLE:D.BASE)*dt;
  if(ctx.rand()>p)return '';
  const pool=[];let sum=0;
  for(const [name,w0,max,need,visual] of CATALOG){
    if((d.used[name]||0)>=max)continue;
    if(visual&&d.budget<=0)continue;
    if(need==='foyer'&&s.z<-5.3)continue;
    if(need==='view'&&!ctx.lookingDownHall)continue;
    let w=w0;
    if(ctx.overlay){w=visual?(name==='flash'?6:1):w*.6;}else if(name==='flash')continue;
    pool.push([name,w,visual]);sum+=w;
  }
  if(!pool.length)return '';
  let r=ctx.rand()*sum,pick=pool[0];for(const e of pool){r-=e[1];if(r<=0){pick=e;break;}}
  return fire(s,d,pick[0],!!pick[2]);
}
export function fire(s,d,name,visual=name==='runner'||name==='flash'){d.last=s.age;d.used[name]=(d.used[name]||0)+1;if(visual)d.budget--;d.log.push([+s.age.toFixed(1),name]);return name;}
