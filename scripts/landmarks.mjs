import {shapes} from "./collection-shapes.mjs";
import {ID,TITLE} from "./identity.mjs";
import {markFaceMaterial,maskRearFaces} from "./face-visibility.mjs";
export const LANDMARK_TYPES=Object.freeze(["d4","d6","d8","d10","d100","d12","d20"]);
export const LANDMARKS=Object.freeze([
  {key:"shire",name:"The Shire",setting:"Hearthlight",defaultGlow:1,emissivePrefix:"Hearth window"},
  {key:"lonely-mountain",name:"The Lonely Mountain",setting:"Jewel radiance",defaultGlow:1,emissivePrefix:"Arkenstone-inspired jewel"}
].map(p=>Object.freeze({...p,systemId:ID+"."+p.key,modelFile:"modules/"+ID+"/assets/"+p.key+"-d20-v080.glb"})));
const original=new WeakMap();
export function applyLandmarkGlow(p,type,m,appearance) {
  if(!LANDMARK_TYPES.includes(type) || !m || !(m.name?.startsWith(p.emissivePrefix) || (p.key==="lonely-mountain"&&m.name?.startsWith("Jewel |"))))return;
  if(!original.has(m))original.set(m,m.emissiveIntensity??1);
  const value=appearance?.systemSettings?.landmarkGlow;
  const number=value==null||value===""?p.defaultGlow:Number(value);
  m.emissiveIntensity=original.get(m)*(Number.isFinite(number)?Math.min(2,Math.max(0,number)):p.defaultGlow);
}
export function registerLandmarks(dice3d,DiceSystem,colliderName) {
  for(const p of LANDMARKS) {
    const system=new DiceSystem(p.systemId,p.name,"default",TITLE);
    system.registerBeforeShaderCompileCallback(maskRearFaces);
    system.addSettingRange({id:"landmarkGlow",name:p.setting,defaultValue:p.defaultGlow,min:0,max:2,step:0.05});
    system.registerProcessMaterialCallback((type,material,appearance)=> {
      markFaceMaterial(type,material);
      applyLandmarkGlow(p,type,material,appearance);
    });
    dice3d.addSystem(system);
    for(const type of LANDMARK_TYPES) {
      const collider=type==="d4"?null:type==="d20"?colliderName:shapes[type==="d100"?"d10":type].name;
      const modelFile=type==="d20"?p.modelFile:`modules/${ID}/assets/${p.key}-${type}-v081.glb`;
      dice3d.addDicePreset({type,system:p.systemId,modelFile},collider);
    }
  }
}
