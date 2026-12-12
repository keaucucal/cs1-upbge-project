"""Assemble the teammate's 11/19 scene into a new, self-contained playable copy."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / '鬼_動補_1119.blend'


def build(output):
    if bpy.app.background:
        raise RuntimeError('Component registration requires foreground UPBGE; omit -b')
    if output.exists():
        raise FileExistsError(f'Preserve existing output; choose a new path: {output}')
    if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
        raise RuntimeError('Open 鬼_動補_1119.blend as the source')
    sys.path.insert(0, str(ROOT / 'game_ui'))
    import build_escape
    scene = bpy.context.scene
    for name in ('player', 'player_camera_firstperson', 'Ghost', 'Ghost_Armature', 'Navmesh',
                 'Reticle_UI', 'REAL_Camera_Exterior'):
        if name not in scene.objects:
            raise RuntimeError(f'Source scene missing required object: {name}')
    if not any(c.module == 'ghost_pursuit_controller.update' for c in scene.objects['Ghost'].game.controllers):
        raise RuntimeError('Ghost source controller attachment differs from inspected 11/19 scene')
    source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    build_escape.build(ROOT / '3d建模')
    # 玩家出生於正門口內側 (44.20, -14.50, 3.98) 面朝大廳南方 (-Y)；鬼出生於大廳中間偏南 (43.50, -42.50, 3.92)
    scene.objects['delta_start'].location = (44.20, -14.50, 3.98)
    scene.objects['delta_start'].rotation_euler = (0.0, 0.0, math.pi)
    scene.objects['player'].location = (44.20, -14.50, 3.98)
    scene.objects['player'].rotation_euler = (0.0, 0.0, math.pi)
    scene.objects['Ghost'].location = (43.50, -42.50, 3.92)
    scene.objects['Ghost'].rotation_euler = (0.0, 0.0, math.pi / 2)
    for comp in scene.objects['player'].game.components:
        if comp.module == 'character_controller_basic' and 'Move Speed' in comp.properties:
            comp.properties['Move Speed'].value = 0.042
    # The teammate player is 1.42m tall; set return floor centers per floor (1F=3.99, B1=-1.90).
    scene.objects['office_door_outside'].location.z = 3.99
    scene.objects['lab_door_outside'].location.z = 3.99
    scene.objects['power_door_outside'].location.z = -1.90
    for room in ('office', 'power', 'lab'):
        scene.objects[room + '_inside'].location.z = .74
    image = bpy.data.images.load(str(ROOT / 'game_ui/labels.png'))
    image.name = 'Delta UI Labels'
    image.use_fake_user = True
    image.pack()
    exam_path = ROOT / 'game_ui' / 'exam_paper.png'
    if exam_path.is_file() and 'Delta Exam Paper' not in bpy.data.images:
        exam_img = bpy.data.images.load(str(exam_path))
        exam_img.name = 'Delta Exam Paper'
        exam_img.use_fake_user = True
        exam_img.pack()
    for img_file, img_name in (
        ('minimap_1f.png', 'Delta Minimap 1F'),
        ('minimap_static.png', 'Delta Minimap Static'),
    ):
        img_path = ROOT / 'game_ui' / img_file
        if img_path.is_file() and img_name not in bpy.data.images:
            mm_img = bpy.data.images.load(str(img_path))
            mm_img.name = img_name
            mm_img.use_fake_user = True
            mm_img.pack()
    icons_dir = ROOT / 'game_ui' / 'icons'
    if icons_dir.is_dir():
        for icon_path in sorted(icons_dir.glob('*.png')):
            icon_img = bpy.data.images.load(str(icon_path))
            icon_img.name = f'Delta Item Icon {icon_path.stem}'
            icon_img.use_fake_user = True
            icon_img.pack()
    files = [ROOT / 'game_ui' / n for n in (
        'round_ui.py', 'escape_flow.py', 'escape_runtime.py',
        'minimap.py', 'intro.py', 'round_camera.py', 'round_audio.py',
    )]
    files += [ROOT / 'scripts' / n for n in ('ghost_pursuit_controller.py', 'character_controller_basic.py',
                                            'character_controller_first_person_camera.py')]
    hashes = {}
    for path in files:
        text = bpy.data.texts.get(path.name)
        if text is None:
            text = bpy.data.texts.new(path.name)
        text.clear()
        text.write(path.read_text())
        text.use_fake_user = True
        text.filepath = ''
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(text.as_string().encode()).hexdigest()
    ui = bpy.data.objects.new('Delta Round UI', None)
    scene.collection.objects.link(ui)
    with bpy.context.temp_override(object=ui, active_object=ui):
        if bpy.ops.logic.python_component_register(component_name='round_ui.RoundUI') != {'FINISHED'}:
            raise RuntimeError('Could not register shared round UI')
    for key, asset in [('intro_movie', 'assets/opening.mp4'), ('escape_movie', 'assets/escape.mov'),
                       ('audio_dir', '音效'),
                       ('escape_font', 'assets/fonts/NotoSansTC.ttf'),
                       ('eye_tracker_script', 'scripts/eye_tracker_daemon.py')]:
        build_escape.property_value(ui, key, '//' + os.path.relpath(ROOT / asset, output.parent))
    for text in bpy.data.texts:
        text.filepath = ''
    scene.camera = scene.objects['REAL_Camera_Exterior']
    scene.game_settings.show_mouse = True
    scene.game_settings.logic_step_max = 2
    scene.game_settings.physics_step_max = 2
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.shading.use_scene_lights = False
                area.spaces.active.shading.use_scene_world = False
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    report = {'source': str(SOURCE), 'source_sha256': source_hash, 'output': str(output),
              'embedded_sha256': hashes, 'objects': len(scene.objects),
              'engine': bpy.app.version_string, 'source_preserved': hashlib.sha256(SOURCE.read_bytes()).hexdigest() == source_hash}
    output.with_suffix('.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print('GHOST_BUILD_SAVED', str(output), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--quit', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    build(args.output.resolve())
    if args.quit:
        bpy.app.timers.register(lambda: (bpy.ops.wm.quit_blender(), None)[1], first_interval=0.2)
