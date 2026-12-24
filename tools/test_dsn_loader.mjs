import fs from 'node:fs';
import assert from 'node:assert/strict';
import {GLTFLoader} from './node_modules/three/examples/jsm/loaders/GLTFLoader.js';
import {Group,Quaternion,Euler,MathUtils,Vector3} from 'three';
import {pathToFileURL} from 'node:url';

const file=process.argv[2], shapePath=process.argv[3];
const {shape}=await import(pathToFileURL(shapePath).href);
const read=async (p)=>{
 const raw=fs.readFileSync(p);
 return new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
};
const result=await read(file);
assert.equal(result.scene.children.length,1);
const mesh=result.scene.children[0].clone();
let count=0, triangles=0, shell, masked=0;
mesh.traverse(c=>{if(c.isMesh){if(c.material.name.startsWith("Gold face numerals")||c.material.name.startsWith("One Ring dark numeral outline")){assert(c.geometry.getAttribute("_face_normal"));masked++;}count++; triangles+=c.geometry.index.count/3; if(c.name.startsWith('D20_crystal_shell')||c.material.name.startsWith('Clear faceted'))shell=c;}});
assert.equal(count,6); assert.equal(triangles,220830);assert.equal(masked,2);assert(shell);
assert.equal(shell.material.transmission,1);
assert.equal(result.scene.children[0].type,'Object3D');
const scopedScale=0.016;const group=new Group();
group.scale.setScalar(scopedScale/100);
group.add(mesh);group.updateMatrixWorld(true);
let maxR=0;
const pos=shell.geometry.attributes.position;
for(let i=0;i<pos.count;i++){
 const p=new Vector3().fromBufferAttribute(pos,i).applyMatrix4(shell.matrixWorld);
 maxR=Math.max(maxR,p.length());
}
assert(maxR>scopedScale*.95 && maxR<=scopedScale*1.001);
const n=shape.faces.map(f=>{
 const [a,b,c]=f.map(i=>new Vector3(...shape.vertices[i]));
 return b.sub(a).cross(c.sub(a)).normalize();
});
let combos=0;
for(let physical=1;physical<=20;physical++)for(let forced=1;forced<=20;forced++){
 if(physical===forced)continue;
 const k=[physical,forced].sort((a,b)=>a-b).join(',');
 const angle=shape.rotationCombinations[k].map(MathUtils.degToRad);
 const q=new Quaternion().setFromEuler(new Euler(...angle));
 if(physical>forced)q.invert();
 const wanted=n[shape.faceValues.indexOf(forced)].clone().applyQuaternion(q);
 assert(wanted.distanceTo(n[shape.faceValues.indexOf(physical)])<1e-6);
 combos++;
}
console.log('Actual DSN 6.4.6 Three.js and GLTFLoader: 1 root; cloned '+count+' meshes; '+triangles+' triangles. Physical shell radius '+maxR+' m vs collider '+scopedScale+' m. '+combos+' directed rotations pass.');
