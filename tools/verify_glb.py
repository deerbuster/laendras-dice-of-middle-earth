"""Check GLB structure and shell fit against the emitted collider."""
from pathlib import Path
import json,struct
import numpy as np
root=Path(__file__).resolve().parents[1]
raw=(root/'assets/one-ring-d20-v033.glb').read_bytes()
magic,version,size=struct.unpack_from('<4sII',raw)
assert magic==b'glTF' and version==2 and size==len(raw)
n,t=struct.unpack_from('<II',raw,12); assert t==0x4e4f534a
data=json.loads(raw[20:20+n])
q=20+n; bl,bt=struct.unpack_from('<II',raw,q); assert bt==0x004e4942
payload=raw[q+8:q+8+bl]
assert len(payload)==bl
assert not data.get('cameras')
assert not any('matrix' in node or 'rotation' in node or 'translation' in node or 'scale' in node for node in data['nodes'])
assert len(data['nodes'])==7
scene=data['scenes'][data.get('scene',0)]
assert len(scene['nodes'])==1
root_node=data['nodes'][scene['nodes'][0]]
assert len(root_node['children'])==6
assert all('mesh' in data['nodes'][i] for i in root_node['children'])
shell=next(x for x in data['nodes'] if x['name'].startswith('D20 crystal shell'))
prim=data['meshes'][shell['mesh']]['primitives'][0]
a=data['accessors'][prim['attributes']['POSITION']]; b=data['bufferViews'][a['bufferView']]
assert a['componentType']==5126 and a['type']=='VEC3'
coords=np.ndarray((a['count'],3),dtype='<f4',buffer=payload,offset=b.get('byteOffset',0)+a.get('byteOffset',0),strides=(b.get('byteStride',12),4))
shape=json.loads((root/'scripts/shape.mjs').read_text().removeprefix('export const shape = ').strip().removesuffix(';'))
v=np.array(shape['vertices']); f=np.array(shape['faces']); normals=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
normals/=np.linalg.norm(normals,axis=1)[:,None]
planes=np.sum(normals*v[f[:,0]],axis=1)
dist=(coords/100)@normals.T-planes
# Beveled shell must stay inside the collider apart from negligible float error;
# each face plane must have visible shell vertices on it.
assert np.max(dist)<.001
assert np.min(np.max(dist,axis=0))>-.002
expected={'KHR_materials_transmission','KHR_materials_ior','KHR_materials_emissive_strength','KHR_materials_clearcoat'}
assert expected<=set(data['extensionsUsed'])
triangles=sum(data['accessors'][p['indices']]['count']//3 for m in data['meshes'] for p in m['primitives'])
print(f"GLB valid: one root, 6 meshes, {triangles:,} triangles, crystal scaled to 100x unit hull, aligned to all 20 collider planes.")
