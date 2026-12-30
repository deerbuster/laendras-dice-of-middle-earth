import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Vector3,Quaternion,Euler,MathUtils} from "three";
import {pathToFileURL} from "node:url";
const root=process.argv[2];
const {shape}=await import(pathToFileURL(path.join(root,"scripts/shape.mjs")).href);
const {shapes}=await import(pathToFileURL(path.join(root,"scripts/collection-shapes.mjs")).href);
const native=JSON.parse(fs.readFileSync(process.argv[3],"utf8"));
const shapeFor={d4:native,d6:shapes.d6,d8:shapes.d8,d10:shapes.d10,d100:shapes.d10,d12:shapes.d12,d20:shape};
const scales={d4:1.2,d6:.9,d8:1,d10:.9,d100:.9,d12:.9,d20:1};
let total=0;
for(const theme of ["shire","lonely-mountain"])for(const [kind,shape] of Object.entries(shapeFor)){
 const v=shape.vertices.map(p=>new Vector3(...p).normalize().multiplyScalar(100*scales[kind]));
 const norms=shape.faces.map(f=>{
   const [a,b,c]=f.map(i=>v[i].clone());const n=b.sub(a).cross(c.sub(a)).normalize();return n.dot(v[f[0]])<0?n.negate():n;
 });
 const planes=shape.faces.map((f,i)=>norms[i].dot(v[f[0]]));
 const raw=fs.readFileSync(path.join(root,"assets",theme+"-"+kind+"-v"+(kind==="d20"?"080":"081")+".glb"));
 const g=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),"");
 assert.equal(g.scene.children.length,1);let meshcount=0,masked=0,triangles=0,interior=0,shell=0;
 const point=new Vector3();
 g.scene.children[0].clone().traverse(m=>{
  if(!m.isMesh)return;meshcount++;triangles+=m.geometry.index.count/3;
  assert(!m.name.includes("Polishedgoldring"));
  if(m.material.name.startsWith("Gold face numerals")||m.material.name.startsWith("One Ring dark numeral outline")){
   const fn=m.geometry.getAttribute("_face_normal");assert(fn);masked++;
   const used=new Set();for(let i=0;i<fn.count;i++){point.fromBufferAttribute(fn,i);const ds=norms.map(n=>n.dot(point));assert(Math.max(...ds)>.999);used.add(ds.indexOf(Math.max(...ds)));}
   assert.equal(used.size,shape.faces.length);return;
  }
  if(m.material.name.startsWith("Clear faceted")){assert.equal(m.material.transmission,1);shell++;}
  const isFrame=m.material.name.startsWith("One Ring |")||m.material.name.startsWith("Ivy leaves")||m.material.name.startsWith("Erebor |");
  const isInterior=!isFrame&&!m.material.name.startsWith("Clear faceted");
  if(isInterior)interior++;
  const a=m.geometry.attributes.position;
  for(let i=0;i<a.count;i++){point.fromBufferAttribute(a,i);for(let j=0;j<norms.length;j++){
    const delta=norms[j].dot(point)-planes[j];assert(delta<(isInterior?-1:.8),theme+" "+kind+" "+m.name+" "+delta);
  }}
 });
 assert.equal(masked,2);assert.equal(shell,1);assert(interior>=8);
 let swaps=0;
 for(const [key,rot] of Object.entries(shape.rotationCombinations)){
  const [a,b]=key.split(",").map(Number),q=new Quaternion().setFromEuler(new Euler(...rot.map(MathUtils.degToRad)));
  const i=shape.faceValues.indexOf(a),j=shape.faceValues.indexOf(b);
  assert(norms[j].clone().applyQuaternion(q).distanceTo(norms[i])<1e-6);assert(norms[i].clone().applyQuaternion(q.clone().invert()).distanceTo(norms[j])<1e-6);swaps+=2;
 }
 assert.equal(swaps,shape.faceValues.length*(shape.faceValues.length-1));total+=swaps;console.log(theme+" "+kind+": actual DSN GLTFLoader, "+meshcount+" meshes / "+triangles+" triangles, clear crystal, all face masks, interior clearance, "+swaps+" directed scoring rotations passed");
}

assert.equal(total,1580);console.log("All fourteen landmark GLBs passed, "+total+" directed rotations.");
