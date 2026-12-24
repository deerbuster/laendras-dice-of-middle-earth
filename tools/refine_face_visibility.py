"""Create shader normals and a dark silhouette backing from the existing enlarged glyphs.
Requires numpy and Pillow. Preserves the crystal mesh, ring and both inscriptions.
"""
from pathlib import Path
import sys,json,struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from refine_readability import read,write,accessor,ROOT

def append_array(data,payload,arr,kind,target=None):
    arr=np.ascontiguousarray(arr)
    payload.extend(b'\0'*(-len(payload)%4))
    offset=len(payload); raw=arr.tobytes()
    payload.extend(raw)
    view={'buffer':0,'byteOffset':offset,'byteLength':len(raw)}
    if target:view['target']=target
    vi=len(data['bufferViews']);data['bufferViews'].append(view)
    a={'bufferView':vi,'componentType':5126 if arr.dtype==np.dtype('<f4') else 5125,'count':len(arr),'type':kind}
    if kind=='VEC3':
        a.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
    ai=len(data['accessors']);data['accessors'].append(a)
    return ai

def build(source,dest):
    data,b=read(source); previous=bytes(b)
    original_nodes=len(data['nodes'])
    root=data['nodes'][data['scenes'][data.get('scene',0)]['nodes'][0]]
    node=next(n for n in data['nodes'] if n['name'].startswith('Gold face numerals'))
    mesh_i=node['mesh']; p=data['meshes'][mesh_i]['primitives'][0]
    # Copy because appending bytes invalidates numpy buffer views.
    pos=accessor(data,b,p['attributes']['POSITION']).copy()
    ids=accessor(data,b,p['indices']).reshape(-1,3).copy()
    shape=json.loads((ROOT/'scripts/shape.mjs').read_text().removeprefix('export const shape = ').strip().removesuffix(';'))
    v=np.array(shape['vertices'])*100; f=np.array(shape['faces'])
    center=v[f].mean(axis=1); face_norm=center/np.linalg.norm(center,axis=1)[:,None]
    face=np.argmax(pos@face_norm.T,axis=1)
    assert np.all(face[ids]==face[ids[:,0],None])
    p['attributes']['_FACE_NORMAL']=append_array(data,b,face_norm[face].astype('<f4'),'VEC3',34962)
    node.setdefault('extras',{})['castShadow']=False
    # For each face, rasterize the existing gold numeral silhouette projected into
    # its local plane, dilate it by ~1.25 model units, and convert the mask into
    # merged horizontal rectangles. Each rectangle lies just above the crystal
    # and behind the gold front surface; no textures/alpha sorting are necessary.
    res=256; half=38; pix=2*half/res
    verts=[]; norms=[]; indices=[]
    for i,value in enumerate(shape['faceValues']):
        n=face_norm[i]; c=center[i]
        u=v[f[i,1]]-v[f[i,0]]; u/=np.linalg.norm(u); w=np.cross(n,u)
        project=np.stack([u,w],axis=1)
        xy=(pos-c)@project
        pixels=(xy+half)/pix
        image=Image.new('L',(res,res),0);draw=ImageDraw.Draw(image)
        for tri in ids[face[ids[:,0]]==i]:
            draw.polygon([tuple(z) for z in pixels[tri]],fill=255)
        mask=np.array(image.filter(ImageFilter.MaxFilter(9)))>0
        # Keep the outline safely inside every face edge, including cell corners.
        tri=v[f[i]]-c; pinv=np.linalg.pinv(tri).T
        yy,xx=np.mgrid[:res,:res]
        for dx,dy in ((0,0),(1,0),(0,1),(1,1)):
            flat=((xx+dx)*pix-half)[...,None]*u+((yy+dy)*pix-half)[...,None]*w
            bary=flat@pinv+1/3
            mask&=bary.min(axis=-1)>=.025
        active={}
        def add_rect(x0,x1,y0,y1):
            base=len(verts)
            for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1)):
                verts.append(c+n*.17+(x*pix-half)*u+(y*pix-half)*w)
                norms.append(n)
            indices.extend((base,base+1,base+2,base,base+2,base+3))
        for y in range(res+1):
            row=mask[y] if y<res else np.zeros(res,bool)
            cuts=np.flatnonzero(np.diff(np.r_[False,row,False].astype(np.int8)))
            runs=set(zip(cuts[::2],cuts[1::2]))
            for rr,y0 in list(active.items()):
                if rr not in runs:
                    add_rect(*rr,y0,y);del active[rr]
            for rr in runs:
                if rr not in active:active[rr]=y
        assert np.any(mask)
        print(f'Face {value:2d}: outline created')
    newmat=len(data['materials'])
    data['materials'].append({'name':'One Ring dark numeral outline','doubleSided':False,
        'pbrMetallicRoughness':{'baseColorFactor':[.012,.007,.004,1],'metallicFactor':0,'roughnessFactor':.68}})
    newmesh=len(data['meshes'])
    norm=np.array(norms,dtype='<f4')
    data['meshes'].append({'name':'One Ring numeral silhouette outline','primitives':[{'attributes':{
        'POSITION':append_array(data,b,np.array(verts,dtype='<f4'),'VEC3',34962),
        'NORMAL':append_array(data,b,norm,'VEC3',34962),
        '_FACE_NORMAL':append_array(data,b,norm,'VEC3',34962)},
        'indices':append_array(data,b,np.array(indices,dtype='<u4'),'SCALAR',34963),'material':newmat}]})
    root['children'].append(len(data['nodes']))
    data['nodes'].append({'name':'One Ring numeral outline','mesh':newmesh,'extras':{'castShadow':False}})
    shell=next(m for m in data['materials'] if m['name'].startswith('Clear faceted'))
    shell['pbrMetallicRoughness']['baseColorFactor']=[.29,.26,.23,1]
    shell['pbrMetallicRoughness']['roughnessFactor']=.009
    shell['extensions']['KHR_materials_ior']['ior']=1.29
    # Leave ring, all lettering on ring, gold numeral geometry, crystal mesh,
    # and all previous buffers entirely unchanged; only append new data.
    assert bytes(b[:len(previous)])==previous
    data['buffers'][0]['byteLength']=len(b)
    write(dest,data,b)
    print(f'Added {len(indices)//3:,} outline triangles; all original buffers unchanged.')
if __name__=='__main__':
    build(sys.argv[1],sys.argv[2])
