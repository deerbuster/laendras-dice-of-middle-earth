"""Build six Rivendell dice from the approved moonstone D20.
The approved D20 GLB and maps are read-only. All six dice reuse its physical
material parameters and the original procedural leafwork and pearl recipe.
D8 uses exact existing triangle face art. Native DSN d4 vertex scoring.
Requires numpy, scipy and Pillow. Run from module root: python tools/build_rivendell_collection.py
"""
from pathlib import Path
from io import BytesIO
import copy,json,math
import numpy as np
from scipy.ndimage import gaussian_filter,distance_transform_edt
from scipy.spatial import ConvexHull
from PIL import Image,ImageDraw,ImageFont
from refine_readability import ROOT,read,write
from refine_face_visibility import append_array

S=512; yy,xx=np.mgrid[:S,:S];xy=np.stack([xx,yy],-1)
rng=np.random.default_rng(7071)
source,blob=read(ROOT/'assets/rivendell-d20-v070.glb')
shapes=json.loads((ROOT/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
d20shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
scale={'d4':1.2,'d6':.9,'d8':1,'d10':.9,'d100':.9,'d12':.9}
kinds=list(scale)
maps=('basecolor','normal','metalrough','emissive','height')
source_dir=ROOT/'assets/rivendell-source';outdir=source_dir/'collection';outdir.mkdir(exist_ok=True)
d20maps={k:Image.open(source_dir/(k+'.png')).convert('RGB') for k in maps}
master_audit=json.loads((source_dir/'face-audit.json').read_text())
font_path='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'
if not Path(font_path).is_file():font_path='DejaVuSerif.ttf'

def unit(a):return a/np.linalg.norm(a)
def mask():return Image.new('L',(S,S))
def noise(sig):
    a=gaussian_filter(rng.normal(size=(S,S)),sig);return a/(a.std()+1e-9)
def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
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

def clamp(a):return np.clip(a,0,1)
def mix(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
def curve(a,b,c,d,count=42):
    t=np.linspace(0,1,count)[:,None];return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
def line(draw,pts,width,fill=255):draw.line([tuple(map(float,p)) for p in pts],fill=fill,width=width,joint='curve')
def leaf(draw,filldraw,base,tip,width):
    axis=tip-base; perp=unit(np.array([-axis[1],axis[0]]))
    a=curve(base,base+axis*.28+perp*width,base+axis*.71+perp*width,tip)
    b=curve(tip,base+axis*.72-perp*width,base+axis*.27-perp*width,base)
    polygon=np.concatenate([a,b])
    filldraw.polygon([tuple(p) for p in polygon],fill=255)
    line(draw,polygon,4);line(draw,curve(base,base+axis*.33+perp*2,base+axis*.67-perp*2,tip),2)

def draw_number(txt,center,up,target,dist,clearance):
    # Use the identical serif glyphs from the approved d20. Rotate locally
    # for d4 vertex-facing labels, then fit the actual raster to each face.
    for font_px in range(target,55,-3):
        font=ImageFont.truetype(font_path,font_px)
        bbox=font.getbbox(txt);w=bbox[2]-bbox[0];h=bbox[3]-bbox[1]
        im=mask();d=ImageDraw.Draw(im)
        d.text((center[0]-w/2-bbox[0],center[1]-h/2-bbox[1]),txt,font=font,fill=255)
        if txt in ('6','9'):
            r=max(3,font_px*.022)
            d.ellipse((center[0]+w/2+1.7*r,center[1]+h/2-1.4*r,center[0]+w/2+3.7*r,center[1]+h/2+.6*r),fill=255)
        angle=math.degrees(math.atan2(-up[0],-up[1]))
        if abs(angle)>1e-6:im=im.rotate(angle,resample=Image.Resampling.BICUBIC,center=tuple(center))
        num=np.asarray(im)>96
        if num.any() and dist[num].min()>clearance:
            return num,font_px
    raise RuntimeError((txt,center,target))

def face_maps(poly,kind,face,vals,idx,faces):
    c=poly.mean(0);dist=signed_dist(poly,xy)
    if kind=='d8':
        val=vals[idx];j=d20shape['faceValues'].index(val)
        result={k:im.crop((j%5*S,j//5*S,(j%5+1)*S,(j//5+1)*S)) for k,im in d20maps.items()}
        return result,[{'label':str(val),**master_audit[j]}]
    num=np.zeros((S,S),bool);label_audit=[]
    if kind=='d4':
        vvals={next(j for j in range(4) if j not in ff):v for ff,v in zip(faces,vals)}
        for j,v in enumerate(face):
            up=unit(poly[j]-c);center=c+(poly[j]-c)*.45
            m,h=draw_number(str(vvals[v]),center,up,121,dist,19)
            assert not (num&m).any()
            num|=m;label_audit.append({'label':str(vvals[v]),'vertex':v,'font_px':h,'minimum_edge_px':float(dist[m].min())})
    else:
        val=vals[idx]
        label=f'{(val%10)*10:02d}' if kind=='d100' else str(val%10) if kind=='d10' else str(val)
        target={'d6':300,'d10':252,'d100':220,'d12':240}[kind]
        center=c+np.array([0,12 if kind in ('d10','d100') else 0])
        num,h=draw_number(label,center,np.array([0.,-1.]),target,dist,25)
        label_audit.append({'label':label,'font_px':h,'minimum_edge_px':float(dist[num].min())})
    silver=mask();leaves=mask();glints=mask()
    d=ImageDraw.Draw(silver);ld=ImageDraw.Draw(leaves);e=ImageDraw.Draw(glints)
    inner=c+(poly-c)*.93
    line(d,np.vstack([inner,inner[0]]),5)
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        L=np.linalg.norm(b-a);u=unit(b-a)
        n=np.array([-u[1],u[0]])
        if (c-(a+b)/2)@n<0:n=-n
        depth=min(1.,L/420)
        def p(t,h):return a+u*(L*t)+n*h*depth
        line(d,curve(p(.08,14),p(.33,65),p(.69,5),p(.92,17)),7)
        line(d,curve(p(.10,9),p(.28,35),p(.43,75),p(.53,30)),2)
        leaf(d,ld,p(.24,38),p(.10,34),10*depth)
        leaf(d,ld,p(.36,39),p(.48,67),13*depth)
        leaf(d,ld,p(.68,23),p(.81,49),11*depth)
        leaf(d,ld,p(.80,18),p(.90,30),7*depth)
        line(e,curve(p(.34,39),p(.37,41),p(.40,43),p(.43,43)),2)
    for a in poly:
        direction=unit(c-a);base=a+direction*26;tip=a+direction*83
        leaf(d,ld,base,tip,8)

    nm=distance_transform_edt(~num)
    # thin silver outline like the concept's raised metallic lettering.
    numrim=(nm<=4.4)&~num
    seat=(nm<=6.5)&~num&~numrim
    ornament=(np.asarray(silver)>0)&(nm>12)&(dist>4)
    greenleaf=(np.asarray(leaves)>0)&(nm>12)&(dist>4)&~ornament
    glint=(np.asarray(glints)>0)&(nm>14)&(dist>4)&~ornament

    # Pearl-like laminated wisps, broad milky clouds and localized blue-green
    # refraction simulated in base color. Keep the high-contrast core bright.
    broad=noise(31); mid=noise(9); fine=noise(1.1)
    angle=rng.uniform(-1.1,1.1)
    sx=xx*np.cos(angle)+yy*np.sin(angle); sy=-xx*np.sin(angle)+yy*np.cos(angle)
    swirl=np.sin(sx*.035+sy*.009+noise(25)*.63+noise(11)*.09)
    silk=np.power(clamp(.5+.5*swirl),5)
    sheen=clamp(.40+.23*broad+.14*mid+.22*silk)
    mint=clamp(.45+.22*noise(33)+.16*swirl)
    base=np.stack([113+87*sheen-15*mint,166+66*sheen,172+67*sheen+12*(1-mint)],-1)
    base+=fine[...,None]*1.1+silk[...,None]*np.array([13,12,12])
    # darker patchy streaks behind pearl layers, never near-black.
    base-=clamp(-broad*.25)[...,None]*np.array([13,10,9])
    # Warm-neutral silver filigree: restrained highlight rather than yellow gold.
    grain=noise((.8,7))*2+noise(6)*1.5
    metal=np.stack([187+grain,191+grain,181+grain],-1)
    leafcol=np.stack([95+35*sheen,155+39*sheen,135+40*sheen],-1)
    filigree_seat=(distance_transform_edt(~ornament)<2.6)&~ornament&(nm>12)
    base=mix(base,leafcol,greenleaf.astype(float)*.90)
    base=mix(base,[65,101,96],filigree_seat.astype(float)*.67)
    base=mix(base,metal,ornament.astype(float))
    base=mix(base,[72,111,105],seat.astype(float)*.72)
    base=mix(base,[211,218,210],numrim.astype(float))
    teal=np.stack([15+grain*.55,49+grain*.9,53+grain*.85],-1)
    base=mix(base,teal,num.astype(float))

    # normal map and roughness combine fine mineral grain with raised conductors.
    h=(sheen-.5)*.045+fine*.006-filigree_seat*.11+bevel(ornament,2.2)*.70+bevel(numrim,2)*.72+bevel(num,4)*.34-seat*.13
    h=gaussian_filter(h,.62)
    dy,dx=np.gradient(h)
    normal=np.stack([-dx*2.6,-dy*2.6,np.ones_like(h)],-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    mr=np.empty((S,S,3)); mr[...,0]=255; mr[...,1]=np.clip(95-25*sheen+fine*3,56,115);mr[...,2]=10
    mr[greenleaf]=[255,82,22];mr[ornament]=[255,88,163];mr[numrim]=[255,72,175]
    mr[num]=[255,174,4];mr[seat]=[255,160,8]
    # Very soft glimmer behind translucent-looking stone. Numerals emit nothing.
    em=np.zeros_like(base)
    shimmer=clamp((sheen-.65)*3)*clamp((mint-.42)*2)
    em+=shimmer[...,None]*[13,27,25]
    em[greenleaf]=[6,17,14];em[glint]=[13,33,29];em[num|numrim|seat]=0
    arrays={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+.2)/1.3*255)[...,None],3,axis=2)}
    return {k:Image.fromarray(np.uint8(np.clip(a,0,255))) for k,a in arrays.items()},label_audit

def embed(data,payload,k,raw):
    payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
    vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
    i=len(data['images']);data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'})
    data['textures'].append({'source':i,'sampler':0})

def mesh(data,payload,name,p,n,indices,mat,uv=None):
    attrs={'POSITION':append_array(data,payload,np.asarray(p,dtype='<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,np.asarray(n,dtype='<f4'),'VEC3',34962)}
    if uv is not None:attrs['TEXCOORD_0']=append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)
    prim={'attributes':attrs,'indices':append_array(data,payload,np.asarray(indices,dtype='<u4').reshape(-1),'SCALAR',34963),'material':mat}
    mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]})
    ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)

def build(kind):
    v,f,vals=get_shape(kind);centers=np.array([v[ff].mean(0) for ff in f])
    inner=np.concatenate([c+(v[ff]-c)*.958 for ff,c in zip(f,centers)])
    offsets=np.r_[0,np.cumsum([len(ff) for ff in f])]
    hull=ConvexHull(inner);owner=np.repeat(np.arange(len(f)),[len(ff) for ff in f])
    cols=math.ceil(math.sqrt(len(f)));rows=math.ceil(len(f)/cols)
    atlas={k:Image.new('RGB',(cols*S,rows*S)) for k in maps}
    p=[];n=[];uv=[];ix=[];audit=[]
    for i,face in enumerate(f):
        c,no,right,up=face_frame(v,face);a=inner[offsets[i]:offsets[i+1]]
        q=np.column_stack([(a-c)@right,-(a-c)@up])
        if kind=='d8':
            # Reuse exact approved Rivendell d20 triangular UV layout, corresponding to top
            # vertex + base left/right, no mirrored text.
            tpl=np.array([[256,30],[16,446],[496,446]],float)*S/512
            order=[0,*sorted([1,2],key=lambda j:q[j,0])]
            poly=np.empty((3,2));poly[order]=tpl
        else:
            low=q.min(0);high=q.max(0);poly=(q-(low+high)/2)*(S-48)/max(high-low)+S/2
        tiles,labels=face_maps(poly,kind,face,vals,i,f)
        off=np.array([i%cols*S,i//cols*S]);uvs=(poly+off)/np.array([cols*S,rows*S])
        for k,im in tiles.items():atlas[k].paste(im,tuple(off))
        audit.append({'face':i,'value':vals[i],'labels':labels,'polygon':poly.round(3).tolist()})
        start=len(p);p.extend(a);n.extend([no]*len(face));uv.extend(uvs)
        for j in range(1,len(face)-1):
            ids=[0,j,j+1]
            if np.cross(a[j]-a[0],a[j+1]-a[0])@no<0:ids=[0,j+1,j]
            ix.extend(start+t for t in ids)
    data={'asset':{'version':'2.0','generator':'Rivendell collection from approved D20'},'scene':0,'scenes':[{'nodes':[0]}],
        'nodes':[{'name':f'Rivendell {kind.upper()}','children':[]}],'meshes':[],'buffers':[{'byteLength':0}],
        'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':copy.deepcopy(source['samplers']),
        'materials':copy.deepcopy(source['materials']),'extensionsUsed':source['extensionsUsed'][:]}
    payload=bytearray()
    for k in maps:
        # Source height maps remain available for edits; four PBR maps
        # are embedded in the GLB and can be extracted without loss.
        if k=='height':
            atlas[k].save(outdir/f'{kind}-height.png');continue
        bio=BytesIO();atlas[k].save(bio,format='PNG')
        embed(data,payload,k,bio.getvalue())
    mesh(data,payload,'Numbered moonstone faces',p,n,ix,0,uv)
    p=[];n=[];uv=[];ix=[]
    for tri,eq in zip(hull.simplices,hull.equations):
        if len(set(owner[tri]))==1:continue
        a=inner[tri];no=eq[:3]
        if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
        delta=np.roll(a,-1,axis=0)-a;axis=unit(delta[np.argmax(np.linalg.norm(delta,axis=1))]);across=np.cross(no,axis)
        uv.extend(np.column_stack([a@axis,a@across])/30)
        ix.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
    mesh(data,payload,'Shaped silver chamfers and corner facets',p,n,ix,1)
    data['buffers'][0]['byteLength']=len(payload)
    dest=ROOT/'assets'/f'rivendell-{kind}-v071.glb';write(dest,data,payload)
    print(kind, 'faces',len(f), 'labels',[[x['label'] for x in a['labels']] for a in audit], 'bytes',dest.stat().st_size,flush=True)
    # Rectangular atlas preview for face-by-face inspection.
    atlas['basecolor'].save(outdir/f'{kind}-face-layout.png')
    return {'faceValues':vals,'baseScale':scale[kind],'atlas':[cols,rows],'faces':audit}

if __name__=='__main__':
    report={k:build(k) for k in kinds}
    (ROOT/'tools/rivendell-collection-audit.json').write_text(json.dumps(report,indent=2)+'\n')
