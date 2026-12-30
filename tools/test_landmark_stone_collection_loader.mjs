/** Exercise exact DSN 6.4.6 GLTFLoader and collider table for all new models.
 * PNG decode is independently checked with Pillow; this Node test uses a
 * bitmap-dimension shim, not browser GPU rendering.
 */
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Quaternion,Euler,MathUtils,Vector3} from 'three';
import {pathToFileURL} from 'node:url';
globalThis.self=globalThis;
globalThis.createImageBitmap=async(blob)=>{
 const a=new Uint8Array(await blob.arrayBuffer());
 assert.deepEqual([...a.slice(0,8)],[137,80,78,71,13,10,26,10]);
 const d=new DataView(a.buffer);return {width:d.getUint32(16),height:d.getUint32(20),close(){}};
};
const root=process.argv[2];
const {shapes}=await import(pathToFileURL(path.join(root,'scripts/collection-shapes.mjs')).href);
const {shape}=await import(pathToFileURL(path.join(root,'scripts/shape.mjs')).href);
const native=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const allAudit=JSON.parse(fs.readFileSync(path.join(root,'tools/landmark-stone-collection-audit.json'),'utf8'));
const shapeFor={d4:native,d6:shapes.d6,d8:shapes.d8,d10:shapes.d10,d100:shapes.d10,d12:shapes.d12,d20:shape};
const baseScale={d4:1.2,d6:.9,d8:1,d10:.9,d100:.9,d12:.9,d20:1};
let directed=0;
for(const theme of ["shire","lonely-mountain"]){
const audit=allAudit[theme];
for(const [kind,s] of Object.entries(shapeFor)){
 const filename=path.join(root,'assets',`${theme}-${kind}-v090.glb`);
 const raw=fs.readFileSync(filename);
 const gltf=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
 assert.equal(gltf.scene.children.length,1);
 const meshes=gltf.scene.children[0].clone().children.filter(c=>c.isMesh);
 assert.equal(meshes.length,2);
 const body=meshes.find(m=>m.name.toLowerCase().includes('numbered'));
 const frame=meshes.find(m=>m.name.toLowerCase().includes('chamfered'));
 assert(body.material.map&&body.material.normalMap&&body.material.roughnessMap&&body.material.metalnessMap&&body.geometry.attributes.uv);
 assert(frame.material.metalness>.5&&frame.material.roughness<.4);
 for(const m of meshes){assert.equal(m.material.transparent,false);assert.equal(m.material.transmission??0,0);assert.equal(m.material.emissive.getHex(),0);}
 assert(body.material.emissiveMap);assert(!frame.material.emissiveMap);
 const v=s.vertices.map(a=>new Vector3(...a).normalize().multiplyScalar(100*baseScale[kind]));
 const normals=s.faces.map(f=>{
  const [a,b,c]=f.map(i=>v[i].clone());
  const n=b.sub(a).cross(c.sub(a)).normalize();return n.dot(v[f[0]])<0?n.negate():n;
 });
 const planes=s.faces.map((f,i)=>v[f[0]].dot(normals[i]));
 const p=new Vector3(),uv=body.geometry.attributes.uv,a=body.geometry.attributes.position;
 for(const m of meshes){
  const attr=m.geometry.attributes.position;
  for(let i=0;i<attr.count;i++){
   p.fromBufferAttribute(attr,i);
   for(let j=0;j<planes.length;j++)assert(p.dot(normals[j])-planes[j]<.015,`${kind}: outside collider`);
  }
 }
 const entry=audit[kind],cols=entry?.atlas[0]??5,rows=entry?.atlas[1]??4;
 if(entry)assert.deepEqual(entry.faceValues,s.faceValues);
 let off=0;
 for(let i=0;i<s.faces.length;i++){
  const f=s.faces[i];
  for(let j=0;j<f.length;j++){
   p.fromBufferAttribute(a,off+j);
   assert(Math.abs(p.dot(normals[i])-planes[i])<.01,`${kind} plane ${i}`);
   assert.equal(Math.floor(uv.getX(off+j)*cols),i%cols);
   assert.equal(Math.floor(uv.getY(off+j)*rows),Math.floor(i/cols));
  }
  off+=f.length;
  if(entry){
   const labels=entry.faces[i].labels;
   if(kind==='d4'){
    // Each vertex is labelled by the scoring value of the opposite face.
    assert.equal(labels.length,3);
    for(const l of labels){
     const opposite=s.faces.findIndex(f=>!f.includes(l.vertex));
     assert.equal(Number(l.label),s.faceValues[opposite]);
     assert(f.includes(l.vertex));
    }
   }else{
    const val=s.faceValues[i];
    const expected=kind==='d100'?String((val%10)*10).padStart(2,'0'):kind==='d10'?String(val%10):String(val);
    assert.equal(labels[0].label,expected);
   }
  }
 }
 assert.equal(off,a.count);
 let count=0;
 for(const [key,rot] of Object.entries(s.rotationCombinations)){
  const [a,b]=key.split(',').map(Number);
  const q=new Quaternion().setFromEuler(new Euler(...rot.map(MathUtils.degToRad)));
  const i=s.faceValues.indexOf(a),j=s.faceValues.indexOf(b);
  assert(normals[j].clone().applyQuaternion(q).distanceTo(normals[i])<1e-6);
  assert(normals[i].clone().applyQuaternion(q.clone().invert()).distanceTo(normals[j])<1e-6);count+=2;
 }
 assert.equal(count,s.faceValues.length*(s.faceValues.length-1));directed+=count;
 console.log(`${theme} ${kind}: two opaque meshes, texture slots, face planes, label audit, UVs, ${count} directed rotations passed`);
}
}
assert.equal(directed,1580);
console.log(`All fourteen opaque landmark GLBs validated; ${directed} directed scoring rotations passed.`);
