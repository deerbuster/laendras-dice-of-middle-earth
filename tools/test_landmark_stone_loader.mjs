/** Exact DSN Three/GLTFLoader model structure test.
 * Node has no browser image decoder; PNG bytes are structurally decoded in
 * Python, while the bitmap shim supplies dimensions to the real GLTFLoader.
 */
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Vector3,Quaternion,Euler,MathUtils} from 'three';
import {pathToFileURL} from 'node:url';
globalThis.self=globalThis;
globalThis.createImageBitmap=async(blob)=>{
 const arr=new Uint8Array(await blob.arrayBuffer());
 assert.deepEqual([...arr.slice(0,8)],[137,80,78,71,13,10,26,10]);
 const dv=new DataView(arr.buffer);return {width:dv.getUint32(16),height:dv.getUint32(20),close(){}};
};
const root=process.argv[2];
const {shape}=await import(pathToFileURL(path.join(root,'scripts/shape.mjs')).href);
for(const theme of ['shire','lonely-mountain']) {
const raw=fs.readFileSync(path.join(root,'assets',theme+'-d20-v090.glb'));
const gltf=await new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
assert.equal(gltf.scene.children.length,1);
const cloned=gltf.scene.children[0].clone();
const children=cloned.children.filter(c=>c.isMesh);
assert.equal(children.length,2);
const body=children.find(m=>m.name.includes('numbered'));
assert(body&&body.material.map&&body.material.normalMap&&body.material.metalnessMap&&body.material.roughnessMap&&body.material.emissiveMap);
assert.equal(body.material.transparent,false);
assert.equal(body.material.transmission,0);
assert.equal(body.material.emissive.getHex(),0);
const frame=children.find(m=>m.name.toLowerCase().includes('chamfered'));
assert(frame&&frame.material.metalness>.5&&frame.material.roughness<.4);
assert.equal(frame.material.transparent,false);
const attr=body.geometry.attributes.position,uv=body.geometry.attributes.uv;
assert.equal(attr.count,60);assert.equal(uv.count,60);
for(let i=0;i<20;i++){
 const center=shape.faces[i].map(k=>new Vector3(...shape.vertices[k]).multiplyScalar(100)).reduce((a,b)=>a.add(b),new Vector3()).divideScalar(3);
 const normal=center.clone().normalize();
 for(let j=0;j<3;j++){
  const point=new Vector3().fromBufferAttribute(attr,i*3+j);
  assert(Math.abs(point.dot(normal)-center.length())<.01);
  assert.equal(Math.floor(uv.getX(i*3+j)*5),i%5);
  assert.equal(Math.floor(uv.getY(i*3+j)*4),Math.floor(i/5));
 }
}
const normals=shape.faces.map(f=>f.map(i=>new Vector3(...shape.vertices[i])).reduce((a,b)=>a.add(b),new Vector3()).normalize());
let count=0;
for(const [key,rot] of Object.entries(shape.rotationCombinations)){
 const [a,b]=key.split(',').map(Number);
 const q=new Quaternion().setFromEuler(new Euler(...rot.map(MathUtils.degToRad)));
 const i=shape.faceValues.indexOf(a),j=shape.faceValues.indexOf(b);
 assert(normals[j].clone().applyQuaternion(q).distanceTo(normals[i])<1e-6);
 assert(normals[i].clone().applyQuaternion(q.clone().invert()).distanceTo(normals[j])<1e-6);count+=2;
}
assert.equal(count,380);
console.log(theme+': exact DSN GLTFLoader structure, four embedded texture maps, 20 face UV assignments and 380 directed scoring swaps passed (Node bitmap shim; not GPU rendering).');

}
