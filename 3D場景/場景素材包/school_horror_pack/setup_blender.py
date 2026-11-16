"""Import school_horror.glb and build a night scene in Blender 4.x/5.x.
Run in Blender's Text Editor, or:
blender --background --python setup_blender.py -- /path/to/school_horror.glb
The current scene is retained; this creates Campus_Horror_Night.
"""
import bpy
import math
import os
import sys
from mathutils import Vector

def source_path():
    if '--' in sys.argv:
        args = sys.argv[sys.argv.index('--') + 1:]
        if args:
            return os.path.abspath(args[0])
    if '__file__' in globals():
        base = os.path.dirname(os.path.abspath(__file__))
    else:
        text = getattr(bpy.context.space_data, 'text', None)
        base = os.path.dirname(bpy.path.abspath(text.filepath)) if text and text.filepath else bpy.path.abspath('//')
    return os.path.join(base, 'school_horror.glb')

asset = source_path()
if not os.path.isfile(asset):
    raise FileNotFoundError('Place setup_blender.py beside school_horror.glb, or pass the GLB path after --.')
scene = bpy.data.scenes.new('Campus_Horror_Night')
bpy.context.window.scene = scene
bpy.ops.import_scene.gltf(filepath=asset)
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1
scene.render.engine = 'CYCLES'
scene.cycles.samples = 128
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 300
scene.view_settings.view_transform = 'AgX'
scene.view_settings.exposure = 0.4

world = bpy.data.worlds.new('Campus_Night_Environment')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.025, 0.043, 0.075, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.18
scene.world = world
for obj in scene.objects:
    if obj.type == 'LIGHT':
        obj.data.use_shadow = True
        if obj.data.type == 'SUN':
            obj.data.angle = math.radians(3)
        elif hasattr(obj.data, 'shadow_soft_size'):
            obj.data.shadow_soft_size = 0.16
        if obj.data.type == 'SPOT':
            obj.data.spot_blend = 0.6

# Restrained distance haze, kept as editable native Blender volume.
bpy.ops.mesh.primitive_cube_add(size=2, location=(42, -24, 12))
fog = bpy.context.object
fog.name = 'ATMOSPHERE_Humid_Haze'
fog.scale = (65, 65, 25)
fog.display_type = 'WIRE'
fogmat = bpy.data.materials.new('ATMOSPHERE_Density_00018')
fogmat.use_nodes = True
nodes = fogmat.node_tree.nodes
nodes.clear()
out = nodes.new('ShaderNodeOutputMaterial')
volume = nodes.new('ShaderNodeVolumePrincipled')
volume.inputs['Density'].default_value = 0.0018
volume.inputs['Color'].default_value = (0.55, 0.65, 0.70, 1)
volume.inputs['Anisotropy'].default_value = 0.2
fogmat.node_tree.links.new(volume.outputs['Volume'], out.inputs['Volume'])
fog.data.materials.append(fogmat)

# Glass is kept portable and opaque in the GLB; native Blender gets transmission.
for material in bpy.data.materials:
    if material.name.startswith('HORROR_glass') and material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Transmission Weight'].default_value = 0.55
                node.inputs['IOR'].default_value = 1.45

# Subtle optical bloom. No image compositing is required for the GLB itself.
scene.use_nodes = True
nodes = scene.node_tree.nodes
nodes.clear()
render = nodes.new('CompositorNodeRLayers')
render.scene = scene
bloom = nodes.new('CompositorNodeGlare')
bloom.glare_type = 'FOG_GLOW'
bloom.quality = 'HIGH'
bloom.threshold = 1.4
bloom.size = 7
composite = nodes.new('CompositorNodeComposite')
scene.node_tree.links.new(render.outputs['Image'], bloom.inputs['Image'])
scene.node_tree.links.new(bloom.outputs['Image'], composite.inputs['Image'])

# One failing fluorescent: short irregular cuts over a ten-second shot.
keys = [(1,1),(52,1),(54,.08),(55,.7),(58,.04),(61,1),(62,.15),(64,1),
        (179,1),(181,0),(184,0),(185,.4),(188,1),(300,1)]
for obj in scene.objects:
    if obj.type == 'LIGHT' and obj.name.startswith('HORROR_FL_03'):
        full = obj.data.energy
        for frame, factor in keys:
            obj.data.energy = full * factor
            obj.data.keyframe_insert(data_path='energy', frame=frame)
    if obj.type == 'MESH' and obj.name == 'HORROR_Diffuser_3' and obj.data.materials:
        material = obj.data.materials[0].copy()
        obj.data.materials[0] = material
        for node in material.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                strength = node.inputs.get('Emission Strength')
                if strength:
                    full = strength.default_value
                    for frame, factor in keys:
                        strength.default_value = full * factor
                        strength.keyframe_insert(data_path='default_value', frame=frame)

cameras = [o for o in scene.objects if o.type == 'CAMERA']
scene.camera = next((o for o in cameras if 'Corridor' in o.name), cameras[0] if cameras else None)
scene.frame_set(1)
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(os.path.dirname(asset), 'blender_preview.png')
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'MATERIAL'
            area.spaces.active.shading.use_scene_world = True
            area.spaces.active.shading.use_scene_lights = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(asset), 'school_horror.blend'))
print('Saved school_horror.blend. Press F12 to render; frames 1-300 contain light flicker.')
