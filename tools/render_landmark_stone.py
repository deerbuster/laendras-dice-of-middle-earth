"""Render the actual opaque GLBs. Blender only; not a Foundry screenshot."""
import bpy,json
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
s=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
v=[Vector(x) for x in s['vertices']]
f=s['faces'][s['faceValues'].index(20)]
c=sum((v[i] for i in f),Vector())/3;n=c.normalized()
up=(v[f[0]]-c).normalized();right=up.cross(n)
back=(n+right*.16+up*.12).normalized()
cy=(up-up.dot(back)*back).normalized();cx=cy.cross(back)
convert=lambda p:Vector((p[0],-p[2],p[1]))
src=Matrix((convert(cx),convert(cy),convert(back))).transposed()
tgt=Matrix((Vector((1,0,0)),Vector((0,0,1)),Vector((0,-1,0)))).transposed()
rot=tgt@src.transposed()
for index,name in enumerate(['shire-d20-v090.glb','lonely-mountain-d20-v090.glb']):
 before=set(bpy.context.scene.objects);bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets'/name))
 for o in set(bpy.context.scene.objects)-before:
  if o.parent is None:o.scale=(.01,.01,.01);o.rotation_mode='QUATERNION';o.rotation_quaternion=rot.to_quaternion();o.location=(2.15*(index-.5),0,0)
bpy.ops.object.camera_add(location=(0,-7,0))
cam=bpy.context.object;cam.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=4.25
bpy.context.scene.camera=cam
def area(name,location,power,color,size):
 bpy.ops.object.light_add(type='AREA',location=location)
 o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
area('Warm key',(-3,-4,4),630,(1,.91,.76),4)
area('Gold trim',(4,1,3),600,(1,.83,.57),3)
area('Front fill',(0,-5,-2),530,(.86,.93,1),5)
area('Rim',(-2,3,2),500,(.85,.93,1),3)
scene=bpy.context.scene;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.13,.14,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=False
scene.render.resolution_x=1360;scene.render.resolution_y=780;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(ROOT/'docs'/'landmark-stone-studio.png')
bpy.ops.render.render(write_still=True)
