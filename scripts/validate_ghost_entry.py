"""Open an integration copy and run native automated menu/intro/gaze checks."""
import argparse
import json
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--skip-intro', action='store_true')
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.unlink(missing_ok=True)
text = bpy.data.texts.new('native_ghost_entry.py')
text.write('from pathlib import Path\nOUTPUT = Path(' + repr(str(args.report.resolve())) + ')\nSKIP = ' + repr(args.skip_intro) + '\n')
text.write((ROOT / 'tests/native_ghost_entry.py').read_text())
obj = bpy.data.objects.new('Native Entry Diagnostic', None)
bpy.context.scene.collection.objects.link(obj)
with bpy.context.temp_override(object=obj, active_object=obj):
    if bpy.ops.logic.python_component_register(component_name='native_ghost_entry.EntryDiagnostic') != {'FINISHED'}:
        raise RuntimeError('Could not register diagnostic')


def run():
    bpy.ops.view3d.game_start()
    records = json.loads(args.report.read_text()) if args.report.exists() else []
    if not records or records[-1]['check'] != 'done':
        print('GHOST_ENTRY_FAILED', records[-1:] or 'no result', flush=True)
        import os
        os._exit(1)
    print('GHOST_ENTRY_PASSED', flush=True)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=1)
