import assert from "node:assert/strict";
import {LANDMARKS,LANDMARK_TYPES,registerLandmarks} from "../scripts/landmarks.mjs";
import {filterPreviewConfig} from "../scripts/preview-filter.mjs";
import {shapes} from "../scripts/collection-shapes.mjs";
import {shape} from "../scripts/shape.mjs";
import fs from "node:fs";
const systems=[],presets=[];
class DiceSystem {
 constructor(id,name){this.id=id;this.name=name;}
 addSettingRange(s){this.setting=s;}
 registerProcessMaterialCallback(cb){this.process=cb;}
 registerBeforeShaderCompileCallback(cb){this.shader=cb;}
}
registerLandmarks({addSystem(s){systems.push(s)},addDicePreset(p,s){presets.push({p,s})}},DiceSystem,shape.name);
assert.equal(systems.length,2);assert.equal(presets.length,20);
for(let i=0;i<2;i++){
 const p=LANDMARKS[i],system=systems[i];
 assert.equal(system.id,p.systemId);
 const own=presets.filter(a=>a.p.system===p.systemId);assert.deepEqual(own.map(a=>a.p.type),[...LANDMARK_TYPES]);
 for(const preset of own){
  const type=preset.p.type;
  assert.equal(preset.s,["d2","dc","d4"].includes(type)?null:type==="d20"?shape.name:shapes[type==="df"?"d6":type==="d100"?"d10":type].name);
  assert(fs.existsSync(new URL("../"+preset.p.modelFile.split("/").slice(2).join("/"),import.meta.url)));
 }
 assert.deepEqual(filterPreviewConfig({appearance:{global:{system:p.systemId}}}).dieTypes,[...LANDMARK_TYPES]);
 const c={appearance:{global:{system:p.systemId}}};assert.equal(filterPreviewConfig(c,false),c);
 assert.equal(system.setting,undefined);
 assert.equal(system.process,undefined);
 assert.equal(system.shader,undefined);
 for(const preset of own)assert(preset.p.modelFile.endsWith(["d2","dc","df"].includes(preset.p.type)?"-special.glb":"-v090.glb"));
}
console.log("Two complete opaque ten-die collections, exact collider mapping, preview filtering and no obsolete glow or mask hooks passed.");
