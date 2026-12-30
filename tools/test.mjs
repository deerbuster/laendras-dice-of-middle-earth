import assert from "node:assert/strict";
import {register, SYSTEM_ID, PRESETS} from "../scripts/register.mjs";
import {shape} from "../scripts/shape.mjs";
import {shapes} from "../scripts/collection-shapes.mjs";
import {KHAZAD_SYSTEM_ID,KHAZAD_TYPES,applyForgeGlow} from "../scripts/khazad.mjs";
const calls=[];
class DiceSystem {constructor(...args){this.args=args;} addSettingRange(setting){this.setting=setting;} registerProcessMaterialCallback(cb){this.process=cb;} registerBeforeShaderCompileCallback(cb){this.shader=cb;}}
const fake = {
 addDiceShape(s){calls.push(["shape",s]);return true;},
 addSystem(s){calls.push(["system",s]);},
 addDicePreset(p,s){calls.push(["preset",p,s]);}
};
await register(fake,DiceSystem);
const shapeCalls=calls.filter(c=>c[0]==="shape");
assert.equal(shapeCalls.length,5);
const system=calls.find(c=>c[0]==="system")[1];
assert.equal(system.args[0],SYSTEM_ID);
assert.equal(Object.keys(shape.rotationCombinations).length,190);
const presets=calls.filter(c=>c[0]==="preset");
assert.equal(presets.length,35);
const khazad=presets.find(c=>c[1].system===KHAZAD_SYSTEM_ID&&c[1].type==="d20");
assert.equal(khazad[1].type,"d20");assert.equal(khazad[2],shape.name);
assert.deepEqual(presets.filter(c=>c[1].system===KHAZAD_SYSTEM_ID).map(c=>c[1].type),[...KHAZAD_TYPES]);
for(const type of KHAZAD_TYPES){
 const k=presets.find(c=>c[1].system===KHAZAD_SYSTEM_ID&&c[1].type===type);
 const o=presets.find(c=>c[1].system===SYSTEM_ID&&c[1].type===type);
 assert.equal(k[2],o[2]);
 assert(k[1].modelFile.includes(`khazad-dum-${type}-v`));
}
const ks=calls.filter(c=>c[0]==="system")[1][1];assert.equal(ks.setting.id,"forgeGlow");
const m={emissiveMap:{}};applyForgeGlow("d20",m,{systemSettings:{forgeGlow:0}});assert.equal(m.emissiveIntensity,0);
applyForgeGlow("d20",m,{systemSettings:{forgeGlow:10}});assert.equal(m.emissiveIntensity,2);
applyForgeGlow("d20",m,{});assert.equal(m.emissiveIntensity,.8);
for (const type of KHAZAD_TYPES) {applyForgeGlow(type,m,{systemSettings:{forgeGlow:1.4}});assert.equal(m.emissiveIntensity,1.4);}
applyForgeGlow("d2",m,{systemSettings:{forgeGlow:0}});assert.equal(m.emissiveIntensity,1.4);
assert.equal(presets.find(c=>c[1].type==="d4")[2],null);
assert.equal(presets.find(c=>c[1].type==="d100")[2],shapes.d10.name);
for(const p of PRESETS){
 const gold={name:"Gold face numerals | embossed bevel"};
 const ring={name:"Ring | polished warm yellow gold"};
 system.process(p.type,gold);
 assert.equal(gold.customProgramCacheKey(),"laendras-dice-of-middle-earth.one-ring-face-mask-v033");
 system.process(p.type,ring);
 assert.equal(ring.customProgramCacheKey,undefined);
 const shader={vertexShader:"#include <project_vertex>",fragmentShader:"#include <clipping_planes_fragment>"};
 system.shader(shader,gold,p.type);
 assert(shader.vertexShader.includes("_face_normal")&&shader.fragmentShader.includes("discard"));
}
await assert.rejects(register({...fake,addDiceShape:()=>false},DiceSystem),/rejected/);
console.log("Thirty-five-preset registration and material callback contract checks passed.");
