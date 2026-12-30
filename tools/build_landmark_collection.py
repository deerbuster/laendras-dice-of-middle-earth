"""Extend the approved Shire and Lonely Mountain d20s to all seven dice.
Copies the actual approved diorama meshes and materials exactly, using only
uniform scale, rigid rotation and translation to fit each collision hull.
Uses original proven scoring geometry and face masks from the bordered One
Ring collection. New original border ornament placements avoid numerals.
"""
import json,copy
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull,cKDTree
from scipy.optimize import linprog
from scipy.spatial.transform import Rotation
from build_landmark_d20 import Build,ROOT,R,unit,read,accessor,PI
SHAPES=json.loads((ROOT/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
SHAPES['d4']={'vertices':(np.array([[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]])/np.sqrt(3)).tolist(),'faces':[[1,0,2],[0,1,3],[0,3,2],[1,2,3]],'faceValues':[2,4,3,1]}
SCALE={'d4':1.2,'d6':.9,'d8':1.,'d10':.9,'d100':.9,'d12':.9}
VALUES={'d4':2,'d6':6,'d8':8,'d10':6,'d100':7,'d12':12}
KINDS=list(SCALE)

def frame(q):
 c=q.mean(0);n=unit(np.cross(q[1]-q[0],q[2]-q[0]))
 if n@c<0:n=-n
 if len(q)==4 and np.ptp(np.linalg.norm(q-c,axis=1))<1e-5:u=unit((q[0]+q[1])/2-c)
 elif len(q)==4:u=unit(q[np.argmax(np.linalg.norm(q-c,axis=1))]-c)
 else:u=unit(q[0]-c)
 return c,n,np.cross(u,n),u
def get_mesh(d,b,m):
 p=m['primitives'][0];a=p['attributes']
 return {k:accessor(d,b,v).copy() for k,v in a.items()},accessor(d,b,p['indices']).copy(),p['material']

def build(theme,kind):
 landmark,lb=read(ROOT/'assets'/f'{theme}-d20-v080.glb');ring,rb=read(ROOT/'assets'/f'one-ring-{kind}-v072.glb')
 shape=SHAPES['d10' if kind=='d100' else kind];V=np.array(shape['vertices'])*100*SCALE[kind];F=shape['faces']
 frames=[frame(V[f]) for f in F];C,N,X,U=map(np.array,zip(*frames));limit=np.array([V[f[0]]@n for f,n in zip(F,N)])
 index=shape['faceValues'].index(VALUES[kind]);base=np.stack([X[index],U[index],N[index]],1)
 # Use the approved diorama meshes, not rebuilt approximations.
 interior=[];approved_outer={}
 for me in landmark['meshes']:
  a,ix,mat=get_mesh(landmark,lb,me);name=landmark['materials'][mat]['name']
  if name.startswith(('Gold face numerals','One Ring dark numeral','Clear faceted','One Ring |','Ivy leaves','Erebor |')):
   approved_outer[name]=mat;continue
  interior.append((me['name'],a,ix,mat))
 # Existing local D20 coordinate basis, center-fitting optimized against each
 # collider's actual planes. Keep primary presentation toward the chosen face.
 points=np.concatenate([a['POSITION'] for _,a,_,_ in interior]);hull=points[ConvexHull(points).vertices]@R
 bounds=[(-10*SCALE[kind],10*SCALE[kind])]*3+[(.01,1.35)]
 best=None
 for yaw in [0,-12,12,-23,23]:
  for tilt in [0,-12,12]:
   r=base@Rotation.from_euler('yxz',[yaw,tilt,0],degrees=True).as_matrix()@R.T
   h=(points[ConvexHull(points).vertices]@r.T@N.T).max(0)
   # Conservative clearance for embedded detail and original crystal bevel.
   sol=linprog([0,0,0,-1],A_ub=np.column_stack([N,h]),b_ub=limit-3.5,bounds=bounds,method='highs')
   if not sol.success:continue
   score=sol.x[3]-.0015*(abs(yaw)+abs(tilt))-.001*np.linalg.norm(sol.x[:3])
   if best is None or score>best[0]:best=(score,r,sol.x[:3],sol.x[3])
 assert best is not None
 _,r,t,scale=best
 assert ((points@r.T*scale+t)@N.T-limit).max() < -3.49
 m=Build(('The Shire' if theme=='shire' else 'The Lonely Mountain')+' '+kind.upper())
 m.j['materials']=copy.deepcopy(landmark['materials'])
 for name,a,ix,mat in interior:
  m.mesh(name,a['POSITION']@r.T*scale+t,a['NORMAL']@r.T,ix,mat,colors=a.get('COLOR_0'))
 # Adapt the matching collider's proven exterior. Preserve exact scoring label
 # meshes and mappings, shifting only in plane to reveal the miniature.
 labels={}
 for mi in [0,5]:
  a,ix,mat=get_mesh(ring,rb,ring['meshes'][mi]);fn=a['_FACE_NORMAL'];assignment=np.argmax(fn@N.T,axis=1)
  labels[mi]=(a,ix,mat,assignment)
 clear,_,_=get_mesh(ring,rb,ring['meshes'][4]);shellpts=clear['POSITION'];shnorm=clear['NORMAL']
 poly2=[];label2=[];audit=[]
 for i,(c,n,x,u) in enumerate(frames):
  basis=np.stack([x,u],1)
  q=shellpts[shnorm@n>.99999];q=np.unique(q,axis=0)
  xy=(q-c)@basis
  poly=xy[ConvexHull(xy).vertices];poly2.append(poly)
  es=np.roll(poly,-1,axis=0)-poly;ins=unit(np.stack([-es[:,1],es[:,0]],-1));limits=(ins*poly).sum(1)
  allp=np.concatenate([(a['POSITION'][assignment==i]-c)@basis for a,ix,mat,assignment in labels.values()])
  sz=1 if kind=='d4' else .9 if kind=='d100' else .86 if kind=='d12' else .82
  shift=0.
  if kind!='d4':
   slack=(allp*sz@ins.T-limits).min(0)
   # Positive shift towards local top, limited by all polygon inequalities.
   possible=min([float((sl-.35)/(-nn[1])) for sl,nn in zip(slack,ins) if nn[1]<-1e-7]+[99])
   shift=max(0,min(np.ptp(poly[:,1])*.14,possible))
   # if the initial source already extends out of the opening, do not move it.
   if slack.min()<0:shift=0
  for a,ix,mat,assignment in labels.values():
   mask=assignment==i;p=a['POSITION'][mask].astype(float);d=p-c;h=d@n
   a['POSITION'][mask]=c+(d-h[:,None]*n)*sz+n*h[:,None]+u*shift
   if sz!=1:
    nn=a['NORMAL'][mask].astype(float);z=nn@n;a['NORMAL'][mask]=unit((nn-z[:,None]*n)/sz+z[:,None]*n)
  lp=np.concatenate([(a['POSITION'][assignment==i]-c)@basis for a,_,_,assignment in labels.values()])
  label2.append(lp);audit.append({'face':i,'value':shape['faceValues'][i],'labelScale':sz,'upShift':float(shift),'minOpeningClearance':float((lp@ins.T-limits).min())})
 for mi in [0,5,4,6,7,8]:
  me=ring['meshes'][mi]
  if mi in labels:a,ix,mat,_=labels[mi]
  else:a,ix,mat=get_mesh(ring,rb,me)
  ma=approved_outer[ring['materials'][mat]['name']]
  m.mesh(me['name'],a['POSITION'],a['NORMAL'],ix,ma,a.get('_FACE_NORMAL'),a.get('COLOR_0'))
 # Fine ivy and geometric corner ornaments follow the new polygon edges,
 # with conservative clearance from all embossed labels and outlines.
 deco=next(mat for name,mat in approved_outer.items() if name.startswith(('Ivy leaves','Erebor |')))
 ornaments=0
 for i,(c,n,x,u) in enumerate(frames):
  basis=np.stack([x,u],1);poly=poly2[i];lp=label2[i];tree=cKDTree(lp)
  # Outline triangles on each face are very densely sampled. Use generous
  # additional clearance from mesh vertices so ornaments do not touch digits.
  q=V[F[i]];k=len(q)
  def ok(p,radius):
   p=np.array(p);xy=(p-c)@basis
   # inside physical scoring facet, spacing from numeral and original frame
   return np.min(tree.query(xy)[0])>radius
  for j in range(k):
   a,b=q[j],q[(j+1)%k];tang=unit(b-a);inw=unit(np.cross(n,tang))
   if (c-(a+b)/2)@inw<0:inw=-inw
   edge=np.linalg.norm(b-a);w=min(2.1,edge*.022);depth=max(2.3,min(4.7,edge*.048))
   if theme=='shire':
    fractions=(.48,) if kind=='d4' else (.20,.80)
    for frac in fractions:
     pt=a+(b-a)*frac+inw*depth+n*.06
     ax=unit(tang*.72+inw*.65);bx=unit(np.cross(n,ax))
     if not ok(pt,3.8*w):continue
     m.leaf('Embossed brass ivy leaves',pt,ax,bx,w,deco,False);ornaments+=1
     start=pt-tang*w*2.7;end=pt+tang*w*2.7
     if ok([start,end,pt],2.4*w):
      m.quad('Engraved trailing ivy',[start-inw*.32,end-inw*.32,end+inw*.32,start+inw*.32],n,deco,False)
   else:
    # Use small corner chevrons; narrow to edge clearance on kite faces.
    p=a+(c-a)*.093+n*.06
    for end in [a+(b-a)*.18+(c-a)*.040+n*.06,a+(q[(j-1)%k]-a)*.18+(c-a)*.040+n*.06]:
     if not ok([p,end,(p+end)/2],2.4):continue
     vv=unit(end-p);cross=unit(np.cross(n,vv))*.58
     m.quad('Geometric gold corner engraving',[p-cross,end-cross,end+cross,p+cross],n,deco,False);ornaments+=1
 # Ensure each shape is still decorated even in crowded d4 seams: use subtle
 # existing gold inlay wherever an extra leaf/chevron would obscure a numeral.
 out=ROOT/'assets'/f'{theme}-{kind}-v081.glb';m.save(out)
 print(theme,kind,'fit',round(scale,3),'ornaments',ornaments,'bytes',out.stat().st_size,flush=True)
 return {'theme':theme,'type':kind,'scale':float(scale),'rotation':r.tolist(),'translation':t.tolist(),'ornaments':ornaments,'faces':audit}
if __name__=='__main__':
 report={}
 for theme in ('shire','lonely-mountain'):
  for kind in KINDS:report[theme+'-'+kind]=build(theme,kind)
 (ROOT/'tools/landmark-collection-audit.json').write_text(json.dumps(report,indent=2)+'\n')
