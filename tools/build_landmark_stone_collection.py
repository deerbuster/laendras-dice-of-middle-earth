"""Complete approved opaque landmark dice. D20s untouched; d8 exact downsampled face
art, other shapes receive new shape-fitted botanical and mountain engravings.
Requires Pillow, NumPy, SciPy and the d20 source assets.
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
from build_landmark_stone import line,leaf,curve,acorn,house,mountain,unit,mix,clip,font_path

S=512; yy,xx=np.mgrid[:S,:S]; xy=np.stack([xx,yy],-1)
shapes=json.loads((ROOT/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
d20shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
scale={'d4':1.2,'d6':.9,'d8':1,'d10':.9,'d100':.9,'d12':.9}
maps=('basecolor','normal','metalrough','emissive','height')
def mask():return Image.new('L',(S,S))
def signed_dist(poly):
 c=poly.mean(0);result=np.full((S,S),np.inf)
 for a,b in zip(poly,np.roll(poly,-1,axis=0)):
  d=unit(b-a);n=np.array([-d[1],d[0]])
  if (c-a)@n<0:n=-n
  result=np.minimum(result,(xy-a)@n)
 return result
def get_shape(kind):
 if kind=='d4':
  v=np.array([[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]],float)/np.sqrt(3)
  f=[[1,0,2],[0,1,3],[0,3,2],[1,2,3]];vals=[2,4,3,1]
 else:
  d=shapes['d10' if kind=='d100' else kind];v=np.array(d['vertices']);f=d['faces'];vals=d['faceValues']
 return v*100*scale[kind],f,vals
def frame(v,f):
 pts=v[f];c=pts.mean(0);n=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
 if n@c<0:n=-n
 if len(f)==4 and np.ptp(np.linalg.norm(pts-c,axis=1))<1e-6:up=unit((pts[0]+pts[1])/2-c)
 elif len(f)==4:up=unit(pts[np.argmax(np.linalg.norm(pts-c,axis=1))]-c)
 else:up=unit(pts[0]-c)
 return c,n,np.cross(up,n),up
def draw_number(label,center,up,target,dist,clearance):
 for size in range(target,45,-3):
  font=ImageFont.truetype(font_path,size);b=font.getbbox(label);w=b[2]-b[0];h=b[3]-b[1]
  im=mask();d=ImageDraw.Draw(im);x,y=center
  d.text((x-w/2-b[0],y-h/2-b[1]),label,font=font,fill=255)
  if label in ('6','9'):d.line([(x-w*.22,y+h/2+8),(x+w*.22,y+h/2+8)],fill=255,width=4)
  angle=math.degrees(math.atan2(-up[0],-up[1]))
  if abs(angle)>1e-6:im=im.rotate(angle,resample=Image.Resampling.BICUBIC,center=tuple(center))
  num=np.asarray(im)>127
  if num.any() and dist[num].min()>clearance:return num,size
 raise RuntimeError((label,center,target))
def motif(shire,big):
 im=Image.new('L',(640,640));d=ImageDraw.Draw(im)
 if shire:house(d)
 else:mountain(d,big)
 return im.crop(im.getbbox())
def add_motif(art,im,center,w,h):
 a=im.copy();a.thumbnail((int(w),int(h)),Image.Resampling.LANCZOS)
 art.paste(a,(round(center[0]-a.width/2),round(center[1]-a.height/2)),a)
def closed_path(d,q,w=3):line(d,np.vstack([q,q[0]]),w)
def face_maps(theme,kind,poly,face,vals,idx,faces,rng,source_maps,source_audit):
 shire=theme=='shire';c=poly.mean(0);dist=signed_dist(poly);val=vals[idx]
 if kind=='d8':
  j=d20shape['faceValues'].index(val)
  result={k:im.crop((j%5*640,j//5*640,(j%5+1)*640,(j//5+1)*640)).resize((S,S),Image.Resampling.LANCZOS) for k,im in source_maps.items()}
  return result,[{'label':str(val),**source_audit[j]}]
 art=mask();d=ImageDraw.Draw(art);num=np.zeros((S,S),bool);labels=[]
 if kind=='d4':
  vm={next(j for j in range(4) if j not in ff):v for ff,v in zip(faces,vals)}
  for j,v in enumerate(face):
   up=unit(poly[j]-c);center=c+(poly[j]-c)*.52
   m,h=draw_number(str(vm[v]),center,up,161,dist,18);assert not (num&m).any()
   num|=m;labels.append({'label':str(vm[v]),'vertex':v,'font_px':h,'minimum_edge_px':float(dist[m].min())})
  add_motif(art,motif(shire,True),c+[0,6],94,48)
 else:
  label=f'{(val%10)*10:02d}' if kind=='d100' else str(val%10) if kind=='d10' else str(val)
  target={'d6':280,'d10':244,'d100':204,'d12':241}[kind]
  # put some breathing room beneath the glyphs; preserve central readability.
  featured=val==max(vals)
  dy=-15 if featured else 2
  center=c+np.array([0,dy]);num,h=draw_number(label,center,np.array([0.,-1.]),target,dist,23)
  labels.append({'label':label,'font_px':h,'minimum_edge_px':float(dist[num].min())})
  if featured or not shire:
   lower=max(np.where(num)[0])+9
   # Find widest portion beneath the numeral fully inside the inset face.
   avail=max(0,poly[:,1].max()-lower-12)
   if avail>=25:
    h0=min(84 if featured else 44,avail)
    midy=lower+h0/2+4
    row=dist[min(S-1,int(midy))]
    safe=np.where(row>15)[0]
    if len(safe):
     width=min(212 if featured else 148,safe[-1]-safe[0]-8)
     if width>40:add_motif(art,motif(shire,featured),(c[0],midy),width,h0)
  if shire and not featured:
   # paired wheat tufts, clear from numeral by the final distance mask.
   for sign in [-1,1]:
    base=c+np.array([sign*48,111]);tip=base+np.array([sign*25,-59])
    line(d,curve(base,base+[sign*5,-20],tip+[0,12],tip),3)
    for j in range(4):
     p=base+(tip-base)*(.35+j*.15)
     leaf(d,p,p+[sign*13,-13],4);leaf(d,p,p+[-sign*10,-14],4)
 # Thin border plus botanical stems or restrained geometric corner diamonds.
 inner=c+(poly-c)*.966;closed_path(d,inner,3)
 for k,(a,b) in enumerate(zip(poly,np.roll(poly,-1,axis=0))):
  L=np.linalg.norm(b-a);u=unit(b-a);n=np.array([-u[1],u[0]])
  if (c-(a+b)/2)@n<0:n=-n
  depth=min(1,L/410)
  def p(t,h):return a+u*L*t+n*h*depth
  if shire:
   line(d,curve(p(.12,21),p(.30,55),p(.65,12),p(.87,24)),3)
   for j,t in enumerate([.20,.36,.55,.72]):
    leaf(d,p(t,28),p(t+(.102 if j%2 else -.10),48 if j%2 else 12),11*depth,oak=(idx+k+j)%2==0)
   if (idx+k)%3==0:acorn(d,*p(.35,46),6*depth)
  else:
   point=a+unit(c-a)*24;dr=unit(c-a);side=np.array([-dr[1],dr[0]])
   line(d,[point,point+dr*9+side*7,point+dr*18,point+dr*9-side*7,point],2)
 nm=distance_transform_edt(~num);metal=(np.asarray(art)>90)&(nm>9)&(dist>3)
 def noise(sig):
  a=gaussian_filter(rng.normal(size=(S,S)),sig);return a/(a.std()+1e-8)
 broad=noise(29);mid=noise(8);fine=noise(1.1);grain=noise(.45)
 angle=rng.uniform(-1.2,1.2);u=xx*np.cos(angle)+yy*np.sin(angle);w=-xx*np.sin(angle)+yy*np.cos(angle)
 field=u*.029+w*.011+noise(34)*.72+noise(13)*.18+noise(4)*.055
 veins=np.exp(-np.abs(np.sin(field))*25)*clip(.35+noise(9)*.34)
 veins=np.maximum(veins,np.exp(-np.abs(np.sin(field*.61+noise(19)*.27+.51))*42)*clip(.14+noise(6)*.27))
 seam=np.exp(-np.abs(np.sin(field+.11))*9)*clip(.45+mid*.24)
 q=clip(.46+broad*.17+mid*.13+fine*.045)
 if shire:
  base=mix([26,38,14],[102,111,51],q);base=mix(base,[128,90,33],clip(seam*.76));base=mix(base,[156,112,46],veins*.65)
  metalcol=np.array([193,154,80]);numcol=np.array([239,219,170])
 else:
  base=mix([18,19,21],[69,68,65],q);base=mix(base,[118,88,39],seam*.32);base=mix(base,[176,122,42],veins*.82)
  metalcol=np.array([204,150,54]);numcol=np.array([235,176,66])
 base+=fine[...,None]*2.7+grain[...,None]*2.8
 fleck=clip((noise(.85)-1)*.18)*clip(.5+mid*.2)
 base+=fleck[...,None]*(np.array([29,31,13]) if shire else np.array([51,48,40]))
 seat=(nm<=3.2)&~num;artseat=(distance_transform_edt(~metal)<1.8)&~metal
 base=mix(base,[13,17,9] if shire else [14,13,12],(seat|artseat)*.8)
 base=mix(base,metalcol+(fine*4+grain*2)[...,None],metal*1.)
 base=mix(base,numcol+(fine*2.5)[...,None],num*1.)
 def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
 h=(q-.5)*.07+fine*.006+veins*.035+bevel(metal,2)*.41-bevel(artseat,2)*.10+bevel(num,4)*.81-seat*.17
 h=gaussian_filter(h,.65);dy,dx=np.gradient(h);normal=np.stack([-dx*2.4,-dy*2.4,np.ones_like(h)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
 mr=np.empty((S,S,3));mr[...,0]=255;mr[...,1]=np.clip((123 if shire else 137)+fine*5-q*15,80,160);mr[...,2]=0
 mr[metal]=[255,100,176];mr[num]=[255,116,8] if shire else [255,93,173]
 em=np.zeros_like(base)
 arrays={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+.2)/1.25*255)[...,None],3,axis=2)}
 return {k:Image.fromarray(np.uint8(np.clip(a,0,255))) for k,a in arrays.items()},labels
def embed(data,payload,k,raw):
 payload.extend(b'\0'*(-len(payload)%4));off=len(payload);payload.extend(raw)
 vi=len(data['bufferViews']);data['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(raw)})
 i=len(data['images']);data['images'].append({'name':k,'bufferView':vi,'mimeType':'image/png'});data['textures'].append({'source':i,'sampler':0})
def mesh(data,payload,name,p,n,indices,mat,uv=None):
 attrs={'POSITION':append_array(data,payload,np.asarray(p,dtype='<f4'),'VEC3',34962),'NORMAL':append_array(data,payload,np.asarray(n,dtype='<f4'),'VEC3',34962)}
 if uv is not None:attrs['TEXCOORD_0']=append_array(data,payload,np.asarray(uv,dtype='<f4'),'VEC2',34962)
 prim={'attributes':attrs,'indices':append_array(data,payload,np.asarray(indices,dtype='<u4').reshape(-1),'SCALAR',34963),'material':mat}
 mi=len(data['meshes']);data['meshes'].append({'name':name,'primitives':[prim]});ni=len(data['nodes']);data['nodes'].append({'name':name,'mesh':mi});data['nodes'][0]['children'].append(ni)
def build(theme,kind):
 rng=np.random.default_rng((9631 if theme=='shire' else 1267)+list(scale).index(kind)*31)
 source,_=read(ROOT/'assets'/f'{theme}-d20-v090.glb')
 src=ROOT/'assets'/f'{theme}-stone-source';outdir=src/'collection';outdir.mkdir(exist_ok=True)
 source_maps={k:Image.open(src/(k+'.png')).convert('RGB') for k in maps}
 source_audit=json.loads((src/'face-audit.json').read_text())
 v,f,vals=get_shape(kind);centers=np.array([v[ff].mean(0) for ff in f])
 inner=np.concatenate([c+(v[ff]-c)*.979 for ff,c in zip(f,centers)])
 offsets=np.r_[0,np.cumsum([len(ff) for ff in f])];hull=ConvexHull(inner);owner=np.repeat(np.arange(len(f)),[len(ff) for ff in f])
 cols=math.ceil(math.sqrt(len(f)));rows=math.ceil(len(f)/cols)
 atlas={k:Image.new('RGB',(cols*S,rows*S)) for k in maps}
 p=[];n=[];uv=[];ix=[];audit=[]
 for i,face in enumerate(f):
  c,no,right,up=frame(v,face);a=inner[offsets[i]:offsets[i+1]];q=np.column_stack([(a-c)@right,-(a-c)@up])
  if kind=='d8':
   tpl=np.array([[320,37.5],[20,557.5],[620,557.5]],float)*S/640
   order=[0,*sorted([1,2],key=lambda j:q[j,0])];poly=np.empty((3,2));poly[order]=tpl
  else:
   low=q.min(0);high=q.max(0);poly=(q-(low+high)/2)*(S-48)/max(high-low)+S/2
  tiles,labels=face_maps(theme,kind,poly,face,vals,i,f,rng,source_maps,source_audit)
  off=np.array([i%cols*S,i//cols*S]);uvs=(poly+off)/np.array([cols*S,rows*S])
  for k,im in tiles.items():atlas[k].paste(im,tuple(off))
  audit.append({'face':i,'value':vals[i],'labels':labels,'polygon':poly.round(3).tolist()})
  start=len(p);p.extend(a);n.extend([no]*len(face));uv.extend(uvs)
  for j in range(1,len(face)-1):
   ids=[0,j,j+1] if np.cross(a[j]-a[0],a[j+1]-a[0])@no>=0 else [0,j+1,j]
   ix.extend(start+t for t in ids)
 data={'asset':{'version':'2.0','generator':'Laendra opaque landmark collection from approved D20'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':theme+' '+kind,'children':[]}],'meshes':[],'buffers':[{'byteLength':0}],'bufferViews':[],'accessors':[],'images':[],'textures':[],'samplers':copy.deepcopy(source['samplers']),'materials':copy.deepcopy(source['materials']),'extensionsUsed':source['extensionsUsed'][:]}
 payload=bytearray()
 for k in maps:
  if k=='height':atlas[k].save(outdir/f'{kind}-height.png');continue
  bio=BytesIO();atlas[k].save(bio,format='PNG');embed(data,payload,k,bio.getvalue())
 mesh(data,payload,'Numbered opaque stone faces',p,n,ix,0,uv)
 p=[];n=[];ix=[]
 for tri,eq in zip(hull.simplices,hull.equations):
  if len(set(owner[tri]))==1:continue
  a=inner[tri];no=eq[:3]
  if np.cross(a[1]-a[0],a[2]-a[0])@no<0:a=a[[0,2,1]]
  ix.extend(range(len(p),len(p)+3));p.extend(a);n.extend([no]*3)
 mesh(data,payload,'Fine chamfered edge and corner facets',p,n,ix,1)
 data['buffers'][0]['byteLength']=len(payload);dest=ROOT/'assets'/f'{theme}-{kind}-v090.glb';write(dest,data,payload)
 print(theme,kind,len(f),'faces',dest.stat().st_size,flush=True)
 return {'faceValues':vals,'baseScale':scale[kind],'atlas':[cols,rows],'faces':audit}
if __name__=='__main__':
 from concurrent.futures import ProcessPoolExecutor
 jobs=[(t,k) for t in ['shire','lonely-mountain'] for k in scale]
 with ProcessPoolExecutor(max_workers=3) as pool:
  fut=[pool.submit(build,*j) for j in jobs]
  result={}
  for (t,k),f in zip(jobs,fut):result.setdefault(t,{})[k]=f.result()
 (ROOT/'tools/landmark-stone-collection-audit.json').write_text(json.dumps(result,indent=2)+'\n')
