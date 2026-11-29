/* Data tables for the reusable horror systems (v7): which encounters, traces, fake-outs and letters are live, by story
   phase / state flags / zone. Re-sequencing the story = editing these tables, not the systems.
   A condition {phases, flags, not, zones}: phases = list of story phases ('*' = any), flags = state keys that must be
   truthy (e.g. 'slammed', 'radioDone'), not = keys that must be falsy, zones = player zones (foyer|hall|back|out). */
export const DIRECTOR={
  /* the director only runs while this holds */
  when:{phases:['gate','walk','ring','knock','waiting','foyer','photo','radio','ledger','lock','mirror']},
  /* inside = these flags; outside otherwise (picks the fake-out list and the roaming area) */
  insideFlag:'slammed'
};
export const ENCOUNTERS={
  /* weight: relative chance · max: per run · duringPuzzle: allowed while a puzzle/letter overlay covers the view */
  glimpse:   {when:{flags:['slammed']},weight:3},
  lookaway:  {when:{flags:['slammed']},weight:2},
  behind:    {when:{flags:['slammed']},weight:2,duringPuzzle:true},
  reflection:{when:{flags:['slammed']},weight:3},
  peek:      {when:{flags:['slammed'],zones:['foyer','hall','back']},weight:2.5},
  hunt:      {when:{flags:['slammed']},weight:.4,tensionWeight:3,max:4,duringPuzzle:true},
  outside:   {when:{phases:['gate','walk','ring','knock'],not:['slammed']},weight:4,max:2}
};
export const FAKES={
  inside:['creak','wallknock','gutter','door','above','dust','giggle','whisper','clock'],
  outside:['wind','branch','crow']
};
/* Aunt Alka's traces (and other ambient house life) */
export const TRACES={
  chai:     {when:{flags:['slammed']}},
  steam:    {when:{flags:['slammed']}},
  rocker:   {when:{flags:['slammed']}},
  shawlMove:{when:{flags:['slammed','radioDone']}},
  frost:    {when:{phases:['ring','knock','waiting']}},
  hum:      {when:{flags:['slammed']},every:[70,110],first:[40,70],lines:['alka_hum','alka_call_far']},
  phone:    {when:{flags:['slammed','ledger']},delay:[8,16],ringFor:24}
};
/* collectible letters: target id (rules.targets), voice line, overlay image */
export const LETTERS=[
  {id:'letter_1',vo:'letter_1',img:'assets/ui/letter_1.png',when:{flags:['slammed']}},
  {id:'letter_2',vo:'letter_2',img:'assets/ui/letter_2.png',when:{flags:['slammed']}},
  {id:'letter_3',vo:'letter_3',img:'assets/ui/letter_3.png',when:{flags:['slammed']}}
];
/* the roaming graph area by state: before DIRECTOR.insideFlag she roams outside, after it inside + upstairs */
const zoneOfZ=z=>z<-7.62?'back':z<-5.35?'hall':z<-.2?'foyer':'out';
/** does a condition hold for this state? */
export function on(c,s){
  if(!c)return true;
  if(c.phases&&c.phases!=='*'&&!c.phases.includes(s.phase))return false;
  if(c.flags)for(const f of c.flags)if(!s[f])return false;
  if(c.not)for(const f of c.not)if(s[f])return false;
  if(c.zones&&!c.zones.includes(zoneOfZ(s.z)))return false;
  return true;
}
