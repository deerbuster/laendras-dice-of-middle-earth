"""Offline side-by-side render of the published and test GLBs.
Requires Blender. The existing runtime face-normal mask is emulated per camera
by removing only rear-facing numeral triangles from temporary render copies.
"""
import bpy, math,json,struct,tempfile
from pathlib import Path
from mathutils import Vector,Matrix
from array import array
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
s=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
v=[Vector(x) for x in s['vertices']]
f=s['faces'][s['faceValues'].index(1)]
c=sum((v[i] for i in f),Vector())/3;n=c.normalized()
up=(v[f[0]]-c).normalized();right=up.cross(n)
back=(n+right*.20+up*.10).normalized()
cy=(up-up.dot(back)*back).normalized();cx=cy.cross(back)
convert=lambda p:Vector((p[0],-p[2],p[1]))
src=Matrix((convert(cx),convert(cy),convert(back))).transposed()
tgt=Matrix((Vector((1,0,0)),Vector((0,0,1)),Vector((0,-1,0)))).transposed()
rot=tgt@src.transposed()
def masked_copy(source,dest):
    raw=source.read_bytes();jn=struct.unpack_from('<I',raw,12)[0];d=json.loads(raw[20:20+jn])
    b=bytearray(raw[28+jn:])
    def items(i):
        a=d['accessors'][i];bv=d['bufferViews'][a['bufferView']]
        size={5126:4,5125:4,5123:2,5121:1}[a['componentType']]
        count={'SCALAR':1,'VEC3':3}[a['type']]
        fmt='<'+{5126:'f',5125:'I',5123:'H',5121:'B'}[a['componentType']]*count
        off=bv.get('byteOffset',0)+a.get('byteOffset',0)
        return [struct.unpack_from(fmt,b,off+j*bv.get('byteStride',size*count)) for j in range(a['count'])]
    for mesh in d['meshes']:
        for p in mesh['primitives']:
            a=p.get('attributes',{})
            if '_FACE_NORMAL' not in a:continue
            norms=items(a['_FACE_NORMAL']);idx=items(p['indices'])
            ix=[t[0] for t in idx]
            show=[x for j in range(0,len(ix),3) if Vector(norms[ix[j]]).dot(back)>.10 for x in ix[j:j+3]]
            while len(b)%4:b.append(0)
            view=len(d['bufferViews']);d['bufferViews'].append({'buffer':0,'byteOffset':len(b),'byteLength':len(show)*4,'target':34963})
            b.extend(struct.pack('<'+'I'*len(show),*show))
            p['indices']=len(d['accessors']);d['accessors'].append({'bufferView':view,'componentType':5125,'count':len(show),'type':'SCALAR'})
    while len(b)%4:b.append(0)
    d['buffers'][0]['byteLength']=len(b)
    j=json.dumps(d,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
    dest.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(b),0x004e4942)+b)
with tempfile.TemporaryDirectory() as temp:
    for index,name in enumerate(['one-ring-d20-v033.glb','one-ring-d20-v072.glb']):
        p=Path(temp)/name;masked_copy(ROOT/'assets'/name,p)
        before=set(bpy.context.scene.objects);bpy.ops.import_scene.gltf(filepath=str(p))
        added=set(bpy.context.scene.objects)-before
        for o in added:
            if o.parent is None:
                o.scale=(.01,.01,.01);o.rotation_mode='QUATERNION';o.rotation_quaternion=rot.to_quaternion();o.location=(2.25*(index-.5),0,0)
bpy.ops.object.camera_add(location=(0,-7,0))
cam=bpy.context.object;cam.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=4.8
bpy.context.scene.camera=cam
def area(name,location,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=location)
    o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
area('Cool key',(-3,-4,4),850,(.83,.9,1),4)
area('Warm trim',(4,1,3),1000,(1,.58,.25),3)
area('Front fill',(0,-4,-2),550,(1,.9,.72),4)
area('Silver reflection',(-2,3,2),650,(.85,.93,1),3)
scene=bpy.context.scene;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.07,.07,.07,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=False
scene.render.resolution_x=1200;scene.render.resolution_y=620;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(ROOT/'docs/one-ring-border-comparison.png')
bpy.ops.render.render(write_still=True)
