"""Assemble the teammate's 11/19 scene into a new, self-contained playable copy."""
import argparse
import hashlib
import json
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
    original_spawn = scene.objects['player'].matrix_world.copy()
    build_escape.build(ROOT / '3d建模')
    # Keep the teammate's player dimensions, pose, collision and stair geometry.
    scene.objects['delta_start'].matrix_world = original_spawn
    # The teammate player is 1.42m tall; old return centers penetrated the floor.
    for room in ('office', 'power', 'lab'):
        scene.objects[room + '_door_outside'].location.z = 3.99
        scene.objects[room + '_inside'].location.z = .74
    image = bpy.data.images.load(str(ROOT / 'game_ui/labels.png'))
    image.name = 'Delta UI Labels'
    image.use_fake_user = True
    image.pack()
    files = [ROOT / 'game_ui' / n for n in ('round_ui.py', 'escape_flow.py', 'escape_runtime.py', 'intro.py', 'round_camera.py')]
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
    for key, asset in [('intro_movie', 'assets/opening.mp4'), ('escape_font', 'assets/fonts/NotoSansTC.ttf'),
                       ('eye_tracker_script', 'scripts/eye_tracker_daemon.py')]:
        build_escape.property_value(ui, key, '//' + os.path.relpath(ROOT / asset, output.parent))
    for text in bpy.data.texts:
        text.filepath = ''
    scene.camera = scene.objects['REAL_Camera_Exterior']
    scene.game_settings.show_mouse = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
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
        bpy.ops.wm.quit_blender()
