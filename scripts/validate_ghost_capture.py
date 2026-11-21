"""Open the integration copy and run native fixed-pose capture/retry checks."""
import argparse
import json
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.unlink(missing_ok=True)
# Unsaved collision fixture verifies that proximity alone cannot capture through a wall.
bpy.ops.mesh.primitive_cube_add(size=1, location=(45.4, -33, 3.98))
wall = bpy.context.object
wall.name = 'Capture Diagnostic Wall'
wall.dimensions = (.08, 3, 3)
wall.game.physics_type = 'STATIC'
text = bpy.data.texts.new('native_ghost_capture.py')
text.write('from pathlib import Path\nOUTPUT = Path(' + repr(str(args.report.resolve())) + ')\n')
text.write((ROOT / 'tests/native_ghost_capture.py').read_text())
obj = bpy.data.objects.new('Native Capture Diagnostic', None)
bpy.context.scene.collection.objects.link(obj)
with bpy.context.temp_override(object=obj, active_object=obj):
    if bpy.ops.logic.python_component_register(component_name='native_ghost_capture.CaptureDiagnostic') != {'FINISHED'}:
        raise RuntimeError('Could not register capture diagnostic')


def run():
    bpy.ops.view3d.game_start()
    records = json.loads(args.report.read_text()) if args.report.exists() else []
    if not records or records[-1]['check'] != 'done':
        print('GHOST_CAPTURE_FAILED', records[-1:] or 'no result', flush=True)
        import os
        os._exit(1)
    print('GHOST_CAPTURE_PASSED', flush=True)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
