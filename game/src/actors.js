/* Character animation playback (STORY.md §4): one AnimationMixer per loaded character scene when it ships clips,
   cross-faded by name; procedural head/jaw lip-sync from the voice amplitude on the `head` / `jaw` bones.
   Without clips everything still works: the caller gets play() === false and does simple procedural motion. */
import * as T from 'three';
const ONE_SHOT=/_(wave|lunge|startled_jump|run_in|head_snap|face_close|reach)$/;
const qa=new T.Quaternion(),ea=new T.Euler();
export function makeActor(b){
  const clips=b.animations||[],mixer=clips.length?new T.AnimationMixer(b.root):null,actions={};
  if(mixer)for(const c of clips){const a=mixer.clipAction(c);if(ONE_SHOT.test(c.name)){a.setLoop(T.LoopOnce,1);a.clampWhenFinished=true;}actions[c.name]=a;}
  const find=re=>{for(const [n,bn] of Object.entries(b.bones||{}))if(re.test(n))return bn;return null;};
  const rig=(root)=>{/* the head/jaw of one character: bones under that character's root */
    let head=null,jaw=null;if(!root)return {head,jaw};
    root.traverse(o=>{if(!o.isBone)return;const n=o.name.toLowerCase();if(!head&&/(^|[_.:])head(_\d+)?$/.test(n))head=o;if(!jaw&&/(^|[_.:])jaw(_\d+)?$/.test(n))jaw=o;});
    return {head,jaw,headRest:head&&head.quaternion.clone(),jawRest:jaw&&jaw.quaternion.clone()};};
  const rigs=new Map();
  let current={};// per prefix (dad, mum, driver, watcher) the playing clip name
  return {
    mixer,actions,has:n=>!!actions[n],
    /** play clip `name` (cross-fade); prefix groups clips of one character in a shared scene. false if no such clip */
    play(name,fade=.3){const a=actions[name];if(!a)return false;const pre=name.split('_')[0];if(current[pre]===name)return true;
      const old=current[pre]&&actions[current[pre]];a.reset().setEffectiveWeight(1).fadeIn(fade).play();if(old)old.fadeOut(fade);current[pre]=name;return true;},
    playing:pre=>current[pre]||'',
    /** advance; talk = [[rootObject, amplitude]] for lip-sync */
    update(dt,talk){
      for(const [root] of talk){if(!rigs.has(root))rigs.set(root,rig(root));const r=rigs.get(root);if(r.head)r.head.quaternion.copy(r.headRest);if(r.jaw)r.jaw.quaternion.copy(r.jawRest);}
      if(mixer)mixer.update(Math.min(dt,.1));
      const t=performance.now()/1000;
      for(const [root,amp] of talk){const r=rigs.get(root);if(!r||amp<.01)continue;
        if(r.head){ea.set(amp*.075*Math.sin(t*7.3)+amp*.04,amp*.05*Math.sin(t*2.9),amp*.03*Math.sin(t*4.1));qa.setFromEuler(ea);r.head.quaternion.multiply(qa);}
        if(r.jaw){ea.set(amp*.32,0,0);qa.setFromEuler(ea);r.jaw.quaternion.multiply(qa);}}
    },
    rigOf(root){if(!rigs.has(root))rigs.set(root,rig(root));return rigs.get(root);},
    dispose(){if(mixer)mixer.stopAllAction();}
  };
}
