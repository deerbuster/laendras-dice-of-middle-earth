"""Original Shire and Lonely Mountain diorama dice.
Uses the proven mathematical d20 shell/scoring layout and rear label mask.
All miniatures, decorative shapes and materials are generated procedurally.
Requires Python, NumPy and SciPy. No Blender required for generation.
"""
import json,copy,math
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
from refine_readability import read,write,accessor,ROOT
from refine_face_visibility import append_array
PI=np.pi
def unit(p):return p/np.maximum(np.linalg.norm(p,axis=-1,keepdims=True),1e-12)
s=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
V=np.array(s['vertices'])*100;F=np.array(s['faces']);C=V[F].mean(1);N=unit(C)
face=s['faceValues'].index(20);view=N[face];up=unit(V[F[face,0]]-C[face]);right=np.cross(up,view)
R=np.stack([right,up,view],axis=1)
source,buf=read(ROOT/'assets/one-ring-d20-v072.glb')

class Build:
 def __init__(self,name):
  self.j={'asset':{'version':'2.0','generator':'Laendra landmark dice studio'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':name,'children':[]}],'meshes':[],'materials':[],'buffers':[{'byteLength':0}],'bufferViews':[],'accessors':[],'extensionsUsed':['KHR_materials_transmission','KHR_materials_ior','KHR_materials_emissive_strength']}
  self.b=bytearray();self.batches={};self.R=R;self.S=1
 def mat(self,name,color,metal=0,rough=.45,em=None,strength=1,double=False):
  m={'name':name,'doubleSided':double,'pbrMetallicRoughness':{'baseColorFactor':[*color,1],'metallicFactor':metal,'roughnessFactor':rough}}
  if em is not None:
   m['emissiveFactor']=em;m['extensions']={'KHR_materials_emissive_strength':{'emissiveStrength':strength}}
  self.j['materials'].append(m);return len(self.j['materials'])-1
 def mesh(self,name,p,n,ix,mat,face_norm=None,colors=None):
  p=np.array(p,dtype='<f4').reshape(-1,3);n=np.array(n,dtype='<f4').reshape(-1,3);ix=np.array(ix,dtype='<u4').reshape(-1,3)
  flip=np.sum(np.cross(p[ix[:,1]]-p[ix[:,0]],p[ix[:,2]]-p[ix[:,0]])*n[ix].mean(1),axis=1)<0;ix[flip]=ix[flip][:,[0,2,1]]
  a={'POSITION':append_array(self.j,self.b,p,'VEC3',34962),'NORMAL':append_array(self.j,self.b,n,'VEC3',34962)}
  if face_norm is not None:a['_FACE_NORMAL']=append_array(self.j,self.b,np.array(face_norm,dtype='<f4'),'VEC3',34962)
  if colors is not None:a['COLOR_0']=append_array(self.j,self.b,np.array(colors,dtype='<f4'),'VEC3',34962)
  m=len(self.j['meshes']);self.j['meshes'].append({'name':name,'primitives':[{'attributes':a,'indices':append_array(self.j,self.b,ix.flatten(),'SCALAR',34963),'material':mat}]})
  self.j['nodes'][0]['children'].append(len(self.j['nodes']));self.j['nodes'].append({'mesh':m,'name':name})
 def geo(self,name,p,n,ix,mat,inside=True,col=None):
  p=np.array(p).reshape(-1,3);n=np.array(n).reshape(-1,3);ix=np.array(ix).reshape(-1,3)
  if inside:p=p@self.R.T*self.S;n=n@self.R.T
  k=(name,mat,inside,col is not None)
  b=self.batches.setdefault(k,[[],[],[],[],0])
  b[0].append(p);b[1].append(n);b[2].append(ix+b[4]);b[4]+=len(p)
  if col is not None:b[3].append(np.array(col).reshape(-1,3))
 def flush(self):
  for (name,mat,inter,col),b in self.batches.items():
   p=np.concatenate(b[0]);n=np.concatenate(b[1]);ix=np.concatenate(b[2]);self.mesh(name,p,n,ix,mat,colors=np.concatenate(b[3]) if col else None)
  self.batches={}
 def fit(self):
  # Fit every interior vertex within the original collision planes, with reserve.
  mx=max(float((np.concatenate(b[0])@N.T/np.linalg.norm(C,axis=1)).max()) for k,b in self.batches.items() if k[2])
  scale=min(1.18,.92/mx)
  for k,b in self.batches.items():
   if k[2]:b[0]=[a*scale for a in b[0]]
  print('Interior fit',round(scale,3),'max normalized plane',round(mx*scale,3))
 def quad(self,name,q,normal,mat,inside=True):
  self.geo(name,q,np.tile(normal,(len(q),1)),[i for j in range(1,len(q)-1) for i in (0,j,j+1)],mat,inside)
 def box(self,name,c,dim,mat):
  x,y,z=np.array(dim)/2;c=np.array(c)
  for a in range(3):
   for sign in [-1,1]:
    oth=[i for i in range(3) if i!=a];p=[];n=np.zeros(3);n[a]=sign
    for r,t in [(-1,-1),(1,-1),(1,1),(-1,1)]:
     pt=np.zeros(3);pt[a]=sign*[x,y,z][a];pt[oth[0]]=r*[x,y,z][oth[0]];pt[oth[1]]=t*[x,y,z][oth[1]];p.append(pt+c)
    self.quad(name,p,n,mat)
 def ell(self,name,c,scale,mat,steps=16,lat=8):
  th,a=np.meshgrid(np.linspace(0,PI,lat+1),np.linspace(0,2*PI,steps+1),indexing='ij')
  n=np.stack([np.sin(th)*np.cos(a),np.cos(th),np.sin(th)*np.sin(a)],-1)
  self.geo(name,n*np.array(scale)+c,unit(n/np.array(scale)),grid(*th.shape),mat)
 def tube(self,name,pts,r,mat,inside=True,segments=7):
  pts=np.array(pts,float);t=unit(np.gradient(pts,axis=0));h=np.tile([0.,0,1],(len(t),1));h[np.abs(t[:,2])>.92]=[1,0,0]
  u=unit(np.cross(h,t));v=np.cross(t,u);a=np.linspace(0,2*PI,segments+1)
  n=u[:,None,:]*np.cos(a)[None,:,None]+v[:,None,:]*np.sin(a)[None,:,None]
  self.geo(name,pts[:,None,:]+r*n,n,grid(len(pts),len(a)),mat,inside)
 def disc(self,name,center,r,h,mat,axis='z',steps=32):
  a=np.linspace(0,2*PI,steps+1);rays=np.stack([np.cos(a),np.sin(a),np.zeros_like(a)],-1)
  if axis=='y':rays=rays[:,[0,2,1]];n=np.array([0.,1,0])
  else:n=np.array([0.,0,1])
  c=np.array(center);p=np.array([c+r*rays-n*h/2,c+r*rays+n*h/2]);self.geo(name,p,np.stack([rays,rays]),grid(2,len(a)),mat)
  for sign in [-1,1]:
   self.quad(name,(c+r*rays[:-1]+sign*n*h/2),n*sign,mat)
 def leaf(self,name,center,a,b,w,mat,inside=True):
  c=np.array(center);a=unit(np.array(a));b=unit(np.array(b));n=unit(np.cross(a,b));l=w*1.45
  q=np.array([c-a*l,c-b*w*.72,c+a*l,c+b*w*.72,c+n*w*.23])
  self.geo(name,q,np.tile(n,(5,1)),[[0,1,4],[1,2,4],[2,3,4],[3,0,4]],mat,inside)
 def save(self,path):
  self.flush();self.j['buffers'][0]['byteLength']=len(self.b);write(path,self.j,self.b)
def grid(rows,cols):
 q=np.arange(rows*cols).reshape(rows,cols);a=q[:-1,:-1].ravel();b=q[1:,:-1].ravel();c=q[1:,1:].ravel();d=q[:-1,1:].ravel()
 return np.stack([a,b,c,a,c,d],-1)

def shell(m,kind):
 # Existing collision-matched facets and border mesh geometry, new materials.
 tint=[.64,.76,.44] if kind=='shire' else [.43,.58,.79]
 base=[.16,.12,.042] if kind=='shire' else [.075,.053,.024]
 metal=[.80,.53,.19] if kind=='shire' else [.92,.58,.12]
 matmap={}
 for i,mat in enumerate(source['materials']):
  if i in [1,2,3]:continue
  matmap[i]=len(m.j['materials']);m.j['materials'].append(copy.deepcopy(mat))
 for i in [0,4,5,6,7]:
  a=m.j['materials'][matmap[i]]
  if i==0:
   a['pbrMetallicRoughness'].update(baseColorFactor=([.96,.84,.53,1] if kind=='shire' else [1,.66,.20,1]),metallicFactor=.18 if kind=='shire' else .72,roughnessFactor=.21)
   a['emissiveFactor']=[.18,.12,.04] if kind=='shire' else [.24,.10,.012]
  elif i==4:
   a['pbrMetallicRoughness'].update(baseColorFactor=[*tint,1],roughnessFactor=.026)
   a['extensions']['KHR_materials_ior']['ior']=1.19
  elif i==5:a['pbrMetallicRoughness']['baseColorFactor']=[.017,.026,.012,1] if kind=='shire' else [.008,.014,.023,1]
  elif i==6:a['pbrMetallicRoughness'].update(baseColorFactor=[*base,1],metallicFactor=.63,roughnessFactor=.29)
  elif i==7:a['pbrMetallicRoughness'].update(baseColorFactor=[*metal,1],metallicFactor=.73,roughnessFactor=.22)
 # Move the embossed labels upwards in their own triangular face, shrinking a
 # little to reveal the central diorama. Both front label and dark backing
 # receive the exact same tangential transform; face normal remains unchanged.
 label_positions={}
 for mi in [0,5]:
  p=source['meshes'][mi]['primitives'][0];a=p['attributes']
  po=accessor(source,buf,a['POSITION']).copy().astype(float);nn=accessor(source,buf,a['NORMAL']).copy();fn=accessor(source,buf,a['_FACE_NORMAL']).copy()
  idx=accessor(source,buf,p['indices']).copy();assignment=np.argmax(fn@N.T,axis=1)
  label_positions[mi]=(po,nn,fn,idx,assignment,p)
 for i in range(20):
  n=N[i];c=C[i];u=unit(V[F[i,0]]-c);pinv=np.linalg.pinv(V[F[i]]-c)
  parts=[]
  for po,nn,fn,idx,assign,p in label_positions.values():
   q=po[assign==i]-c;dep=q@n;flat=q-dep[:,None]*n;parts.append(flat)
  f=np.concatenate(parts)
  # Base .76 scale and a 12.5-unit upward shift; verify every label is clear.
  scale=.65 if i==face else .76
  angle=np.radians(-59.1) if i==face else 0.
  def rotate(a):return a*np.cos(angle)+np.cross(n,a)*np.sin(angle)
  shift=23.0 if i==face else 12.5
  while ((rotate(f)*scale+u*shift)@pinv+1/3).min()<.074:shift-=.5
  for po,nn,fn,idx,assign,p in label_positions.values():
   mask=assign==i;d=po[mask]-c;dp=d@n;po[mask]=c+rotate(d-dp[:,None]*n)*scale+dp[:,None]*n+u*shift
   normal=nn[mask].astype(float);nd=normal@n;nn[mask]=unit(rotate(normal-nd[:,None]*n)/scale+nd[:,None]*n)
 for mi in [0,5,4,6,7,8]:
  p=source['meshes'][mi]['primitives'][0];a=p['attributes'];mat=matmap[p['material']]
  if mi in label_positions:
   po,nn,fn,ix,_,_=label_positions[mi];m.mesh(source['meshes'][mi]['name'],po,nn,ix,mat,fn)
  else:m.mesh(source['meshes'][mi]['name'],accessor(source,buf,a['POSITION']),accessor(source,buf,a['NORMAL']),accessor(source,buf,p['indices']),mat)
 # All face decorations are original modeled ornaments. Keep them near corners
 # and edges where they do not collide with the moved labels.
 deco=m.mat('Ivy leaves | warm antique brass' if kind=='shire' else 'Erebor | chased gold cornerwork',metal,.74,.25,em=[.04,.018,.004])
 for i in range(20):
  c=C[i];n=N[i];q=V[F[i]]
  for j in range(3):
   a=q[j];b=q[(j+1)%3];t=unit(b-a);inw=unit(c-(a+b)/2)
   # Two small corner ornaments each side. Face plane offset .06 prevents z-fighting.
   if kind=='shire':
    for frac,flip in ((.19,1),(.81,-1)):
     path=[]
     for t0 in np.linspace(-.085,.085,9):
      p=a+(b-a)*(frac+t0)+inw*(3.6+1.1*np.sin(t0*26*flip))+n*.075;path.append(p)
     # Flat metal vine ribbon (one face, rear culled).
     for z0,z1 in zip(path,path[1:]):
      m.quad('Engraved trailing ivy',np.array([z0-inw*.4,z1-inw*.4,z1+inw*.4,z0+inw*.4]),n,deco,False)
     for f0,side in [(-.037,-1),(.041,1)]:
      pt=a+(b-a)*(frac+f0)+inw*(4.7+side*1.1)+n*.08
      ax=unit(t*.72+inw*side*.65);bx=unit(np.cross(n,ax))
      # Low relief pointed leaves rather than excessive thick metal.
      m.leaf('Embossed brass ivy leaves',pt,ax,bx,2.1,deco,False)
   else:
    # Angular doubled chevrons, inset at each vertex, inspired by geometric metalwork.
    p=a+(c-a)*.085+n*.07;l=a+(b-a)*.19+(c-a)*.037+n*.07
    prev=q[(j-1)%3];r=a+(prev-a)*.19+(c-a)*.037+n*.07
    for end in [l,r]:
     vv=unit(end-p);cross=unit(np.cross(n,vv))*.65
     m.quad('Geometric gold corner engraving',[p-cross,end-cross,end+cross,p+cross],n,deco,False)
 # Keep interior and exterior batches independent; fit() is only for interior.
def shire(m):
 rng=np.random.default_rng(482)
 grass=m.mat('Grass and moss | rich meadow greens',[1,1,1],rough=.92)
 dirt=m.mat('Earth and stone foundation',[.14,.095,.055],rough=.95)
 stone=[m.mat('Weathered sandstone '+str(i),[.30+i*.042,.26+i*.035,.19+i*.025],rough=.86) for i in range(4)]
 wood=m.mat('Round door | deep forest green painted wood',[.045,.20,.085],rough=.55)
 boards=[m.mat('Door timber plank '+str(i),[.032+i*.01,.105+i*.017,.042+i*.007],rough=.58) for i in range(4)]
 frame=m.mat('Weathered green door rim',[.032,.095,.045],rough=.49)
 gold=m.mat('Door hardware | hand-worked brass',[.88,.54,.12],.82,.22,em=[.034,.012,.001])
 warm=m.mat('Hearth window | warm amber light',[1,.58,.15],rough=.38,em=[1,.42,.05],strength=2.8)
 leafm=[m.mat('Moss and meadow tufts '+str(i),[.09+i*.045,.23+i*.083,.02+i*.016],rough=.94) for i in range(4)]
 white=m.mat('Wildflowers | cream petals',[.98,.89,.72],rough=.63);yellow=m.mat('Wildflowers | gold centers',[1,.62,.04],rough=.62)
 violet=m.mat('Small lavender blossoms',[.32,.17,.65],rough=.7)
 # A dome truncated at its front, with an exposed organic earth cross section.
 # A full 3D back and sloping roof (not a flat billboard).
 base=-32;front=24;rx=48;rz=39;cz=-6
 def height(x,z):
  t=np.clip(1-(x/rx)**2-((z-cz)/rz)**2,0,1)
  return base+55*t**.55+1.6*np.sin(x*.21)*np.sin(z*.24)*t
 # mesh roof as rows across elliptical section, from rear to front
 zs=np.linspace(cz-rz+.03,front,48);us=np.linspace(-1,1,65)
 pts=[];cols=[]
 for z in zs:
  width=rx*np.sqrt(max(0,1-((z-cz)/rz)**2))
  xx=us*width;yy=height(xx,z)
  pts.append(np.column_stack([xx,yy,np.full_like(xx,z)]))
  field=.5+.26*np.sin(xx*.61+z*.43)+.16*np.cos(xx*.93-z*.9)
  field=np.clip(field+.18*rng.random(len(xx)),0,1)
  cols.append(np.stack([.024+.075*field,.062+.20*field,.012+.027*field],1))
 pts=np.array(pts);nn=unit(np.cross(np.gradient(pts,axis=0),np.gradient(pts,axis=1)));nn[nn[...,1]<0]*=-1
 m.geo('Textured rolling meadow turf',pts,nn,grid(*pts.shape[:2]),grass,col=np.array(cols))
 # Closed underside, front earth facade beneath grassy roof.
 rear=[]
 for z in zs:
  w=rx*np.sqrt(max(0,1-((z-cz)/rz)**2));rear.append([[-w,base,z],[w,base,z]])
 p=np.array(rear);m.geo('Earthen underside',p,np.tile([0,-1,0],(*p.shape[:2],1)),grid(len(p),2),dirt)
 frontpts=pts[-1];top=frontpts.copy();bottom=top.copy();bottom[:,1]=base
 p=np.stack([bottom,top]);m.geo('Earth cutaway front facade',p,np.tile([0,0,1],(*p.shape[:2],1)),grid(2,len(top)),dirt)
 # Main door with genuine modeling, not a decal. Set it ahead of the mound.
 cx=-8;cy=-11;z=front+1.0;r=16
 m.disc('Round green painted wooden door',[cx,cy,z],r,1.8,wood,steps=48)
 # Clip every board polygon to the circular opening.
 for j,x in enumerate(np.linspace(-r+.8,r-.8,11)):
  lo=max(-r+.15,x-1.38);hi=min(r-.15,x+1.38)
  p=[]
  for X in np.linspace(lo,hi,6):
   p.append([cx+X,cy-np.sqrt(max(0,(r-.65)**2-X*X)),z+1.02])
  for X in np.linspace(hi,lo,6):
   p.append([cx+X,cy+np.sqrt(max(0,(r-.65)**2-X*X)),z+1.02])
  m.quad('Individually modeled painted planks',p,[0,0,1],boards[j%4])
 a=np.linspace(0,2*PI,64);m.tube('Raised circular timber frame',np.stack([cx+(r+.4)*np.cos(a),cy+(r+.4)*np.sin(a),np.full_like(a,z+.7)],-1),.86,frame,segments=8)
 # Thick wedge-shaped stone lintel, each block independently shaded.
 for j in range(18):
  a0=j*2*PI/18+.025;a1=(j+1)*2*PI/18-.025
  q=[[cx+r0*np.cos(t),cy+r0*np.sin(t),z+1.0] for r0,t in [(r+1,a0),(r+4.5,a0),(r+4.5,a1),(r+1,a1)]]
  m.quad('Hand-laid stone arch',q,[0,0,1],stone[j%4])
  # Small relief thickness, stone facing catches side-light.
  for k in range(4):
   b=q[k];e=q[(k+1)%4];p0=np.array(b);p1=np.array(e);p2=p1-[0,0,1.2];p3=p0-[0,0,1.2];n=unit(np.cross(p1-p0,p3-p0));m.quad('Stone arch sidewalls',[p0,p1,p2,p3],n,stone[j%4])
 m.ell('Polished brass door knob',[cx+4.5,cy,z+2.4],[1.5,1.5,1.2],gold)
 for yy in [-7,5]:m.box('Wrought brass hinges',[cx-10,cy+yy,z+1.3],[5.0,1.1,.6],gold)
 # Window next to round door. Warm four panes and contrasting frames.
 wx=23;wy=-10;wz=front+.7
 m.disc('Round glowing window',[wx,wy,wz],7,1.3,warm,steps=36)
 a=np.linspace(0,2*PI,50);m.tube('Circular window rim',np.stack([wx+7.2*np.cos(a),wy+7.2*np.sin(a),np.full_like(a,wz+1)],-1),1.1,stone[0])
 m.box('Window mullion',[wx,wy,wz+1],[1.2,13,.9],frame);m.box('Window mullion',[wx,wy,wz+1],[13,1.2,.9],frame)
 # Thin front garden terrace, stepping stones and plant clusters.
 m.ell('Grass garden apron',[0,base-1,30],[40,2.8,14],leafm[1],32,8)
 for j in range(5):
  m.ell('Garden stepping stones',[cx+1.1*np.sin(j*.8),base+1.8,24+4.0*j],[7.1-j*.4,.9,2.1],stone[j%4],9,4)
 for x,z in [(-31,24),(-38,19),(32,26),(34,21),(16,32),(-28,34)]:
  for k in range(5):
   dx=rng.uniform(-4,4);dz=rng.uniform(-3,4)
   m.ell('Small garden shrubs',[x+dx,base+3,z+dz],[rng.uniform(2.0,4.6),rng.uniform(2.5,5.5),rng.uniform(2.0,4.0)],leafm[int(rng.integers(0,4))],8,5)
 # Flower groups in front of door and on turf. Petal meshes batched by material.
 for j in range(27):
  x=float(rng.uniform(-35,36));z=float(rng.uniform(27,42))
  if abs(x-cx)<9:continue
  y=base+3+rng.uniform(0,2.8)
  m.tube('Wildflower stems',[[x,base+1,z],[x,y,z]],.20,leafm[2],segments=4)
  m.ell('Wildflower hearts',[x,y+.1,z],[.65,.48,.65],yellow,6,4)
  for a in np.arange(5)*2*PI/5:
   m.ell('Daisy and lavender petals',[x+1.0*np.cos(a),y,z+1.0*np.sin(a)],[.85,.35,.85],white if j%4 else violet,6,4)
 # Meadow blades with subtle 3D texture, on top of the mound and near slopes.
 for j in range(520):
  z=rng.uniform(cz-rz+1,front-.8);ww=rx*np.sqrt(max(0,1-((z-cz)/rz)**2))
  x=rng.uniform(-ww*.97,ww*.97);y=height(x,z);a=rng.uniform(0,2*PI);d=np.array([np.cos(a),0,np.sin(a)])*.55
  q=np.array([x,y,z]);m.quad('Fine meadow grass blades',[q-d,q+d,q+np.array([.5,rng.uniform(1.0,3.4),.4])],unit(np.cross(d,[0,1,0])),leafm[j%4])
 # Stone chimney rising above the back/right hillside.
 x=23;z=-8;y=float(height(x,z))
 for i in range(4):
  m.box('Chimney masonry',[x,y+1.4+i*2.8,z],[6.8,2.7,7.0],stone[i%4])
  for k in [-1,1]:m.box('Chimney mortar detail',[x+k*1.8,y+1.4+i*2.8,z+3.6],[.30,2.5,.16],dirt)
 m.box('Chimney cap',[x,y+12.9,z],[8.3,1.8,8.3],stone[1]);m.box('Dark flue opening',[x,y+13.85,z],[4.5,.15,4.5],dirt)
def erebor(m):
 rng=np.random.default_rng(861)
 # Solid brilliant-cut crystal with 3D crown, girdle and pointed pavilion.
 # Facet-specific glTF PBR materials emulate colored internal reflections with
 # no reliance on nested transmission (important for dice rendering).
 palette=[[.035,.11,.35],[.16,.42,.82],[.53,.83,1],[.89,.96,1],[.09,.24,.66],[.30,.48,.90],[.73,.88,1],[.045,.12,.37]]
 gems=[m.mat('Arkenstone-inspired jewel | facet '+str(i),p,.47,.09,em=[p[0]*.13,p[1]*.21,p[2]*.30],strength=1.15) for i,p in enumerate(palette)]
 flash=m.mat('Jewel | icy brilliant highlights',[.91,.98,1],.25,.09,em=[.50,.78,1],strength=1.65)
 y=-8;n=16;ang=np.arange(n)*2*PI/n;tilt=np.radians(16);ct,st=np.cos(tilt),np.sin(tilt)
 # Orientation table on top, broad girdle, taper to lower point.
 rings=[]
 for h,r,offset in [(26,17,PI/n),(19,26,0),(10,34,PI/n),(5,39,0),(-5,32,PI/n),(-30,0,0)]:
  x=r*np.cos(ang+offset)*.84;z=r*np.sin(ang+offset)*.84;hh=h*.84
  rings.append(np.column_stack([x,hh*ct-z*st+y,hh*st+z*ct]))
 def tri(q,mat):
  q=np.asarray(q);normal=unit(np.cross(q[1]-q[0],q[2]-q[0]))
  if normal@(q.mean(0)-np.array([0,y,0]))<0:normal=-normal
  m.quad('Faceted royal jewel',q,normal,mat)
 # 12-sided central table and intricately triangulated ring sections.
 m.quad('Royal jewel table',rings[0],[0,ct,st],gems[2])
 for k in range(5):
  for i in range(n):
   j=(i+1)%n;a,b=rings[k][i],rings[k][j];c,d=rings[k+1][j],rings[k+1][i]
   tri([a,b,d],gems[(i*3+k*5)%len(gems)])
   if k<4:tri([b,c,d],flash if (i+k)%7==0 else gems[(i*5+k*3+1)%len(gems)])
 # Slender girdle glints give the gemstone a brighter, crystalline silhouette.
 for i in range(n):
  j=(i+1)%n
  if i%2==0:m.tube('Silver-blue edge glints',[rings[2][i],rings[2][j]],.36,flash,segments=5)
 # Distinct small treasure pieces, not a repeat of the forge collection.
 coin=m.mat('Treasury | royal gold rounds',[.90,.52,.085],.84,.23,em=[.06,.022,.002])
 rim=m.mat('Coin engraving | gleaming edges',[1,.73,.27],.78,.23,em=[.09,.04,.005])
 dark=m.mat('Stone pedestal | royal blue slate',[.037,.065,.105],.32,.40)
 m.ell('Low carved treasury plinth',[0,-37,0],[42,3.0,32],dark,32,8)
 # Stacks on the stone plinth, with geometric star minted on upper faces.
 for idx,(x,z,count,r) in enumerate([(-25,17,3,8.5),(23,18,2,9),(0,30,1,8.5),(-18,-15,2,7.3),(18,-16,3,7.3),(4,-26,1,6.8)]):
  for j in range(count):
   yy=-33+j*2.1;m.disc('Stacked minted golden coins',[x,yy,z],r,1.6,coin,axis='y',steps=32)
   aa=np.linspace(0,2*PI,33);m.tube('Coin milled perimeter',np.stack([x+r*.90*np.cos(aa),np.full_like(aa,yy+.87),z+r*.90*np.sin(aa)],-1),.22,rim,segments=5)
  yy=-33+(count-1)*2.1+.92
  for a in np.arange(8)*PI/4:
   m.tube('Minted eight-point star',[[x,yy,z],[x+r*.66*np.cos(a),yy,z+r*.66*np.sin(a)]],.28,rim,segments=5)
def build(kind):
 m=Build('The Shire D20' if kind=='shire' else 'The Lonely Mountain D20')
 # Fit the center separately from transparent faces and surface decorations.
 (shire if kind=='shire' else erebor)(m);m.fit();m.flush()
 shell(m,kind);m.save(ROOT/'assets'/f'{kind}-d20-v080.glb')
 print(kind,'written',len(m.j['meshes']),'meshes,',len(m.b),'bytes')
if __name__=='__main__':
 for kind in ('shire','lonely-mountain'):build(kind)
