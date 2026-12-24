"""Convert the unit-radius Blender export to Dice So Nice 6.4.6 model coordinates.

The collider stays unit-radius. DSN applies scopedScale to the collider and
scopedScale/100 to GLTF models, and clones only scene.children[0].
"""
from pathlib import Path
import json
import struct
import sys
import numpy as np

def pack(source, dest):
    raw = Path(source).read_bytes()
    magic, ver, size = struct.unpack_from('<4sII', raw)
    assert magic == b'glTF' and ver == 2 and size == len(raw)
    n, t = struct.unpack_from('<II', raw, 12)
    assert t == 0x4e4f534a
    data = json.loads(raw[20:20+n])
    q = 20+n
    bl, bt = struct.unpack_from('<II', raw, q)
    assert bt == 0x004e4942
    payload = bytearray(raw[q+8:q+8+bl])
    assert len(payload) == bl
    assert len(data['scenes']) == 1 and len(data['scenes'][0]['nodes']) == 5
    assert all(not any(k in node for k in ('scale','translation','rotation','matrix')) for node in data['nodes'])
    positions = {p['attributes']['POSITION'] for m in data['meshes'] for p in m['primitives']}
    for index in positions:
        a = data['accessors'][index]
        b = data['bufferViews'][a['bufferView']]
        assert a['componentType'] == 5126 and a['type'] == 'VEC3' and b['buffer'] == 0
        arr = np.ndarray((a['count'],3), dtype='<f4', buffer=payload,
                         offset=b.get('byteOffset',0)+a.get('byteOffset',0),
                         strides=(b.get('byteStride',12),4))
        assert np.max(np.linalg.norm(arr,axis=1)) < 1.1
        arr *= 100
        a['min'] = arr.min(axis=0).tolist()
        a['max'] = arr.max(axis=0).tolist()
    scene = data['scenes'][0]
    root = len(data['nodes'])
    data['nodes'].append({'name':'One Ring D20', 'children':scene['nodes']})
    scene['nodes'] = [root]
    blob = json.dumps(data, separators=(',',':')).encode()
    blob += b' ' * (-len(blob) % 4)
    payload += b'\x00' * (-len(payload) % 4)
    total = 12+8+len(blob)+8+len(payload)
    Path(dest).write_bytes(struct.pack('<4sII',b'glTF',2,total)+struct.pack('<II',len(blob),0x4e4f534a)+blob+struct.pack('<II',len(payload),0x004e4942)+payload)
    print('Packed one root with five meshes at radius 100 for DSN 6.4.6.')
if __name__ == '__main__':
    pack(sys.argv[1],sys.argv[2])
