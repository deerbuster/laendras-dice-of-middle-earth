"""Render exact packaged GLBs in collection lineups, not Foundry screenshots."""
import bpy, math,json,struct,tempfile,sys
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
shapes=json.loads((ROOT/'scripts/collection-shapes.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
shapes['d20']=json.loads((ROOT/'scripts/shape.mjs').read_text().split('=',1)[1].strip().removesuffix(';'))
shapes['d4']={'vertices':[[s/math.sqrt(3) for s in v] for v in [[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]]],'faces':[[1,0,2],[0,1,3],[0,3,2],[1,2,3]],'faceValues':[2,4,3,1]}
theme=sys.argv[-1] if sys.argv[-1] in ('shire','lonely-mountain') else 'shire'
kinds=['d4','d6','d8','d10','d100','d12','d20']
positions=[(-3.6,0,1.4),(-1.2,0,1.4),(1.2,0,1.4),(3.6,0,1.4),(-2.4,0,-1.2),(0,0,-1.2),(2.4,0,-1.2)]
values=[2,6,8,6,7,12,20]
convert=lambda p:Vector((p[0],-p[2],p[1]))
def frame(v,f):
 p=[v[i] for i in f];c=sum(p,Vector())/len(p);n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
 if n.dot(c)<0:n=-n
 if len(f)==4 and max((q-c).length for q in p)-min((q-c).length for q in p)<1e-5:up=((p[0]+p[1])/2-c).normalized()
 elif len(f)==4:up=(max(p,key=lambda a:(a-c).length)-c).normalized()
 else:up=(p[0]-c).normalized()
 return up.cross(n),up,n
def masked_copy(source,dest,back):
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
 for kind,pos,val in zip(kinds,positions,values):
  s=shapes['d10' if kind=='d100' else kind];v=[Vector(t) for t in s['vertices']];f=s['faces'][s['faceValues'].index(val)]
  x,y,n=frame(v,f);back=(n+x*(.32 if kind in ('d4','d6') else .14)+y*(.21 if kind in ('d4','d6') else .08)).normalized()
  cy=(y-y.dot(back)*back).normalized();cx=cy.cross(back)
  src=Matrix((convert(cx),convert(cy),convert(back))).transposed();tgt=Matrix((Vector((1,0,0)),Vector((0,0,1)),Vector((0,-1,0)))).transposed();rot=tgt@src.transposed()
  name=f'{theme}-{kind}-v{"080" if kind=="d20" else "081"}.glb';p=Path(temp)/name;masked_copy(ROOT/'assets'/name,p,back)
  before=set(bpy.context.scene.objects);bpy.ops.import_scene.gltf(filepath=str(p));added=set(bpy.context.scene.objects)-before
  for o in added:
   if o.parent is None:
    o.scale=(.01,.01,.01);o.rotation_mode='QUATERNION';o.rotation_quaternion=rot.to_quaternion();o.location=pos
bpy.ops.object.camera_add(location=(0,-17,0.25));cam=bpy.context.object;cam.rotation_euler=Vector((0,1,0)).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=10.1;bpy.context.scene.camera=cam
def area(name,location,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=location)
    o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
area('Cool key',(-4,-5,7),1800,(.83,.9,1),4)
area('Warm trim',(4,1,6),2400,(1,.58,.25),3)
area('Front fill',(0,-6,-4),1100,(1,.9,.72),4)
area('Silver reflection',(-3,5,5),1800,(.85,.93,1),3)
scene=bpy.context.scene;scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.07,.07,.07,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
scene.render.engine='CYCLES';scene.cycles.samples=128;scene.cycles.use_denoising=False
scene.render.resolution_x=1600;scene.render.resolution_y=960;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.render.image_settings.file_format='PNG'
(ROOT/"docs").mkdir(exist_ok=True)
scene.render.filepath=str(ROOT/f'docs/{theme}-collection-studio.png')
bpy.ops.render.render(write_still=True)
