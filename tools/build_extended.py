"""Original Laendra specialty dice, retaining the approved theme material/objects.
Build: python build_extended.py path/to/dice-so-nice-6.4.6.zip MODULE_ROOT [...]
Reads the supplied DSN shape definitions only to align new models with native
physics. No DSN source code is included in the model package.
"""
import sys, json, re, zipfile, math, copy
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import distance_transform_edt,gaussian_filter
from scipy.spatial import ConvexHull
from build_special import read,write,empty,mesh,mat_img,texture,STYLE
KINDS=['d3','d5','d7','d14','d16','d24','d30','d1000','d10000']
PHYSICAL={'d3':'d6','d5':'d10','d7':'d14','d14':'d14','d16':'d16','d24':'d24','d30':'d30','d1000':'d10','d10000':'d10'}
SOURCE={'d3':'d6','d5':'d10','d7':'d12','d14':'d20','d16':'d8','d24':'d4','d30':'d20','d1000':'d10','d10000':'d100'}
S=256
FONTDIR=Path('/usr/share/fonts/truetype/dejavu')
ACCENT={'khazad-dum':(203,108,41),'shire':(168,130,60),'lonely-mountain':(176,120,41),'rivendell':(179,193,183),'awakened':(73,137,112),'istan':(192,155,74),'kourna':(181,108,51),'vabbi':(195,159,77)}
def native(zipfile_path):
 with zipfile.ZipFile(zipfile_path) as z:
  d=json.loads(z.read('main.js.map'));src=next(s for n,s in zip(d['sources'],d['sourcesContent']) if n.endswith('/DiceModels.js'))
 text=src.split('export const DICE_SHAPE =')[1]
 ans={}
 for kind in ('d14','d16','d24','d30'):
  sec=text.split('"'+kind+'":',1)[1].split('rotationCombinations:',1)[0]
  v=np.asarray(json.loads(re.search(r'vertices\s*:\s*(\[.*?\])\s*,\s*faces',sec,re.S)[1]),float)
  v/=np.linalg.norm(v,axis=1,keepdims=True)
  f=json.loads(re.search(r'faces\s*:\s*(\[.*?\])\s*,\s*skipLastFaceIndex',sec,re.S)[1])
  vals=json.loads(re.search(r'faceValues\s*:\s*(\[.*?\])',sec,re.S)[1])
  ans[kind]={'vertices':v.tolist(),'faces':f,'faceValues':vals}
 return ans
def theme_of(p):return p.name.split('-df-special.glb')[0]
def label(kind,v):
 if kind in ('d3','d5','d7'):return str((v-1)%int(kind[1:])+1)
 if kind=='d1000':return f'{(v%10)*100:03d}'
 if kind=='d10000':return f'{(v%10)*1000:04d}'
 return str(v)
def unit(a):return a/np.linalg.norm(a)
def frame(v,face):
 pts=v[face];c=pts.mean(0);n=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
 if n@c<0:n=-n
 if len(face)==4 and np.ptp(np.linalg.norm(pts-c,axis=1))<1e-5:up=unit((pts[0]+pts[1])/2-c)
 else: up=unit(pts[np.argmax(np.linalg.norm(pts-c,axis=1))]-c)
 up=unit(up-n*(up@n));return c,n,np.cross(up,n),up
yy,xx=np.mgrid[:S,:S];xy=np.stack([xx,yy],-1)
def dist_poly(poly):
 c=poly.mean(0);dist=np.full((S,S),np.inf)
 for a,b in zip(poly,np.roll(poly,-1,axis=0)):
  u=unit(b-a);n=np.array([-u[1],u[0]])
  if (c-a)@n<0:n=-n
  dist=np.minimum(dist,(xy-a)@n)
 return dist
def fit_label(txt,poly,dist,theme,trans):
 center=poly.mean(0);font='DejaVuSans-Bold.ttf' if trans and theme!='one-ring' or theme=='khazad-dum' else 'DejaVuSerif.ttf'
 if theme=='one-ring':font='DejaVuSerif-Bold.ttf'
 # Maximize readable labels, keep sufficient blank space around borders.
 target=149 if len(txt)==1 else 127 if len(txt)==2 else 102 if len(txt)==3 else 84
 if trans:target=int(target*.91)
 for sz in range(target,22,-2):
  ft=ImageFont.truetype(str(FONTDIR/font),sz)
  x0,y0,x1,y1=ft.getbbox(txt)
  for dy in ([0,-8,8,-16,16] if not trans else [-10,0,-18,8]):
   x,y=center+[0,dy];im=Image.new('L',(S,S));d=ImageDraw.Draw(im);d.text((x-(x1-x0)/2-x0,y-(y1-y0)/2-y0),txt,font=ft,fill=255)
   if txt in ('6','9'):d.line((x-9,y+(y1-y0)/2+4,x+9,y+(y1-y0)/2+4),fill=255,width=3)
   m=np.asarray(im)>100
   if m.any() and dist[m].min()>12:return im,sz
 raise RuntimeError((theme,txt,poly.tolist()))
def get_src(root,theme,kind):
 matches=list((root/'assets').glob(f'{theme}-{kind}*.glb'))
 matches=[p for p in matches if re.fullmatch(re.escape(f'{theme}-{kind}')+r'(?:-v\d+)?\.glb',p.name)]
 assert len(matches)==1,(theme,kind,matches);return matches[0]
def source_maps(path):
 j,b=read(path);m=j['materials'][0];res={}
 for k in ('baseColorTexture','normalTexture','metallicRoughnessTexture','emissiveTexture'):
  a=mat_img(j,b,m,k)
  if a:
   im=a[1].convert('RGB');tile=im.width//3
   # The second Fate tile is the blank face. Crop interior only, to make
   # theme-specific stone and PBR grain conform to new triangular/kite faces.
   res[k]=im.crop((tile+int(.21*tile),int(.21*tile),tile+int(.79*tile),int(.79*tile))).resize((S,S),Image.Resampling.LANCZOS)
 return j,res
def strip_maps(m):
 m=copy.deepcopy(m)
 for key in ('normalTexture','emissiveTexture','occlusionTexture'):m.pop(key,None)
 p=m.get('pbrMetallicRoughness',{})
 for k in ('baseColorTexture','metallicRoughnessTexture'):p.pop(k,None)
 return m
def opaque_tile(poly,dist,lbl,theme,maps):
 a=np.asarray(lbl)>100;c=poly.mean(0);art=Image.new('L',(S,S));d=ImageDraw.Draw(art)
 # Original matching colors and narrow double filigree; botanical, geometric
 # or forge accents follow each theme's design language on the new polygons.
 inner=c+(poly-c)*.94;d.line([tuple(x) for x in list(inner)+[inner[0]]],fill=255,width=2,joint='curve')
 for x,y in zip(inner,np.roll(inner,-1,axis=0)):
  u=unit(y-x);n=unit(c-(x+y)/2);L=np.linalg.norm(y-x)
  for t in (.22,.78):
   p=x+(y-x)*t
   if theme in ('shire','rivendell'):
    q=p+n*7;r=p+u*6+n*10;s=p-u*3+n*11
    d.line([tuple(p),tuple(q),tuple(r),tuple(s),tuple(q)],fill=255,width=2)
   elif theme=='khazad-dum':
    d.line([tuple(p),tuple(p+n*5+u*3),tuple(p+n*3+u*7)],fill=255,width=2)
   else:
    q=p+n*5;d.polygon([tuple(q+u*4),tuple(q+n*4),tuple(q-u*4),tuple(q-n*4)],fill=255)
 am=np.asarray(art)>100;am &= (dist>1)&(distance_transform_edt(~a)>5)
 seat=(distance_transform_edt(~a)<=2)&~a
 col=STYLE[theme];accent=ACCENT[theme]
 im=maps['baseColorTexture'].copy()
 im.paste((12,16,16) if theme!='rivendell' else (84,119,116),mask=Image.fromarray(np.uint8(seat*255)))
 im.paste(accent,mask=Image.fromarray(np.uint8(am*255)));im.paste(col,mask=lbl)
 h=gaussian_filter(a.astype(float)*.8+am.astype(float)*.45,1);dy,dx=np.gradient(h)
 nn=np.stack([-dx*2.8,-dy*2.8,np.ones_like(h)],-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
 normal=maps.get('normalTexture',Image.new('RGB',(S,S),(128,128,255))).copy()
 normal.paste(Image.fromarray(np.uint8((nn*.5+.5)*255)),mask=Image.fromarray(np.uint8(np.clip(gaussian_filter((a|am).astype(float),1.1)*255,0,255))))
 mr=maps.get('metallicRoughnessTexture',Image.new('RGB',(S,S),(255,130,0))).copy()
 mr.paste((255,95,180),mask=Image.fromarray(np.uint8(am*255)));mr.paste((255,112,145 if theme not in ('shire','rivendell') else 0),mask=lbl)
 em=maps.get('emissiveTexture',Image.new('RGB',(S,S))).copy();em.paste((0,0,0),mask=lbl)
 if theme=='khazad-dum':em.paste((85,29,3),mask=Image.fromarray(np.uint8(am*255)))
 return {'baseColorTexture':im,'normalTexture':normal,'metallicRoughnessTexture':mr,'emissiveTexture':em}
def trans_tile(poly,dist,lbl,theme):
 im=Image.new('RGBA',(S,S));d=ImageDraw.Draw(im);a=np.asarray(lbl)>90
 if theme=='one-ring':
  # Slim perimeter and gold inlay around each face, like the approved ring frame.
  c=poly.mean(0);border=c+(poly-c)*.96;pts=[tuple(x) for x in list(border)+[border[0]]]
  d.line(pts,fill=(23,19,15,255),width=6,joint='curve');d.line(pts,fill=(176,112,38,255),width=2,joint='curve')
 col=(242,187,72) if theme in ('one-ring','event-horizon','molten-exoplanet') else (235,247,255)
 outline=(distance_transform_edt(~a)<=2.2)&~a
 im.paste((8,12,16,255),mask=Image.fromarray(np.uint8(outline*255)));im.paste((*col,255),mask=lbl)
 return im
def active_points(j,b,i):
 node=j['nodes'][i];assert not any(k in node for k in ('matrix','rotation','translation','scale')),node
 for prim in j['meshes'][node['mesh']]['primitives']:
  a=j['accessors'][prim['attributes']['POSITION']];bv=j['bufferViews'][a['bufferView']]
  yield np.frombuffer(b,dtype='<f4',count=a['count']*3,offset=bv.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
def compact_texture(j,b,im,k):
 # Indexed PNG keeps multi-face texture atlases small while retaining PBR maps.
 if im.mode=='RGB':im=im.quantize(colors=176,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
 return texture(j,b,im,k)
def generate(job):
 root,theme,kind,sh=job;root=Path(root);v=np.array(sh['vertices'])*100*(.9 if PHYSICAL[kind] in ('d6','d10') else 1)
 faces=sh['faces'];vals=sh['faceValues'];center=np.array([v[f].mean(0) for f in faces])
 trans=theme=='one-ring' or 'universe' in root.name
 factor=.982 if trans and theme!='one-ring' else .958 if theme not in ('one-ring','shire','lonely-mountain') else .976
 inner=np.concatenate([c+(v[f]-c)*factor for c,f in zip(center,faces)])
 offsets=np.r_[0,np.cumsum([len(f) for f in faces])];owner=np.repeat(np.arange(len(faces)),[len(f) for f in faces]);hull=ConvexHull(inner)
 if trans:
  src=get_src(root,theme,'d6' if theme=='one-ring' else SOURCE[kind]);j,b=read(src)
  keep=[i for i in j['nodes'][0]['children'] if not any(t in j['nodes'][i]['name'].lower() for t in ['numeral','scoring','crystal','bevel','face frame','face inlay'])]
  eq=ConvexHull(v).equations;maximum=max(float(np.max((p@eq[:,:3].T)/(-eq[:,3]))) for i in keep for p in active_points(j,b,i))
  scl=min(1.25,.9/maximum)
  for i in keep:j['nodes'][i]['scale']=[scl]*3
  j['nodes'][0]['children']=keep
  glass=next(i for i,m in enumerate(j['materials']) if m.get('name','') in ('Optical crystal shell','Clear faceted smoky optical crystal'))
  edge=next(i for i,m in enumerate(j['materials']) if ('Crystal bevel highlights' in m.get('name','') or 'polished smoky obsidian frame' in m.get('name','')))
  m={'name':'Specialty front-facing scoring numerals','pbrMetallicRoughness':{'metallicFactor':.12,'roughnessFactor':.38},'alphaMode':'MASK','alphaCutoff':.5}
  mat=len(j['materials']);j['materials'].append(m)
 else:
  old,maps=source_maps(root/'assets'/f'{theme}-df-special.glb');j=empty();b=bytearray()
  m=strip_maps(old['materials'][0]);ed=strip_maps(old['materials'][1])
  if theme=='khazad-dum':ed['pbrMetallicRoughness']['baseColorFactor']=[.58,.61,.65,1]
  j['materials']=[m,ed];mat=0;edge=1
 cols=math.ceil(math.sqrt(len(faces)));rows=math.ceil(len(faces)/cols)
 atlas={'baseColorTexture':Image.new('RGBA',(cols*S,rows*S))} if trans else {k:Image.new('RGB',(cols*S,rows*S)) for k in ['baseColorTexture','normalTexture','metallicRoughnessTexture','emissiveTexture']}
 pp=[];nn=[];uv=[];ix=[];audit=[]
 for i,f in enumerate(faces):
  c,n,right,up=frame(v,f);p=inner[offsets[i]:offsets[i+1]]
  # Preserve native scoring normals; projected coordinates authored from the actual collider face.
  q=np.column_stack([(p-c)@right,-(p-c)@up]);lo=q.min(0);hi=q.max(0);poly=(q-(lo+hi)/2)*(S-22)/max(hi-lo)+S/2
  dist=dist_poly(poly);txt=label(kind,vals[i]);lm,fs=fit_label(txt,poly,dist,theme,trans)
  tiles={'baseColorTexture':trans_tile(poly,dist,lm,theme)} if trans else opaque_tile(poly,dist,lm,theme,maps)
  off=np.array([i%cols*S,i//cols*S])
  for k,img in tiles.items():atlas[k].paste(img,tuple(off))
  start=len(pp);pp.extend(p);nn.extend([n]*len(f));uv.extend((poly+off)/[cols*S,rows*S])
  for k in range(1,len(f)-1):
   tri=[0,k,k+1]
   if np.cross(p[k]-p[0],p[k+1]-p[0])@n<0:tri=[0,k+1,k]
   ix.extend(start+t for t in tri)
  audit.append({'shapeValue':vals[i],'label':txt,'fontPx':fs,'face':f,'normal':n.tolist(),'uvPolygon':poly.tolist(),'vertexStart':start,'vertexCount':len(f)})
 for k,im in atlas.items():
  dest=m['pbrMetallicRoughness'] if k in ('baseColorTexture','metallicRoughnessTexture') else m
  dest[k]={'index':compact_texture(j,b,im,k)}
 if trans:mesh(j,b,'New optical crystal faces',np.array(pp)*.995,nn,None,ix,glass)
 mesh(j,b,'Specialty scoring faces',pp,nn,uv,ix,mat)
 ep=[];en=[];ei=[]
 for tri,eq in zip(hull.simplices,hull.equations):
  if len(set(owner[tri]))==1:continue
  a=inner[tri];n=eq[:3]
  if np.cross(a[1]-a[0],a[2]-a[0])@n<0:a=a[[0,2,1]]
  ei.extend(range(len(ep),len(ep)+3));ep.extend(a*.995 if trans else a);en.extend([n]*3)
 mesh(j,b,'Specialty beveled edge facets',ep,en,None,ei,edge)
 j['nodes'][0]['name']=f'{theme} {kind}';j['nodes'][0].setdefault('extras',{})['laendraScoring']={'type':kind,'physicalShape':PHYSICAL[kind],'faces':audit,'atlas':[cols,rows],'tileSize':S}
 p=root/'assets'/f'{theme}-{kind}-extended.glb';write(p,j,b)
 return theme,kind,p.stat().st_size
def main():
 n=native(sys.argv[1]);jobs=[]
 for r in map(Path,sys.argv[2:]):
  f=r/'scripts'/('collection-shapes.mjs' if 'middle-earth' in r.name else 'colliders.mjs')
  sh=json.loads(f.read_text().split('=',1)[1].strip().removesuffix(';'))
  for theme in sorted(theme_of(p) for p in (r/'assets').glob('*-df-special.glb')):
   for k in KINDS:
    if not (r/'assets'/f'{theme}-{k}-extended.glb').exists():jobs.append((str(r),theme,k,sh.get(PHYSICAL[k],n.get(PHYSICAL[k]))))
 with ProcessPoolExecutor(max_workers=4) as pool:
  for theme,kind,size in pool.map(generate,jobs):print(theme,kind,size,flush=True)
if __name__=='__main__':main()
