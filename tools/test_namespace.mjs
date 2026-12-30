import {LANDMARKS,LANDMARK_TYPES} from "../scripts/landmarks.mjs";
/** Verify the branded package identity and registration paths. */
import {RIVENDELL_SYSTEM_ID} from "../scripts/rivendell.mjs";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {ID,TITLE} from "../scripts/identity.mjs";
import {register,SYSTEM_ID} from "../scripts/register.mjs";
import {KHAZAD_SYSTEM_ID,KHAZAD_TYPES} from "../scripts/khazad.mjs";
import {filterPreviewConfig} from "../scripts/preview-filter.mjs";
const root=fileURLToPath(new URL("..",import.meta.url));
const manifest=JSON.parse(fs.readFileSync(path.join(root,"module.json"),"utf8"));
assert.equal(path.basename(root.replace(/\/$/,"")),ID);
assert.equal(manifest.id,ID);
assert.equal(manifest.title,TITLE);
assert.equal(TITLE,"Laendra's Dice of Middle-earth");
assert.equal(SYSTEM_ID,ID+".one-ring");
assert.equal(KHAZAD_SYSTEM_ID,ID+".khazad-dum");
const shapes=new Set(),systems=new Set(),presets=[];
class DiceSystem {
 constructor(id,name,mode,group){assert.equal(group,TITLE);assert.equal(name,id.endsWith(".one-ring")?"The One Ring":id===RIVENDELL_SYSTEM_ID?"Rivendell":LANDMARKS.find(p=>p.systemId===id)?.name??"Khazad-dûm");this.id=id;}
 addSettingRange(){} registerProcessMaterialCallback(){} registerBeforeShaderCompileCallback(){}
}
await register({
 addDiceShape(s){assert(s.name.startsWith(ID+"."));assert(!shapes.has(s.name));shapes.add(s.name);return true;},
 addSystem(s){assert(s.id.startsWith(ID+"."));assert(!systems.has(s.id));systems.add(s.id);},
 addDicePreset(p,s){assert(systems.has(p.system));assert(s===null||shapes.has(s));assert(p.modelFile.startsWith("modules/"+ID+"/"));assert(fs.existsSync(path.join(root,p.modelFile.slice(("modules/"+ID+"/").length))));presets.push(p);}
},DiceSystem);
assert.equal(shapes.size,5);assert.equal(systems.size,5);assert.equal(presets.length,35);
for(const system of systems){assert.deepEqual(filterPreviewConfig({appearance:{global:{system}}}).dieTypes,[...(LANDMARKS.some(p=>p.systemId===system)?LANDMARK_TYPES:KHAZAD_TYPES)]);}
const old={appearance:{global:{system:"dice-of-middle-earth-d20-test.one-ring"}}};
assert.strictEqual(filterPreviewConfig(old),old);
console.log("Namespaced module, group, five colliders, five systems, 35 existing asset paths and old-ID isolation passed.");
