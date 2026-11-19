"""Run from UPBGE with the original test scene open to build the UI copy."""

from pathlib import Path

import bpy
import sys
import os


HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
SCENES = HERE.parent / "3D場景/upbge測試/1027"
SOURCE = SCENES / "台達場景UPBGE測試.blend"
OUTPUT = SCENES / "台達場景逃脫整合.blend"


def gate_controls(text_name, update_signature, prepare=""):
    text = bpy.data.texts[text_name]
    source = text.as_string().replace("import bge\n", "import bge\nimport round_ui\n", 1)
    if source.count(update_signature) != 1:
        raise RuntimeError(f"Could not locate update() in {text_name}")
    source = source.replace(
        update_signature,
        update_signature
        + "        if not round_ui.is_playing(bge.logic.getCurrentScene()):\n"
        + "            return\n"
        + prepare,
    )
    text.clear()
    text.write(source)


def build():
    if bpy.app.background:
        raise RuntimeError("UPBGE 0.50 component registration requires a foreground window; omit -b")
    if OUTPUT.exists():
        raise FileExistsError(f"Preserve existing output; choose a new OUTPUT path: {OUTPUT}")
    sys.path.insert(0, str(HERE))
    import build_escape
    if Path(bpy.data.filepath).resolve() != SOURCE:
        raise RuntimeError("Open the original UPBGE test scene before building the UI copy")

    scene = bpy.context.scene
    player = scene.objects["球體"]
    # Room aisles are built to ordinary human scale; retain height and controls.
    player.scale.x *= .6
    player.scale.y *= .6
    scene.objects["REAL_Camera_Exterior"]
    scene.objects["REAL_Camera_Courtyard"].location.z = 1.25

    image = bpy.data.images.load(str(HERE / "labels.png"))
    image.name = "Delta UI Labels"
    image.use_fake_user = True
    image.pack()

    for name in ('round_ui.py', 'escape_flow.py', 'escape_runtime.py', 'intro.py'):
        path = HERE / name
        if path.exists():
            script = bpy.data.texts.load(str(path))
            script.use_fake_user = True
    build_escape.build(PROJECT_ROOT / '3d建模')

    ui = bpy.data.objects.new("Delta Round UI", None)
    scene.collection.objects.link(ui)
    with bpy.context.temp_override(object=ui, active_object=ui):
        result = bpy.ops.logic.python_component_register(component_name="round_ui.RoundUI")
    if result != {"FINISHED"} or not ui.game.components:
        raise RuntimeError("Could not register the UI component")

    build_escape.property_value(ui, 'intro_movie', '//' + os.path.relpath(PROJECT_ROOT / 'assets/opening.mp4', OUTPUT.parent))
    build_escape.property_value(ui, 'escape_font', '//' + os.path.relpath(PROJECT_ROOT / 'assets/fonts/NotoSansTC.ttf', OUTPUT.parent))

    gate_controls("character_controller_basic.py", "    def update(self):\n")
    gate_controls(
        "character_controller_first_person_camera.py",
        '    def update(self):\n        """Update Function"""\n',
        # Warping the cursor can leave the menu's mouse position cached.
        '        position = tuple(bge.logic.mouse.position)\n'
        '        previous = getattr(self, "ui_mouse_position", None)\n'
        '        self.ui_mouse_position = position\n'
        '        if previous is None:\n'
        '            round_ui.center_mouse()\n'
        '        if previous is None or position == previous:\n'
        '            return\n',
    )
    # Keep embedded scripts self-contained when UPBGE's auto-reload is enabled.
    for text in bpy.data.texts:
        text.filepath = ""
    scene.camera = scene.objects['REAL_Camera_Exterior']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
    scene.game_settings.show_mouse = True
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT), compress=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--quit', action='store_true', help='Close UPBGE after successfully saving')
    arguments = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    options = parser.parse_args(arguments)
    OUTPUT = options.output.resolve()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    build()
    if options.quit:
        bpy.ops.wm.quit_blender()
