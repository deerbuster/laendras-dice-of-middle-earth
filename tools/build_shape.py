"""Derive all scoring rotations from the actual authored shell. Requires numpy/scipy."""
from pathlib import Path
import json, warnings, itertools
import numpy as np
from scipy.spatial.transform import Rotation
ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'tools/collider-source.json').read_text())
authored=np.array(data['vertices']); faces=np.array(data['faces']); values=data['faceValues']
# Blender's icosphere has tiny rounding differences. Fit an exactly regular
# icosahedron to the same orientation, preserving the author's face order.
axis=authored[0]/np.linalg.norm(authored[0])
adj=next(i for f in faces if 0 in f for i in f if i!=0)
tangent=authored[adj]-axis*(axis@authored[adj]); tangent/=np.linalg.norm(tangent)
other=np.cross(axis,tangent)
ring=[axis/np.sqrt(5)+2/np.sqrt(5)*(np.cos(t)*tangent+np.sin(t)*other) for t in np.arange(5)*2*np.pi/5]
ideal=np.array([axis,-axis,*ring,*[-p for p in ring]])
indices=np.argmin(np.linalg.norm(authored[:,None,:]-ideal[None,:,:],axis=2),axis=1)
assert len(set(indices))==12
v=ideal[indices]
assert np.max(np.linalg.norm(v-authored,axis=1))<1e-4
data['vertices']=v.tolist()
assert v.shape==(12,3) and faces.shape==(20,3)
normals=np.cross(v[faces[:,1]]-v[faces[:,0]],v[faces[:,2]]-v[faces[:,0]])
normals/=np.linalg.norm(normals,axis=1)[:,None]
assert np.all(np.sum(normals*v[faces[:,0]],axis=1)>0)
assert sorted(values)==list(range(1,21))
assert np.max(np.abs(np.linalg.norm(v,axis=1)-1))<1e-6
edges={tuple(sorted((f[i],f[(i+1)%3]))) for f in faces for i in range(3)}
assert len(edges)==30
for f,n in zip(faces,normals):
 assert np.max((v-v[f[0]])@n)<1e-6
rotations={}
for a,b in itertools.combinations(range(1,21),2):
 i,j=values.index(a),values.index(b)
 # DSN ThrowEngine applies quaternion when the physical face is low
 # and forced result is high, so the visual high face must move to low.
 source=v[faces[j]].T
 candidates=[]
 for shift in range(3):
  target=v[np.roll(faces[i],shift)].T
  m=target@np.linalg.inv(source)
  r=Rotation.from_matrix(m)
  assert np.max(abs(r.as_matrix()-m))<1e-6
  perm=np.linalg.norm(r.apply(v)[:,None,:]-v[None,:,:],axis=2)
  assert np.max(np.min(perm,axis=1))<1e-6
  assert len(set(np.argmin(perm,axis=1)))==12
  assert np.linalg.norm(r.apply(normals[j])-normals[i])<1e-6
  candidates.append(r)
 r=min(candidates,key=lambda r:r.magnitude())
 with warnings.catch_warnings():
  warnings.simplefilter('ignore')
  e=r.as_euler('XYZ',degrees=True)
 e=np.round(e,8)
 assert np.max(abs(Rotation.from_euler('XYZ',e,degrees=True).as_matrix()-r.as_matrix()))<1e-7
 rotations[f'{a},{b}']=e.tolist()
data['rotationCombinations']=rotations
assert len(rotations)==190
(ROOT/'scripts/shape.mjs').write_text('export const shape = '+json.dumps(data,indent=2)+';\n')
print('Validated 12 vertices, 30 edges, 20 outward faces, 190 proper rotational symmetries.')
