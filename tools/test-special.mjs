import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Vector3,Box3} from 'three';
globalThis.self=globalThis;
globalThis.createImageBitmap=async blob=>{
 const a=new Uint8Array(await blob.arrayBuffer());assert.deepEqual([...a.slice(0,8)],[137,80,78,71,13,10,26,10]);
 const d=new DataView(a.buffer);return {width:d.getUint32(16),height:d.getUint32(20),close(){}};
};
let count=0;
for(const root of process.argv.slice(2)){
 const manifest=JSON.parse(fs.readFileSync(path.join(root,'module.json'),'utf8'));
 const {register}=await import(pathToFileURL(path.join(root,'scripts/register.mjs')).href);
 const {filterPreviewConfig}=await import(pathToFileURL(path.join(root,'scripts/preview-filter.mjs')).href);
 const presets=[],systems=new Set(),shapes=new Map();
 class DiceSystem{constructor(id){this.id=id;} addSettingRange(){} registerProcessMaterialCallback(){} registerBeforeShaderCompileCallback(){}}
 await register({addSystem(s){systems.add(s.id)},addDiceShape(s){shapes.set(s.name,s);return true},addDicePreset(p,shape){presets.push({...p,shape})}},DiceSystem);
 const expected=manifest.id.includes('middle-earth')?5:manifest.id.includes('elona')?4:9;
 assert.equal(systems.size,expected);assert.equal(presets.length,expected*10);
 for(const system of systems){
  const ps=presets.filter(p=>p.system===system);assert.equal(ps.length,10);
  const expectedTypes=['d2','dc','d4','d6','df','d8','d10','d100','d12','d20'];
  assert.deepEqual(ps.map(p=>p.type),expectedTypes);
  assert.deepEqual(filterPreviewConfig({appearance:{global:{system}}}).dieTypes,expectedTypes);
  for(const p of ps){
   const file=path.join(root,p.modelFile.split('/').slice(2).join('/'));assert(fs.existsSync(file));
   if(!['df','d2','dc'].includes(p.type))continue;
   if(p.type==='df'){
    const d6=ps.find(q=>q.type==='d6');assert.equal(p.shape,d6.shape);
    assert.deepEqual(shapes.get(p.shape).faceValues,[3,2,6,1,5,4]);
   }else assert.equal(p.shape,null);
   const raw=fs.readFileSync(file),g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
   assert.equal(g.scene.children.length,1);
   g.scene.updateMatrixWorld(true);
   const box=new Box3().setFromObject(g.scene);
   if(p.type!=='df'){
    assert(Math.abs(box.max.y-4.5)<.02);assert(Math.abs(box.min.y+4.5)<.02);assert(box.max.x<=90.01&&box.max.z<=90.01);
    const caps=g.scene.children[0].children.filter(c=>c.name.startsWith('Scoring_cap'));
    // Transparent sets have two extra clear crystal discs.
    const actual=caps.filter(c=>c.material.name.startsWith('Readable_cap')||c.material.name.startsWith('Readable cap'));
    assert.equal(actual.length,2);
    for(const m of actual){
     const a=m.geometry.attributes.position;const y=a.getY(0);const target=p.type==='d2'?(y>0?'1':'2'):(y>0?'T':'H');
     assert(m.material.name.endsWith(target),m.material.name+' '+target);
     assert(m.geometry.attributes.normal.getY(0)===(y>0?1:-1));
    }
   }else assert(box.max.length()>50&&box.max.length()<110);
   count++;
  }
 }
 console.log(manifest.title+': '+presets.length+' registered dice, '+expected*3+' new GLBs loaded, preview filter and scoring geometry verified.');
}
assert(count>0);
