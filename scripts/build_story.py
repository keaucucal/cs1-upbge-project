"""Run with UPBGE -b artifacts/ghost-escape.blend -P scripts/build_story.py."""
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath).resolve() == root/'artifacts/ghost-escape.blend'
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        shading = area.spaces.active.shading
        # Rendered reopens in Solid. Material Preview persists, and the launcher
        # switches to full Eevee rendering immediately before game_start.
        shading.type = 'MATERIAL'
        shading.use_scene_lights = shading.use_scene_world = True
        shading.use_scene_lights_render = shading.use_scene_world_render = True
for script in ('game_ui/escape_flow.py', 'game_ui/escape_runtime.py', 'game_ui/field_hud.py', 'game_ui/phone.py', 'game_ui/minimap.py',
               'game_ui/round_audio.py', 'game_ui/round_camera.py', 'game_ui/round_ui.py', 'game_ui/story_art.py',
               'scripts/character_controller_basic.py', 'scripts/character_controller_first_person_camera.py',
               'scripts/ghost_pursuit_controller.py'):
    path = root / script
    source = path.read_text(encoding='utf-8')
    compile(source, str(path), 'exec')
    text = bpy.data.texts.get(path.name) or bpy.data.texts.new(path.name)
    text.from_string(source)
    text.filepath = ''
    text.use_fake_user = True
for name in ('handset','iris','marker','mask','sclera','smear','wordmark'):
    image = bpy.data.images.load(str(root/'game_ui'/(name+'.png')))
    image.name = 'Delta Menu ' + name
    image.colorspace_settings.name = 'Non-Color'
    image.use_fake_user = True
    image.pack()
    image.filepath = '//../game_ui/' + name + '.png'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'artifacts/v15-story.blend'), compress=True, copy=True)
