"""UPBGE foreground diagnostic; open generated scene, then --python this script.

Runs actual intro completion and scripted scene interactions. The driver teleports
to fixed standoffs, waits for physics, checks the first ray hit, then applies the
same public action as E. This does not replace a human keyboard/mouse playtest.
"""
from pathlib import Path
import argparse
import sys
import bpy

if bpy.app.background:
    raise RuntimeError('Run UPBGE in foreground; omit -b')

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--skip-intro', action='store_true', help='Diagnostic fast mode; opening coverage is independent')
parser.add_argument('--artifacts', type=Path, default=ROOT / 'artifacts/native')
arguments = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
options = parser.parse_args(arguments)
options.artifacts.mkdir(parents=True, exist_ok=True)
(options.artifacts / 'native-gameplay.json').unlink(missing_ok=True)
module = bpy.data.texts.new('native_validation.py')
module.write('from pathlib import Path\nARTIFACT_ROOT = Path(' + repr(str(options.artifacts.resolve())) + ')\n')
module.write('DIAGNOSTIC_SKIP = ' + repr(options.skip_intro) + '\n')
module.write((ROOT / 'tests/native_gameplay.py').read_text())
obj = bpy.data.objects.new('Native Validation Driver', None)
bpy.context.scene.collection.objects.link(obj)
with bpy.context.temp_override(object=obj, active_object=obj):
    result = bpy.ops.logic.python_component_register(component_name='native_validation.NativeSmoke')
    if result != {'FINISHED'}:
        raise RuntimeError('Could not register native validation driver')


def run():
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
    bpy.ops.view3d.game_start()
    import json
    records = json.loads((options.artifacts / 'native-gameplay.json').read_text())
    if not records or records[-1].get('kind') != 'done' or records[-1].get('phase') != 'success':
        print('NATIVE_VALIDATION_FAILED', records[-1] if records else 'no records', flush=True)
        import os
        os._exit(1)
    print('NATIVE_VALIDATION_PASSED', flush=True)
    # The diagnostic is never saved over the generated playable scene.
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
