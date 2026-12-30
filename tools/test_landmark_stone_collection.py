"""Inspect final collection textures, closed hulls, exact approved d20 and prior 21 GLBs."""
from refine_readability import ROOT,read,accessor
from pathlib import Path
from PIL import Image
from io import BytesIO
from collections import Counter
import json,sys,zipfile,hashlib,numpy as np
audit=json.loads((ROOT/'tools/landmark-stone-collection-audit.json').read_text())
for theme in ('shire','lonely-mountain'):
 for kind in ('d4','d6','d8','d10','d100','d12','d20'):
  p=ROOT/'assets'/f'{theme}-{kind}-v090.glb';d,b=read(p)
  assert len(d['meshes'])==2
  assert all(m.get('alphaMode','OPAQUE')=='OPAQUE' and 'KHR_materials_transmission' not in m.get('extensions',{}) for m in d['materials'])
  edges=Counter()
  for mesh in d['meshes']:
   prim=mesh['primitives'][0];a=accessor(d,b,prim['attributes']['POSITION']);ix=accessor(d,b,prim['indices']).reshape(-1,3)
   for tri in a[ix]:
    keys=[tuple(np.round(x.astype(float),4)) for x in tri]
    edges.update(tuple(sorted((keys[k],keys[(k+1)%3]))) for k in range(3))
  assert set(edges.values())=={2},(theme,kind,'closed solid hull')
  assert len(d['images'])==4
  for im in d['images']:
   v=d['bufferViews'][im['bufferView']];o=v.get('byteOffset',0)
   img=Image.open(BytesIO(b[o:o+v['byteLength']]))
   expected=(3200,2560) if kind=='d20' else tuple(x*512 for x in audit[theme][kind]['atlas'])
   assert img.size==expected;img.load()
   if im['name']=='emissive':assert img.getbbox() is None
  print(theme,kind,'closed opaque hull, decoded texture maps')
if len(sys.argv)>1:
 with zipfile.ZipFile(sys.argv[1]) as z:
  count=0
  for p in z.namelist():
   if not p.endswith('.glb'):continue
   f=ROOT/Path(p).relative_to(ROOT.name)
   assert hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256(z.read(p)).digest(),p
   count+=1
  print(count,'existing GLBs including approved d20 pair unchanged byte-for-byte')
