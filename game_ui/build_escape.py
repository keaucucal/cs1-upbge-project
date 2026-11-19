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


def pickup_hitbox(identity, room, parts, center, size):
    """Move the existing assembled item into view; retain a generous physics target."""
    vertices = [obj.matrix_world @ Vector(v) for obj in parts for v in obj.bound_box]
    midpoint = Vector(tuple((min(v[i] for v in vertices) + max(v[i] for v in vertices))/2
                            for i in range(3)))
    delta = Vector(center) - midpoint
    for obj in parts:
        obj.location += delta
        obj.game.physics_type = 'NO_COLLISION'
        property_value(obj, 'escape_pickup', identity)
    hitbox = block(identity + ' interaction hitbox', center, size)
    target(hitbox, identity, room)
    property_value(hitbox, 'escape_pickup', identity)
    property_value(hitbox, 'escape_hitbox', identity)
    hitbox.hide_render = True
    return hitbox


def marker(name, position):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    return obj


def import_room(path, room, offset):
    """Append original geometry/lights, preserving world transforms and materials."""
    with bpy.data.libraries.load(str(path), link=False) as (source, destination):
        destination.objects = source.objects
    loaded = [o for o in destination.objects if o]
    # Appended matrix_world values are identity until dependency-graph evaluation.
    # Link parents as well, evaluate once, then flatten only renderable objects.
    for obj in loaded:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    objects = [o for o in loaded if o.type in ('MESH', 'LIGHT')]
    worlds = {obj: obj.matrix_world.copy() for obj in objects}
    for obj in objects:
        world = worlds[obj]
        obj.parent = None
        obj.matrix_world = world
        obj.location += Vector(offset)
        original = obj.name
        obj.name = room + '::' + original
        # Material detail should not create hundreds of tiny collision obstacles.
        if obj.type == 'MESH':
            obj.game.physics_type = 'STATIC' if min(obj.dimensions) > .04 else 'NO_COLLISION'
            obj.game.collision_bounds_type = 'TRIANGLE_MESH'
    for obj in loaded:
        if obj.type not in ('MESH', 'LIGHT'):
            bpy.context.scene.collection.objects.unlink(obj)
    bpy.context.view_layer.update()
    return {obj.name.split('::', 1)[1]: obj for obj in objects}


def build_office(asset_root):
    objects = import_room(asset_root / '遊戲場景一系辦.blend', 'office', (120, 0, 0))
    bpy.context.view_layer.update()
    key = [o for name, o in objects.items()
           if name.lower().startswith(('loose brass key', 'key tooth'))]
    crowbar = [o for name, o in objects.items() if 'crowbar' in name.lower()]
    pickup_hitbox('key', 'office', key, (121.53, 1.95, .91), (.23, .20, .16))
    pickup_hitbox('crowbar', 'office', crowbar, (118.45, 4.31, 1.35), (.18, .24, .85))
    # Existing door is the room return target; it stays closed as a transition.
    target(objects['Door solid leaf'], 'room_return', 'office')
    marker('office_inside', (118.6, .9, .7)).rotation_euler.z = 3.14159265359
    marker('office_door_outside', (38, -16, 3.7))
    marker('delta_start', (37.947, -15.856, 3.689))
    door = block('Office entrance', (39.8, -14.0, 4.2), (1.25, .15, 2.3))
    target(door, 'office_door', 'delta')
    # Keep an obvious route out, rather than allowing the player to exit the imported room.
    return objects


def build_power(asset_root):
    # Identical geometry to digit-2 variant; this revision has flicker-tube materials.
    objects = import_room(asset_root / '遊戲場景二配電室.blend', 'power', (160, 0, 0))
    target(objects['Steel entrance door'], 'room_return', 'power')
    panel = target(objects['Closed switchboard door'], 'power_panel', 'power')
    # The thin cabinet door must remain ray selectable despite decorative filtering.
    panel.game.physics_type = 'STATIC'
    panel.game.collision_bounds_type = 'TRIANGLE_MESH'
    marker('power_inside', (158.8, .85, .7))
    marker('power_door_outside', (42, -16, 3.7))
    door = block('Power room entrance', (42.5, -14, 4.2), (1.25, .15, 2.3), (.22, .25, .29, 1))
    target(door, 'power_door', 'delta')
    indicator = block('Power restored indicator', (158.38, 2.25, 1.5), (.035, .15, .08),
                      (.1, .8, .15, 1), physics='NO_COLLISION')
    property_value(indicator, 'escape_power_indicator', 'on')
    return objects


def build_lab(asset_root):
    objects = import_room(asset_root / '遊戲場景三lab.blend', 'lab', (200, 0, 0))
    inside_door = target(objects['Closed classroom door'], 'room_return', 'lab')
    inside_door.game.physics_type = 'STATIC'
    inside_door.game.collision_bounds_type = 'TRIANGLE_MESH'
    marker('lab_inside', (198.3, .8, .7))
    marker('lab_door_outside', (45, -16, 3.7))
    door = block('Lab entrance', (45.2, -14, 4.2), (1.25, .15, 2.3), (.22, .25, .29, 1))
    target(door, 'lab_door', 'delta')
    barrier = block('Lab entrance barricade', (45.2, -14.12, 4.2), (1.5, .1, .18),
                    (.35, .20, .09, 1))
    barrier.rotation_euler.y = .25
    target(barrier, 'lab_door', 'delta')
    property_value(barrier, 'escape_lab_barrier', 'closed')
    return objects


def build_usb(objects):
    usb = objects['Quest_TA_USB']
    inserted = usb.copy()
    inserted.data = usb.data
    inserted.name = 'USB inserted in computer'
    bpy.context.scene.collection.objects.link(inserted)
    inserted.game.physics_type = 'NO_COLLISION'
    property_value(inserted, 'escape_usb_inserted', 'inserted')
    # Relocate the existing USB from the socket to a reachable display pedestal.
    usb.location = (198.9, 1.65, .93)
    usb.scale *= 3
    usb.game.physics_type = 'STATIC'
    usb.game.collision_bounds_type = 'BOX'
    target(usb, 'usb', 'lab')
    property_value(usb, 'escape_pickup', 'usb')
    block('USB display pedestal', (198.9, 1.65, .43), (.45, .45, .86), (.19, .18, .14, 1))
    computer = block('Computer USB interaction panel', (200.82, 2.13, 1.1),
                     (.26, .035, .50), (.06, .08, .09, 1))
    target(computer, 'computer', 'lab')


def build_exit():
    # Main EXIT sign is above the original ground-floor doorway at x33,y-22,z3.
    door = block('Designated escape exit', (33.05, -21.84, 4.05), (1.25, .12, 2.1),
                 (.10, .27, .23, 1))
    target(door, 'exit', 'delta')
    # Close the basement route below the garage EXIT sign, to the inside of x41 wall.
    block('Garage outside passage sealed', (40.70, -24.1, -1.35), (.35, 3.4, 3.5),
          (.23, .18, .12, 1))
    # Two adjacent ramps span x22.04..29.97 and y-11.60..-1.60, z-3..0.
    block('Basement exterior ramps sealed', (26.0, -6.6, -.5), (8.2, .45, 5.2),
          (.23, .18, .12, 1))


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
    build_power(Path(asset_root))
    lab = build_lab(Path(asset_root))
    build_usb(lab)
    build_exit()
    build_intro_surface()
