import assert from "node:assert/strict";
import fs from "node:fs";
import {registerRivendell, RIVENDELL_SYSTEM_ID, RIVENDELL_MODEL, RIVENDELL_TYPES, applyMoonlight} from "../scripts/rivendell.mjs";
import {filterPreviewConfig} from "../scripts/preview-filter.mjs";
import {shape} from "../scripts/shape.mjs";
import {shapes} from "../scripts/collection-shapes.mjs";
let system, presets=[];
class DiceSystem {constructor(id,name,mode,group){this.id=id;this.name=name;}addSettingRange(s){this.setting=s;} registerProcessMaterialCallback(cb){this.callback=cb;}}
registerRivendell({addSystem(s){system=s;},addDicePreset(p,c){presets.push([p,c]);}},DiceSystem,shape.name);
assert.equal(system.id,RIVENDELL_SYSTEM_ID);
assert.equal(system.name,"Rivendell");
assert.deepEqual(presets.map(([p])=>p.type),[...RIVENDELL_TYPES]);
for(const [p,collider] of presets){
 assert.equal(p.system,RIVENDELL_SYSTEM_ID);
 assert.equal(collider,["d2","dc","d4"].includes(p.type)?null:p.type==="d20"?shape.name:shapes[p.type==="df"?"d6":p.type==="d100"?"d10":p.type].name);
 assert(fs.existsSync(new URL("../"+p.modelFile.split("/").slice(2).join("/"),import.meta.url)));
 if(p.type==="d20")assert.equal(p.modelFile,RIVENDELL_MODEL);
}
const config={role:"basic",appearance:{global:{system:RIVENDELL_SYSTEM_ID}}};
assert.deepEqual(filterPreviewConfig(config).dieTypes,[...RIVENDELL_TYPES]);
assert.equal(filterPreviewConfig(config,false),config);
const m={emissiveMap:{}};
for(const kind of RIVENDELL_TYPES){
 applyMoonlight(kind,m,{});assert.equal(m.emissiveIntensity,.65);
 applyMoonlight(kind,m,{systemSettings:{moonlight:0}});assert.equal(m.emissiveIntensity,0);
 applyMoonlight(kind,m,{systemSettings:{moonlight:5}});assert.equal(m.emissiveIntensity,2);
}
applyMoonlight("d3",m,{systemSettings:{moonlight:0}});assert.equal(m.emissiveIntensity,2);
console.log("Rivendell full collection registration, collider, preview isolation and moonlight setting passed");
