"""Original Rivendell d20 concept prototype, procedural moonstone and metal inlay.
Creates four embedded face maps plus a source height map. The existing scoring
collider is unchanged. No external images; glyphs use the installed DejaVu Serif
font, rasterized into the atlas (no font file distributed).
Usage: python tools/build_rivendell.py (NumPy, SciPy, Pillow).
"""
from pathlib import Path
from io import BytesIO
import json
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw, ImageFont
from refine_readability import ROOT, write
from refine_face_visibility import append_array

S=512; N=5; ROWS=4
rng=np.random.default_rng(7070)
shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
v=np.array(shape['vertices'])*100; faces=np.array(shape['faces']); values=shape['faceValues']
T=np.array([[256,30],[16,446],[496,446]],float); C=T.mean(0)
yy,xx=np.mgrid[:S,:S]; xy=np.stack([xx,yy],axis=-1)
bary=(xy-C)@np.linalg.pinv(T-C)+1/3
dist=bary.min(-1)*416
dest=ROOT/'assets'/'rivendell-source';dest.mkdir(exist_ok=True)
names=('basecolor','normal','metalrough','emissive','height')
atlas={k:Image.new('RGB',(S*N,S*ROWS)) for k in names}
def noise(sigma):
    a=gaussian_filter(rng.normal(size=(S,S)),sigma)
    return a/(a.std()+1e-8)
def clamp(a):return np.clip(a,0,1)
def mix(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
def unit(a):return a/np.linalg.norm(a)
def mask():return Image.new('L',(S,S))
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
def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w

# Serifs and strong dark fill are legible at the small DSN appearance scale.
font_path='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'
if not Path(font_path).is_file():font_path='DejaVuSerif.ttf'
checks=[]
for idx,val in enumerate(values):
    silver=mask(); leaves=mask(); glints=mask()
    d=ImageDraw.Draw(silver); ld=ImageDraw.Draw(leaves); e=ImageDraw.Draw(glints)
    # A fine parallel contour accent around the face, inset from metal chamfer.
    inner=C+(T-C)*.93
    line(d,np.vstack([inner,inner[0]]),5)
    # Three mirrored pairs of delicate branches. They hug the triangle margins,
    # while their leaves sweep toward the corners rather than the numeral.
    for k in range(3):
        a=T[k]; b=T[(k+1)%3]; L=np.linalg.norm(b-a); u=unit(b-a)
        n=unit(C-(a+b)/2)
        def p(t,h):return a+u*(L*t)+n*h
        stem=curve(p(.08,14),p(.33,65),p(.69,5),p(.92,17))
        line(d,stem,7)
        # A secondary slender offset arc gives the twin-strand effect.
        line(d,curve(p(.10,9),p(.28,35),p(.43,75),p(.53,30)),2)
        leaf(d,ld,p(.24,38),p(.10,34),10)
        leaf(d,ld,p(.36,39),p(.48,67),13)
        leaf(d,ld,p(.68,23),p(.81,49),11)
        leaf(d,ld,p(.80,18),p(.90,30),7)
        line(e,curve(p(.34,39),p(.37,41),p(.40,43),p(.43,43)),2)
    # Tip-shaped lance leaf ornaments in each corner.
    for a in T:
        direction=unit(C-a); base=a+direction*26; tip=a+direction*83
        leaf(d,ld,base,tip,8)

    # Fit glyphs to the actual triangular safe area, center below centroid.
    text=str(val)
    num=None
    for font_px in range(245 if val<10 else 216,105,-3):
        font=ImageFont.truetype(font_path,font_px)
        bbox=font.getbbox(text); w=bbox[2]-bbox[0]; h=bbox[3]-bbox[1]
        numimg=mask()
        ImageDraw.Draw(numimg).text((256-w/2-bbox[0],319-h/2-bbox[1]),text,font=font,fill=255)
        if val in (6,9):
            ImageDraw.Draw(numimg).ellipse((256+w/2+9,319+h/2-7,256+w/2+18,319+h/2+2),fill=255)
        trial=np.asarray(numimg)>0
        if np.all(dist[trial]>23):
            num=trial;break
    assert num is not None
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
    maps={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+.2)/1.3*255)[...,None],3,axis=2)}
    for name,img in maps.items():
        atlas[name].paste(Image.fromarray(np.uint8(np.clip(img,0,255))),(idx%N*S,idx//N*S))
    checks.append({'value':val,'font_px':font_px,'glyph_pixels':int(num.sum()),'minimum_edge_px':float(dist[num].min())})
for name,img in atlas.items():img.save(dest/(name+'.png'),optimize=False)
# Satin silver chamfers, actual geometry. Keep restrained metalness for DSN.
data={'asset':{'version':'2.0','generator':'Laendra Rivendell procedural D20'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':'Rivendell D20','children':[]}],'meshes':[],'buffers':[{'byteLength':0}],'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071}],'materials':[],'extensionsUsed':['KHR_materials_specular','KHR_materials_clearcoat']}
payload=bytearray()
for k in ('basecolor','normal','metalrough','emissive'):
    bio=BytesIO();atlas[k].save(bio,format='PNG');raw=bio.getvalue()
    payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
    vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
    data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'})
    data['textures'].append({'source':len(data['images'])-1,'sampler':0})
data['materials']=[
 {'name':'Rivendell | moonstone, silver leaf and teal numerals','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':2},'metallicFactor':1,'roughnessFactor':1},'extensions':{'KHR_materials_specular':{'specularFactor':.65},'KHR_materials_clearcoat':{'clearcoatFactor':.20,'clearcoatRoughnessFactor':.22}},'normalTexture':{'index':1,'scale':.86},'emissiveTexture':{'index':3},'emissiveFactor':[.65,.85,.85]},
 {'name':'Rivendell | polished silver chamfers','pbrMetallicRoughness':{'baseColorFactor':[.50,.54,.50,1],'metallicFactor':.67,'roughnessFactor':.24}}
]
def mesh(name,p,n,indices,mat,uv=None):
    p=np.array(p);n=np.array(n);indices=np.asarray(indices)
    attrs={'POSITION':append_array(data,payload,p.astype('<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,n.astype('<f4'),'VEC3',34962)}
    if uv is not None:attrs['TEXCOORD_0']=append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)
    prim={'attributes':attrs,'indices':append_array(data,payload,indices.reshape(-1).astype('<u4'),'SCALAR',34963),'material':mat}
    mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]})
    ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)

centers=v[faces].mean(1);normals=centers/np.linalg.norm(centers,axis=1)[:,None]
inner=np.concatenate([c+(v[f]-c)*.958 for f,c in zip(faces,centers)])
hull=ConvexHull(inner)
p=[];n=[];uv=[];ip=[]
for i,(f,c,no) in enumerate(zip(faces,centers,normals)):
    y=unit(v[f[0]]-c);x=np.cross(y,no)
    a=inner[i*3:(i+1)*3];order=[0,*sorted([1,2],key=lambda j:(a[j]-c)@x)]
    a=a[order];t=T.copy()
    if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]];t=t[[0,2,1]]
    offset=np.array([i%N*S,i//N*S]);ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
    uv.extend((t+offset)/np.array([S*N,S*ROWS]))
mesh('Twenty numbered moonstone faces',p,n,ip,0,uv)
p=[];n=[];ip=[]
for tri,eq in zip(hull.simplices,hull.equations):
    if len(set(tri//3))==1:continue
    a=inner[tri];no=eq[:3]
    if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
    ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
mesh('Shaped silver chamfers and corner facets',p,n,ip,1)
data['buffers'][0]['byteLength']=len(payload)
out=ROOT/'assets'/'rivendell-d20-v070.glb';write(out,data,payload)
(dest/'face-audit.json').write_text(json.dumps(checks,indent=2)+'\n')
print(out,out.stat().st_size,'bytes; face values:',values)
