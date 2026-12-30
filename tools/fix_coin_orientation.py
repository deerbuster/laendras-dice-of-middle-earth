"""Repair 6.4.6 two-sided GLBs to be authored along Z before DSN's X+90 rotation.
Usage: python fix_coin_orientation.py MODULE_ROOT [MODULE_ROOT ...].
Only the glTF scene graph is changed. Geometry, materials and textures remain intact.
"""
from pathlib import Path
import sys, math
from build_special import read,write
MARKER='DSN d2 authoring orientation | X -90 degrees'
def orient(j):
    root=j['nodes'][j['scenes'][j.get('scene',0)]['nodes'][0]]
    children=root.get('children',[])
    if len(children)==1 and j['nodes'][children[0]].get('name')==MARKER:return False
    assert children and 'mesh' not in root, 'Expected a grouped medallion scene'
    j['nodes'].append({'name':MARKER,'rotation':[-math.sqrt(.5),0,0,math.sqrt(.5)],'children':children})
    root['children']=[len(j['nodes'])-1]
    return True
if __name__=='__main__':
    for arg in sys.argv[1:]:
        root=Path(arg);count=0
        for shape in ('d2','dc'):
            for p in sorted((root/'assets').glob(f'*-{shape}-special.glb')):
                j,b=read(p)
                if orient(j):write(p,j,b);count+=1
        print(root.name, count, 'two-sided GLBs rotated to DSN authoring convention')
