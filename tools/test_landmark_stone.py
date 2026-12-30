"""Validate opaque d20s and embedded original artwork. Optionally compare prior ZIP."""
from refine_readability import ROOT,read,accessor
from PIL import Image
from io import BytesIO
from collections import Counter
from pathlib import Path
import sys,zipfile,hashlib,json,numpy as np
shape=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
verts=np.array(shape['vertices'])*100;f=np.array(shape['faces'])
c=verts[f].mean(1);n=c/np.linalg.norm(c,axis=1)[:,None];planes=np.sum(n*c,axis=1)
for theme in ['shire','lonely-mountain']:
 d,b=read(ROOT/'assets'/f'{theme}-d20-v090.glb')
 assert len(d['meshes'])==2
 assert all(m.get('alphaMode','OPAQUE')=='OPAQUE' and 'KHR_materials_transmission' not in m.get('extensions',{}) for m in d['materials'])
 edges=Counter()
 for mesh in d['meshes']:
  p=mesh['primitives'][0];a=accessor(d,b,p['attributes']['POSITION']);ix=accessor(d,b,p['indices']).reshape(-1,3)
  assert (a@n.T-planes).max()<.002
  for tri in a[ix]:
   keys=[tuple(np.round(x.astype(float),4)) for x in tri]
   edges.update(tuple(sorted((keys[k],keys[(k+1)%3]))) for k in range(3))
 assert set(edges.values())=={2},'closed solid shell'
 for im in d['images']:
  v=d['bufferViews'][im['bufferView']];o=v.get('byteOffset',0)
  img=Image.open(BytesIO(b[o:o+v['byteLength']]));assert img.size==(3200,2560);img.load()
  if im['name']=='emissive':assert img.getbbox() is None
 audit=json.loads((ROOT/'assets'/f'{theme}-stone-source/face-audit.json').read_text())
 assert [a['value'] for a in audit]==shape['faceValues']
 assert min(a['minimum_edge_px'] for a in audit)>25
 print(theme,'validated watertight opaque hull, 20 values, four full texture maps, no emission')
if len(sys.argv)>1:
 with zipfile.ZipFile(sys.argv[1]) as z:
  count=0
  for p in z.namelist():
   if not p.endswith('.glb'):continue
   f=ROOT/Path(p).relative_to(ROOT.name)
   assert hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256(z.read(p)).digest(),p
   count+=1
  print(count,'previous GLBs unchanged byte-for-byte')
