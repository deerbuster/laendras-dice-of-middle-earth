"""Optional real-loader test using a user-provided ZIP of installed DSN 6.4.6.
Requires Node.js; third-party source files remain in a temporary directory.
"""
import json
import re
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

root=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(sys.argv[1]) as z:
    tmp=pathlib.Path(tmp)
    assert json.loads(z.read('module.json'))['version']=='6.4.6'
    package=tmp/'node_modules/three'
    (package/'build').mkdir(parents=True)
    (package/'package.json').write_text('{"name":"three","type":"module","exports":{".":"./build/three.module.min.js"}}')
    for p in ['three.module.min.js','three.core.min.js']:
        (package/'build'/p).write_bytes(z.read('libs/'+p))
    d=json.loads(z.read('main.js.map'))
    for n,s in zip(d['sources'],d['sourcesContent']):
        if n.endswith(('/GLTFLoader.js','/BufferGeometryUtils.js','/SkeletonUtils.js')):
            p=package/n.split('node_modules/three/')[1]
            p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
    # Native tetrahedron mapping is taken directly from the supplied version.
    model_src=next(s for n,s in zip(d['sources'],d['sourcesContent']) if n.endswith('/DiceModels.js'))
    d4=model_src.split('export const DICE_SHAPE')[1].split('"d4":')[1].split('"d6":')[0]
    native={}
    for name in ['vertices','faces','faceValues','rotationCombinations']:
        pattern=r'rotationCombinations: (\{.*?\})' if name=='rotationCombinations' else rf'{name}: (\[.*?\]),\s*(?:faces|skipLastFaceIndex|rotationCombinations)'
        native[name]=json.loads(re.search(pattern,d4,re.S)[1])
    native['faces']=[f[:-1] for f in native['faces']]
    native_path=tmp/'native-d4.json';native_path.write_text(json.dumps(native))
    script=tmp/'test_collection_loader.mjs'
    shutil.copyfile(root/'tools/test_collection_loader.mjs',script)
    subprocess.run(['node',str(script),str(root),str(native_path)],check=True)

    script=tmp/"test_khazad_loader.mjs"
    shutil.copyfile(root/"tools/test_khazad_loader.mjs",script)
    subprocess.run(["node",str(script),str(root)],check=True)

    script=tmp/"test_khazad_collection_loader.mjs"
    shutil.copyfile(root/"tools/test_khazad_collection_loader.mjs",script)
    subprocess.run(["node",str(script),str(root),str(native_path)],check=True)

    script=tmp/"test_rivendell_loader.mjs"
    shutil.copyfile(root/"tools/test_rivendell_loader.mjs",script)
    subprocess.run(["node",str(script),str(root)],check=True)

    script=tmp/"test_rivendell_collection_loader.mjs"
    shutil.copyfile(root/"tools/test_rivendell_collection_loader.mjs",script)
    subprocess.run(["node",str(script),str(root),str(native_path)],check=True)

    script=tmp/"test_landmark_stone_collection_loader.mjs"
    shutil.copyfile(root/"tools/test_landmark_stone_collection_loader.mjs",script)
    subprocess.run(["node",str(script),str(root),str(native_path)],check=True)
