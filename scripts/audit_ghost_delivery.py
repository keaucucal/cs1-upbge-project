"""UPBGE read-only audit: packaged scene must embed the packaged runtime sources."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--package', type=Path, required=True)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
root = args.package.resolve()
sys.path.insert(0, str(root / 'scripts'))
from package_ghost_delivery import verify
manifest = verify(root)
build = json.loads((root / 'artifacts/ghost-escape.json').read_text(encoding='utf-8'))
if Path(bpy.data.filepath).resolve() != (root / 'artifacts/ghost-escape.blend').resolve():
    raise RuntimeError('Open the packaged scene before auditing')
report = {'scene_sha256': hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(), 'engine': bpy.app.version_string, 'embedded': {}, 'paths': {}, 'webcam_test': 'NOT RUN'}
for name, expected in build['embedded_sha256'].items():
    text = bpy.data.texts.get(Path(name).name)
    actual = hashlib.sha256(text.as_string().encode()).hexdigest() if text else None
    shipped = hashlib.sha256((root / name).read_bytes()).hexdigest()
    if actual != expected or shipped != expected:
        raise RuntimeError(f'Embedded source mismatch: {name}')
    report['embedded'][name] = actual
scene = bpy.context.scene
for name in ('player', 'player_camera_firstperson', 'Ghost', 'Ghost_Armature', 'Navmesh', 'Reticle_UI', 'Delta Round UI'):
    if name not in scene.objects:
        raise RuntimeError(f'Missing runtime object: {name}')
if not any(c.module == 'ghost_pursuit_controller.update' for c in scene.objects['Ghost'].game.controllers):
    raise RuntimeError('Ghost module is not attached')
modules = {Path(name).stem for name in build['embedded_sha256']}
report['bindings'] = []
for obj in scene.objects:
    for component in obj.game.components:
        if component.module not in modules:
            raise RuntimeError(f'Unshipped component module: {obj.name}: {component.module}')
        report['bindings'].append({'object': obj.name, 'module': component.module, 'component': component.name})
    for controller in obj.game.controllers:
        if controller.type == 'PYTHON':
            if controller.mode != 'MODULE' or controller.module.split('.')[0] not in modules:
                raise RuntimeError(f'Unshipped Python controller: {obj.name}: {controller.name}')
            report['bindings'].append({'object': obj.name, 'module': controller.module})
ui = scene.objects['Delta Round UI']
for key, relative in [('intro_movie', 'assets/opening.mp4'), ('escape_font', 'assets/fonts/NotoSansTC.ttf'),
                      ('eye_tracker_script', 'scripts/eye_tracker_daemon.py')]:
    path = Path(bpy.path.abspath(ui.game.properties[key].value)).resolve()
    if path != (root / relative).resolve() or not path.is_file():
        raise RuntimeError(f'Broken portable runtime path: {key}')
    report['paths'][key] = relative
unpacked = [i.name for i in bpy.data.images if i.source == 'FILE' and not i.packed_file]
if unpacked or bpy.data.libraries:
    raise RuntimeError(f'External image/library dependency: {unpacked}')
report['packed_file_images'] = sum(i.source == 'FILE' and bool(i.packed_file) for i in bpy.data.images)
report['status'] = 'PACKAGED_SCENE_AUDIT_PASSED'
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(report['status'], flush=True)
