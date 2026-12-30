from pathlib import Path
import json,sys,tempfile,zipfile,subprocess,shutil
base=Path(__file__).parent
with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(sys.argv[1]) as z:
 tmp=Path(tmp);assert json.loads(z.read('module.json'))['version']=='6.4.6'
 package=tmp/'node_modules/three';(package/'build').mkdir(parents=True)
 (package/'package.json').write_text('{"name":"three","type":"module","exports":{".":"./build/three.module.min.js"}}')
 for p in ['three.module.min.js','three.core.min.js']:(package/'build'/p).write_bytes(z.read('libs/'+p))
 d=json.loads(z.read('main.js.map'))
 for n,s in zip(d['sources'],d['sourcesContent']):
  if n.endswith(('/GLTFLoader.js','/BufferGeometryUtils.js','/SkeletonUtils.js')):
   p=package/n.split('node_modules/three/')[1];p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
 script=tmp/'test-special.mjs';shutil.copy(base/'test-special.mjs',script)
 subprocess.run(['node',str(script),*[str(p.resolve()) for p in [base.parent]]],check=True)
