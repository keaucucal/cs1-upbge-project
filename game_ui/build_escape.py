"""Non-destructive scene assembly helpers, executed by UPBGE's bpy runtime."""
from pathlib import Path
import bpy
from mathutils import Vector


def property_value(obj, name, value):
    with bpy.context.temp_override(object=obj, active_object=obj):
        bpy.ops.object.game_property_new(type='STRING', name=name)
    obj.game.properties[name].value = value


def block(name, position, size, color=(.18, .3, .28, 1), physics='STATIC'):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.game.physics_type = physics
    obj.game.collision_bounds_type = 'BOX'
    mat = bpy.data.materials.new(name + ' material')
    mat.diffuse_color = color
    obj.data.materials.append(mat)
    return obj


def target(obj, identity, room):
    property_value(obj, 'escape_target', identity)
    property_value(obj, 'escape_room', room)
    return obj


def marker(name, position):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    return obj


def import_room(path, room, offset):
    """Append original geometry/lights, preserving world transforms and materials."""
    with bpy.data.libraries.load(str(path), link=False) as (source, destination):
        destination.objects = source.objects
    objects = [o for o in destination.objects if o and o.type in ('MESH', 'LIGHT')]
    for obj in objects:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        obj.location += Vector(offset)
        bpy.context.scene.collection.objects.link(obj)
        original = obj.name
        obj.name = room + '::' + original
        property_value(obj, 'escape_room', room)
        # Material detail should not create hundreds of tiny collision obstacles.
        if obj.type == 'MESH':
            obj.game.physics_type = 'STATIC' if min(obj.dimensions) > .04 else 'NO_COLLISION'
            obj.game.collision_bounds_type = 'TRIANGLE_MESH'
    return {obj.name.split('::', 1)[1]: obj for obj in objects}


def build_office(asset_root):
    objects = import_room(asset_root / '遊戲場景一系辦.blend', 'office', (120, 0, 0))
    for name, obj in objects.items():
        low = name.lower()
        if low.startswith(('loose brass key', 'key tooth')):
            target(obj, 'key', 'office')
            property_value(obj, 'escape_pickup', 'key')
        elif 'crowbar' in low:
            target(obj, 'crowbar', 'office')
            property_value(obj, 'escape_pickup', 'crowbar')
    # Existing door is the room return target; it stays closed as a transition.
    target(objects['Door solid leaf'], 'room_return', 'office')
    marker('office_inside', (118.6, .9, .7)).rotation_euler.z = 3.14159265359
    marker('office_door_outside', (38, -16, 3.7))
    marker('delta_start', (37.947, -15.856, 3.689))
    door = block('Office entrance', (39.8, -14.0, 4.2), (1.25, .15, 2.3))
    target(door, 'office_door', 'delta')
    # Keep an obvious route out, rather than allowing the player to exit the imported room.
    return objects


def build_intro_surface():
    # Native textured quad avoids VideoFFmpeg GPUTexture proxy bugs in 0.50.
    mesh = bpy.data.meshes.new('Delta Intro Quad')
    mesh.from_pydata([(-8, 0, -4.5), (8, 0, -4.5), (8, 0, 4.5), (-8, 0, 4.5)], [], [(0, 1, 2, 3)])
    mesh.uv_layers.new()
    for uv, coord in zip(mesh.uv_layers.active.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.uv = coord
    obj = bpy.data.objects.new('Delta Intro Surface', mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location.z = -100
    obj.game.physics_type = 'NO_COLLISION'
    mat = bpy.data.materials.new('Delta Intro Movie')
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.name = 'Delta Intro Image'
    node.image = bpy.data.images.new('Delta Intro Placeholder', width=2, height=2)
    node.image.pack()
    emission = mat.node_tree.nodes.new('ShaderNodeEmission')
    output = mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
    mat.node_tree.links.new(node.outputs['Color'], emission.inputs['Color'])
    mat.node_tree.links.new(emission.outputs[0], output.inputs['Surface'])
    obj.data.materials.append(mat)
    camera_data = bpy.data.cameras.new('Delta Intro Camera')
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = 16
    camera_data.sensor_fit = 'HORIZONTAL'
    camera = bpy.data.objects.new('Delta Intro Camera', camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (0, -2, -100)
    camera.rotation_euler = (1.57079632679, 0, 0)
    return obj


def build(asset_root):
    build_office(Path(asset_root))
    build_intro_surface()
