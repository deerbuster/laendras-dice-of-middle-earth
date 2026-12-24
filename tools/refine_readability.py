"""Refine the packed v0.3.1 GLB without touching the ring, calligraphy or hull.

Scale each numeral tangentially around its own triangular face center; keep the
original embossing depth. Transform normals by the inverse-transpose matrix.
All other mesh data, topology, and original face-to-value mapping stay identical.
"""
from pathlib import Path
import json, struct, sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
def read(path):
    raw=Path(path).read_bytes()
    magic,ver,size=struct.unpack_from('<4sII',raw)
    assert magic==b'glTF' and ver==2 and size==len(raw)
    n,t=struct.unpack_from('<II',raw,12);assert t==0x4e4f534a
    j=json.loads(raw[20:20+n]);q=20+n
    bl,t=struct.unpack_from('<II',raw,q);assert t==0x004e4942
    b=bytearray(raw[q+8:q+8+bl]);assert len(b)==bl
    return j,b

def accessor(data, payload, index):
    a=data['accessors'][index]; b=data['bufferViews'][a['bufferView']]
    assert b['buffer']==0 and not a.get('sparse')
    dtype={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]
    cols={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    size=np.dtype(dtype).itemsize
    return np.ndarray((a['count'],cols),dtype=dtype,buffer=payload,
        offset=b.get('byteOffset',0)+a.get('byteOffset',0),
        strides=(b.get('byteStride',cols*size),size))

def write(path,data,payload):
    blob=json.dumps(data,separators=(',',':')).encode()
    blob+=b' '*(-len(blob)%4)
    payload+=b'\x00'*(-len(payload)%4)
    total=12+8+len(blob)+8+len(payload)
    Path(path).write_bytes(struct.pack('<4sII',b'glTF',2,total)+struct.pack('<II',len(blob),0x4e4f534a)+blob+struct.pack('<II',len(payload),0x004e4942)+payload)

def refine(source,dest):
    data,payload=read(source)
    original=bytes(payload)
    root=data['nodes'][data['scenes'][data.get('scene',0)]['nodes'][0]]
    assert len(root['children'])==5
    node=next(n for n in data['nodes'] if n['name'].startswith('Gold face numerals'))
    prim=data['meshes'][node['mesh']]['primitives'][0]
    assert 'TANGENT' not in prim['attributes']
    pi,ni=prim['attributes']['POSITION'],prim['attributes']['NORMAL']
    pos=accessor(data,payload,pi); smooth=accessor(data,payload,ni)
    ids=accessor(data,payload,prim['indices']).reshape(-1,3)
    shape=json.loads((ROOT/'scripts/shape.mjs').read_text().removeprefix('export const shape = ').strip().removesuffix(';'))
    v=np.array(shape['vertices'])*100
    f=np.array(shape['faces']); center=v[f].mean(axis=1)
    normal=center/np.linalg.norm(center,axis=1)[:,None]
    # All vertices of each embossed glyph sit closest to its scoring face.
    face=np.argmax(pos@normal.T,axis=1)
    assert np.all(face[ids]==face[ids[:,0],None]), 'Mixed-face text triangle'
    for i,value in enumerate(shape['faceValues']):
        mask=face==i
        assert np.any(mask)
        p=pos[mask].astype(float); d=p-center[i]; n=normal[i]
        height=d@n; flat=d-height[:,None]*n
        bary=flat@np.linalg.pinv(v[f[i]]-center[i]).T+1/3
        # Keep a safe distance from the triangular edge and adjacent numerals.
        budget=(1/3-.065)/(1/3-bary.min())
        target=2.25 if value<10 else 2.05
        factor=min(target,budget)
        assert factor>=2.0
        pnew=center[i]+flat*factor+height[:,None]*n
        pos[mask]=pnew
        # Tangential enlargement keeps the original embossed depth.
        nn=smooth[mask].astype(float)
        ndot=nn@n
        nn=(nn-ndot[:,None]*n)/factor+ndot[:,None]*n
        nn/=np.linalg.norm(nn,axis=1)[:,None]
        smooth[mask]=nn
        newd=pnew-center[i]
        assert (newd@n-height).max()<1e-9
        newflat=newd-(newd@n)[:,None]*n
        newbary=newflat@np.linalg.pinv(v[f[i]]-center[i]).T+1/3
        assert newbary.min()>=.06499
        print(f'Face {value:2d}: {factor:.2f}x linear size, minimum barycentric edge margin {newbary.min():.3f}')
    for idx,arr in [(pi,pos),(ni,smooth)]:
        a=data['accessors'][idx]
        if idx==pi or 'min' in a:a['min']=arr.min(axis=0).tolist()
        if idx==pi or 'max' in a:a['max']=arr.max(axis=0).tolist()
    # Verify every other mesh's vertex/normal/index data is byte-identical.
    before=bytearray(original)
    for i,m in enumerate(data['meshes']):
        if i==node['mesh']:continue
        for p in m['primitives']:
            for idx in [*p['attributes'].values(),p['indices']]:
                assert np.array_equal(accessor(data,payload,idx),accessor(data,before,idx))
    gold=data['materials'][prim['material']]
    gold['pbrMetallicRoughness']['metallicFactor']=.68
    gold['pbrMetallicRoughness']['roughnessFactor']=.21
    gold['emissiveFactor']=[.28,.095,.014]
    shell=next(m for m in data['materials'] if m['name'].startswith('Clear faceted'))
    shell['pbrMetallicRoughness']['baseColorFactor']=[.48,.43,.39,1]
    shell['pbrMetallicRoughness']['roughnessFactor']=.012
    shell['extensions']['KHR_materials_ior']['ior']=1.23
    # A closed solid should not render redundant rear-facing layers in the transmission pass.
    shell['doubleSided']=False
    write(dest,data,payload)
    print('Ring, both inscriptions, crystal shell geometry and indices verified unchanged.')
if __name__=='__main__':
    refine(sys.argv[1],sys.argv[2])
