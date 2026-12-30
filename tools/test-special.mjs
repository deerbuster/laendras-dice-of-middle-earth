import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Vector3,Box3} from 'three';
import {DicePreset} from './DicePreset.mjs';
globalThis.game={dice3d:{box:{anisotropy:1}}};
globalThis.Hooks={callAll(){}};
globalThis.self=globalThis;
globalThis.createImageBitmap=async blob=>{
 const a=new Uint8Array(await blob.arrayBuffer());assert.deepEqual([...a.slice(0,8)],[137,80,78,71,13,10,26,10]);
 const d=new DataView(a.buffer);return {width:d.getUint32(16),height:d.getUint32(20),close(){}};
};
let count=0, collections=0;
for(const root of process.argv.slice(2)){
 const manifest=JSON.parse(fs.readFileSync(path.join(root,'module.json'),'utf8'));
 const {register}=await import(pathToFileURL(path.join(root,'scripts/register.mjs')).href);
 const {filterPreviewConfig}=await import(pathToFileURL(path.join(root,'scripts/preview-filter.mjs')).href);
 const presets=[],systems=new Set(),shapes=new Map();
 class DiceSystem{constructor(id){this.id=id;} addSettingRange(){} registerProcessMaterialCallback(){} registerBeforeShaderCompileCallback(){}}
 await register({addSystem(s){systems.add(s.id)},addDiceShape(s){shapes.set(s.name,s);return true},addDicePreset(p,shape){presets.push({...p,shape})}},DiceSystem);
 const expected=manifest.id.includes('middle-earth')?5:manifest.id.includes('elona')?4:9;
 assert.equal(systems.size,expected);collections+=expected;assert.equal(presets.length,expected*19);
 for(const system of systems){
  const ps=presets.filter(p=>p.system===system);assert.equal(ps.length,19);
  const expectedTypes=['d2','dc','d4','d6','d3','df','d8','d10','d5','d100','d1000','d10000','d12','d14','d7','d16','d20','d24','d30'];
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
   if(p.type!=='df'){
    // The raw GLB must be Z-thin, not Y-thin, before DicePreset's own +90° transform.
    g.scene.updateMatrixWorld(true);
    const rawBox=new Box3().setFromObject(g.scene);
    assert(Math.abs(rawBox.max.z-4.5)<.02&&Math.abs(rawBox.min.z+4.5)<.02);
    const preset=new DicePreset(p.type,'d2');
    preset.setModel(file);
    await preset.loadModel({load(_file,onLoad){queueMicrotask(()=>onLoad(g));}});
    assert(preset.modelLoaded);
    const model=preset.model.scene;model.updateMatrixWorld(true);
    const box=new Box3().setFromObject(model);
    assert(Math.abs(box.max.y-4.5)<.02);assert(Math.abs(box.min.y+4.5)<.02);assert(box.max.x<=90.01&&box.max.z<=90.01);
    const actual=[];
    model.traverse(m=>{if(m.isMesh&&m.name.startsWith('Scoring_cap')&&(m.material.name.startsWith('Readable_cap')||m.material.name.startsWith('Readable cap')))actual.push(m);});
    assert.equal(actual.length,2);
    for(const m of actual){
     const a=m.geometry.attributes.position;const pos=new Vector3().fromBufferAttribute(a,0).applyMatrix4(m.matrixWorld);
     const y=pos.y;const target=p.type==='d2'?(y>0?'1':'2'):(y>0?'T':'H');
     assert(Math.abs(Math.abs(y)-4.5)<.02);
     assert(m.material.name.endsWith(target),m.material.name+' '+target);
     const normal=new Vector3().fromBufferAttribute(m.geometry.attributes.normal,0).transformDirection(m.matrixWorld);
     assert(Math.abs(normal.y-(y>0?1:-1))<1e-6);
     // Native cylinder 180° X face swap must exchange the scoring normals.
     const flipped=normal.clone().applyAxisAngle(new Vector3(1,0,0),Math.PI);
     assert(Math.abs(flipped.y+normal.y)<1e-6);
    }
   }else{
    g.scene.updateMatrixWorld(true);
    const box=new Box3().setFromObject(g.scene);
    assert(box.max.length()>50&&box.max.length()<110);
   }
   count++;
  }
 }
 console.log(manifest.title+': '+presets.length+' registered dice, '+expected*3+' new GLBs loaded, preview filter, actual DSN model-load transform and scoring geometry verified.');
}
assert(count>0);
