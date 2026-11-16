"""Campus realistic v5 -- Blender 4.5 / 5.x.
Unzip the whole package, open this file in Blender's Text Editor and Run Script.
If Blender cannot locate the GLB, a file picker opens automatically.
Optional command line: blender --background --python setup_blender_v5.py -- /path/school_realistic_v5.glb
The script uses a new scene. It never re-imports a v5 scene already loaded.
Validation: isolated path/node regressions passed; full Blender execution untested.
"""
import bpy
import os
import sys
import math
import traceback
from bpy.props import StringProperty

MODEL_NAME = 'school_realistic_v5.glb'
# Optional override. Normally leave empty; the script finds its adjacent GLB.
MODEL_PATH = ''
ENABLE_FOG = True
ENABLE_BLOOM = True
AUTO_SAVE_NEW_FILE = True
SCRIPT_VERSION = '5.0'


def existing_v5_scene():
    current = bpy.context.scene
    if str(current.get('campus_realistic_version', '')).startswith('5.'):
        return current
    # Also recognise a GLB that was imported manually, without requiring path lookup.
    for obj in current.objects:
        if obj.name.startswith('V5_Middle_Return_Walkway'):
            return current
    for scene in bpy.data.scenes:
        if str(scene.get('campus_realistic_version', '')).startswith('5.'):
            return scene
    return None


def model_candidates():
    candidates = []
    folders = []
    def add_folder(path):
        if path:
            folders.append(os.path.dirname(os.path.abspath(bpy.path.abspath(path))))
    if MODEL_PATH:
        candidates.append(bpy.path.abspath(MODEL_PATH))
    if '--' in sys.argv:
        tail = sys.argv[sys.argv.index('--') + 1:]
        if tail and tail[0].lower().endswith('.glb'):
            candidates.append(os.path.abspath(tail[0]))
    # IMPORTANT: Text.filepath is authoritative. __file__ can be just '\\setup_blender.py'.
    space = getattr(bpy.context, 'space_data', None)
    active_text = getattr(space, 'text', None)
    if active_text is not None:
        add_folder(active_text.filepath)
    for text in bpy.data.texts:
        if text.name.startswith('setup_blender_v5') or text.name.startswith('setup_blender'):
            add_folder(text.filepath)
    script_file = globals().get('__file__', '')
    if script_file and os.path.isfile(script_file):
        add_folder(script_file)
    if bpy.data.filepath:
        add_folder(bpy.data.filepath)
    folders.append(os.path.abspath(os.getcwd()))
    for folder in folders:
        candidates.append(os.path.join(folder, MODEL_NAME))
        candidates.append(os.path.join(folder, 'v5', MODEL_NAME))
    return list(dict.fromkeys(os.path.normpath(p) for p in candidates))


def find_model():
    return next((p for p in model_candidates() if os.path.isfile(p)), None)


def note(message):
    print('[Campus v5] ' + message)


def set_socket(node, names, value):
    for name in names:
        socket = next((s for s in node.inputs if s.identifier == name), None) or node.inputs.get(name)
        if socket is not None and hasattr(socket, 'default_value'):
            try:
                socket.default_value = value
                return True
            except (TypeError, ValueError, AttributeError):
                pass
    return False


def configure_compositor(scene, warnings):
    if not ENABLE_BLOOM:
        return
    if hasattr(scene, 'compositing_node_group'):
        # Blender >= 5: standalone node group; Composite node and scene.node_tree are removed.
        tree = bpy.data.node_groups.new('Campus_v5_Compositor', 'CompositorNodeTree')
        scene.compositing_node_group = tree
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        output = tree.nodes.new('NodeGroupOutput')
    else:
        # Blender 4.x compatibility.
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        output = tree.nodes.new('CompositorNodeComposite')
    source = tree.nodes.new('CompositorNodeRLayers')
    source.scene = scene
    glare = tree.nodes.new('CompositorNodeGlare')
    fog_glow_set = False
    if hasattr(glare, 'glare_type'):
        try:
            glare.glare_type = 'FOG_GLOW'
            fog_glow_set = True
        except (TypeError, ValueError, AttributeError):
            pass
    if not fog_glow_set:
        for value in ['FOG_GLOW', 'Fog Glow', 'BLOOM', 'Bloom']:
            if set_socket(glare, ['Type', 'Glare Type'], value):
                fog_glow_set = True
                break
    if not fog_glow_set:
        tree.nodes.remove(glare)
        tree.links.new(source.outputs[0], output.inputs[0])
        warnings.append('This Blender build did not expose a recognised bloom type; compositing remains a direct image pass.')
        return
    if not set_socket(glare, ['Threshold'], 1.15) and hasattr(glare, 'threshold'):
        glare.threshold = 1.15
    if hasattr(glare, 'quality'):
        glare.quality = 'HIGH'
    if hasattr(glare, 'size'):
        glare.size = 7
    tree.links.new(source.outputs[0], glare.inputs[0])
    tree.links.new(glare.outputs[0], output.inputs[0])
    scene.render.use_compositing = True


def configure_fog(scene):
    if not ENABLE_FOG or any(o.get('campus_v5_fog') for o in scene.objects):
        return
    # Data API avoids primitive-add operator context assumptions in Text Editor.
    mesh = bpy.data.meshes.new('Campus_v5_FogMesh')
    verts = [(x, y, z) for x in (-25, 110) for y in (-85, 45) for z in (-4, 40)]
    faces = [(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new('ATMOSPHERE_Humidity', mesh)
    scene.collection.objects.link(obj)
    obj['campus_v5_fog'] = True
    obj.display_type = 'WIRE'
    material = bpy.data.materials.new('Campus_v5_Thin_Haze')
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    volume = tree.nodes.new('ShaderNodeVolumePrincipled')
    set_socket(volume, ['Density'], 0.0006)
    set_socket(volume, ['Color'], (0.48, 0.59, 0.63, 1))
    set_socket(volume, ['Anisotropy'], 0.18)
    tree.links.new(volume.outputs[0], output.inputs[1])
    mesh.materials.append(material)


def configure_world_nodes(world):
    # Node names are user-editable and may be translated; use RNA type, never name.
    tree = world.node_tree
    background = next((n for n in tree.nodes if n.bl_idname == 'ShaderNodeBackground'), None)
    if background is None:
        background = tree.nodes.new('ShaderNodeBackground')
    output = next((n for n in tree.nodes if n.bl_idname == 'ShaderNodeOutputWorld'), None)
    if output is None:
        output = tree.nodes.new('ShaderNodeOutputWorld')
    # These node socket indices are stable and independent of the UI language.
    background.inputs[0].default_value = (0.18, 0.23, 0.32, 1)
    background.inputs[1].default_value = 0.55
    tree.links.new(background.outputs[0], output.inputs[0])
    output.is_active_output = True


def configure_scene(scene, asset_path=None):
    warnings = []
    if bpy.context.window:
        bpy.context.window.scene = scene
    if asset_path:
        scene['campus_realistic_asset'] = os.path.abspath(asset_path)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 1.0
    world = scene.world
    if not world or not world.name.startswith('Campus_v5'):
        world = bpy.data.worlds.new('Campus_v5_Night')
        scene.world = world
    world.use_nodes = True
    configure_world_nodes(world)
    for obj in scene.objects:
        if obj.type == 'LIGHT':
            # Set Blender radiant power explicitly; imported glTF photometric units
            # can otherwise leave the scene much darker than the GLB preview.
            name = obj.name
            if obj.data.type == 'SUN':
                obj.data.energy = 1.2
                obj.data.color = (0.62, 0.76, 1.0)
            elif 'Interior' in name: obj.data.energy = 180
            elif 'Street' in name: obj.data.energy = 650
            elif 'Garage' in name: obj.data.energy = 220
            elif 'Stair' in name: obj.data.energy = 65
            elif 'EXIT' in name: obj.data.energy = 5
            elif 'Fire_Cabinet' in name: obj.data.energy = 10
            elif 'Courtyard_Fill' in name: obj.data.energy = 550
            elif 'Middle_' in name: obj.data.energy = 100
            elif 'Lower_Fill' in name: obj.data.energy = 120
            elif 'Entry' in name: obj.data.energy = 180

            if hasattr(obj.data, 'use_shadow'):
                obj.data.use_shadow = True
            if obj.data.type == 'SUN':
                obj.data.angle = math.radians(4)
            elif hasattr(obj.data, 'shadow_soft_size'):
                obj.data.shadow_soft_size = 0.12
            if obj.data.type == 'SPOT':
                obj.data.spot_blend = 0.65
    try:
        configure_fog(scene)
    except Exception as exc:
        warnings.append('Optional haze skipped: ' + str(exc))
    try:
        configure_compositor(scene, warnings)
    except Exception as exc:
        # An optional post effect must not prevent the actual scene from being usable.
        scene.render.use_compositing = False
        warnings.append('Bloom was skipped: ' + str(exc))
        traceback.print_exc()
    cameras = [o for o in scene.objects if o.type == 'CAMERA' and o.name.startswith('REAL_Camera_')]
    scene.camera = next((o for o in cameras if 'Stair_L' in o.name), cameras[0] if cameras else scene.camera)
    # Hide hierarchy/rig overlays without touching model coordinates.
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                if hasattr(space.overlay, 'show_relationship_lines'):
                    space.overlay.show_relationship_lines = False
                space.overlay.show_extras = False
                space.clip_end = 1000
                space.shading.type = 'MATERIAL'
                space.shading.use_scene_lights = True
                space.shading.use_scene_world = True
                if hasattr(space.shading, 'use_scene_lights_render'):
                    space.shading.use_scene_lights_render = True
                    space.shading.use_scene_world_render = True
                if scene.camera:
                    space.region_3d.view_perspective = 'CAMERA'
    scene.render.image_settings.file_format = 'PNG'
    folder = os.path.dirname(asset_path) if asset_path else bpy.path.abspath('//')
    scene.render.filepath = os.path.join(folder, 'campus_v5_render.png')
    scene.frame_set(1)
    log = bpy.data.texts.get('Campus_v5_Status') or bpy.data.texts.new('Campus_v5_Status')
    log.clear()
    log.write('Campus realistic v5 setup complete.\nBlender: ' + bpy.app.version_string + '\n')
    log.write('Model: ' + str(asset_path or 'already imported v5 scene') + '\n')
    log.write('Press F12 to render. Use Ctrl+Shift+S to save your editable .blend.\n')
    for warning in warnings:
        log.write('NOTE: ' + warning + '\n')
        note(warning)
    scene['campus_realistic_version'] = SCRIPT_VERSION
    if AUTO_SAVE_NEW_FILE and asset_path:
        destination = os.path.join(folder, 'school_realistic_v5.blend')
        if not os.path.exists(destination):
            try:
                bpy.ops.file.pack_all()
                bpy.ops.wm.save_as_mainfile(filepath=destination)
                note('Saved: ' + destination)
            except Exception as exc:
                note('Scene is ready; automatic save failed. Use Ctrl+Shift+S: ' + str(exc))
        else:
            note('Existing .blend was kept. Use Ctrl+Shift+S to choose a save name.')
    scene['campus_realistic_version'] = SCRIPT_VERSION
    note('Scene ready. F12 renders; Numpad 0 shows the camera.')
    return scene


def load_and_setup(path):
    path = os.path.abspath(bpy.path.abspath(path))
    if not os.path.isfile(path):
        raise FileNotFoundError('The selected GLB does not exist: ' + path)
    scene = bpy.data.scenes.new('Campus_Realistic_v5')
    previous = bpy.context.window.scene if bpy.context.window else None
    if not bpy.context.window:
        raise RuntimeError('No Blender window context is available for glTF import.')
    bpy.context.window.scene = scene
    try:
        bpy.ops.import_scene.gltf(filepath=path)
    except Exception:
        if previous:
            bpy.context.window.scene = previous
        raise
    return configure_scene(scene, path)


class CAMPUS_OT_pick_v5_model(bpy.types.Operator):
    bl_idname = 'campus.pick_v5_model'
    bl_label = 'Select school_realistic_v5.glb'
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.glb', options={'HIDDEN'})
    def execute(self, context):
        try:
            load_and_setup(self.filepath)
        except Exception as exc:
            traceback.print_exc()
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, 'Campus v5 scene is ready. Press F12 to render.')
        return {'FINISHED'}
    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}


def main():
    scene = existing_v5_scene()
    if scene:
        path = scene.get('campus_realistic_asset') or find_model()
        configure_scene(scene, path)
        return
    path = find_model()
    if path:
        load_and_setup(path)
        return
    note('Could not find the adjacent GLB. Opening a file picker; select ' + MODEL_NAME)
    if bpy.app.background:
        raise FileNotFoundError('Pass the GLB path after -- when running Blender in background mode.')
    old_class = getattr(bpy.types, 'CAMPUS_OT_pick_v5_model', None)
    if old_class:
        bpy.utils.unregister_class(old_class)
    bpy.utils.register_class(CAMPUS_OT_pick_v5_model)
    bpy.ops.campus.pick_v5_model('INVOKE_DEFAULT')


if __name__ == '__main__':
    main()
