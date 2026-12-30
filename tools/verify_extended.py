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
 # Extract the genuine DicePreset class from the supplied DSN installation.
 # Stubs are only for unrelated shader/asset hooks; model loading and its rotation are real.
 preset=next(s for n,s in zip(d['sources'],d['sourcesContent']) if n.endswith('/DicePreset.js'))
 (tmp/'DicePreset.mjs').write_text(preset.replace("import { ShaderUtils } from './ShaderUtils';","const ShaderUtils = {applyDiceSoNiceShader(){}};").replace("import { AssetsLoader } from '../AssetsLoader.js';","const AssetsLoader = {};"))
 for filename in ('DiceModels','DiceShapeLibrary','DiceDefaultPresets'):
  s=next(s for n,s in zip(d['sources'],d['sourcesContent']) if n.endswith('/'+filename+'.js'))
  (tmp/(filename+'.mjs')).write_text(s.replace('./DiceModels.js','./DiceModels.mjs').replace('./DicePreset.js','./DicePreset.mjs'))
 script=tmp/'test-extended.mjs';shutil.copy(base/'test-extended.mjs',script)
 subprocess.run(['node',str(script),*[str(p.resolve()) for p in (list(map(Path,sys.argv[2:])) or ([base.parent] if (base.parent/'module.json').exists() else sorted(base.glob('laendras-*'))))]],check=True)
