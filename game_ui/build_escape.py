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
    obj = block('Delta Intro Surface', (0, 0, -100), (1, .01, 1), physics='NO_COLLISION')
    mat = obj.data.materials[0]
    mat.use_nodes = True
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.name = 'Delta Intro Image'
    node.image = bpy.data.images.new('Delta Intro Placeholder', width=2, height=2)
    node.image.pack()
    return obj


def build(asset_root):
    build_office(Path(asset_root))
    build_intro_surface()
