"""Build six matching Khazad-dum dice from the approved v0.5.1 D20 design.

Uses the existing One Ring collider tables (same physical geometry, no ring
assets) plus native DSN D4 vertex scoring. Generates original face maps and
reuses the approved D20 brushed metal tile and material parameters.
Does not rebuild or change the D20. Requires numpy, scipy, Pillow.
"""
from pathlib import Path
from io import BytesIO
import ast,copy,json,math
import numpy as np
from scipy.ndimage import gaussian_filter,distance_transform_edt
from scipy.spatial import ConvexHull
from PIL import Image,ImageDraw
from refine_readability import ROOT,read,write
from refine_face_visibility import append_array

S=384; yy,xx=np.mgrid[:S,:S];xy=np.stack([xx,yy],-1)
rng=np.random.default_rng(652)
source,blob=read(ROOT/'assets/khazad-dum-d20-v051.glb')
# Read only literal authored glyph data, never execute the D20 generator.
tree=ast.parse((ROOT/'tools/build_khazad.py').read_text())
serifs=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='serifs' for t in n.targets))
shapes=json.loads((ROOT/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
d20shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
scale={'d4':1.2,'d6':.9,'d8':1,'d10':.9,'d100':.9,'d12':.9}
kinds=list(scale)
maps=('basecolor','normal','metalrough','emissive','height')
source_dir=ROOT/'assets/khazad-source'; outdir=source_dir/'collection';outdir.mkdir(exist_ok=True)
# Exact original source atlas for triangular D8 faces, preserving the D20 art.
d20maps={k:Image.open(source_dir/(k+'.png')).convert('RGB') for k in maps}

def unit(a):return a/np.linalg.norm(a)
def mask():return Image.new('L',(S,S))
def line(d,pts,w):d.line([tuple(p) for p in pts],fill=255,width=max(1,round(w)),joint='curve')
def noise(sig):
    a=gaussian_filter(rng.normal(size=(S,S)),sig);return a/(a.std()+1e-9)
def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
def blend(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
def signed_dist(poly,coords):
    c=poly.mean(0);result=np.full(coords.shape[:-1],np.inf)
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        d=unit(b-a);norm=np.array([-d[1],d[0]])
        if (c-a)@norm<0:norm=-norm
        result=np.minimum(result,(coords-a)@norm)
    return result

def get_shape(kind):
    if kind=='d4':
        v=np.array([[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]],float)/np.sqrt(3)
        f=[[1,0,2],[0,1,3],[0,3,2],[1,2,3]]
        vals=[2,4,3,1]
    else:
        d=shapes['d10' if kind=='d100' else kind];v=np.array(d['vertices']);f=d['faces'];vals=d['faceValues']
    return v*100*scale[kind],f,vals

def face_frame(verts,face):
    pts=verts[face];c=pts.mean(0);n=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
    if n@c<0:n=-n
    if len(face)==4 and np.ptp(np.linalg.norm(pts-c,axis=1))<1e-6:
        up=unit((pts[0]+pts[1])/2-c)
    elif len(face)==4:up=unit(pts[np.argmax(np.linalg.norm(pts-c,axis=1))]-c)
    else:up=unit(pts[0]-c)
    right=np.cross(up,n)
    return c,n,right,up

def draw_number(txt,center,up,height,dist,clearance=16):
    # Glyph proportions reflect the approved hand-drawn serif set. Fit the
    # actual raster to the face with a safety margin, without stretching.
    ratio=.58 if len(txt)==1 else .60
    for h in np.arange(height,35,-3):
        w=h*ratio;gap=h*.105
        total=len(txt)*w+(len(txt)-1)*gap
        right=np.array([-up[1],up[0]])
        im=mask();d=ImageDraw.Draw(im)
        for j,ch in enumerate(txt):
            for i,contour in enumerate(serifs[ch]):
                pts=[center+right*(-total/2+j*(w+gap)+x*w/100)+up*(h/2-y*h/100) for x,y in contour]
                d.polygon([tuple(p) for p in pts],fill=255 if i==0 else 0)
        if txt in ('6','9'):
            p=center+right*(w*.59)+up*(-h*.48)
            r=max(2.5,h*.025)
            pts=[p+right*dx*r+up*dy*r for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            d.polygon([tuple(p) for p in pts],fill=255)
        m=np.asarray(im)>0
        if m.any() and dist[m].min()>=clearance:
            return m,float(h)
    raise ValueError(('cannot fit label',txt,center,height))

def face_maps(poly,kind,face,vals,idx,faces):
    c=poly.mean(0);dist=signed_dist(poly,xy)
    if kind=='d8':
        # Identical triangle art, with same vertex-to-UV convention as D20.
        val=vals[idx];j=d20shape['faceValues'].index(val)
        result={k:im.crop((j%5*512,j//5*512,(j%5+1)*512,(j//5+1)*512)).resize((S,S),Image.Resampling.LANCZOS) for k,im in d20maps.items()}
        return result,[{'label':str(val),'height':round(195*S/512,1)}]
    number=np.zeros((S,S),bool);label_audit=[]
    if kind=='d4':
        vvals={next(j for j in range(4) if j not in ff):v for ff,v in zip(faces,vals)}
        for j,v in enumerate(face):
            up=unit(poly[j]-c);center=c+(poly[j]-c)*.39
            m,h=draw_number(str(vvals[v]),center,up,75,dist,24)
            assert not (number&m).any()
            number|=m;label_audit.append({'label':str(vvals[v]),'vertex':v,'height':h})
    else:
        val=vals[idx]
        label=f'{(val%10)*10:02d}' if kind=='d100' else str(val%10) if kind=='d10' else str(val)
        target={'d6':190,'d10':165,'d100':145,'d12':150}[kind]
        # The kite centroid is a little higher than the widest portion.
        center=c+np.array([0,9 if kind in ('d10','d100') else 0])
        number,h=draw_number(label,center,np.array([0.,-1.]),target,dist,21 if kind in ("d10","d100") else 16)
        label_audit.append({'label':label,'height':h})
    bronze=mask();ember=mask();D=ImageDraw.Draw(bronze);E=ImageDraw.Draw(ember)
    inner=c+(poly-c)*.84
    profile=[(0,0),(.13,0),(.13,7),(.20,7),(.20,14),(.29,14),(.29,7),(.36,7),(.36,0),(.64,0),(.64,7),(.71,7),(.71,14),(.80,14),(.80,7),(.87,7),(.87,0),(1,0)]
    for a,b in zip(inner,np.roll(inner,-1,axis=0)):
        edge=b-a;u=unit(edge);inward=c-(a+b)/2;inward=unit(inward-u*(u@inward))
        depth=.70 if kind in ("d10","d100") else 1.0
        line(D,[a+edge*t+inward*h*depth for t,h in profile],8)
        for l,r in ((.212,.278),(.722,.788)):
            line(E,[a+edge*l+inward*14*depth,a+edge*r+inward*14*depth],4)
    for a in poly:
        p=c+(a-c)*.67;direction=unit(a-c);cross=np.array([-direction[1],direction[0]])
        line(D,[p-cross*8-direction*11,p-cross*8+direction*2,p+direction*10,p+cross*8+direction*2,p+cross*8-direction*11],5)
    met=np.asarray(bronze)>0;glow=np.asarray(ember)>0
    met &= (distance_transform_edt(~number)>6)&(dist>10);glow &= met
    rim=(dist<8)
    # Match the D20 master shader's colors, vein scale, and surface profile.
    stone=20+3.2*noise(7.5)+1.8*noise(1.5)+1.0*noise(.45)
    warp=noise(16);angle=rng.uniform(-np.pi,np.pi)
    vc=(xx*np.cos(angle)+yy*np.sin(angle))*.024+warp*.15
    stone+=np.exp(-(np.sin(vc*2.5)/.032)**2)*np.clip(.55+noise(30)*.32,0,1)*12
    stone=np.clip(stone,11,42);base=np.stack([stone*.96,stone,stone*1.045],-1)
    grain=gaussian_filter(rng.normal(size=(S,S)),(.5,7));grain/=grain.std()+1e-9
    fine=2*noise(.55)+3.8*grain+2.2*noise(7)
    numbevel=bevel(number,3);metbevel=bevel(met,2.5)
    silver=np.stack([159+fine,166+fine,176+fine],-1)*(.81+.19*numbevel)[...,None]
    brass=np.stack([143+fine,89+fine,43+fine],-1)*(.77+.23*metbevel)[...,None]
    rimcolor=np.stack([139+fine,148+fine,160+fine],-1)
    base=blend(base,brass,met.astype(float));base=blend(base,rimcolor,rim.astype(float))
    outline=(distance_transform_edt(~number)<2.5)&~number
    base=blend(base,[8,9,11],outline.astype(float));base=blend(base,silver,number.astype(float));base=blend(base,[218,105,22],glow.astype(float))
    h=(stone-20)*.009+bevel(rim,4)*.55+metbevel*.52+numbevel*1.2-outline*.37-glow*.42
    h=gaussian_filter(h,.5);dy,dx=np.gradient(h)
    normal=np.stack([-dx*1.3,-dy*1.3,np.ones_like(h)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    mr=np.zeros((S,S,3));mr[...,0]=255;mr[...,1]=207
    mr[met]=[255,143,170];mr[number]=[255,127,155];mr[glow]=[255,160,45];mr[rim]=[255,145,185]
    mr[...,1]=np.clip(mr[...,1]+fine,0,255)
    em=np.zeros_like(base);em[glow]=[255,130,28]
    arrays={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+1)/3*255)[...,None],3,axis=2)}
    return {k:Image.fromarray(np.uint8(np.clip(a,0,255))) for k,a in arrays.items()},label_audit

def embed(data,payload,k,raw):
    payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
    vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
    i=len(data['images']);data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'})
    data['textures'].append({'source':i,'sampler':1 if k.startswith('frame-') else 0})

def mesh(data,payload,name,p,n,indices,mat,uv):
    attrs={'POSITION':append_array(data,payload,np.asarray(p,dtype='<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,np.asarray(n,dtype='<f4'),'VEC3',34962),'TEXCOORD_0':append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)}
    prim={'attributes':attrs,'indices':append_array(data,payload,np.asarray(indices,dtype='<u4').reshape(-1),'SCALAR',34963),'material':mat}
    mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]})
    ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)

def build(kind):
    v,f,vals=get_shape(kind);centers=np.array([v[ff].mean(0) for ff in f])
    inner=np.concatenate([c+(v[ff]-c)*.93 for ff,c in zip(f,centers)])
    offsets=np.r_[0,np.cumsum([len(ff) for ff in f])]
    hull=ConvexHull(inner);owner=np.repeat(np.arange(len(f)),[len(ff) for ff in f])
    cols=math.ceil(math.sqrt(len(f)));rows=math.ceil(len(f)/cols)
    atlas={k:Image.new('RGB',(cols*S,rows*S)) for k in maps}
    p=[];n=[];uv=[];ix=[];audit=[]
    for i,face in enumerate(f):
        c,no,right,up=face_frame(v,face);a=inner[offsets[i]:offsets[i+1]]
        q=np.column_stack([(a-c)@right,-(a-c)@up])
        if kind=='d8':
            # Reuse exact v0.5.1 triangular UV layout, corresponding to top
            # vertex + base left/right, no mirrored text.
            tpl=np.array([[256,30],[16,446],[496,446]],float)*S/512
            order=[0,*sorted([1,2],key=lambda j:q[j,0])]
            poly=np.empty((3,2));poly[order]=tpl
        else:
            low=q.min(0);high=q.max(0);poly=(q-(low+high)/2)*(S-40)/max(high-low)+S/2
        tiles,labels=face_maps(poly,kind,face,vals,i,f)
        off=np.array([i%cols*S,i//cols*S]);uvs=(poly+off)/np.array([cols*S,rows*S])
        for k,im in tiles.items():atlas[k].paste(im,tuple(off))
        audit.append({'face':i,'value':vals[i],'labels':labels,'polygon':poly.round(3).tolist()})
        start=len(p);p.extend(a);n.extend([no]*len(face));uv.extend(uvs)
        for j in range(1,len(face)-1):
            ids=[0,j,j+1]
            if np.cross(a[j]-a[0],a[j+1]-a[0])@no<0:ids=[0,j+1,j]
            ix.extend(start+t for t in ids)
    data={'asset':{'version':'2.0','generator':'Khazad-dum collection from approved D20'},'scene':0,'scenes':[{'nodes':[0]}],
        'nodes':[{'name':f'Khazad-dum {kind.upper()}','children':[]}],'meshes':[],'buffers':[{'byteLength':0}],
        'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':copy.deepcopy(source['samplers']),
        'materials':copy.deepcopy(source['materials']),'extensionsUsed':source['extensionsUsed'][:]}
    payload=bytearray()
    for k in maps:
        # The source-height maps remain available for edits; the four PBR
        # maps are embedded in the GLB and can also be extracted without loss.
        if k=='height':
            atlas[k].save(outdir/f'{kind}-height.png');continue
        bio=BytesIO();atlas[k].save(bio,format='PNG')
        embed(data,payload,k,bio.getvalue())
    for im in source['images'][4:]:
        view=source['bufferViews'][im['bufferView']];off=view.get('byteOffset',0)
        embed(data,payload,im['name'],blob[off:off+view['byteLength']])
    mesh(data,payload,'Numbered basalt faces',p,n,ix,0,uv)
    p=[];n=[];uv=[];ix=[]
    for tri,eq in zip(hull.simplices,hull.equations):
        if len(set(owner[tri]))==1:continue
        a=inner[tri];no=eq[:3]
        if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
        delta=np.roll(a,-1,axis=0)-a;axis=unit(delta[np.argmax(np.linalg.norm(delta,axis=1))]);across=np.cross(no,axis)
        uv.extend(np.column_stack([a@axis,a@across])/30)
        ix.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
    mesh(data,payload,'Beveled mithril edges and corners',p,n,ix,1,uv)
    data['buffers'][0]['byteLength']=len(payload)
    dest=ROOT/'assets'/f'khazad-dum-{kind}-v060.glb';write(dest,data,payload)
    print(kind, 'faces',len(f), 'labels',[[x['label'] for x in a['labels']] for a in audit], 'bytes',dest.stat().st_size,flush=True)
    # Rectangular atlas preview for face-by-face inspection.
    atlas['basecolor'].save(outdir/f'{kind}-face-layout.png')
    return {'faceValues':vals,'baseScale':scale[kind],'atlas':[cols,rows],'faces':audit}

if __name__=='__main__':
    report={k:build(k) for k in kinds}
    (ROOT/'tools/khazad-collection-audit.json').write_text(json.dumps(report,indent=2)+'\n')
