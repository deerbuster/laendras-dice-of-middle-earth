"""Render a studio lineup of the exact packaged GLBs. Requires Blender 4.x.
Run from module root: blender -b -t 6 --python tools/render_rivendell_collection.py
Not a Foundry screenshot. Oriented so a readable scoring face appears forward.
"""
import bpy, math,json,sys
from pathlib import Path
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[1]
theme=sys.argv[-1] if sys.argv[-1] in ("shire","lonely-mountain") else "shire"
bpy.ops.wm.read_factory_settings(use_empty=True)
shapes=json.loads((root/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
shape=json.loads((root/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
d4={'vertices':[[s/math.sqrt(3) for s in v] for v in [[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]]],'faces':[[1,0,2],[0,1,3],[0,3,2],[1,2,3]],'faceValues':[2,4,3,1]}
# camera along -Y, Z up and X right
kinds=['d4','d6','d8','d10','d100','d12','d20']
positions=[(-3.6,0,1.4),(-1.2,0,1.4),(1.2,0,1.4),(3.6,0,1.4),(-2.4,0,-1.2),(0,0,-1.2),(2.4,0,-1.2)]
values=[2,6,8,7,9,12,20]
def frame(v,f):
    p=[v[i] for i in f];c=sum(p,Vector())/len(p);n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
    if n.dot(c)<0:n=-n
    if len(f)==4 and max((q-c).length for q in p)-min((q-c).length for q in p)<1e-6:up=((p[0]+p[1])/2-c).normalized()
    elif len(f)==4:up=(max(p,key=lambda a:(a-c).length)-c).normalized()
    else:up=(p[0]-c).normalized()
    right=up.cross(n)
    return right,up,n
for k,pos,val in zip(kinds,positions,values):
    before=set(bpy.context.scene.objects)
    file=root/'assets'/f'{theme}-{k}-v090.glb'
    bpy.ops.import_scene.gltf(filepath=str(file))
    added=set(bpy.context.scene.objects)-before
    s=d4 if k=='d4' else shape if k=='d20' else shapes['d10' if k=='d100' else k]
    v=[Vector((x,-z,y)) for x,y,z in s['vertices']]
    f=s['faces'][s['faceValues'].index(val)]
    x,y,n=frame(v,f)
    # Small off-axis view, showing neighboring faces and actual chamfers.
    back=(n+x*(.50 if k in ('d4','d6') else .28)+y*(.32 if k in ('d4','d6') else .18)).normalized()
    cy=(y-y.dot(back)*back).normalized();cx=cy.cross(back).normalized()
    src=Matrix((cx,cy,back)).transposed()
    tgt=Matrix((Vector((1,0,0)),Vector((0,0,1)),Vector((0,-1,0)))).transposed()
    rot=tgt@src.transposed()
    for o in added:
        if o.parent is None:
            # Keep the underlying scale relationship from Dice So Nice but
            # orient each model for clarity in the product lineup.
            o.scale=(.01,.01,.01);o.rotation_mode='QUATERNION';o.rotation_quaternion=rot.to_quaternion();o.location=pos
bpy.ops.object.camera_add(location=(0,-17,0.25))
cam=bpy.context.object
cam.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO';cam.data.ortho_scale=10.1;bpy.context.scene.camera=cam
def area(label,loc,power,color,size,target=(0,0,0)):
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=label
    o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Cool key',(-4,-5,7),1800,(.93,.96,1),7)
area('Soft sunlight rim',(4,1,6),2600,(1,.89,.69),5)
area('Fill',(0,-6,-4),850,(1,.9,.75),6)
area('Front soft',(3,-5,2),700,(1,1,1),4)
scene=bpy.context.scene;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.04,.04,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=False
scene.render.resolution_x=1500;scene.render.resolution_y=820;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.view_settings.exposure=-.35;scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(root/'docs'/f'{theme}-stone-collection-studio.png')
bpy.ops.render.render(write_still=True)
