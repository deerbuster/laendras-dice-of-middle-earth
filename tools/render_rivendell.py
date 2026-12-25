"""Optional studio preview of the exact packaged GLB, using Blender 4.x.
Not a Foundry renderer. Usage: blender -b -t 4 --python tools/render_rivendell.py
"""
import bpy, math,json
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/'assets/rivendell-d20-v070.glb'))
for obj in list(bpy.context.scene.objects):
    if obj.parent is None:obj.scale=(.01,.01,.01)
bpy.context.view_layer.update()
shape=json.loads((root/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
verts=[Vector((x,-z,y)) for x,y,z in shape['vertices']]
f=shape['faces'][shape['faceValues'].index(20)]
c=sum((verts[i] for i in f),Vector())/3
n=c.normalized();up=(verts[f[0]]-c).normalized();right=up.cross(n)
target=Vector((0,0,0))
# Face 20 presented almost directly, with adjacent faces clearly visible.
pos=(n+right*.22+up*.12).normalized()*4.6
bpy.ops.object.camera_add(location=pos)
cam=bpy.context.object
# Track local Z toward viewer while using the face's actual up as camera Y
from mathutils import Matrix
back=pos.normalized();ry=(up-up.dot(back)*back).normalized();rx=ry.cross(back).normalized()
cam.rotation_euler=Matrix((rx,ry,back)).transposed().to_euler()
cam.data.type='ORTHO';cam.data.ortho_scale=2.4;bpy.context.scene.camera=cam
def area(label,loc,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=label
    o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size
    o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
area('Cool key',n*3+up*3-right*2,550,(.8,.9,1),3)
area('Warm sunlight rim',-n*1+right*3+up*2,630,(1,.89,.69),2.1)
area('Fill',n*3-right*2-up*2,420,(1,.9,.75),3)
area('Soft top',n*2+up*4,300,(1,1,1),2)
scene=bpy.context.scene;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.075,.075,.075,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45
scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=False
scene.render.resolution_x=700;scene.render.resolution_y=700;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.view_settings.exposure=-.35;scene.render.image_settings.file_format='PNG';scene.render.filepath=str(root/'docs/rivendell-d20-studio.png')
bpy.ops.render.render(write_still=True)
