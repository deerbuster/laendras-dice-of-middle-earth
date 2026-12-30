"""Opaque Shire / Lonely Mountain D20s, original procedural PBR and engravings.
Run with Python, NumPy, SciPy, Pillow. Uses the existing native d20 scoring face order.
"""
from pathlib import Path
from io import BytesIO
import json, math
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw, ImageFont
from refine_readability import ROOT, write
from refine_face_visibility import append_array

S=640; N=5; ROWS=4
shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
v=np.array(shape['vertices'])*100; faces=np.array(shape['faces']); values=shape['faceValues']
T=np.array([[320,37.5],[20,557.5],[620,557.5]],float); C=T.mean(0)
yy,xx=np.mgrid[:S,:S]; xy=np.stack([xx,yy],axis=-1)
dist=((xy-C)@np.linalg.pinv(T-C)+1/3).min(-1)*520
font_path='/usr/share/fonts/truetype/artifacts/cormorant-garamond/CormorantGaramond_700Bold.ttf'
if not Path(font_path).is_file():font_path='/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
def unit(a):return a/max(np.linalg.norm(a),1e-9)
def clip(a):return np.clip(a,0,1)
def mix(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
def mask():return Image.new('L',(S,S))
def line(d,pts,w=3,fill=255):d.line([tuple(map(float,p)) for p in pts],width=w,fill=fill,joint='curve')
def curve(a,b,c,d,n=42):
 t=np.linspace(0,1,n)[:,None]; a,b,c,d=map(np.array,(a,b,c,d))
 return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
def leaf(d,a,b,width,oak=False):
 a,b=np.asarray(a),np.asarray(b); ax=b-a; perp=unit(np.array([-ax[1],ax[0]]))
 t=np.linspace(0,1,45); w=np.sin(np.pi*t)**.78*width
 if oak:w*=.72+.28*np.cos(t*8*np.pi)
 p=a+t[:,None]*ax; poly=np.vstack([p+w[:,None]*perp,(p-w[:,None]*perp)[::-1]])
 d.polygon([tuple(q) for q in poly],fill=255)
 line(d,[a,b],2,90)
 for k in [.28,.50,.72]:
  for s in [-1,1]:line(d,[a+ax*k,a+ax*(k+.12)+perp*width*.68*s],1,125)
def ring(d,x,y,r,w=3,fill=255):d.ellipse((x-r,y-r,x+r,y+r),outline=fill,width=w)
def acorn(d,x,y,s):
 d.ellipse((x-s*.48,y,x+s*.48,y+s*1.1),fill=255)
 d.ellipse((x-s*.65,y-s*.25,x+s*.65,y+s*.31),fill=180)
 line(d,[(x,y-s*.25),(x+s*.18,y-s*.55)],2)
def house(d):
 # Original finely engraved rural circular doorway, windows, turf, garden and path.
 x=320;y=499
 for r in [38,44]:ring(d,x,y,r,3)
 for a in np.linspace(0,2*np.pi,15,endpoint=False):
  line(d,[(x+39*np.cos(a),y+39*np.sin(a)),(x+44*np.cos(a),y+44*np.sin(a))],2)
 for dx in range(-30,31,9):
  span=np.sqrt(35**2-dx*dx);line(d,[(x+dx,y-span),(x+dx,y+span)],2)
 ring(d,x+8,y,3,2)
 for wx in [254,386]:
  ring(d,wx,501,15,3);ring(d,wx,501,12,1);line(d,[(wx-12,501),(wx+12,501)],2);line(d,[(wx,489),(wx,513)],2)
 for off in [0,5,10]:
  line(d,curve((205,520-off),(246,419-off),(384,414-off),(435,520-off)),2)
 for j in range(16):
  t=j/15;p=curve((214,506),(254,443),(389,441),(426,506),16)[j]
  line(d,[p,p+[-7,-9],p+[2,-12]],2)
 for ax in [203,220,239,402,419,436]:
  for dx in [-8,0,8]:line(d,curve((ax,541),(ax,532),(ax+dx,524),(ax+dx,518)),2)
 for j in range(3):
  y=544+j*3;line(d,[(303-j*7,y),(334+j*7,y-2)],2)
def mountain(d,big=True):
 # One dominant summit, independent asymmetric ridges and lower foothills.
 if big:
  pts=np.array([[153,540],[181,524],[199,513],[215,487],[240,478],[256,451],[273,449],[300,421],[318,402],[331,425],[349,436],[371,459],[388,484],[405,491],[430,524],[485,540]])
  line(d,pts,4)
  d.polygon([(318,402),(309,424),(299,435),(293,450),(279,467),(291,461),(306,449),(314,432)],fill=255)
  d.polygon([(273,449),(263,459),(254,474),(241,483),(252,479),(267,466)],fill=185)
  d.polygon([(333,448),(343,467),(354,477),(350,468),(339,449)],fill=180)
  for p in [[(318,402),(307,440),(292,458),(285,487),(257,520),(235,536)],
            [(318,402),(333,448),(355,465),(365,492),(395,523),(425,540)],
            [(300,421),(279,468),(250,481),(221,517),(191,535)],
            [(349,436),(341,469),(350,490),(328,519),(315,539)],
            [(256,451),(266,480),(245,502),(232,516)],
            [(388,484),(382,503),(403,523)],[(181,524),(219,523),(249,535)],[(365,492),(348,516),(375,535)]]:
   line(d,p,2)
  # etched rock striations, fanning down away from apex
  for a,b in [((301,438),(264,491)),((310,449),(291,504)),((320,460),(302,522)),((334,454),(355,485)),((347,488),(384,528)),((278,473),(252,514)),((391,503),(425,532))]:
   a,b=np.array(a),np.array(b)
   for t in np.linspace(.15,.85,6):
    p=a+t*(b-a);line(d,[p,p+[-5,10],p+[-9,15]],1,190)
 else:
  line(d,[(169,527),(201,512),(228,515),(260,485),(284,502),(307,472),(320,455),(344,488),(366,503),(390,490),(420,520),(471,527)],3)
  line(d,[(307,472),(305,498),(289,518)],2)
  line(d,[(320,455),(330,491),(355,519)],2)
def make(theme):
 shire=theme=='shire';rng=np.random.default_rng(9631 if shire else 1267)
 dest=ROOT/'assets'/f'{theme}-stone-source';dest.mkdir(exist_ok=True)
 atlas={k:Image.new('RGB',(S*N,S*ROWS)) for k in ('basecolor','normal','metalrough','emissive','height')}
 def noise(sigma):
  a=gaussian_filter(rng.normal(size=(S,S)),sigma);return a/(a.std()+1e-8)
 def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
 checks=[]
 for i,val in enumerate(values):
  art=mask();d=ImageDraw.Draw(art)
  inner=C+(T-C)*.968
  line(d,np.vstack([inner,inner[0]]),4)
  if shire:
   # Hand-laid botanical vines, not a uniform perimeter pattern.
   for k in range(3):
    a,b=T[k],T[(k+1)%3];u=unit(b-a);n=unit(C-(a+b)/2);L=np.linalg.norm(b-a)
    def p(t,h):return a+u*L*t+n*h
    if k==1:continue
    line(d,curve(p(.12,25),p(.29,56),p(.63,17),p(.86,27)),3)
    for j,t in enumerate([.21,.33,.49,.65,.77]):
     base=p(t,32);tip=p(t+(.10 if j%2 else -.10),55 if j%2 else 15)
     leaf(d,base,tip,13 if j%2 else 14,oak=(i+j+k)%2==0)
    if (i+k)%3==0:
     spot=p(.27,55);acorn(d,*spot,7)
   if val==20:
    # A small acorn branch at the apex, in the same decorative language.
    line(d,curve((320,100),(324,135),(305,169),(320,202)),3)
    leaf(d,(316,147),(290,125),12,oak=True);leaf(d,(316,168),(345,148),12,oak=True)
    acorn(d,309,187,8);acorn(d,330,183,7)
    house(d)
   else:
    # Golden wheat at the foot of non-featured faces.
    for s in [-1,1]:
     base=np.array([320+s*52,533]);tip=np.array([320+s*92,473]);line(d,curve(base,base+[s*15,-26],tip+[s*-9,12],tip),3)
     for j in range(4):
      p=base+(tip-base)*(.38+j*.15)
      leaf(d,p,p+[s*17,-13],5);leaf(d,p,p+[-s*12,-17],5)
  else:
   for a in T:
    direction=unit(C-a);side=np.array([-direction[1],direction[0]])
    p=a+direction*32;line(d,[p,p+direction*12+side*9,p+direction*24,p+direction*12-side*9,p],3)
   mountain(d,val==20)
  # Fit bold classic serif, especially the natural 20, above the engraved landmark.
  for size in range(305 if val<10 else 272,125,-3):
   font=ImageFont.truetype(font_path,size);b=font.getbbox(str(val));w=b[2]-b[0];h=b[3]-b[1]
   ni=mask();nd=ImageDraw.Draw(ni);cy=348 if val!=20 else 320
   nd.text((320-w/2-b[0],cy-h/2-b[1]),str(val),font=font,fill=255)
   if val in (6,9):nd.line([(294,cy+h/2+13),(346,cy+h/2+13)],fill=255,width=5)
   num=np.asarray(ni)>127
   if np.min(dist[num])>25 and (val!=20 or np.max(np.where(num)[0])<405):break
  assert np.min(dist[num])>25
  nm=distance_transform_edt(~num)
  metal=(np.asarray(art)>90)&(nm>12)&(dist>3)
  artwork=np.asarray(art)/255.
  # Multi-scale stone grain, variegation and narrow warped mineral seams.
  broad=noise(36);mid=noise(10);fine=noise(1.4);grain=noise(.45)
  angle=rng.uniform(-1.2,1.2);u=xx*np.cos(angle)+yy*np.sin(angle);w=-xx*np.sin(angle)+yy*np.cos(angle)
  field=u*.023+w*.009+noise(43)*.72+noise(16)*.18+noise(5)*.055
  veins=np.exp(-np.abs(np.sin(field))*25)*clip(.35+noise(11)*.34)
  veins=np.maximum(veins,np.exp(-np.abs(np.sin(field*.61+noise(24)*.27+.51))*42)*clip(.14+noise(7)*.27))
  seam=np.exp(-np.abs(np.sin(field+.11))*9)*clip(.45+mid*.24)
  q=clip(.46+broad*.17+mid*.13+fine*.045)
  if shire:
   base=mix([26,38,14],[102,111,51],q)
   base=mix(base,[128,90,33],clip(seam*.76))
   base=mix(base,[156,112,46],veins*.65)
   metalcol=np.array([193,154,80]); numcol=np.array([239,219,170])
  else:
   base=mix([18,19,21],[69,68,65],q)
   base=mix(base,[118,88,39],seam*.32)
   base=mix(base,[176,122,42],veins*.82)
   metalcol=np.array([204,150,54]);numcol=np.array([235,176,66])
  base+=fine[...,None]*2.7+grain[...,None]*2.8
  fleck=clip((noise(.85)-1.0)*.18)*clip(.5+mid*.2)
  base+=fleck[...,None]*(np.array([29,31,13]) if shire else np.array([51,48,40]))
  seat=(nm<=4)&~num
  artseat=(distance_transform_edt(~metal)<2)&~metal
  base=mix(base,[13,17,9] if shire else [14,13,12],(seat|artseat)*.8)
  base=mix(base,metalcol+(fine*4+grain*2)[...,None],metal*1.)
  base=mix(base,numcol+(fine*2.5)[...,None],np.asarray(ni)/255.)
  h=(q-.5)*.07+fine*.006+veins*.035 +bevel(metal,2.3)*.41-bevel(artseat,2)*.10+bevel(num,5)*.81-seat*.17
  h=gaussian_filter(h,.65)
  dy,dx=np.gradient(h);normal=np.stack([-dx*2.4,-dy*2.4,np.ones_like(h)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
  mr=np.empty((S,S,3));mr[...,0]=255;mr[...,1]=np.clip((123 if shire else 137)+fine*5-q*15,80,160);mr[...,2]=0
  mr[metal]=[255,100,176];mr[num]=[255,116,8] if shire else [255,93,173]
  em=np.zeros_like(base)
  maps={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+.2)/1.25*255)[...,None],3,axis=2)}
  for k,img in maps.items():atlas[k].paste(Image.fromarray(np.uint8(np.clip(img,0,255))),(i%N*S,i//N*S))
  checks.append({'value':val,'glyph_pixels':int(num.sum()),'minimum_edge_px':float(dist[num].min()),'font_size':size})
 for k,img in atlas.items():img.save(dest/(k+'.png'),optimize=False)
 data={'asset':{'version':'2.0','generator':'Laendra opaque landmark d20 original stone and inlay'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':theme+' d20','children':[]}],'meshes':[],'buffers':[{'byteLength':0}],'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071}],'materials':[],'extensionsUsed':['KHR_materials_clearcoat','KHR_materials_specular']}
 payload=bytearray()
 for k in ('basecolor','normal','metalrough','emissive'):
  bio=BytesIO();atlas[k].save(bio,format='PNG');raw=bio.getvalue();payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
  vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
  data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'});data['textures'].append({'source':len(data['images'])-1,'sampler':0})
 data['materials']=[
  {'name':theme+' | Opaque carved stone and inlay','alphaMode':'OPAQUE','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':2},'metallicFactor':1,'roughnessFactor':1},'normalTexture':{'index':1,'scale':1},'emissiveTexture':{'index':3},'emissiveFactor':[0,0,0],'extensions':{'KHR_materials_clearcoat':{'clearcoatFactor':.035,'clearcoatRoughnessFactor':.52},'KHR_materials_specular':{'specularFactor':.28}}},
  {'name':theme+' | narrow antique gold chamfer','alphaMode':'OPAQUE','pbrMetallicRoughness':{'baseColorFactor':[.38,.23,.078,1] if shire else [.49,.30,.072,1],'metallicFactor':.74,'roughnessFactor':.38}}]
 def mesh(name,p,n,idx,mat,uv=None):
  attrs={'POSITION':append_array(data,payload,np.asarray(p,dtype='<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,np.asarray(n,dtype='<f4'),'VEC3',34962)}
  if uv is not None:attrs['TEXCOORD_0']=append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)
  prim={'attributes':attrs,'indices':append_array(data,payload,np.asarray(idx,dtype='<u4').reshape(-1),'SCALAR',34963),'material':mat}
  mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]});ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)
 centers=v[faces].mean(1);normals=centers/np.linalg.norm(centers,axis=1)[:,None]
 inner=np.concatenate([c+(v[f]-c)*.979 for f,c in zip(faces,centers)])
 hull=ConvexHull(inner);p=[];n=[];uv=[];ip=[]
 for i,(f,c,no) in enumerate(zip(faces,centers,normals)):
  y=unit(v[f[0]]-c);x=np.cross(y,no);a=inner[i*3:(i+1)*3];order=[0,*sorted([1,2],key=lambda j:(a[j]-c)@x)]
  a=a[order];t=T.copy()
  if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]];t=t[[0,2,1]]
  offset=np.array([i%N*S,i//N*S]);ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3);uv.extend((t+offset)/np.array([S*N,S*ROWS]))
 mesh('Twenty opaque numbered stone faces',p,n,ip,0,uv)
 p=[];n=[];ip=[]
 for tri,eq in zip(hull.simplices,hull.equations):
  if len(set(tri//3))==1:continue
  a=inner[tri];no=eq[:3]
  if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
  ip.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
 mesh('Fine chamfered edge and corner facets',p,n,ip,1)
 data['buffers'][0]['byteLength']=len(payload)
 out=ROOT/'assets'/f'{theme}-d20-v090.glb';write(out,data,payload)
 (dest/'face-audit.json').write_text(json.dumps(checks,indent=2)+'\n')
 print(out,out.stat().st_size,'bytes',len(checks),'numbered faces',flush=True)
if __name__=='__main__':
 for theme in ['shire','lonely-mountain']:make(theme)
