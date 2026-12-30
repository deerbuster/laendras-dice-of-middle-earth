/** Run with the exact Three.js/GLTFLoader extracted from DSN 6.4.6. */
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Quaternion,Euler,MathUtils,Vector3} from 'three';
import {pathToFileURL} from 'node:url';
const root=process.argv[2];
const {shape}=await import(pathToFileURL(path.join(root,'scripts/shape.mjs')).href);
const {shapes}=await import(pathToFileURL(path.join(root,'scripts/collection-shapes.mjs')).href);
const native=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const shapeFor={d4:native,d6:shapes.d6,d8:shapes.d8,d10:shapes.d10,d100:shapes.d10,d12:shapes.d12,d20:shape};
const baseScale={d4:1.2,d6:.9,d8:1,d10:.9,d100:.9,d12:.9,d20:1};
let directed=0;
for(const [kind,s] of Object.entries(shapeFor)){
 const file=path.join(root,'assets',`one-ring-${kind}-v072.glb`);
 const raw=fs.readFileSync(file);
 const gltf=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
 assert.equal(gltf.scene.children.length,1);
 let meshes=0,masked=0,triangles=0,shell,ring=[],frame=[];
 gltf.scene.children[0].clone().traverse(c=>{
   if(!c.isMesh)return;meshes++;triangles+=c.geometry.index.count/3;
   if(c.material.name.startsWith("Gold face numerals")||c.material.name.startsWith("One Ring dark numeral outline")){
      assert(c.geometry.getAttribute('_face_normal'));masked++;
   }
   if(c.material.name.startsWith("Clear faceted"))shell=c;
   if(c.material.name.startsWith("One Ring |"))frame.push(c);
   if(c.material.name.startsWith("Ring |")||c.material.name.startsWith("Outer calligraphy")||c.material.name.startsWith("Inner calligraphy"))ring.push(c);
 });
 assert.equal(meshes,9);assert.equal(frame.length,3);assert.equal(masked,2);assert.equal(ring.length,3);assert(shell&&shell.material.transmission===1);
 const v=s.vertices.map(a=>new Vector3(...a).normalize().multiplyScalar(100*baseScale[kind]));
 const normals=s.faces.map(f=>{
  const [a,b,c]=f.map(i=>v[i].clone());
  const n=b.sub(a).cross(c.sub(a)).normalize();
  return n.dot(v[f[0]])<0?n.negate():n;
 });
 const planes=s.faces.map((f,i)=>v[f[0]].dot(normals[i]));
 // Model and collider use identical native radius scale after DSN's /100.
 const pos=new Vector3();let maxShell=-Infinity,minGap=Infinity;
 const a=shell.geometry.attributes.position;
 for(let i=0;i<a.count;i++){
  pos.fromBufferAttribute(a,i);
  for(let k=0;k<planes.length;k++)maxShell=Math.max(maxShell,pos.dot(normals[k])-planes[k]);
 }
 assert(maxShell<.015,`${kind} crystal extends beyond collider: ${maxShell}`);
 for(const m of frame){
   const a=m.geometry.attributes.position;
   for(let i=0;i<a.count;i++){pos.fromBufferAttribute(a,i);for(let k=0;k<planes.length;k++)assert(pos.dot(normals[k])-planes[k]<.015,"frame outside collider");}
 }
 for(const m of ring){
  const a=m.geometry.attributes.position;
  for(let i=0;i<a.count;i++){
   pos.fromBufferAttribute(a,i);
   for(let k=0;k<planes.length;k++)minGap=Math.min(minGap,planes[k]-pos.dot(normals[k]));
  }
 }
 assert(minGap>2.6,`${kind} ring too close to shell: ${minGap}`);
 let checked=0;
 for(const [key,rot] of Object.entries(s.rotationCombinations)){
  const [a,b]=key.split(',').map(Number);
  const q=new Quaternion().setFromEuler(new Euler(...rot.map(MathUtils.degToRad)));
  const i=s.faceValues.indexOf(a),j=s.faceValues.indexOf(b);
  assert(normals[j].clone().applyQuaternion(q).distanceTo(normals[i])<1e-6,`${kind} ${a},${b}`);
  assert(normals[i].clone().applyQuaternion(q.clone().invert()).distanceTo(normals[j])<1e-6);
  checked+=2;
 }
 assert.equal(checked,s.faceValues.length*(s.faceValues.length-1));
 directed+=checked;
 console.log(`${kind}: ${meshes} meshes, ${triangles.toLocaleString()} triangles; ring clearance ${minGap.toFixed(2)}; ${checked} directed swaps passed`);
}
console.log(`All seven GLBs validated; ${directed} directed scoring rotations passed.`);
