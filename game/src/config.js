import { defineConfig } from '../pixelfork/config.js';
export default defineConfig({
  walk: {label:'First person', speed:{value:2.65,min:1.4,max:4.5,step:.05,label:'Walking speed',unit:'m/s'}, reach:{value:2.35,min:1.4,max:3.5,step:.05,label:'Use distance',unit:'m'}, eye:{value:1.62,min:1.35,max:1.84,step:.01,label:'Eye height',unit:'m'}, lens:{value:94,min:70,max:106,step:1,label:'Portrait field of view'}},
  story: {label:'Chapter timing', drive:{value:14,min:8,max:30,step:1,label:'Approach in the car (minimum)',unit:'s'}, ring:{value:8.6,min:4,max:14,step:.1,label:'Time before the ring stops',unit:'s'}, wait:{value:3.1,min:1,max:8,step:.1,label:'Time after knocking',unit:'s'}},
  storm: {label:'Monsoon night', drops:{value:1460,min:180,max:1800,step:20,label:'Rain streaks'}, fog:{value:.047,min:.02,max:.095,step:.001,label:'Mist density'}, flash:{value:1.15,min:.4,max:2.5,step:.05,label:'Lightning strength'}, sky:{value:'#263542',type:'color',label:'Sky colour'}, pixel:{value:1.35,min:.75,max:1.75,step:.05,label:'Maximum render scale'}}
});
