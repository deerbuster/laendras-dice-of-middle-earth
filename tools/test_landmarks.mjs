import assert from "node:assert/strict";
import {LANDMARKS,LANDMARK_TYPES,registerLandmarks,applyLandmarkGlow} from "../scripts/landmarks.mjs";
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
assert.equal(systems.length,2);assert.equal(presets.length,14);
for(let i=0;i<2;i++){
 const p=LANDMARKS[i],system=systems[i];
 assert.equal(system.id,p.systemId);
 const own=presets.filter(a=>a.p.system===p.systemId);assert.deepEqual(own.map(a=>a.p.type),[...LANDMARK_TYPES]);
 for(const preset of own){
  const type=preset.p.type;
  assert.equal(preset.s,type==="d4"?null:type==="d20"?shape.name:shapes[type==="d100"?"d10":type].name);
  assert(fs.existsSync(new URL("../"+preset.p.modelFile.split("/").slice(2).join("/"),import.meta.url)));
 }
 assert.deepEqual(filterPreviewConfig({appearance:{global:{system:p.systemId}}}).dieTypes,[...LANDMARK_TYPES]);
 const c={appearance:{global:{system:p.systemId}}};assert.equal(filterPreviewConfig(c,false),c);
 for(const type of LANDMARK_TYPES) {
  const m={name:p.emissivePrefix+" test",emissiveIntensity:3};system.process(type,m,{systemSettings:{landmarkGlow:.5}});assert.equal(m.emissiveIntensity,1.5);
  system.process(type,m,{systemSettings:{landmarkGlow:2}});assert.equal(m.emissiveIntensity,6);
 }
 const label={name:"Gold face numerals | embossed bevel"};system.process("d20",label,{});
 assert(label.customProgramCacheKey());
 const shader={vertexShader:"#include <project_vertex>",fragmentShader:"#include <clipping_planes_fragment>"};
 system.shader(shader,label,"d20");assert(shader.fragmentShader.includes("discard"));assert(shader.vertexShader.includes("_face_normal"));
}
console.log("Two seven-die collections, existing collider, exact preview filtering, scoped glow and numeral masking passed.");
