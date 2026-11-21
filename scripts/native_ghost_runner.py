"""Shared UPBGE setup and completion checks for unsaved native diagnostics."""
import json
import os
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]


def launch(driver, component, report, label, *, settings=None, success=None):
    if bpy.app.background:
        raise RuntimeError('Native diagnostics require foreground UPBGE; omit -b')
    report = report.resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    report.unlink(missing_ok=True)
    text = bpy.data.texts.new(driver + '.py')
    text.write('from pathlib import Path\nROOT = Path(' + repr(str(ROOT))
               + ')\nOUTPUT = Path(' + repr(str(report)) + ')\n')
    for name, value in (settings or {}).items():
        text.write(name + ' = ' + repr(value) + '\n')
    text.write((ROOT / 'tests' / (driver + '.py')).read_text())
    obj = bpy.data.objects.new('Native ' + component, None)
    bpy.context.scene.collection.objects.link(obj)
    with bpy.context.temp_override(object=obj, active_object=obj):
        if bpy.ops.logic.python_component_register(component_name=driver + '.' + component) != {'FINISHED'}:
            raise RuntimeError('Could not register ' + driver)

    def run():
        bpy.ops.view3d.game_start()
        try:
            records = json.loads(report.read_text()) if report.exists() else []
            if (not isinstance(records, list) or not records
                    or not isinstance(records[-1], dict) or records[-1].get('check') != 'done'):
                raise RuntimeError(records[-1:] or 'no result')
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            print(label + '_FAILED', str(error), flush=True)
            os._exit(1)
        print(success or label + '_PASSED', flush=True)
        bpy.ops.wm.quit_blender()

    bpy.app.timers.register(run, first_interval=1)
