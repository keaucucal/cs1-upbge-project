"""Run native camera lifecycle checks using an explicit synthetic UDP process."""
import argparse
import json
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
parser.add_argument('--python', default='/usr/bin/python3')
parser.add_argument('--recovery', action='store_true', help='Exercise faults, reconnect and room freshness')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.unlink(missing_ok=True)
driver = 'native_ghost_camera_recovery' if args.recovery else 'native_ghost_camera'
text = bpy.data.texts.new(driver + '.py')
text.write('from pathlib import Path\nROOT = Path(' + repr(str(ROOT)) + ')\nOUTPUT = Path(' + repr(str(args.report.resolve())) + ')\nPYTHON = ' + repr(args.python) + '\n')
text.write((ROOT / 'tests' / (driver + '.py')).read_text())
obj = bpy.data.objects.new('Native Camera Diagnostic', None)
bpy.context.scene.collection.objects.link(obj)
with bpy.context.temp_override(object=obj, active_object=obj):
    if bpy.ops.logic.python_component_register(component_name=driver + '.CameraDiagnostic') != {'FINISHED'}:
        raise RuntimeError('Could not register diagnostic')


def run():
    bpy.ops.view3d.game_start()
    records = json.loads(args.report.read_text()) if args.report.exists() else []
    if not records or records[-1].get('check') != 'done':
        print('CAMERA_NATIVE_FAILED', records[-1:] or 'no result', flush=True)
        import os
        os._exit(1)
    print('CAMERA_NATIVE_PASSED_SIMULATION_ONLY', flush=True)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
