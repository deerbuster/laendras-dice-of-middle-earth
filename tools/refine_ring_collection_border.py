"""Extend the approved d20 frame to all six remaining One Ring dice.
Exactly preserves existing lettering and ring and all non-shell geometry.
Adjust each edge's inlay to clear the existing numeral silhouette.
"""
import copy
import numpy as np
from scipy.spatial import ConvexHull
from refine_readability import read,write,accessor,ROOT
from refine_face_visibility import append_array

def build(kind):
    data,b=read(ROOT/f'assets/one-ring-{kind}-v040.glb');before=bytes(b);original=copy.deepcopy(data)
    root=data['nodes'][data['scenes'][data.get('scene',0)]['nodes'][0]]
    shell_node=next(n for n in data['nodes'] if n['name'].startswith('D20 crystal shell'))
    shell=data['meshes'][shell_node['mesh']];p=copy.deepcopy(shell['primitives'][0])
    pos=accessor(data,b,p['attributes']['POSITION']).copy()
    ix=accessor(data,b,p['indices']).reshape(-1,3).copy();tris=pos[ix]
    no=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]);no/=np.linalg.norm(no,axis=1)[:,None]
    labeldata=[]
    for m in [data['meshes'][0],data['meshes'][5]]:
        a=m['primitives'][0]['attributes']
        labeldata.append((accessor(data,b,a['POSITION']).copy(),accessor(data,b,a['_FACE_NORMAL']).copy()))
    lab=np.concatenate([a for a,_ in labeldata]);ln=np.concatenate([a for _,a in labeldata])
    groups=[];flat=np.zeros(len(tris),bool)
    for nm in np.unique(np.round(ln,5),axis=0):
        nm=nm/np.linalg.norm(nm)
        if any(nm@g[0]>.99999 for g in groups):continue
        ids=np.where(no@nm>.99999)[0];assert len(ids)
        # use exact original face normal and triangles, not rounded labels
        nm=no[ids[0]].astype(float);nm/=np.linalg.norm(nm);flat[ids]=True
        q=np.unique(tris[ids].reshape(-1,3),axis=0).astype(float);c=q.mean(0);u=q[0]-c;u/=np.linalg.norm(u);w=np.cross(nm,u)
        uv=np.stack(((q-c)@u,(q-c)@w),-1);poly=uv[ConvexHull(uv).vertices]
        l=lab[ln@nm>.99999];lxy=np.stack(((l-c)@u,(l-c)@w),-1)
        edges=np.roll(poly,-1,axis=0)-poly;ins=np.stack([-edges[:,1],edges[:,0]],-1);ins/=np.linalg.norm(ins,axis=1)[:,None]
        limits=np.sum(poly*ins,axis=1);center_dist=-limits
        label_dist=np.min(lxy@ins.T-limits,axis=0)
        # .0716 is the approved d20 proportional width. Small d100 clearances
        # narrow the frame locally rather than moving or covering the labels.
        widths=np.maximum(.0001,np.minimum(center_dist*.0716,label_dist*.80))
        assert np.all(widths<label_dist), (kind,label_dist)
        groups.append((nm,c,u,w,poly,ins,limits,widths))
    assert len(groups)=={'d4':4,'d6':6,'d8':8,'d10':10,'d100':10,'d12':12}[kind]
    approved,_=read(ROOT/'assets/one-ring-d20-v072.glb')
    obsidian=len(data['materials']);gold=obsidian+1
    data['materials'].extend(copy.deepcopy(approved['materials'][-2:]))
    def add(name,primitive):
        mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[primitive]});root['children'].append(len(data['nodes']));data['nodes'].append({'name':name,'mesh':mi})
    bp=copy.deepcopy(p);bp['indices']=append_array(data,b,ix[~flat].reshape(-1).astype('<u4'),'SCALAR',34963);bp['material']=obsidian
    add('One Ring | existing polished bevels',bp)
    rings=[[],[],[]];norms=[[],[],[]];ids=[[],[],[]]
    def add_poly(k,q,no):
        if np.dot(np.cross(q[1]-q[0],q[2]-q[0]),no)<0:q=q[::-1]
        start=len(rings[k]);rings[k].extend(q);norms[k].extend([no]*len(q))
        for j in range(1,len(q)-1):ids[k].extend([start,start+j,start+j+1])
    for nm,c,u,w,poly,ins,limits,widths in groups:
        def inset(amount):
            return np.array([np.linalg.solve(ins[[i-1,i]],(limits+widths*amount)[[i-1,i]]) for i in range(len(poly))])
        q=poly;mid=inset(.48);inner=inset(1)
        def lift(q):return c+q[:,0,None]*u+q[:,1,None]*w
        for j in range(len(poly)):
            h=(j+1)%len(poly)
            add_poly(0,lift(np.array([q[j],q[h],mid[h],mid[j]])),nm)
            add_poly(1,lift(np.array([mid[j],mid[h],inner[h],inner[j]])),nm)
        add_poly(2,lift(inner),nm)
    def prim(k,m):
        return {'attributes':{'POSITION':append_array(data,b,np.array(rings[k],dtype='<f4'),'VEC3',34962),'NORMAL':append_array(data,b,np.array(norms[k],dtype='<f4'),'VEC3',34962)},'indices':append_array(data,b,np.array(ids[k],dtype='<u4'),'SCALAR',34963),'material':m}
    add('One Ring | smoky face frame',prim(0,obsidian));add('One Ring | narrow warm gold face inlay',prim(1,gold))
    shell['primitives']=[prim(2,p['material'])]
    assert bytes(b[:len(before)])==before
    assert data['materials'][:len(original['materials'])]==original['materials']
    assert all(a==o for i,(a,o) in enumerate(zip(data['meshes'],original['meshes'])) if i!=shell_node['mesh'])
    assert len(root['children'])==9
    data['buffers'][0]['byteLength']=len(b)
    write(ROOT/f'assets/one-ring-{kind}-v072.glb',data,b)
    print(kind,'preserved original ring & numeral data,',len(groups),'framed faces; minimum inlay width',round(min(g[-1].min() for g in groups),3))
if __name__=='__main__':
    for kind in ('d4','d6','d8','d10','d100','d12'):build(kind)
