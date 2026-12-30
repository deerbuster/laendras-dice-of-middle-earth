import {TYPES,isExtended,specialtyShape} from "./extended.mjs";
import {shapes} from "./collection-shapes.mjs";
import {ID,TITLE} from "./identity.mjs";
export const LANDMARK_TYPES=TYPES;
export const LANDMARKS=Object.freeze([
  {key:"shire",name:"The Shire"},
  {key:"lonely-mountain",name:"The Lonely Mountain"}
].map(p=>Object.freeze({...p,systemId:ID+"."+p.key,modelFile:"modules/"+ID+"/assets/"+p.key+"-d20-v090.glb"})));
/** Solid opaque stone models need no transmission, rear-face masking, or glow controls. */
export function registerLandmarks(dice3d,DiceSystem,colliderName) {
  for(const p of LANDMARKS) {
    const system=new DiceSystem(p.systemId,p.name,"default",TITLE);
    dice3d.addSystem(system);
    for(const type of LANDMARK_TYPES) {
      const collider=isExtended(type)?specialtyShape(type,shapes):["d2","dc","d4"].includes(type)?null:type==="d20"?colliderName:shapes[type==="df"?"d6":type==="d100"?"d10":type].name;
      const modelFile=`modules/${ID}/assets/${p.key}-${type}-${isExtended(type)?"extended":["d2","dc","df"].includes(type)?"special":"v090"}.glb`;
      dice3d.addDicePreset({type,system:p.systemId,modelFile},collider);
    }
  }
}
