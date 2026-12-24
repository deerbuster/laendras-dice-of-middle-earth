"""Run in Blender against the refinement-03 source: blender -b file.blend --python export.py -- /path/to/module"""
import bpy, collections, json, sys, re
from pathlib import Path
from mathutils import Matrix, Vector
out=Path(sys.argv[sys.argv.index('--')+1])
s=bpy.context.scene
shell=bpy.data.objects['D20 crystal shell | flat facets']
vertices=[shell.matrix_world @ v.co for v in shell.data.vertices]
radius=max(v.length for v in vertices)
faces=[list(p.vertices) for p in shell.data.polygons]
normals=[(vertices[f[1]]-vertices[f[0]]).cross(vertices[f[2]]-vertices[f[0]]).normalized() for f in faces]
centers=[sum((vertices[i] for i in f),Vector())/3 for f in faces]
values=[None]*20
for ob in s.objects:
 match=re.match(r'Face (\d+) \| gilding',ob.name)
 if not match: continue
 center=ob.matrix_world.translation
 idx=min(range(20),key=lambda i:(center-centers[i]).length)
 assert (center-centers[idx]).length<.05 and values[idx] is None, (ob.name,idx)
 values[idx]=int(match[1])
assert sorted(values)==list(range(1,21))
for i,f in enumerate(faces):
 if normals[i].dot(centers[i])<0: f.reverse()
def gltf(v): return [float(v.x/radius),float(v.z/radius),float(-v.y/radius)]
data=dict(name='laendras-dice-of-middle-earth.crystal',type='ConvexPolyhedron',vertices=[gltf(v) for v in vertices],faces=faces,skipLastFaceIndex=False,faceValues=values)
(out/'tools'/'collider-source.json').write_text(json.dumps(data,indent=2)+'\n')
for ob in list(s.objects):
 if ob.type in ('CAMERA','LIGHT') or ob.name.startswith('Stage backdrop'):bpy.data.objects.remove(ob,do_unlink=True)
m=bpy.data.materials['Gold face numerals | embossed bevel'];n=m.node_tree.nodes;l=m.node_tree.links;o=n.get('Material Output');bs=n.get('Principled BSDF')
for link in list(o.inputs['Surface'].links):l.remove(link)
l.new(bs.outputs[0],o.inputs[0])
for ob in list(s.objects):
 if ob.type in ('FONT','CURVE'):
  bpy.ops.object.select_all(action='DESELECT')
  if ob.name.startswith(('Inner','Outer')):ob.data.bevel_resolution=1
  bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH')
groups=collections.defaultdict(list)
for ob in s.objects:
 if ob.type=='MESH' and ob.data.materials:groups[ob.data.materials[0].name].append(ob)
for name,obs in groups.items():
 if len(obs)<=1:continue
 bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=obs[0]
 for ob in obs:ob.select_set(True)
 bpy.ops.object.join();bpy.context.object.name=name
for ob in s.objects:
 if ob.type=='MESH':
  ob.data.transform(Matrix.Scale(1/radius,4) @ ob.matrix_world)
  ob.matrix_world=Matrix.Identity(4)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(out/'tools'/'one-ring-unit.glb'),export_format='GLB',use_selection=True,export_apply=True)
print('Face mapping:',values,'radius:',radius)
