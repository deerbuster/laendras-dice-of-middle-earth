"""Expand an existing Laendra collection using its original d6 GLB as the source.
Usage: python build_special.py MODULE_ROOT. Requires numpy, scipy, Pillow.
Native DSN 6.4.6 cylinder: +Y is shape value 1, -Y is value 2.
GLB coin authoring axis must be Z; DicePreset.loadModel rotates +90 degrees around X.
Fate: 1/4 = minus, 2/5 = blank, 3/6 = plus.
"""
import sys, copy, json, struct, io, math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import distance_transform_edt,gaussian_filter,binary_dilation
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
ORDER=[3,2,6,1,5,4]
FATE={1:'−',2:'',3:'+',4:'−',5:'',6:'+'}
STYLE={'one-ring':(242,187,72),'khazad-dum':(203,205,209),'rivendell':(25,56,63),'shire':(239,219,170),'lonely-mountain':(235,176,66),'awakened':(242,214,145),'istan':(244,209,135),'kourna':(244,202,134),'vabbi':(244,208,134)}
def read(p):
 b=p.read_bytes();n=struct.unpack_from('<I',b,12)[0];return json.loads(b[20:20+n]),bytearray(b[28+n:])
def write(p,j,b):
 j['buffers'][0]['byteLength']=len(b);a=json.dumps(j,separators=(',',':')).encode();a+=b' '*(-len(a)%4);b+=b'\0'*(-len(b)%4)
 p.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(a)+8+len(b))+struct.pack('<I4s',len(a),b'JSON')+a+struct.pack('<I4s',len(b),b'BIN\0')+b)
def view(j,b,raw,target=None):
 b.extend(b'\0'*(-len(b)%4));i=len(j['bufferViews']);v={'buffer':0,'byteOffset':len(b),'byteLength':len(raw)}
 if target:v['target']=target
 j['bufferViews'].append(v);b.extend(raw);return i
def arr(j,b,a,typ='VEC3',idx=False):
 a=np.asarray(a,dtype='<u4' if idx else '<f4');v=view(j,b,a.tobytes(),34963 if idx else 34962)
 d={'bufferView':v,'componentType':5125 if idx else 5126,'count':len(a),'type':typ,'min':a.min(axis=0).reshape(-1).tolist(),'max':a.max(axis=0).reshape(-1).tolist()};j['accessors'].append(d);return len(j['accessors'])-1
def image(j,b,i):
 v=j['bufferViews'][j['images'][i]['bufferView']];o=v.get('byteOffset',0);return Image.open(io.BytesIO(b[o:o+v['byteLength']])).copy()
def replace_image(j,b,i,img):
 f=io.BytesIO();img.save(f,format='PNG',compress_level=3);j['images'][i]['bufferView']=view(j,b,f.getvalue())
def texture(j,b,img,name):
 j.setdefault('images',[]);j.setdefault('textures',[]);f=io.BytesIO();img.save(f,format='PNG',compress_level=3);i=len(j['images']);j['images'].append({'name':name,'bufferView':view(j,b,f.getvalue()),'mimeType':'image/png'});t=len(j['textures']);j['textures'].append({'source':i});return t
def mat_img(j,b,m,key):
 block=m.get('pbrMetallicRoughness',{}) if key in ['baseColorTexture','metallicRoughnessTexture'] else m
 if key not in block:return None
 i=j['textures'][block[key]['index']]['source'];return i,image(j,b,i)
def mesh(j,b,name,p,n,uv,ix,mat,face=False):
 attrs={'POSITION':arr(j,b,p),'NORMAL':arr(j,b,n)}
 if uv is not None:attrs['TEXCOORD_0']=arr(j,b,uv,'VEC2')
 if face:attrs['_FACE_NORMAL']=arr(j,b,n)
 j['meshes'].append({'name':name,'primitives':[{'attributes':attrs,'indices':arr(j,b,np.asarray(ix).reshape(-1),'SCALAR',True),'material':mat}]})
 j['nodes'].append({'name':name,'mesh':len(j['meshes'])-1});j['nodes'][0]['children'].append(len(j['nodes'])-1)
def glyph(im,txt,xy,size,col):
 if not txt:return
 d=ImageDraw.Draw(im);f=ImageFont.truetype(FONT,int(size));d.text(xy,txt,font=f,anchor='mm',fill=col,stroke_width=0)
def labelmask(img,theme):
 a=np.asarray(img.convert('RGB'),dtype=float);S=a.shape[0];y,x=np.mgrid[:S,:S]
 center=(abs(x/S-.5)<.30)&(abs(y/S-.5)<.34)
 r,g,b=a.transpose(2,0,1)
 if theme=='rivendell':m=(r<140)&(g<172)&(b<180)
 elif theme=='khazad-dum':m=(r>105)&(g>105)&(b>105)&(abs(r-b)<36)
 else:m=(r>153)&(g>106)&(r>g*.97)&(r>b*1.12)
 m &= center
 return binary_dilation(m,iterations=max(4,S//65))
def clean(a,mask):
 a=np.asarray(a);dist,indices=distance_transform_edt(mask,return_indices=True);nearest=a[tuple(indices)]
 if a.ndim==3:blend=gaussian_filter(mask.astype(float),1.4)[...,None];blur=gaussian_filter(nearest.astype(float),(2,2,0))
 else:blend=gaussian_filter(mask.astype(float),1.4);blur=gaussian_filter(nearest.astype(float),2)
 return np.uint8(np.clip(a*(1-blend)+blur*blend,0,255))
def edit_opaque(j,b,theme):
 m=j['materials'][0];base=mat_img(j,b,m,'baseColorTexture')[1];S=base.width//3
 masks=[]
 for k in range(6):
  tile=base.crop((k%3*S,k//3*S,(k%3+1)*S,(k//3+1)*S));masks.append(labelmask(tile,theme))
 blank={}
 if theme=="rivendell":
  from special_rivendell import regenerate
  generated=regenerate(ORDER)
 else:generated=None
 for key in ['baseColorTexture','normalTexture','metallicRoughnessTexture','emissiveTexture']:
  res=mat_img(j,b,m,key)
  if res is None:continue
  i,img=res;out=img.copy()
  for k,v in enumerate(ORDER):
   x,y=k%3*S,k//3*S;tile=img.crop((x,y,x+S,y+S))
   tile=Image.fromarray(clean(tile,masks[k]))
   if v==2:blank[key]=tile.copy()
   if generated:
    tile=generated[k][{"baseColorTexture":"basecolor","normalTexture":"normal","metallicRoughnessTexture":"metalrough","emissiveTexture":"emissive"}[key]]
    if v==2:blank[key]=tile.copy()
    out.paste(tile,(x,y));continue
   mask=Image.new('L',(S,S));glyph(mask,FATE[v],(S/2,S*.49),S*.56,255)
   if key=='baseColorTexture':
    dark=Image.new('L',(S,S));glyph(dark,FATE[v],(S/2,S*.49+1),S*.56,255)
    tile.paste((13,17,19),mask=dark.filter(__import__('PIL.ImageFilter',fromlist=['MaxFilter']).MaxFilter(5)))
    tile.paste(STYLE[theme],mask=mask)
   elif key=='normalTexture':
    # beveled glyph height gradient; preserve actual surface normal detail outside
    h=gaussian_filter(np.asarray(mask,dtype=float)/255,1.4);dy,dx=np.gradient(h)
    arrn=np.stack([-dx*2.5,-dy*2.5,np.ones_like(h)],-1);arrn/=np.linalg.norm(arrn,axis=-1,keepdims=True)
    tile.paste(Image.fromarray(np.uint8((arrn*.5+.5)*255)),mask=Image.fromarray(np.uint8(gaussian_filter(np.asarray(mask,dtype=float),1.5))))
   elif key=='metallicRoughnessTexture':tile.paste((255,102,165 if theme!='rivendell' else 25),mask=mask)
   out.paste(tile,(x,y))
  replace_image(j,b,i,out)
 return blank
def transparent_fate(j,b,theme):
 if theme=='one-ring':
  # retain all original ring and crystal geometry; replace only scoring meshes.
  j['nodes'][0]['children']=[i for i in j['nodes'][0]['children'] if not ('numeral' in j['nodes'][i]['name'].lower())]
  # use planar gold glyphs with explicit face-normal attribute for existing masking hook.
  for v,normal in zip(ORDER,[(0,0,-1),(0,-1,0),(1,0,0),(-1,0,0),(0,1,0),(0,0,1)]):
   label=FATE[v]
   if not label:continue
   no=np.array(normal,float);up=np.array([0,1,0]) if abs(no[1])<.5 else np.array([0,0,1]);right=np.cross(up,no)
   for mat,dist,w in [(5,52.15,5.6),(0,52.7,4.4)]:
    p=[];n=[];ix=[]
    for u,z in [(16,w)]+([(w,16)] if label=='+' else []):
     q=len(p);p.extend([no*dist+right*a+up*c for a,c in [(-u,-z),(u,-z),(u,z),(-u,z)]]);n.extend([no]*4);ix.extend([q,q+1,q+2,q,q+2,q+3])
    mesh(j,b,'Fate '+label+' face '+str(v),p,n,None,ix,mat,True)
 else:
  m=next(m for m in j['materials'] if m.get('name')=='Scoring numerals')
  i,img=mat_img(j,b,m,'baseColorTexture');S=img.width//3;out=Image.new('RGBA',img.size)
  a=np.asarray(img);valid=a[(a[:,:,3]>200)&(a[:,:,0]>150)];col=tuple(np.median(valid,axis=0).astype(int)) if len(valid) else (230,230,230,255)
  for k,v in enumerate(ORDER):
   x,y=k%3*S,k//3*S;d=Image.new('RGBA',(S,S));mask=Image.new('L',(S,S));glyph(mask,FATE[v],(S/2,S*.26),S*.45,255)
   outline=Image.fromarray(np.uint8(binary_dilation(np.asarray(mask)>0,iterations=3)*255));d.paste((7,11,15,255),mask=outline);d.paste(col,mask=mask);out.paste(d,(x,y))
  replace_image(j,b,i,out)
def empty():
 return {'asset':{'version':'2.0','generator':'Laendra special dice'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':'Medallion','children':[]}],'meshes':[],'accessors':[],'bufferViews':[],'buffers':[{'byteLength':0}],'materials':[],'textures':[],'images':[]}
def cap(j,b,mat,y,sign,R=86):
 p=[[0,y,0]];n=[[0,sign,0]];uv=[[.5,.5]]
 for i in range(128):
  a=2*math.pi*i/128; x,z=R*math.cos(a),R*math.sin(a);p.append([x,y,z]);n.append([0,sign,0]);uv.append([.5+x/(2*R),.5+sign*z/(2*R)])
 ix=[]
 for i in range(128):
  a,b0=i+1,(i+1)%128+1;ix.extend([0,b0,a] if sign>0 else [0,a,b0])
 mesh(j,b,'Scoring cap '+str(sign),p,n,uv,ix,mat)
def rim(j,b,col):
 m=len(j['materials']);j['materials'].append({'name':'Beveled medallion rim','pbrMetallicRoughness':{'baseColorFactor':[*[c/255 for c in col],1],'metallicFactor':.75,'roughnessFactor':.34}})
 p=[];n=[];ix=[];rings=[(86,-4.5),(89.5,-2.8),(89.5,2.8),(86,4.5)]
 for r,y in rings:
  for i in range(128):
   a=2*math.pi*i/128; p.append([r*math.cos(a),y,r*math.sin(a)]);normal=np.array([math.cos(a),(-.65 if y< -3 else .65 if y>3 else 0),math.sin(a)]);n.append(normal/np.linalg.norm(normal))
 for k in range(3):
  for i in range(128):
   a=k*128+i;c=k*128+(i+1)%128;ix.extend([a,a+128,c,c,a+128,c+128])
 mesh(j,b,'Machined beveled rim',p,n,None,ix,m)
def medallion(source,theme,kind,blank,transparent):
 j,b=read(source) if transparent else (empty(),bytearray())
 col=STYLE.get(theme,(226,232,238));gold=(171,119,47) if theme in STYLE and theme not in ['rivendell','khazad-dum'] else (132,152,165)
 if transparent:
  # Flatten the existing central object into a shallow medallion relief.
  # Original die meshes and ring geometry are never edited.
  children=[]
  for i in j['nodes'][0]['children']:
   name=j['nodes'][i]['name'].lower()
   if any(s in name for s in ['numeral','scoring','crystal','bevel','face frame','face inlay']):continue
   children.append(i)
  if not children:raise RuntimeError(theme)
  # scale bounds based on actual active vertices; transforms in source are identity.
  bounds=[]
  for i in children:
   mi=j['meshes'][j['nodes'][i]['mesh']]
   for prim in mi['primitives']:
    a=j['accessors'][prim['attributes']['POSITION']];bounds.extend([a['min'],a['max']])
  ext=np.max(np.abs(bounds),axis=0);s=min(1.55,72/max(ext[0],ext[2]));sy=3.0/max(ext[1],.01)
  for i in children:j['nodes'][i]['scale']=[s,sy,s]
  j['nodes'][0]['children']=children
  # translucent center, opaque symbols and outer border on a separate face layer
  shell=len(j['materials']);j['materials'].append({'name':'Clear medallion crystal','pbrMetallicRoughness':{'baseColorFactor':[.8,.87,.94,.035],'metallicFactor':0,'roughnessFactor':.22},'alphaMode':'BLEND','doubleSided':False})
  cap(j,b,shell,4.44,1);cap(j,b,shell,-4.44,-1)
 rim(j,b,gold)
 for sign,txt in [(1,'1' if kind=='d2' else 'T'),(-1,'2' if kind=='d2' else 'H')]:
  S=512;im=Image.new('RGBA',(S,S),(0,0,0,0)) if transparent else blank["baseColorTexture"].resize((S,S)).convert('RGBA')
  d=ImageDraw.Draw(im)
  if transparent:
   d.ellipse((6,6,S-6,S-6),outline=(*gold,255),width=12)
   d.ellipse((24,24,S-24,S-24),outline=(*col,255),width=3)
   for a in range(0,360,30):
    x=256+229*math.cos(math.radians(a));y=256+229*math.sin(math.radians(a));d.ellipse((x-3,y-3,x+3,y+3),fill=(*col,255))
   # Leave interior central feature unobstructed.
   xy=(256,110);size=146
  else:
   d.ellipse((10,10,S-10,S-10),outline=(*gold,255),width=14)
   d.ellipse((29,29,S-29,S-29),outline=(*col,255),width=3)
   xy=(256,256);size=285 if kind=='d2' else 234
   if kind=='dc':
    for a in range(0,360,30):
     x=256+209*math.cos(math.radians(a));y=256+209*math.sin(math.radians(a));d.ellipse((x-5,y-5,x+5,y+5),fill=(*gold,255))
  f=ImageFont.truetype(FONT,size);d.text(xy,txt,font=f,anchor='mm',fill=(*col,255),stroke_width=4,stroke_fill=(12,15,18,255) if theme!='rivendell' else (193,225,225,255))
  t=texture(j,b,im,'Original themed cap '+txt);mat=len(j['materials'])
  j['materials'].append({'name':'Readable cap '+txt,'pbrMetallicRoughness':{'baseColorTexture':{'index':t},'metallicFactor':.12,'roughnessFactor':.48},**({'alphaMode':'MASK','alphaCutoff':.5} if transparent else {}),'doubleSided':False})
  if not transparent:
   # Use the actual original surface channels, and add a shallow glyph relief.
   mask=Image.new('L',(S,S));glyph(mask,txt,xy,size,255)
   if 'normalTexture' in blank:
    nm=blank['normalTexture'].resize((S,S)).convert('RGB')
    h=gaussian_filter(np.asarray(mask,dtype=float)/255,1.5);dy,dx=np.gradient(h)
    a=np.stack([-dx*2.5,-dy*2.5,np.ones_like(h)],-1);a/=np.linalg.norm(a,axis=-1,keepdims=True)
    nm.paste(Image.fromarray(np.uint8((a*.5+.5)*255)),mask=Image.fromarray(np.uint8(gaussian_filter(np.asarray(mask,dtype=float),1.5))))
    j['materials'][mat]['normalTexture']={'index':texture(j,b,nm,'Cap relief '+txt)}
   if 'metallicRoughnessTexture' in blank:
    mr=blank['metallicRoughnessTexture'].resize((S,S)).convert('RGB');mr.paste((255,105,125),mask=mask)
    pbr=j['materials'][mat]['pbrMetallicRoughness'];pbr.update({'metallicRoughnessTexture':{'index':texture(j,b,mr,'Cap surface '+txt)},'metallicFactor':1,'roughnessFactor':1})
   if 'emissiveTexture' in blank:
    em=blank['emissiveTexture'].resize((S,S)).convert('RGB');em.paste((0,0,0),mask=mask)
    j['materials'][mat].update({'emissiveTexture':{'index':texture(j,b,em,'Cap glow '+txt)},'emissiveFactor':[1,1,1]})
  cap(j,b,mat,sign*4.5,sign)
 return j,b
def run(root):
 for path in sorted((root/'assets').glob('*-d6*.glb')):
  theme=path.name.split('-d6')[0];j,b=read(path);trans=theme=='one-ring' or any(m.get('name')=='Scoring numerals' for m in j['materials'])
  if trans:transparent_fate(j,b,theme);blank=None
  else:blank=edit_opaque(j,b,theme)
  # name all new files consistently without changing source models.
  write(root/'assets'/f'{theme}-df-special.glb',j,b)
  for kind in ['d2','dc']:
   j,b=medallion(path,theme,kind,blank,trans)
   from fix_coin_orientation import orient
   orient(j);write(root/'assets'/f'{theme}-{kind}-special.glb',j,b)
  print(theme,'D2 DC DF',flush=True)
 from mint_coins import mint
 mint(root)
if __name__=='__main__':run(Path(sys.argv[1]))
