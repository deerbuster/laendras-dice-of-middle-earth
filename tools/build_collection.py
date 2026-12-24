"""Generate the rest of the One Ring set from the approved v0.3.3 D20.

No third-party dice mesh, artwork or font is required. The glyphs, ring, script
and materials are extracted from our own D20 master. Standard mathematical
convex solids are generated, and scoring symmetries are verified explicitly.
Requires NumPy, SciPy and Pillow.
"""
from pathlib import Path
from itertools import combinations
import copy,json,warnings,sys,struct
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from PIL import Image,ImageDraw,ImageFilter
from refine_readability import read,write,accessor,ROOT
from refine_face_visibility import append_array

MASTER=ROOT/'assets/one-ring-d20-v033.glb'
source, sb=read(MASTER)
master_shape=json.loads((ROOT/'scripts/shape.mjs').read_text().removeprefix('export const shape = ').strip().removesuffix(';'))
mv=np.array(master_shape['vertices'])*100;mf=np.array(master_shape['faces']);mc=mv[mf].mean(1);mn=mc/np.linalg.norm(mc,axis=1)[:,None]

def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True)
def source_mesh(prefix):
    node=next(n for n in source['nodes'] if n['name'].startswith(prefix))
    p=source['meshes'][node['mesh']]['primitives'][0]
    return tuple(accessor(source,sb,i).copy() for i in (p['attributes']['POSITION'],p['attributes']['NORMAL'],p['indices']))

# Derive upright orientations from the actual digit outline's minimum bounding rectangle.
# Quarter-turn choices were visually checked against the approved typeface.
p,no,ix=source_mesh('Gold face numerals');ix=ix.reshape(-1,3)
face=np.argmax(p@mn.T,axis=1)
quarters=[0,1,3,2,1,1,0,0,0,1]
glyph={}
for value in range(1,11):
    i=master_shape['faceValues'].index(value);mask=face==i
    y=unit(mv[mf[i,0]]-mc[i]);x=np.cross(y,mn[i])
    xy=(p[mask]-mc[i])@np.stack([x,y],axis=1)
    hull=xy[ConvexHull(xy).vertices];edges=np.roll(hull,-1,axis=0)-hull
    an=[]
    for a in np.arctan2(edges[:,1],edges[:,0]):
        m=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
        an.append((np.prod(np.ptp(xy@m,axis=0)),a))
    a=min(an)[1]%(np.pi/2)+quarters[value-1]*np.pi/2
    rot=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
    q=xy@rot
    normal_xy=no[mask]@np.stack([x,y],axis=1)@rot
    xyz=np.column_stack([q,(p[mask]-mc[i])@mn[i]])
    ns=np.column_stack([normal_xy,no[mask]@mn[i]])
    remap=np.full(len(p),-1);remap[mask]=np.arange(mask.sum())
    ids=remap[ix[face[ix[:,0]]==i]]
    if value==10:
        # Right-hand character in the source "10" is the reusable zero.
        centers=np.sort(np.unique(np.round(xyz[:,0],5)))
        # choose the widest empty horizontal gap near the middle of the two glyphs
        span=np.ptp(centers);mid=(centers[0]+centers[-1])/2
        gaps=np.diff(centers); candidates=np.where(np.abs((centers[1:]+centers[:-1])/2-mid)<span*.25)[0]
        cut=candidates[np.argmax(gaps[candidates])]; threshold=(centers[cut]+centers[cut+1])/2
        select=xyz[:,0]>threshold
        if not np.all(select[ids]==select[ids[:,0],None]):
            # Numerical glyph silhouette gap, not a gap within a curved digit.
            intervals=np.stack([xyz[ids,0].min(1),xyz[ids,0].max(1)],axis=1)
            for k in candidates[np.argsort(gaps[candidates])[::-1]]:
                test=(centers[k]+centers[k+1])/2
                if not np.any((intervals[:,0]<test)&(intervals[:,1]>test)):
                    threshold=test;break
            else:raise ValueError("No inter-glyph gap")
            select=xyz[:,0]>threshold
        assert np.all(select[ids]==select[ids[:,0],None])
        ids=ids[select[ids[:,0]]]; rem=np.full(len(xyz),-1);rem[select]=np.arange(select.sum());ids=rem[ids]
        xyz=xyz[select];ns=ns[select];value=0
    xyz[:,:2]-=(xyz[:,:2].min(0)+xyz[:,:2].max(0))/2
    # Common cap height. Keep the original beveled 3D profile & normals.
    xyz/=np.ptp(xyz[:,1])
    glyph[str(value)]=(xyz,ns,ids)

# Small raised orientation dot for 6/9 where both values occur on one die.
# A clean serif numeral remains intact; the dot shares its gold material and mask.
theta=np.arange(20)*2*np.pi/20
dp=[];dn=[];di=[]
for z,r in [(-.004,.085),(.012,.10),(.026,.076)]:
    for t in theta:
        dp.append((r*np.cos(t),-.40+r*np.sin(t),z))
        dn.append((.5*np.cos(t),.5*np.sin(t),.707))
for k in range(2):
    for i in range(20):
        a=k*20+i;b=k*20+(i+1)%20
        di.extend([(a,b,b+20),(a,b+20,a+20)])
dp.append((0,-.40,.026));dn.append((0,0,1))
for i in range(20):di.append((40+i,40+(i+1)%20,60))
glyph['.']=(np.array(dp),unit(np.array(dn)),np.array(di))
rings=[source_mesh(pre) for pre in ['Polished gold ring','Outer calligraphy','Inner calligraphy']]
ringpts=np.concatenate([r[0] for r in rings],0)
# Convex hull of the exact master ring and lettering is enough for fit calculations.
ringhull=ringpts[ConvexHull(ringpts).vertices]

def solid(kind):
    if kind=='d4':
        v=unit(np.array([[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]],float))
        f=[[1,0,2],[0,1,3],[0,3,2],[1,2,3]]
        vals=[2,4,3,1] # native d4 reads the vertex opposite the resting face
        return v,f,vals,1.2
    if kind=='d6':v=np.array(list(__import__('itertools').product([-1.,1.],repeat=3)))
    elif kind=='d8':v=np.vstack([np.eye(3),-np.eye(3)])
    elif kind=='d12':
        phi=(1+np.sqrt(5))/2
        v=np.array(list(__import__('itertools').product([-1.,1.],repeat=3))+[(0,a/phi,b*phi) for a in [-1,1] for b in [-1,1]]+[(a/phi,b*phi,0) for a in [-1,1] for b in [-1,1]]+[(a*phi,0,b/phi) for a in [-1,1] for b in [-1,1]])
    elif kind=='d10':
        # A mathematically planar pentagonal trapezohedron with unit apex and
        # ring radius. Exact axial symmetries, no nonplanar quad approximations.
        a=(1-np.cos(np.pi/5))/(1+np.cos(np.pi/5));r=np.sqrt(1-a*a)
        v=np.array([(r*np.cos(k*np.pi/5),r*np.sin(k*np.pi/5),a*(-1)**(k+1)) for k in range(10)]+[(0,0,-1),(0,0,1)])
    else:raise ValueError(kind)
    v=unit(v)
    h=ConvexHull(v); groups=[]
    for tri,eq in zip(h.simplices,h.equations):
        g=next((g for g in groups if np.linalg.norm(eq-g[0])<1e-7),None)
        if g is None:groups.append((eq,set(tri)))
        else:g[1].update(tri)
    f=[]
    for eq,indices in groups:
        idx=[int(i) for i in indices];c=v[idx].mean(0);n=eq[:3]
        x=unit(v[idx[0]]-c);y=np.cross(n,x)
        idx=sorted(idx,key=lambda i:np.arctan2((v[i]-c)@y,(v[i]-c)@x))
        f.append(idx)
    count=int(kind[1:]);assert len(f)==count
    fc=np.array([v[face].mean(0) for face in f])
    # Opposite pairs sum to N+1, preserving conventional polyhedral numbering.
    vals=[0]*count;lo=1
    order=sorted(range(count),key=lambda j:tuple(np.round(fc[j],6)))
    for i in order:
        if vals[i]:continue
        j=np.argmin(np.linalg.norm(fc+fc[i],axis=1))
        assert np.linalg.norm(fc[j]+fc[i])<1e-6 and i!=j and not vals[j]
        vals[i]=lo;vals[j]=count+1-lo;lo+=1
    return v,f,vals,1 if kind=='d8' else .9

def frame(vertices,face):
    pts=vertices[face];c=pts.mean(0)
    n=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
    if n@c<0:n=-n
    # Up direction toward a face vertex works for triangular/pentagonal/kite
    # faces. A square uses the nearest edge midpoint, for level numerals.
    if len(face)==4 and np.ptp(np.linalg.norm(pts-c,axis=1))<1e-6:
        up=unit((pts[0]+pts[1])/2-c)
    elif len(face)==4:up=unit(pts[np.argmax(np.linalg.norm(pts-c,axis=1))]-c)
    else:up=unit(pts[0]-c)
    x=np.cross(up,n)
    return c,n,x,up

def exact_shape(kind,v,f,vals):
    result={'name':'laendras-dice-of-middle-earth.'+kind+'-ring','type':'ConvexPolyhedron','vertices':v.tolist(),'faces':f,'skipLastFaceIndex':False,'faceValues':vals}
    normals=np.array([frame(v,face)[1] for face in f]); rotations={}
    for a,b in combinations(range(1,len(f)+1),2):
        i,j=vals.index(a),vals.index(b); best=None
        assert len(f[i])==len(f[j])
        for k in range(len(f[i])):
            tgt=v[np.roll(f[i],k)];src=v[f[j]]
            fit,_=Rotation.align_vectors(tgt,src)
            if np.max(np.linalg.norm(fit.apply(src)-tgt,axis=1))>1e-6:continue
            errors=np.linalg.norm(fit.apply(v)[:,None]-v[None,:],axis=2)
            if errors.min(axis=1).max()>1e-6 or np.linalg.norm(fit.apply(normals[j])-normals[i])>1e-6:continue
            if best is None or fit.magnitude()<best.magnitude():best=fit
        assert best is not None,(kind,a,b)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');e=best.as_euler('XYZ',degrees=True)
        rotations[f'{a},{b}']=np.round(e,8).tolist()
    result['rotationCombinations']=rotations
    return result

def assemble_text(text):
    ps=[];ns=[];ids=[];current=0;offset=0
    for ch in text:
        p,n,i=glyph[ch];p=p.copy();p[:,0]+=current-p[:,0].min()
        current=p[:,0].max()+.12
        ps.append(p);ns.append(n);ids.append(i+offset);offset+=len(p)
    p=np.concatenate(ps);p[:,:2]-=(p[:,:2].min(0)+p[:,:2].max(0))/2
    return p,np.concatenate(ns),np.concatenate(ids)

class Batch:
    def __init__(self):self.p=[];self.n=[];self.fn=[];self.i=[];self.count=0
    def add(self,p,n,ix,fn=None):
        self.p.append(np.asarray(p));self.n.append(np.asarray(n));self.i.append(np.asarray(ix).reshape(-1)+self.count);self.count+=len(p)
        if fn is not None:self.fn.append(np.broadcast_to(fn,(len(p),3)).copy())
    def mesh(self,data,b,name,material,shadow=True):
        attrs={'POSITION':append_array(data,b,np.concatenate(self.p).astype('<f4'),'VEC3',34962),'NORMAL':append_array(data,b,np.concatenate(self.n).astype('<f4'),'VEC3',34962)}
        if self.fn:attrs['_FACE_NORMAL']=append_array(data,b,np.concatenate(self.fn).astype('<f4'),'VEC3',34962)
        prim={'attributes':attrs,'indices':append_array(data,b,np.concatenate(self.i).astype('<u4'),'SCALAR',34963),'material':material}
        i=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]})
        j=len(data['nodes']);data['nodes'].append({'name':name,'mesh':i,'extras':{'castShadow':shadow}})
        return j

def add_outline(batch,polygon,c,n,x,y,points,triangles):
    # Reuse the D20's outline technique: planar dilated silhouette, cut to safe inset.
    # Use a tighter per-label raster box to keep resolution consistent.
    xy=(points-c)@np.stack([x,y],axis=1);margin=1.5
    low=xy.min(0)-margin;high=xy.max(0)+margin
    pix=max(np.ptp(xy,axis=0).max()/150,.16)
    wh=np.ceil((high-low)/pix).astype(int)+2;w,h=map(int,wh)
    im=Image.new('L',(w,h));draw=ImageDraw.Draw(im)
    pp=(xy-low)/pix
    for t in triangles:draw.polygon([tuple(z) for z in pp[t]],fill=255)
    fil=max(3,2*round(.75/pix)+1)
    mask=np.array(im.filter(ImageFilter.MaxFilter(fil)))>0
    # Check the planar outline cells against face edges.
    poly=(polygon-c)@np.stack([x,y],axis=1)
    edges=np.roll(poly,-1,axis=0)-poly
    sign=np.sign(np.sum(poly[:,0]*np.roll(poly[:,1],-1)-poly[:,1]*np.roll(poly[:,0],-1)))
    yy,xx=np.mgrid[:h,:w]
    for dx,dy in [(0,0),(0,1),(1,0),(1,1)]:
        z=np.stack([(xx+dx)*pix+low[0],(yy+dy)*pix+low[1]],axis=-1)
        for a,e in zip(poly,edges):
            dist=sign*(e[0]*(z[...,1]-a[1])-e[1]*(z[...,0]-a[0]))/np.linalg.norm(e)
            mask&=dist>.65
    active={}
    def rect(x0,x1,y0,y1):
        pp=np.array([(x0,y0),(x1,y0),(x1,y1),(x0,y1)])*pix+low
        pv=c+n*.17+pp[:,0,None]*x+pp[:,1,None]*y
        batch.add(pv,np.tile(n,(4,1)),[0,1,2,0,2,3],n)
    for row in range(h+1):
        rr=mask[row] if row<h else np.zeros(w,bool)
        cuts=np.flatnonzero(np.diff(np.r_[False,rr,False].astype(np.int8)))
        runs=set(zip(cuts[::2],cuts[1::2]))
        for run,y0 in list(active.items()):
            if run not in runs:rect(*run,y0,row);del active[run]
        for run in runs:
            if run not in active:active[run]=row

def label(batch,outline,polygon,c,n,x,y,text,target,local_center=None):
    p,ns,ids=assemble_text(text)
    center=c if local_center is None else local_center
    # Fit all label vertices inside convex face with useful margin.
    poly=(polygon-c)@np.stack([x,y],axis=1)
    uv=(center-c)@np.stack([x,y],axis=1)
    edges=np.roll(poly,-1,axis=0)-poly
    sign=np.sign(np.sum(poly[:,0]*np.roll(poly[:,1],-1)-poly[:,1]*np.roll(poly[:,0],-1)))
    scale=target
    for a,e in zip(poly,edges):
        inward=sign*np.array([-e[1],e[0]])/np.linalg.norm(e)
        dist=(uv-a)@inward
        min_delta=(p[:,:2]@inward).min()
        if min_delta<0:scale=min(scale,(dist-2.1)/(-min_delta))
    assert scale>5,(text,scale)
    # Same fine raised height as the master: scale XY only, depth remains subtle.
    pp=center+p[:,0,None]*x*scale+p[:,1,None]*y*scale+p[:,2,None]*n*min(scale,35)
    scaled_n=unit(ns[:,0,None]*x/scale+ns[:,1,None]*y/scale+ns[:,2,None]*n/min(scale,35))
    batch.add(pp,scaled_n,ids,n);add_outline(outline,polygon,c,n,x,y,pp,ids)
    return scale

def shell_mesh(v,f):
    # Flat facet interiors lie on original collider planes; narrow chamfers
    # connect inset corners and edges of the actual mathematical solid.
    inner=np.concatenate([v[face].mean(0)+(v[face]-v[face].mean(0))*.955 for face in f])
    hull=ConvexHull(inner);batch=Batch()
    for tri,eq in zip(hull.simplices,hull.equations):
        p=inner[tri];n=eq[:3]
        if np.cross(p[1]-p[0],p[2]-p[0])@n<0:p=p[[0,2,1]]
        batch.add(p,np.tile(n,(3,1)),[0,1,2])
    return batch

def build(kind,base,v,f,vals,base_scale):
    verts=v*100*base_scale
    normals=np.array([frame(verts,face)[1] for face in f])
    planes=np.array([verts[face[0]]@n for face,n in zip(f,normals)])
    # Keep the ring profile and original inscriptions unchanged; a uniform fit
    # and rigid rotation are the only transforms. Seek a centered orientation
    # giving maximal breathing room between the band and crystal.
    best=None
    rng=np.random.default_rng(14)
    candidates=[Rotation.identity(),*Rotation.random(64,random_state=rng)]
    for rot in candidates:
        fit=np.min((planes-2.7)/np.max(rot.apply(ringhull)@normals.T,axis=0))
        if best is None or fit>best[0]:best=(fit,rot)
    target={'d4':.95,'d6':1.06,'d8':1.05,'d10':1.04,'d100':1.04,'d12':1.13}[kind]
    factor=min(target*base_scale,best[0]);rot=best[1]
    if np.min(planes-np.max(rot.apply(ringhull*factor)@normals.T,axis=0))<2.69:raise ValueError('Ring clearance')
    data={'asset':{'version':'2.0','generator':'One Ring collection generator'},'scene':0,'scenes':[{'nodes':[0]}],
        'nodes':[{'name':f'One Ring {kind.upper()}','children':[]}],'meshes':[],'accessors':[],'bufferViews':[],'buffers':[{'byteLength':0}],
        'materials':copy.deepcopy(source['materials']),'extensionsUsed':source['extensionsUsed'][:]}
    b=bytearray();children=data['nodes'][0]['children'];gold=Batch();out=Batch();shown=[]
    for j,face in enumerate(f):
        poly=verts[face];c,n,x,y=frame(verts,face)
        if base=='d4':
            # Native DSN d4 reports the vertex opposite its downward face.
            # Mark each vertex on all three adjacent triangular faces.
            vvals={next(i for i in range(4) if i not in ff):val for ff,val in zip(f,vals)}
            for vertex in face:
                up=unit(verts[vertex]-c);right=np.cross(up,n)
                center=c+.53*(verts[vertex]-c)
                val=vvals[vertex]
                scale=label(gold,out,poly,c,n,right,up,str(val),30,center);shown.append((j,val,scale))
        else:
            value=vals[j]
            text=(f'{(value%10)*10:02d}' if kind=='d100' else str(value%10) if kind=='d10' else str(value))
            if kind in ('d10','d12') and text in ('6','9'):text+='.'
            desired={'d6':50,'d8':42,'d10':40,'d100':36,'d12':35}[kind]
            scale=label(gold,out,poly,c,n,x,y,text,desired);shown.append((j,text,scale))
    children.append(gold.mesh(data,b,'Gold face numerals | embossed bevel',0,False))
    for idx,(p,n,ix) in enumerate(rings):
        ba=Batch();ba.add(rot.apply(p*factor),rot.apply(n),ix)
        children.append(ba.mesh(data,b,['Polished gold ring | smooth domed tapered profile','Outer calligraphy | hot honey-gold','Inner calligraphy | warm golden glow'][idx],idx+1))
    children.append(shell_mesh(verts,f).mesh(data,b,'D20 crystal shell | flat facets',4,False))
    children.append(out.mesh(data,b,'One Ring numeral outline',5,False))
    data['buffers'][0]['byteLength']=len(b)
    dest=ROOT/'assets'/f'one-ring-{kind}-v040.glb';write(dest,data,b)
    triangles=sum(data['accessors'][p['indices']]['count']//3 for m in data['meshes'] for p in m['primitives'])
    print(kind, 'ring scale',round(factor,3),'label heights',[(a,val,round(sc,1)) for a,val,sc in shown], 'tris',triangles,'bytes',dest.stat().st_size)
    return {'base':base,'ringScale':factor,'baseScale':base_scale,'faceValues':vals,'labelPlacements':shown,'triangleCount':triangles}

shapes={};info={}
for kind in ['d4','d6','d8','d10','d100','d12']:
    base='d10' if kind=='d100' else kind
    v,f,vals,base_scale=solid(base)
    if base!='d4' and base not in shapes:shapes[base]=exact_shape(base,v,f,vals)
    info[kind]=build(kind,base,v,f,vals,base_scale)
(ROOT/'scripts'/'collection-shapes.mjs').write_text('export const shapes = '+json.dumps(shapes,indent=2)+';\n')
(ROOT/'tools'/'collection-audit.json').write_text(json.dumps(info,indent=2)+'\n')
