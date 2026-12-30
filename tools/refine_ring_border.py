"""Add an obsidian/gold face frame to the existing One Ring D20.

Preserves every non-shell mesh and material, including the exact ring, both
inscriptions, numerals and their face normals. Uses the published collider
and bevel triangles; no new shape, face values or scoring orientation.
Requires NumPy. Usage: python tools/refine_ring_border.py
"""
from pathlib import Path
import copy,json
import numpy as np
from refine_readability import read,write,accessor,ROOT
from refine_face_visibility import append_array

SOURCE=ROOT/'assets/one-ring-d20-v033.glb'
DEST=ROOT/'assets/one-ring-d20-v072.glb'

def build(source=SOURCE,dest=DEST):
    data,b=read(source);before=bytes(b)
    original=copy.deepcopy(data)
    root=data['nodes'][data['scenes'][data.get('scene',0)]['nodes'][0]]
    shell_node=next(n for n in data['nodes'] if n['name'].startswith('D20 crystal shell'))
    shell=data['meshes'][shell_node['mesh']];p=copy.deepcopy(shell['primitives'][0])
    pos=accessor(data,b,p['attributes']['POSITION']).copy()
    ix=accessor(data,b,p['indices']).reshape(-1,3).copy()
    shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
    v=np.array(shape['vertices'])*100
    f=np.array(shape['faces']);c=v[f].mean(1);n=c/np.linalg.norm(c,axis=1)[:,None]
    tris=pos[ix];normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    alignment=normal@n.T;flat=alignment.max(1)>.99999
    assert flat.sum()==20
    assert len(set(alignment.argmax(1)[flat]))==20

    def mat(name,color,metal,rough,em=None):
        i=len(data['materials'])
        m={'name':name,'doubleSided':False,'pbrMetallicRoughness':
            {'baseColorFactor':[*color,1],'metallicFactor':metal,'roughnessFactor':rough}}
        if em:m['emissiveFactor']=em
        data['materials'].append(m);return i
    obsidian=mat('One Ring | polished smoky obsidian frame',[.040,.023,.014],.42,.24,[.012,.004,.001])
    gold=mat('One Ring | slender antique gold inlay',[.82,.40,.065],.72,.22,[.15,.048,.008])
    # Existing chamfers become opaque obsidian. Exact positions, normals and
    # topology are kept. Separate mesh avoids splitting a single glTF primitive.
    bp=copy.deepcopy(p);bp['indices']=append_array(data,b,ix[~flat].reshape(-1).astype('<u4'),'SCALAR',34963)
    bp['material']=obsidian
    def add(name,primitive):
        mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[primitive]})
        root['children'].append(len(data['nodes']));data['nodes'].append({'name':name,'mesh':mi})
    add('One Ring | existing polished bevels',bp)
    rings=[[],[],[]];norms=[[],[],[]];ids=[[],[],[]]

    def add_polygon(k,q,no):
        q=np.asarray(q)
        if np.dot(np.cross(q[1]-q[0],q[2]-q[0]),no)<0:q=q[::-1]
        start=len(rings[k]);rings[k].extend(q);norms[k].extend([no]*len(q))
        for j in range(1,len(q)-1):ids[k].extend([start,start+j,start+j+1])
    # Form three nested zones in each existing planar face. No coplanar overlays:
    # the original clear panel is replaced by a smaller opening, not covered.
    # Border widths are expressed as barycentric distances from the outer edge.
    # The inner boundary .031 is below the smallest outline margin (.033665).
    for ti in np.where(flat)[0]:
        fi=int(alignment[ti].argmax());no=n[fi];q=tris[ti].astype(float);center=q.mean(0)
        def inset(bary):
            # Original bevel already uses barycentric inset ~.00769.
            return center+(q-center)*((1-3*bary)/(1-3*.00769))
        qmid=inset(.019);qinner=inset(.031)
        for j in range(3):
            h=(j+1)%3
            add_polygon(0,[q[j],q[h],qmid[h],qmid[j]],no)
            add_polygon(1,[qmid[j],qmid[h],qinner[h],qinner[j]],no)
        add_polygon(2,qinner,no)
    def prim(k,m):
        po=np.array(rings[k],dtype='<f4');no=np.array(norms[k],dtype='<f4')
        return {'attributes':{'POSITION':append_array(data,b,po,'VEC3',34962),
                              'NORMAL':append_array(data,b,no,'VEC3',34962)},
                'indices':append_array(data,b,np.array(ids[k],dtype='<u4'),'SCALAR',34963),'material':m}
    add('One Ring | smoky face frame',prim(0,obsidian))
    add('One Ring | narrow warm gold face inlay',prim(1,gold))
    shell['primitives']=[prim(2,p['material'])]
    # The original crystal is still fully transmissive and the same tint.
    # Prove the ring and all existing non-shell objects remained exact.
    assert bytes(b[:len(before)])==before
    assert data['materials'][:len(original['materials'])]==original['materials']
    assert all(a==o for i,(a,o) in enumerate(zip(data['meshes'],original['meshes'])) if i!=shell_node['mesh'])
    assert len(root['children'])==9
    data['buffers'][0]['byteLength']=len(b)
    write(dest,data,b)
    print('Preserved all original binary data, ring, scripts, gold numerals and shadow outlines.')
    print('20 clear face centers, 240 original bevel triangles, 120 dark frame and 120 gold accent triangles.')
if __name__=='__main__':build()
