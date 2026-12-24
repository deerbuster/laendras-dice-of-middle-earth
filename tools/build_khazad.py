"""Original Khazad-dum D20: procedural PBR face atlas and chamfered icosahedron.
Reuses the existing proven d20 collider, not its visual assets. No external art/font.
Dependencies: NumPy, SciPy, Pillow. All textures embedded in the final GLB.
"""
from pathlib import Path
from io import BytesIO
import json
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw
from refine_readability import ROOT,write
from refine_face_visibility import append_array

S=512
N=5
shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
v=np.array(shape['vertices'])*100; faces=np.array(shape['faces'])
rng=np.random.default_rng(641)
texdir=ROOT/'assets'/'khazad-source';texdir.mkdir(exist_ok=True)
atlas={k:Image.new('RGB',(S*N,S*4)) for k in ('basecolor','normal','metalrough','emissive','height')}
# All glyphs are hand-designed angular single-stroke paths, scaled to face.
glyphs={
'0':[[(.24,0),(.76,0),(1,.22),(1,.78),(.76,1),(.24,1),(0,.78),(0,.22),(.24,0)]],
'1':[[(.12,.22),(.58,0),(.58,1)],[(.08,1),(.95,1)]],
'2':[[(0,.20),(.23,0),(.75,0),(1,.24),(1,.36),(0,.92),(0,1),(1,1)]],
'3':[[(0,0),(.77,0),(1,.23),(.65,.48),(.35,.48)],[(.65,.48),(1,.70),(1,.80),(.78,1),(0,1)]],
'4':[[(.74,0),(0,.66),(1,.66)],[(.75,0),(.75,1)]],
'5':[[(1,0),(0,0),(0,.45),(.75,.45),(1,.67),(1,.80),(.76,1),(0,1)]],
'6':[[(.93,0),(.42,0),(0,.48),(0,.80),(.22,1),(.78,1),(1,.80),(1,.65),(.78,.45),(0,.45)]],
'7':[[(0,0),(1,0),(.36,1)]],
'8':[[(.24,0),(.76,0),(1,.20),(.76,.50),(.24,.50),(0,.20),(.24,0)],[(.24,.50),(0,.77),(.24,1),(.76,1),(1,.77),(.76,.50)]],
'9':[[(1,.55),(.22,.55),(0,.35),(0,.20),(.22,0),(.78,0),(1,.20),(1,.52),(.59,1),(.07,1)]]
}
# Original faceted serif silhouettes: exterior followed by counters.
# Each is fitted into the exact v0.5.0 glyph bounding box (not rescaled as a label).
serifs={
'0': [[(22,0),(78,0),(100,20),(100,80),(78,100),(22,100),(0,80),(0,20)],
      [(30,15),(70,15),(77,25),(77,75),(70,85),(30,85),(23,75),(23,25)]],
'1': [[(0,22),(48,0),(68,0),(68,83),(100,91),(100,100),(0,100),(0,91),(39,83),(39,22),(10,30)]],
'2': [[(0,20),(20,0),(76,0),(100,20),(100,37),(35,80),(78,80),(100,67),(100,100),(0,100),(0,80),(76,30),(76,22),(65,15),(32,15),(12,34)]],
'3': [[(0,0),(77,0),(100,18),(100,37),(75,48),(100,62),(100,82),(78,100),(0,100),(0,80),(21,85),(67,85),(77,75),(77,66),(65,58),(31,58),(31,42),(62,42),(77,30),(77,23),(66,15),(24,15),(0,28)]],
'4': [[(62,0),(89,0),(89,60),(100,60),(100,77),(89,77),(89,86),(100,92),(100,100),(48,100),(48,92),(65,86),(65,77),(0,77),(0,60)],
      [(65,25),(25,60),(65,60)]],
'5': [[(0,0),(100,0),(100,28),(78,16),(23,16),(23,39),(75,39),(100,60),(100,82),(78,100),(0,100),(0,76),(20,84),(68,84),(77,75),(77,65),(66,55),(0,55)]],
'6': [[(93,0),(93,22),(72,15),(47,15),(23,42),(76,42),(100,60),(100,82),(78,100),(22,100),(0,82),(0,44),(39,0)],
      [(23,58),(65,58),(77,67),(77,77),(67,85),(33,85),(23,75)]],
'7': [[(0,0),(100,0),(100,17),(47,100),(17,100),(73,17),(22,17),(0,32)]],
'8': [[(21,0),(79,0),(100,19),(100,34),(82,49),(100,64),(100,82),(79,100),(21,100),(0,82),(0,64),(18,49),(0,34),(0,19)],
      [(31,15),(69,15),(77,24),(77,30),(68,41),(32,41),(23,30),(23,24)],
      [(32,58),(68,58),(77,68),(77,76),(68,85),(32,85),(23,76),(23,68)]],
'9': [[(7,100),(7,78),(28,85),(53,85),(77,58),(24,58),(0,40),(0,18),(22,0),(78,0),(100,18),(100,56),(61,100)],
      [(77,42),(35,42),(23,33),(23,23),(33,15),(67,15),(77,25)]],
}

def serif_glyph(ch, bbox):
    # High resolution local raster of hand-authored straight-edged outlines.
    left,top,right,bottom=bbox
    width,height=right-left,bottom-top
    im=Image.new('L',(width,height));d=ImageDraw.Draw(im)
    for i,contour in enumerate(serifs[ch]):
        d.polygon([(round(x*(width-1)/100),round(y*(height-1)/100)) for x,y in contour],fill=255 if i==0 else 0)
    assert im.getbbox()==(0,0,width,height), (ch,im.getbbox())
    return im

# Top point and base endpoints. Mapping covers entire actual triangular face.
T=np.array([[256,30],[16,446],[496,446]],float);C=T.mean(0)
yy,xx=np.mgrid[:S,:S];xy=np.stack([xx,yy],axis=-1)
bary=(xy-C)@np.linalg.pinv(T-C)+1/3
dist=bary.min(-1)*416
def drawpath(draw,pts,width,fill=255):
    pts=[tuple(map(float,p)) for p in pts]
    draw.line(pts,fill=fill,width=width,joint='curve')
def noise(sig):
    a=gaussian_filter(rng.normal(size=(S,S)),sig)
    return a/(a.std()+1e-8)
def smooth(x):return np.clip(x,0,1)
def mask():return Image.new('L',(S,S))
def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
def blend(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
for idx,val in enumerate(shape['faceValues']):
    # A connected, symmetric stepped border, rather than overlapping strokes.
    bronze=mask();ember=mask();D=ImageDraw.Draw(bronze);E=ImageDraw.Draw(ember)
    inner=C+(T-C)*.83
    profile=[(0,0),(.13,0),(.13,10),(.20,10),(.20,20),(.29,20),(.29,10),(.36,10),(.36,0),
             (.64,0),(.64,10),(.71,10),(.71,20),(.80,20),(.80,10),(.87,10),(.87,0),(1,0)]
    for k in range(3):
        a=inner[k];b=inner[(k+1)%3];d=b-a;u=d/np.linalg.norm(d)
        inward=C-(a+b)/2;inward-=u*(u@inward);inward/=np.linalg.norm(inward)
        pts=[a+d*t+inward*h for t,h in profile]
        drawpath(D,pts,11)
        # Short glowing inserts at the two inner step shoulders, not the
        # entire decorative line. An unlit bronze border surrounds each.
        for l,r in ((.212,.278),(.722,.788)):
            drawpath(E,[a+d*l+inward*20,a+d*r+inward*20],5)
    # Small pointed capstone arches on the corners.
    for k in range(3):
        a=T[k];p=C+(a-C)*.68;direction=(a-C)/np.linalg.norm(a-C)
        cross=np.array([-direction[1],direction[0]])
        pts=[p-cross*11-direction*15,p-cross*11+direction*3,p+direction*14,p+cross*11+direction*3,p+cross*11-direction*15]
        drawpath(D,pts,7)
    number=mask();nd=ImageDraw.Draw(number)
    txt=str(val);height=143 if len(txt)==2 else 170
    width=height*.57;gap=30;stroke=23 if len(txt)==2 else 25
    if len(txt)==2:width=76
    total=len(txt)*width+(len(txt)-1)*gap
    # lower center slightly to maximize number size within triangle
    x0=256-total/2;y0=309-height/2
    for j,ch in enumerate(txt):
        legacy=mask();ld=ImageDraw.Draw(legacy)
        for path in glyphs[ch]:
            pts=[(x0+j*(width+gap)+x*width,y0+y*height) for x,y in path]
            drawpath(ld,pts,stroke)
        bbox=legacy.getbbox()
        new=serif_glyph(ch,bbox)
        # Trim only the ends of sharp serifs that approach the adjacent face.
        l,t,r,b=bbox
        new=Image.fromarray(np.where(dist[t:b,l:r]>14,np.asarray(new),0).astype(np.uint8))
        assert new.getbbox()==(0,0,r-l,b-t), (val,ch,new.getbbox(),bbox)
        number.paste(new,bbox[:2],new)
        # Exact previous per-character dimensions and position.
    if val in (6,9):nd.rectangle((299,395,308,404),fill=255)
    num=np.asarray(number)>0;met=np.asarray(bronze)>0;glow=np.asarray(ember)>0
    # Keep decorations away from numeral, remove edge overlap.
    met &= distance_transform_edt(~num)>9;glow &= met
    rim=(dist<11)
    # Fine charcoal stone with subtle warped mineral seams, not glowing cracks.
    stone=20+3.2*noise(10)+1.8*noise(2)+1.0*noise(.5)
    warp=noise(21);angle=rng.uniform(-np.pi,np.pi)
    vein_coord=(xx*np.cos(angle)+yy*np.sin(angle))*.018+warp*.15
    vein=np.exp(-(np.sin(vein_coord*2.5)/.032)**2)*smooth(.55+noise(40)*.32)
    stone+=vein*12
    stone=np.clip(stone,11,42);base=np.stack([stone*.96,stone,stone*1.045],-1)
    # Real directional micrograin in the numbers and silver face rim.
    grain=gaussian_filter(rng.normal(size=(S,S)),(0.55,9))
    grain/=grain.std()+1e-9
    fine=2.0*noise(.7)+3.8*grain+2.2*noise(9)
    numbevel=bevel(num,4);metbevel=bevel(met,3)
    # Sides of the glyph catch less light than the brushed crown.
    silver=np.stack([159+fine,166+fine,176+fine],-1)
    silver*= (.81+.19*numbevel)[...,None]
    brass=np.stack([143+fine,89+fine,43+fine],-1)
    brass*= (.77+.23*metbevel)[...,None]
    rimcolor=np.stack([139+fine,148+fine,160+fine],-1)
    base=blend(base,brass,met.astype(float));base=blend(base,rimcolor,rim.astype(float))
    # A narrow dark seat around the glyph, preserving its original footprint.
    outline=(distance_transform_edt(~num)<3)&~num
    base=blend(base,[8,9,11],outline.astype(float));base=blend(base,silver,num.astype(float))
    base=blend(base,[218,105,22],glow.astype(float))
    # Distinct bevels with a recessed emissive insert and restrained seam relief.
    h=(stone-20)*.009+bevel(rim,5)*.55+metbevel*.52+numbevel*1.2-outline*.37-glow*.42
    h=gaussian_filter(h,.58)
    dy,dx=np.gradient(h);normal=np.stack([-dx*1.7,-dy*1.7,np.ones_like(h)],-1)
    normal=normal/np.linalg.norm(normal,axis=-1,keepdims=True)
    mr=np.zeros((S,S,3));mr[...,0]=255;mr[...,1]=207;mr[...,2]=0
    mr[met]=[255,143,170];mr[num]=[255,127,155];mr[glow]=[255,160,45]
    mr[rim]=[255,145,185]
    mr[...,1]=np.clip(mr[...,1]+fine*1.0,0,255)
    em=np.zeros_like(base);em[glow]=[255,130,28]
    maps={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+1)/3*255)[...,None],3,axis=2)}
    for name,pixels in maps.items():atlas[name].paste(Image.fromarray(np.uint8(np.clip(pixels,0,255))),(idx%N*S,idx//N*S))
    assert np.all(dist[num]>14), (val,dist[num].min())
for k,img in atlas.items():img.save(texdir/(k+'.png'),optimize=False)

# Fine brushed metal tile for the real chamfer mesh. Local UVs align along
# the longest edge of each triangle, with no change to position or normals.
field=gaussian_filter(rng.normal(size=(S,S)),(.48,10),mode='wrap')
field/=field.std()+1e-9
cloud=gaussian_filter(rng.normal(size=(S,S)),(20,35),mode='wrap')
cloud/=cloud.std()+1e-9
fgrain=field*5.5+cloud*3.5
metal=np.stack([140+fgrain,149+fgrain,160+fgrain],-1)
rough=np.stack([np.full_like(field,255),np.clip(136+field*10+cloud*5,90,175),np.full_like(field,209)],-1)
height=gaussian_filter(field,.45,mode='wrap')*.045
dy,dx=np.gradient(height);nor=np.stack([-dx,-dy,np.ones_like(height)],-1);nor/=np.linalg.norm(nor,axis=-1,keepdims=True)
for k,a in [('frame-basecolor',metal),('frame-metalrough',rough),('frame-normal',(nor*.5+.5)*255)]:
    atlas[k]=Image.fromarray(np.uint8(np.clip(a,0,255)))
    atlas[k].save(texdir/(k+'.png'))
data={'asset':{'version':'2.0','generator':'Khazad-dum original procedural D20'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':'Khazad-dum D20','children':[]}],'meshes':[],'buffers':[{'byteLength':0}],'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071},{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'materials':[],'extensionsUsed':['KHR_materials_specular']}
payload=bytearray()
for k in ('basecolor','normal','metalrough','emissive','frame-basecolor','frame-metalrough','frame-normal'):
    bio=BytesIO();atlas[k].save(bio,format='PNG',optimize=False);raw=bio.getvalue()
    payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
    vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
    data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'});data['textures'].append({'source':len(data['images'])-1,'sampler':1 if k.startswith('frame-') else 0})
data['materials']=[
 {'name':'Basalt, carved silver numbers and bronze inlays','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':2},'metallicFactor':1,'roughnessFactor':1},'extensions':{'KHR_materials_specular':{'specularFactor':.3}},'normalTexture':{'index':1,'scale':1},'emissiveTexture':{'index':3},'emissiveFactor':[.72,.45,.18]},
 {'name':'Mithril framework | brushed satin silver','pbrMetallicRoughness':{'baseColorTexture':{'index':4},'metallicRoughnessTexture':{'index':5},'metallicFactor':1,'roughnessFactor':1},'normalTexture':{'index':6,'scale':0.8}}
]
def mesh(name,p,n,indices,mat,uv=None):
    p=np.array(p);n=np.array(n);indices=np.asarray(indices)
    attrs={'POSITION':append_array(data,payload,p.astype('<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,n.astype('<f4'),'VEC3',34962)}
    if uv is not None:attrs['TEXCOORD_0']=append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)
    prim={'attributes':attrs,'indices':append_array(data,payload,indices.reshape(-1).astype('<u4'),'SCALAR',34963),'material':mat}
    mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]})
    ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)
# Face inset geometry creates real chamfer strips and corner facets.
centers=v[faces].mean(1);normals=centers/np.linalg.norm(centers,axis=1)[:,None]
inner=np.concatenate([c+(v[f]-c)*.93 for f,c in zip(faces,centers)])
hull=ConvexHull(inner)
p=[];n=[];uv=[];ip=[]
for i,(f,c,no) in enumerate(zip(faces,centers,normals)):
    # y-up toward first vertex, x-right from outward-facing frame.
    y=v[f[0]]-c;y/=np.linalg.norm(y);x=np.cross(y,no)
    a=inner[i*3:(i+1)*3]; order=[0,*sorted([1,2],key=lambda j: (a[j]-c)@x)]
    a=a[order]; t=T.copy()
    if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]];t=t[[0,2,1]]
    offset=np.array([i%N*S,i//N*S])
    ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3);uv.extend((t+offset)/np.array([S*N,S*4]))
mesh('Twenty numbered basalt faces',p,n,ip,0,uv)
p=[];n=[];ip=[];uv=[]
for tri,eq in zip(hull.simplices,hull.equations):
    if len(set(tri//3))==1:continue
    a=inner[tri];no=eq[:3]
    if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
    # Geometric attributes kept identical; only add local planar UVs.
    delta=np.roll(a,-1,axis=0)-a
    axis=delta[np.argmax(np.linalg.norm(delta,axis=1))]
    axis/=np.linalg.norm(axis);across=np.cross(no,axis)
    coords=np.column_stack([a@axis,a@across])/30
    uv.extend(coords)
    ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
mesh('Beveled mithril edges and corners',p,n,ip,1,uv)
data['buffers'][0]['byteLength']=len(payload)
dest=ROOT/'assets'/'khazad-dum-d20-v051.glb';write(dest,data,payload)
print(dest, dest.stat().st_size, 'bytes; face values',shape['faceValues'])
