/* Data tables for the horror systems (v8): which encounters and fake-outs are live, by chapter/phase/state flags/zone,
   and the director's timing per chapter. Re-sequencing = editing these tables.
   A condition {chs, phases, flags, not, zones}: chs = chapters (0..7), phases = story phases, flags = state keys that must be
   truthy, not = keys that must be falsy, zones = rooms the player is in (layout.js ids). */
import { roomAt } from './layout.js';
const MID=['search','fused','loop','lock'];
/* the director runs while this holds; per chapter: window [min,max] s, fake share, hunts */
export const DIRECTOR={
  when:{chs:[2,5]},
  timing:{2:{win:[55,110],fake:.5,cap:2},5:{win:[13,38],fake:1/3,cap:99}}
};
export const ENCOUNTERS={
  /* evening: 1–2 sharp glimpses only, in the dark section of the hallway */
  peek_eve:  {when:{chs:[2],phases:['chores'],zones:['hall']},weight:2,max:1,type:'peek',dark:true},
  glimpse_eve:{when:{chs:[2],phases:['chores'],zones:['hall']},weight:2,max:1,type:'glimpse',dark:true},
  /* midnight: she roams and hunts */
  glimpse:   {when:{chs:[5],phases:MID},weight:2},
  drag:      {when:{chs:[5],phases:MID,zones:['hall']},weight:1.5,type:'glimpse',anim:'drag'},
  peek:      {when:{chs:[5],phases:MID,zones:['hall']},weight:2.5},
  stand:     {when:{chs:[5],phases:MID},weight:2.5,type:'lookaway'},
  crawl:     {when:{chs:[5],phases:MID,zones:['hall','living']},weight:3},
  behind:    {when:{chs:[5],phases:MID},weight:2.5,duringPuzzle:true},
  reflection:{when:{chs:[5],phases:MID,zones:['living','guest']},weight:3},
  reach:     {when:{chs:[5],phases:MID,zones:['hall']},weight:2},
  torchout:  {when:{chs:[5],phases:MID,flags:['torch']},weight:2.5},
  tvstatic:  {when:{chs:[5],phases:MID,zones:['living']},weight:4,max:2},
  hunt:      {when:{chs:[5],phases:['search','fused','lock']},weight:.5,tensionWeight:3,max:6,duringPuzzle:true}
};
export const FAKES={
  2:['creak','wallknock','above'],
  5:['creak','wallknock','whisper','giggle','footprints','doorslams','rocker','breath','scratch','dust','sister','knock3']
};
/* chance a midnight fake-out turns real after a beat of silence, and what it turns into */
export const CHAIN={p:.45,silence:[1.6,2.8],into:['behind','torchout','stand','crawl']};
/** does a condition hold for this state? */
export function on(c,s){
  if(!c)return true;
  if(c.chs&&!c.chs.includes(s.ch))return false;
  if(c.phases&&!c.phases.includes(s.phase))return false;
  if(c.flags)for(const f of c.flags)if(!s[f])return false;
  if(c.not)for(const f of c.not)if(s[f])return false;
  if(c.zones&&!c.zones.includes(roomAt(s.x,s.z,s.lvl||0)))return false;
  return true;
}
