"""Non-destructive scene assembly helpers, executed by UPBGE's bpy runtime."""
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def property_value(obj, name, value):
    with bpy.context.temp_override(object=obj, active_object=obj):
        if name not in obj.game.properties:
            bpy.ops.object.game_property_new(type='STRING', name=name)
    obj.game.properties[name].value = value


def room_member(obj, room):
    property_value(obj, 'escape_room_member', room)
    return obj


def _pbr_mat(name, color, roughness=0.55, metallic=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is not None:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
        if emission is not None and 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = emission
            bsdf.inputs['Emission Strength'].default_value = emission_strength
    return mat


def _weathered_mat(name, color_stops, roughness_stops=((0.2, 0.55), (0.8, 0.94)),
                   metallic=0.35, noise_scale=7.0, noise_detail=6.0, noise_roughness=0.72,
                   detail_scale=95.0, bump_strength=0.36, bump_distance=0.010,
                   mapping_scale=(1.0, 1.0, 1.0), emission=None, emission_strength=0.0):
    """Build procedural multi-layer rusted/weathered PBR material matching horror room assets."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color_stops[len(color_stops) // 2][1]
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = metallic
    if emission is not None and 'Emission Color' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = emission
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = mapping_scale
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = noise_scale
    noise.inputs['Detail'].default_value = noise_detail
    noise.inputs['Roughness'].default_value = noise_roughness
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])

    ramp = nodes.new('ShaderNodeValToRGB')
    elems = ramp.color_ramp.elements
    while len(elems) > 2:
        elems.remove(elems[-1])
    elems[0].position, elems[0].color = color_stops[0]
    elems[1].position, elems[1].color = color_stops[-1]
    for pos, col in color_stops[1:-1]:
        e = elems.new(pos)
        e.color = col
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    r_ramp = nodes.new('ShaderNodeValToRGB')
    r_elems = r_ramp.color_ramp.elements
    r_elems[0].position = roughness_stops[0][0]
    r_elems[0].color = (roughness_stops[0][1],) * 3 + (1.0,)
    r_elems[1].position = roughness_stops[1][0]
    r_elems[1].color = (roughness_stops[1][1],) * 3 + (1.0,)
    links.new(noise.outputs['Fac'], r_ramp.inputs['Fac'])
    links.new(r_ramp.outputs['Color'], bsdf.inputs['Roughness'])

    fine = nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = detail_scale
    fine.inputs['Detail'].default_value = 3.0
    fine.inputs['Roughness'].default_value = 0.72
    links.new(tex_coord.outputs['Object'], fine.inputs['Vector'])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = bump_distance
    links.new(fine.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def _highlight_mat(name, backface_cull=False):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = backface_cull
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    info = nodes.new('ShaderNodeObjectInfo')
    emit = nodes.new('ShaderNodeEmission')
    emit.inputs['Strength'].default_value = 3.2
    out = nodes.new('ShaderNodeOutputMaterial')
    links.new(info.outputs['Color'], emit.inputs['Color'])
    links.new(emit.outputs['Emission'], out.inputs['Surface'])
    return mat


def _add_box(bm, center, size, mat_index=0, rot_euler=(0.0, 0.0, 0.0)):
    rot = Euler(rot_euler).to_matrix().to_4x4()
    scale = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    mat = Matrix.Translation(center) @ rot @ scale
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = set(res['verts'])
    for face in bm.faces:
        if all(v in verts for v in face.verts):
            face.material_index = mat_index


def _add_cylinder(bm, center, radius, depth, segments=14, mat_index=0, rot_euler=(0.0, 0.0, 0.0)):
    rot = Euler(rot_euler).to_matrix().to_4x4()
    mat = Matrix.Translation(center) @ rot
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments,
        radius1=radius, radius2=radius, depth=depth, matrix=mat
    )
    verts = set(res['verts'])
    for face in bm.faces:
        if all(v in verts for v in face.verts):
            face.material_index = mat_index


def _make_mesh_obj(name, bm, materials, location=(0.0, 0.0, 0.0), rot_z=0.0,
                   physics='STATIC', bounds='BOX'):
    mesh = bpy.data.meshes.new(name + ' Mesh')
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    for m in materials:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, rot_z)
    obj.game.physics_type = physics
    if physics != 'NO_COLLISION':
        obj.game.collision_bounds_type = bounds
    return obj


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
    if room in ('office', 'power', 'lab'):
        room_member(obj, room)
    return obj


def build_rect_rim_outline(name, center, width, height, axis, room, target_id,
                           thickness=0.04, depth=0.045):
    """Build a crisp 4-strip emissive edge border around a door/panel/screen."""
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    if axis == 'Y':
        # Lies in XZ plane (North/South facing)
        _add_box(bm, (0.0, 0.0, hh), (width + thickness, depth, thickness))
        _add_box(bm, (0.0, 0.0, -hh), (width + thickness, depth, thickness))
        _add_box(bm, (-hw, 0.0, 0.0), (thickness, depth, height))
        _add_box(bm, (hw, 0.0, 0.0), (thickness, depth, height))
    elif axis == 'Z':
        # Lies in XY plane (horizontal tabletop/floor facing up)
        _add_box(bm, (0.0, hh, 0.0), (width + thickness, thickness, depth))
        _add_box(bm, (0.0, -hh, 0.0), (width + thickness, thickness, depth))
        _add_box(bm, (-hw, 0.0, 0.0), (thickness, height, depth))
        _add_box(bm, (hw, 0.0, 0.0), (thickness, height, depth))
    else:
        # Lies in YZ plane (East/West facing)
        _add_box(bm, (0.0, 0.0, hh), (depth, width + thickness, thickness))
        _add_box(bm, (0.0, 0.0, -hh), (depth, width + thickness, thickness))
        _add_box(bm, (0.0, -hw, 0.0), (depth, thickness, height))
        _add_box(bm, (0.0, hw, 0.0), (depth, thickness, height))
    mat = _highlight_mat('Escape_Rim_Glow_Mat', backface_cull=False)
    obj = _make_mesh_obj(name, bm, [mat], location=center, physics='NO_COLLISION')
    obj.color = (1.0, 0.90, 0.42, 1.0)
    property_value(obj, 'escape_highlight_target', target_id)
    property_value(obj, 'escape_highlight_room', room)
    return obj


def build_hull_outline(name, source_objs, room, target_id, inflate=0.008):
    """Build an inverted-hull emissive silhouette shell around 3D handheld items."""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    temp_meshes = []
    for src in source_objs:
        if src.type != 'MESH' or not src.data or len(src.data.polygons) == 0:
            continue
        me_copy = src.data.copy()
        temp_meshes.append(me_copy)
        me_copy.transform(src.matrix_world)
        bm.from_mesh(me_copy)
    if temp_meshes:
        bpy.data.batch_remove(temp_meshes)
    if len(bm.verts) == 0:
        bm.free()
        return None
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.normal_update()
    for v in bm.verts:
        if v.normal.length > 1e-5:
            v.co += v.normal.normalized() * inflate
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 0
    mat = _highlight_mat('Escape_Hull_Glow_Mat', backface_cull=True)
    obj = _make_mesh_obj(name, bm, [mat], location=(0.0, 0.0, 0.0), physics='NO_COLLISION')
    obj.color = (1.0, 0.90, 0.42, 1.0)
    property_value(obj, 'escape_highlight_target', target_id)
    property_value(obj, 'escape_highlight_room', room)
    return obj


def build_office_door_prop(name, location, rot_z=0.0):
    """Weathered dark timber office door with rusted iron frame, corroded hinges, dusty glass & tarnished hardware."""
    mat_frame = _weathered_mat(
        'Prop_Office_Frame',
        [(0.22, (0.040, 0.020, 0.010, 1.0)), (0.42, (0.220, 0.072, 0.020, 1.0)),
         (0.54, (0.275, 0.105, 0.030, 1.0)), (0.66, (0.095, 0.088, 0.082, 1.0))],
        roughness_stops=((0.25, 0.94), (0.78, 0.58)),
        metallic=0.60, noise_scale=7.5, detail_scale=115.0, bump_strength=0.40,
        mapping_scale=(1.5, 1.5, 0.60),
    )
    mat_wood = _weathered_mat(
        'Prop_Office_Wood',
        [(0.20, (0.032, 0.020, 0.011, 1.0)), (0.42, (0.095, 0.056, 0.028, 1.0)),
         (0.62, (0.165, 0.098, 0.050, 1.0)), (0.82, (0.215, 0.130, 0.068, 1.0))],
        roughness_stops=((0.20, 0.92), (0.80, 0.68)),
        metallic=0.0, noise_scale=6.5, detail_scale=80.0, bump_strength=0.34,
        mapping_scale=(4.2, 4.2, 0.55),
    )
    mat_trim = _weathered_mat(
        'Prop_Office_Trim',
        [(0.22, (0.028, 0.016, 0.009, 1.0)), (0.46, (0.115, 0.064, 0.030, 1.0)),
         (0.75, (0.160, 0.090, 0.044, 1.0))],
        roughness_stops=((0.20, 0.94), (0.80, 0.72)),
        metallic=0.0, noise_scale=8.0, detail_scale=95.0, bump_strength=0.36,
        mapping_scale=(3.5, 3.5, 0.65),
    )
    mat_hardware = _weathered_mat(
        'Prop_Rusted_Hardware',
        [(0.24, (0.048, 0.022, 0.009, 1.0)), (0.48, (0.255, 0.082, 0.022, 1.0)),
         (0.62, (0.310, 0.140, 0.045, 1.0)), (0.80, (0.340, 0.250, 0.115, 1.0))],
        roughness_stops=((0.20, 0.95), (0.80, 0.45)),
        metallic=0.72, noise_scale=18.0, detail_scale=130.0, bump_strength=0.36,
    )
    mat_glass = _weathered_mat(
        'Prop_Frosted_Glass',
        [(0.22, (0.18, 0.19, 0.16, 1.0)), (0.52, (0.36, 0.38, 0.34, 1.0)),
         (0.80, (0.48, 0.50, 0.44, 1.0))],
        roughness_stops=((0.20, 0.75), (0.80, 0.35)),
        metallic=0.05, noise_scale=5.5, detail_scale=60.0, bump_strength=0.14,
        emission=(0.14, 0.15, 0.11, 1.0), emission_strength=0.08,
    )
    mat_plaque = _weathered_mat(
        'Prop_Office_Plaque',
        [(0.26, (0.21, 0.070, 0.020, 1.0)), (0.44, (0.06, 0.12, 0.09, 1.0)),
         (0.75, (0.09, 0.17, 0.13, 1.0))],
        roughness_stops=((0.20, 0.92), (0.80, 0.52)),
        metallic=0.35, noise_scale=12.0, detail_scale=110.0, bump_strength=0.28,
    )

    bm = bmesh.new()
    # Corroded iron outer door jambs & header (1.28w x 0.14d x 2.24h)
    _add_box(bm, (-0.59, 0.0, 0.0), (0.10, 0.14, 2.24), 0)
    _add_box(bm, (0.59, 0.0, 0.0), (0.10, 0.14, 2.24), 0)
    _add_box(bm, (0.0, 0.0, 1.07), (1.28, 0.14, 0.10), 0)
    # Aged timber door leaf
    _add_box(bm, (0.0, -0.01, -0.03), (1.08, 0.06, 2.12), 1)
    # Lower raised wooden molding frame + rusted metal kickplate
    _add_box(bm, (0.0, 0.025, -0.46), (0.78, 0.02, 0.74), 2)
    _add_box(bm, (0.0, 0.032, -0.46), (0.68, 0.015, 0.64), 1)
    _add_box(bm, (0.0, 0.026, -0.96), (1.04, 0.016, 0.22), 0)
    # Upper smoky frosted glass window & corroded mullion frame
    _add_box(bm, (0.0, 0.024, 0.56), (0.76, 0.022, 0.58), 0)
    _add_box(bm, (0.0, 0.032, 0.56), (0.66, 0.014, 0.48), 4)
    _add_box(bm, (0.0, 0.038, 0.56), (0.03, 0.016, 0.48), 0)
    # Three rusted barrel hinges on left edge
    for z_hinge in (-0.72, 0.02, 0.76):
        _add_cylinder(bm, (-0.54, 0.045, z_hinge), 0.016, 0.12, 10, 3)
    # Weathered office nameplate plaque
    _add_box(bm, (0.0, 0.030, 0.14), (0.38, 0.016, 0.12), 3)
    _add_box(bm, (0.0, 0.036, 0.14), (0.34, 0.012, 0.09), 5)
    # Corroded brass/iron handle escutcheon + lever
    _add_box(bm, (0.42, 0.030, -0.08), (0.055, 0.018, 0.20), 3)
    _add_cylinder(bm, (0.42, 0.055, -0.05), 0.014, 0.05, 10, 3, (math.pi / 2, 0.0, 0.0))
    _add_box(bm, (0.36, 0.080, -0.05), (0.14, 0.022, 0.026), 3)

    return _make_mesh_obj(
        name, bm, [mat_frame, mat_wood, mat_trim, mat_hardware, mat_glass, mat_plaque],
        location=location, rot_z=rot_z, physics='STATIC', bounds='BOX'
    )


def build_power_door_prop(name, location, rot_z=0.0):
    """Heavily rusted industrial steel blast door with flaking oxidized enamel & dirty hazard stripes."""
    mat_frame = _weathered_mat(
        'Prop_Steel_Frame',
        [(0.22, (0.038, 0.018, 0.008, 1.0)), (0.44, (0.235, 0.074, 0.020, 1.0)),
         (0.56, (0.290, 0.105, 0.028, 1.0)), (0.64, (0.095, 0.105, 0.110, 1.0))],
        roughness_stops=((0.20, 0.96), (0.78, 0.56)),
        metallic=0.58, noise_scale=7.0, detail_scale=125.0, bump_strength=0.42,
        mapping_scale=(1.4, 1.4, 0.55),
    )
    mat_steel = _weathered_mat(
        'Prop_Steel_Door',
        [(0.24, (0.042, 0.020, 0.009, 1.0)), (0.40, (0.225, 0.072, 0.020, 1.0)),
         (0.49, (0.315, 0.125, 0.036, 1.0)), (0.52, (0.145, 0.175, 0.165, 1.0)),
         (0.76, (0.215, 0.235, 0.210, 1.0))],
        roughness_stops=((0.22, 0.96), (0.78, 0.54)),
        metallic=0.45, noise_scale=5.8, detail_scale=120.0, bump_strength=0.40,
        mapping_scale=(1.5, 1.5, 0.50),
    )
    mat_rib = _weathered_mat(
        'Prop_Steel_Rib',
        [(0.24, (0.045, 0.020, 0.009, 1.0)), (0.50, (0.250, 0.080, 0.022, 1.0)),
         (0.66, (0.300, 0.112, 0.032, 1.0)), (0.76, (0.120, 0.130, 0.135, 1.0))],
        roughness_stops=((0.20, 0.97), (0.80, 0.58)),
        metallic=0.62, noise_scale=10.0, detail_scale=135.0, bump_strength=0.42,
    )
    mat_yellow = _weathered_mat(
        'Prop_Hazard_Yellow',
        [(0.26, (0.160, 0.052, 0.015, 1.0)), (0.40, (0.285, 0.105, 0.028, 1.0)),
         (0.47, (0.420, 0.285, 0.035, 1.0)), (0.78, (0.530, 0.380, 0.055, 1.0))],
        roughness_stops=((0.20, 0.95), (0.80, 0.62)),
        metallic=0.18, noise_scale=9.0, detail_scale=110.0, bump_strength=0.34,
        mapping_scale=(1.6, 1.6, 0.70),
    )
    mat_black = _weathered_mat(
        'Prop_Hazard_Black',
        [(0.24, (0.140, 0.048, 0.014, 1.0)), (0.40, (0.038, 0.038, 0.040, 1.0)),
         (0.78, (0.075, 0.072, 0.068, 1.0))],
        roughness_stops=((0.20, 0.96), (0.80, 0.70)),
        metallic=0.25, noise_scale=10.0, detail_scale=115.0, bump_strength=0.32,
    )
    mat_chrome = _weathered_mat(
        'Prop_Industrial_Chrome',
        [(0.22, (0.195, 0.068, 0.020, 1.0)), (0.42, (0.280, 0.285, 0.275, 1.0)),
         (0.78, (0.410, 0.420, 0.405, 1.0))],
        roughness_stops=((0.20, 0.92), (0.80, 0.42)),
        metallic=0.80, noise_scale=14.0, detail_scale=130.0, bump_strength=0.28,
    )

    bm = bmesh.new()
    # Heavy corroded steel frame (1.34w x 0.16d x 2.28h)
    _add_box(bm, (-0.61, 0.0, 0.0), (0.12, 0.16, 2.28), 0)
    _add_box(bm, (0.61, 0.0, 0.0), (0.12, 0.16, 2.28), 0)
    _add_box(bm, (0.0, 0.0, 1.08), (1.34, 0.16, 0.12), 0)
    # Oxidized flaking blast door leaf
    _add_box(bm, (0.0, -0.01, -0.03), (1.12, 0.08, 2.16), 1)
    # Rusted reinforcement ribs
    for z_rib in (-0.42, 0.08, 0.88):
        _add_box(bm, (0.0, 0.036, z_rib), (1.04, 0.025, 0.06), 2)
    # Heavy rusted hinges & rivets
    for z_hinge in (-0.76, 0.02, 0.78):
        _add_cylinder(bm, (-0.55, 0.055, z_hinge), 0.020, 0.14, 10, 2)
    # Upper louvered vent grille
    _add_box(bm, (0.0, 0.035, 0.64), (0.68, 0.025, 0.28), 0)
    for idx in range(5):
        _add_box(bm, (0.0, 0.048, 0.54 + idx * 0.05), (0.62, 0.015, 0.024), 2, (0.35, 0.0, 0.0))
    # Weathered high-voltage diamond warning sign
    _add_box(bm, (0.0, 0.044, 0.30), (0.24, 0.016, 0.24), 3, (0.0, math.pi / 4, 0.0))
    _add_box(bm, (0.0, 0.050, 0.30), (0.18, 0.012, 0.18), 4, (0.0, math.pi / 4, 0.0))
    _add_box(bm, (0.0, 0.055, 0.30), (0.14, 0.010, 0.14), 3, (0.0, math.pi / 4, 0.0))
    # Faded rusted hazard kickplate stripes at bottom
    for idx in range(7):
        x_s = -0.45 + idx * 0.15
        _add_box(bm, (x_s, 0.042, -0.88), (0.14, 0.016, 0.22), 3 if idx % 2 == 0 else 4)
    # Tarnished steel push bar
    _add_box(bm, (-0.36, 0.06, -0.10), (0.06, 0.06, 0.08), 0)
    _add_box(bm, (0.36, 0.06, -0.10), (0.06, 0.06, 0.08), 0)
    _add_box(bm, (0.0, 0.095, -0.10), (0.82, 0.035, 0.05), 5)

    return _make_mesh_obj(
        name, bm, [mat_frame, mat_steel, mat_rib, mat_yellow, mat_black, mat_chrome],
        location=location, rot_z=rot_z, physics='STATIC', bounds='BOX'
    )


def build_lab_barricade_prop(name, location):
    """Weathered damp timber barricade planks with heavily rusted iron nail heads."""
    mat_plank = _weathered_mat(
        'Prop_Barricade_Wood',
        [(0.20, (0.045, 0.028, 0.014, 1.0)), (0.48, (0.175, 0.102, 0.046, 1.0)),
         (0.80, (0.245, 0.145, 0.068, 1.0))],
        roughness_stops=((0.20, 0.95), (0.80, 0.78)),
        metallic=0.0, noise_scale=7.0, detail_scale=95.0, bump_strength=0.38,
        mapping_scale=(0.6, 3.8, 3.8),
    )
    mat_plank2 = _weathered_mat(
        'Prop_Barricade_Wood_Dark',
        [(0.20, (0.032, 0.020, 0.010, 1.0)), (0.50, (0.125, 0.072, 0.034, 1.0)),
         (0.80, (0.185, 0.108, 0.052, 1.0))],
        roughness_stops=((0.20, 0.96), (0.80, 0.82)),
        metallic=0.0, noise_scale=8.0, detail_scale=105.0, bump_strength=0.40,
        mapping_scale=(0.6, 4.2, 4.2),
    )
    mat_nail = _weathered_mat(
        'Prop_Iron_Nail',
        [(0.25, (0.050, 0.022, 0.010, 1.0)), (0.55, (0.265, 0.088, 0.024, 1.0)),
         (0.82, (0.150, 0.145, 0.140, 1.0))],
        roughness_stops=((0.20, 0.96), (0.80, 0.65)),
        metallic=0.70, noise_scale=25.0, detail_scale=140.0, bump_strength=0.35,
    )

    bm = bmesh.new()
    _add_box(bm, (0.0, 0.0, 0.20), (1.38, 0.045, 0.16), 0, (0.0, 0.18, 0.0))
    _add_box(bm, (0.0, 0.048, -0.18), (1.38, 0.045, 0.16), 1, (0.0, -0.16, 0.0))
    for nx, nz, ny in (
        (-0.56, 0.30, 0.03), (-0.56, 0.22, 0.03), (0.56, 0.10, 0.03), (0.56, 0.02, 0.03),
        (-0.56, -0.26, 0.078), (-0.56, -0.34, 0.078), (0.56, -0.08, 0.078), (0.56, -0.16, 0.078),
    ):
        _add_cylinder(bm, (nx, ny, nz), 0.016, 0.02, 8, 2, (math.pi / 2, 0.0, 0.0))

    return _make_mesh_obj(
        name, bm, [mat_plank, mat_plank2, mat_nail],
        location=location, physics='STATIC', bounds='BOX'
    )


def build_exit_lightbox_prop(name, location):
    """Illuminated green EXIT sign box mounted above the main entrance doors."""
    mat_case = _weathered_mat(
        'Prop_Exit_Case',
        [(0.25, (0.16, 0.055, 0.016, 1.0)), (0.50, (0.09, 0.10, 0.11, 1.0)),
         (0.80, (0.14, 0.15, 0.16, 1.0))],
        roughness_stops=((0.20, 0.90), (0.80, 0.50)),
        metallic=0.65, noise_scale=12.0, detail_scale=110.0, bump_strength=0.25,
    )
    mat_glow = _pbr_mat('Prop_Exit_Green_Glow', (0.08, 0.90, 0.35, 1.0), roughness=0.20,
                        emission=(0.10, 0.95, 0.40, 1.0), emission_strength=4.5)
    bm = bmesh.new()
    _add_box(bm, (0.0, 0.0, 0.0), (1.16, 0.14, 0.34), 0)
    _add_box(bm, (0.0, -0.075, 0.0), (1.04, 0.015, 0.24), 1)
    _add_box(bm, (-0.42, 0.0, 0.24), (0.03, 0.03, 0.18), 0)
    _add_box(bm, (0.42, 0.0, 0.24), (0.03, 0.03, 0.18), 0)
    return _make_mesh_obj(name, bm, [mat_case, mat_glow], location=location, physics='NO_COLLISION')


def build_shutter_seal_prop(name, location, size, axis='X'):
    """Rusted corrugated metal security roll-up shutter with side rails and faded hazard barricade beam."""
    mat_rail = _weathered_mat(
        'Prop_Shutter_Rail',
        [(0.24, (0.042, 0.020, 0.009, 1.0)), (0.48, (0.240, 0.078, 0.022, 1.0)),
         (0.68, (0.115, 0.122, 0.128, 1.0))],
        roughness_stops=((0.20, 0.96), (0.80, 0.58)),
        metallic=0.65, noise_scale=6.5, detail_scale=110.0, bump_strength=0.38,
        mapping_scale=(1.4, 1.4, 0.50),
    )
    mat_slat = _weathered_mat(
        'Prop_Shutter_Slat',
        [(0.25, (0.055, 0.026, 0.011, 1.0)), (0.42, (0.230, 0.080, 0.024, 1.0)),
         (0.54, (0.175, 0.185, 0.192, 1.0)), (0.80, (0.255, 0.265, 0.260, 1.0))],
        roughness_stops=((0.22, 0.95), (0.80, 0.55)),
        metallic=0.55, noise_scale=4.5, detail_scale=100.0, bump_strength=0.36,
        mapping_scale=(1.2, 1.2, 0.45),
    )
    mat_yellow = _weathered_mat(
        'Prop_Hazard_Yellow',
        [(0.26, (0.160, 0.052, 0.015, 1.0)), (0.40, (0.285, 0.105, 0.028, 1.0)),
         (0.47, (0.420, 0.285, 0.035, 1.0)), (0.78, (0.530, 0.380, 0.055, 1.0))],
        roughness_stops=((0.20, 0.95), (0.80, 0.62)),
        metallic=0.18, noise_scale=9.0, detail_scale=110.0, bump_strength=0.34,
        mapping_scale=(1.6, 1.6, 0.70),
    )
    mat_black = _weathered_mat(
        'Prop_Hazard_Black',
        [(0.24, (0.140, 0.048, 0.014, 1.0)), (0.40, (0.038, 0.038, 0.040, 1.0)),
         (0.78, (0.075, 0.072, 0.068, 1.0))],
        roughness_stops=((0.20, 0.96), (0.80, 0.70)),
        metallic=0.25, noise_scale=10.0, detail_scale=115.0, bump_strength=0.32,
    )

    sx, sy, sz = size
    bm = bmesh.new()
    # Main backing plate + top roller drum + side rails
    _add_box(bm, (0.0, 0.0, 0.0), (sx * 0.45, sy * 0.96, sz * 0.96) if axis == 'X'
             else (sx * 0.96, sy * 0.45, sz * 0.96), 1)
    if axis == 'X':
        # Shutter faces X (width along Y, depth along X)
        _add_box(bm, (0.0, -sy * 0.48, 0.0), (sx, 0.14, sz), 0)
        _add_box(bm, (0.0, sy * 0.48, 0.0), (sx, 0.14, sz), 0)
        _add_box(bm, (0.0, 0.0, sz * 0.46), (sx * 1.15, sy, 0.30), 0)
        slats = max(8, int(sz / 0.28))
        for i in range(slats):
            z_s = -sz * 0.46 + (i + 0.5) * (sz * 0.88 / slats)
            _add_box(bm, (0.0, 0.0, z_s), (sx * 0.65, sy * 0.92, 0.14), 1)
        stripes = max(6, int(sy / 0.40))
        for i in range(stripes):
            y_s = -sy * 0.44 + (i + 0.5) * (sy * 0.88 / stripes)
            _add_box(bm, (-sx * 0.42, y_s, -sz * 0.22), (0.08, sy * 0.84 / stripes, 0.22),
                     2 if i % 2 == 0 else 3)
    else:
        # Shutter faces Y (width along X, depth along Y)
        _add_box(bm, (-sx * 0.48, 0.0, 0.0), (0.18, sy, sz), 0)
        _add_box(bm, (sx * 0.48, 0.0, 0.0), (0.18, sy, sz), 0)
        _add_box(bm, (0.0, 0.0, sz * 0.46), (sx, sy * 1.15, 0.36), 0)
        slats = max(10, int(sz / 0.32))
        for i in range(slats):
            z_s = -sz * 0.46 + (i + 0.5) * (sz * 0.88 / slats)
            _add_box(bm, (0.0, 0.0, z_s), (sx * 0.94, sy * 0.65, 0.16), 1)
        stripes = max(10, int(sx / 0.55))
        for i in range(stripes):
            x_s = -sx * 0.45 + (i + 0.5) * (sx * 0.90 / stripes)
            _add_box(bm, (x_s, -sy * 0.42, -sz * 0.22), (sx * 0.86 / stripes, 0.10, 0.26),
                     2 if i % 2 == 0 else 3)

    return _make_mesh_obj(
        name, bm, [mat_rail, mat_slat, mat_yellow, mat_black],
        location=location, physics='STATIC', bounds='BOX'
    )


def build_pilot_lamp_prop(name, location, lit=True):
    """Industrial steel indicator bezel + glowing red fault (unlit) or green restored (lit) lens."""
    mat_body = _weathered_mat(
        'Prop_Lamp_Bezel',
        [(0.24, (0.16, 0.055, 0.015, 1.0)), (0.50, (0.10, 0.11, 0.12, 1.0)),
         (0.80, (0.16, 0.17, 0.18, 1.0))],
        roughness_stops=((0.20, 0.92), (0.80, 0.48)),
        metallic=0.75, noise_scale=18.0, detail_scale=130.0, bump_strength=0.28,
    )
    if lit:
        mat_lens = _pbr_mat('Prop_Lamp_Green_On', (0.10, 0.95, 0.25, 1.0), roughness=0.15,
                            emission=(0.12, 1.0, 0.28, 1.0), emission_strength=5.5)
    else:
        mat_lens = _pbr_mat('Prop_Lamp_Red_Fault', (0.75, 0.08, 0.06, 1.0), roughness=0.22,
                            emission=(0.85, 0.10, 0.06, 1.0), emission_strength=1.8)
    bm = bmesh.new()
    _add_box(bm, (0.0, 0.0, 0.0), (0.036, 0.18, 0.095), 0)
    _add_cylinder(bm, (-0.025, 0.0, 0.0), 0.032, 0.03, 14, 1, (0.0, math.pi / 2, 0.0))
    return _make_mesh_obj(name, bm, [mat_body, mat_lens], location=location, physics='NO_COLLISION')


def build_door_indicator_lamp(name, location, rot_z=0.0,
                              lens_color=(0.95, 0.88, 0.68, 1.0),
                              emission_strength=2.2,
                              light_color=(0.95, 0.88, 0.72),
                              light_energy=14.0, cutoff=7.0):
    """Compact bulkhead indicator lamp above a doorway with a weak shadowless point light."""
    mat_body = _weathered_mat(
        'Prop_Lamp_Bezel',
        [(0.24, (0.16, 0.055, 0.015, 1.0)), (0.50, (0.10, 0.11, 0.12, 1.0)),
         (0.80, (0.16, 0.17, 0.18, 1.0))],
        roughness_stops=((0.20, 0.92), (0.80, 0.48)),
        metallic=0.75, noise_scale=18.0, detail_scale=130.0, bump_strength=0.28,
    )
    lens_mat_name = f'Prop_Door_Lamp_Lens_{name.replace(" ", "_")}'
    mat_lens = _pbr_mat(
        lens_mat_name, lens_color, roughness=0.22,
        emission=lens_color, emission_strength=emission_strength,
    )
    bm = bmesh.new()
    _add_box(bm, (0.0, 0.0, 0.0), (0.24, 0.06, 0.11), 0)
    _add_box(bm, (0.0, 0.032, 0.0), (0.18, 0.025, 0.065), 1)
    lamp_obj = _make_mesh_obj(
        name, bm, [mat_body, mat_lens],
        location=location, rot_z=rot_z, physics='NO_COLLISION',
    )

    light_data = bpy.data.lights.new(name + ' Light', type='POINT')
    light_data.energy = light_energy
    light_data.color = light_color
    light_data.use_shadow = False
    light_data.use_custom_distance = True
    light_data.cutoff_distance = cutoff
    light_data.shadow_soft_size = 0.18
    light_obj = bpy.data.objects.new(name + ' Light', light_data)
    bpy.context.scene.collection.objects.link(light_obj)
    offset = Euler((0.0, 0.0, rot_z)).to_matrix() @ Vector((0.0, 0.32, -0.10))
    light_obj.location = Vector(location) + offset
    return lamp_obj, light_obj


def add_subtle_fill_light(name, location, energy, color=(0.85, 0.90, 0.88), cutoff=10.0):
    """Create a very weak shadowless fill light for pitch-black corridor blind spots."""
    light_data = bpy.data.lights.new(name, type='POINT')
    light_data.energy = energy
    light_data.color = color
    light_data.use_shadow = False
    light_data.use_custom_distance = True
    light_data.cutoff_distance = cutoff
    light_data.shadow_soft_size = 0.35
    light_obj = bpy.data.objects.new(name, light_data)
    bpy.context.scene.collection.objects.link(light_obj)
    light_obj.location = location
    return light_obj


def calibrate_dark_area_lighting():
    """Gently lift pitch-black blind spots without touching power-room interior lights."""
    world = bpy.context.scene.world
    if world is not None and world.use_nodes:
        bg = next((n for n in world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if bg is not None:
            bg.inputs[0].default_value = (0.052, 0.056, 0.062, 1.0)
            bg.inputs[1].default_value = 0.20

    build_door_indicator_lamp(
        'Office door indicator lamp',
        (21.20, -21.78, 5.62),
        rot_z=0.0,
        lens_color=(0.95, 0.88, 0.68, 1.0),
        emission_strength=0.75,
        light_color=(0.95, 0.90, 0.76),
        light_energy=2.75,
        cutoff=5.5,
    )
    add_subtle_fill_light(
        'West corridor subtle fill',
        (27.50, -20.30, 5.65),
        energy=3.25,
        color=(0.82, 0.88, 0.86),
        cutoff=8.5,
    )
    build_door_indicator_lamp(
        'Power door indicator lamp',
        (21.44, -28.50, -0.20),
        rot_z=-math.pi / 2,
        lens_color=(1.0, 0.55, 0.14, 1.0),
        emission_strength=0.90,
        light_color=(1.0, 0.68, 0.30),
        light_energy=3.75,
        cutoff=6.0,
    )
    add_subtle_fill_light(
        'B1 southwest subtle fill',
        (25.00, -27.20, -0.35),
        energy=2.5,
        color=(0.82, 0.86, 0.90),
        cutoff=7.5,
    )


def pickup_hitbox(identity, room, parts, center, size):
    """Move the existing assembled item into view; retain a generous physics target."""
    bpy.context.view_layer.update()
    vertices = [obj.matrix_world @ Vector(v) for obj in parts for v in obj.bound_box]
    midpoint = Vector(tuple((min(v[i] for v in vertices) + max(v[i] for v in vertices)) / 2
                            for i in range(3)))
    delta = Vector(center) - midpoint
    for obj in parts:
        obj.location += delta
        obj.game.physics_type = 'NO_COLLISION'
        property_value(obj, 'escape_pickup', identity)
        room_member(obj, room)
    bpy.context.view_layer.update()
    hitbox = block(identity + ' interaction hitbox', center, size)
    target(hitbox, identity, room)
    property_value(hitbox, 'escape_pickup', identity)
    property_value(hitbox, 'escape_hitbox', identity)
    hitbox.hide_render = True
    return hitbox


def marker(name, position, rot_z=0.0):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (0.0, 0.0, rot_z)
    return obj


def _unlinked_world_matrix(obj, cache):
    if obj in cache:
        return cache[obj]
    mat = obj.matrix_basis.copy()
    if obj.parent is not None:
        mat = _unlinked_world_matrix(obj.parent, cache) @ obj.matrix_parent_inverse @ mat
    cache[obj] = mat
    return mat


def _is_interactive_room_mesh(name):
    low = name.lower()
    return (low.startswith(('loose brass key', 'key tooth'))
            or 'crowbar' in low
            or name in ('Door solid leaf', 'Steel entrance door',
                        'Closed switchboard door', 'Closed classroom door',
                        'Quest_TA_USB', 'Quest_Fuse', 'Quest_Question_Sheet',
                        'Generator_Fuse_Socket', 'Generator_Fuse_Service_Panel'))


def _merge_static_batch(name, room, batch, physics_type):
    if not batch:
        return None
    mats = []
    mat_idx = {}
    bm = bmesh.new()
    temp_meshes = []
    fallback_mat = None
    for obj, world in batch:
        me = obj.data
        if not me or len(me.polygons) == 0:
            continue
        me_copy = me.copy()
        temp_meshes.append(me_copy)
        if me_copy.uv_layers and me_copy.uv_layers.active:
            active_uv = me_copy.uv_layers.active
            if active_uv.name != 'UVMap':
                existing = me_copy.uv_layers.get('UVMap')
                if existing is not None and existing is not active_uv:
                    existing.name = '_old_uv'
                active_uv.name = 'UVMap'
        extra_uvs = [a for a in me_copy.attributes
                     if a.domain == 'CORNER' and a.data_type == 'FLOAT2' and a.name != 'UVMap']
        for attr in extra_uvs:
            try:
                me_copy.attributes.remove(attr)
            except Exception:
                pass
        me_copy.transform(world)
        for poly in me_copy.polygons:
            idx = poly.material_index
            mat = me_copy.materials[idx] if idx < len(me_copy.materials) else None
            if mat is None:
                if fallback_mat is None:
                    fallback_mat = _pbr_mat('Static_Fallback_Mat', (0.15, 0.15, 0.16, 1.0), roughness=0.85)
                mat = fallback_mat
            if mat not in mat_idx:
                mat_idx[mat] = len(mats)
                mats.append(mat)
            poly.material_index = mat_idx[mat]
        bm.from_mesh(me_copy)
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')
    out_mesh = bpy.data.meshes.new(name)
    bm.to_mesh(out_mesh)
    bm.free()
    if temp_meshes:
        bpy.data.batch_remove(temp_meshes)
    for mat in mats:
        out_mesh.materials.append(mat)
    out_obj = bpy.data.objects.new(name, out_mesh)
    bpy.context.scene.collection.objects.link(out_obj)
    out_obj.game.physics_type = physics_type
    if physics_type == 'STATIC':
        out_obj.game.collision_bounds_type = 'TRIANGLE_MESH'
    room_member(out_obj, room)
    return out_obj


_SUBSPACE_COLLISION_KEYWORDS = (
    'glass pane', 'window pane', 'transom pane', 'transom glass',
    'window mullion', 'window vertical frame', 'window transom frame',
    'panel inset door',
    'cabinet rear panel', 'cabinet side panel', 'cabinet cap',
    'steel cabinet door', 'storage shelf',
    'switchboard back', 'switchboard side', 'switchboard shelf',
    'upper control fascia', 'recessed electrical backplate',
    'desk rear modesty panel', 'desk modesty panel',
    'desk front edge band', 'desk edge band',
    'cubicle edge channel', 'cubicle top rail',
    'pedestal drawer front', 'steel desk leg',
    'ta chassis', 'ta front upper panel',
    'seat plastic shell', 'backrest rear shell', 'chair gas lift',
    'radiator fin field',
)


def _needs_subspace_collision(name):
    low = name.lower()
    return any(tok in low for tok in _SUBSPACE_COLLISION_KEYWORDS)


def import_room(path, room, offset):
    """Append room assets, stripping unapplied modifiers and consolidating static meshes."""
    with bpy.data.libraries.load(str(path), link=False) as (source, destination):
        destination.objects = source.objects
    loaded = [o for o in destination.objects if o]
    raw_worlds = {}
    offset_vec = Vector(offset)
    worlds = {}
    for obj in loaded:
        w = _unlinked_world_matrix(obj, raw_worlds).copy()
        w.translation += offset_vec
        worlds[obj] = w
        if obj.type == 'MESH':
            obj.modifiers.clear()

    kept = {}
    collision_batch = []
    visual_batch = []
    to_remove = []

    for obj in loaded:
        original = obj.name
        if obj.type == 'LIGHT' or (obj.type in ('MESH', 'CURVE') and _is_interactive_room_mesh(original)):
            bpy.context.scene.collection.objects.link(obj)
            obj.parent = None
            obj.matrix_world = worlds[obj]
            if obj.type == 'CURVE':
                deps = bpy.context.evaluated_depsgraph_get()
                mesh_data = bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
                mesh_obj = bpy.data.objects.new(room + '::' + original, mesh_data)
                mesh_obj.matrix_world = worlds[obj]
                bpy.context.scene.collection.objects.link(mesh_obj)
                bpy.context.scene.collection.objects.unlink(obj)
                to_remove.append(obj)
                obj = mesh_obj
            else:
                obj.name = room + '::' + original
            room_member(obj, room)
            if obj.type == 'MESH':
                obj.game.physics_type = 'STATIC'
                obj.game.collision_bounds_type = 'TRIANGLE_MESH'
            kept[original] = obj
        elif obj.type == 'MESH' and obj.data and len(obj.data.polygons) > 0:
            pts = [worlds[obj] @ Vector(v) for v in obj.bound_box]
            dims = (max(p.x for p in pts) - min(p.x for p in pts),
                    max(p.y for p in pts) - min(p.y for p in pts),
                    max(p.z for p in pts) - min(p.z for p in pts))
            z_min = min(p.z for p in pts)
            z_max = max(p.z for p in pts)
            is_horizontal_slab = (
                (dims[0] >= 1.5 and dims[1] >= 1.5 and (z_max >= 2.3 or z_min <= 0.15))
                or (dims[0] >= 0.50 and dims[1] >= 0.50 and z_max >= 2.75)
            )
            if (((max(dims) >= 0.45 and (min(dims) > 0.04 or is_horizontal_slab))
                 or _needs_subspace_collision(original))
                    and not original.startswith('Quest_Box_')):
                collision_batch.append((obj, worlds[obj]))
            else:
                visual_batch.append((obj, worlds[obj]))
            to_remove.append(obj)
        else:
            to_remove.append(obj)

    col_obj = _merge_static_batch(room + '::Static_Collision', room, collision_batch, 'STATIC')
    vis_obj = _merge_static_batch(room + '::Static_Visual', room, visual_batch, 'NO_COLLISION')
    if col_obj is not None:
        kept['Static_Collision'] = col_obj
    if vis_obj is not None:
        kept['Static_Visual'] = vis_obj

    if to_remove:
        bpy.data.batch_remove(to_remove)

    bpy.context.view_layer.update()
    return kept


def build_office(asset_root):
    objects = import_room(asset_root / '遊戲場景一系辦.blend', 'office', (120, 0, 0))
    bpy.context.view_layer.update()
    key = [o for name, o in objects.items()
           if name.lower().startswith(('loose brass key', 'key tooth'))]
    crowbar = [o for name, o in objects.items() if 'crowbar' in name.lower()]
    pickup_hitbox('key', 'office', key, (121.53, 1.95, .91), (.23, .20, .16))
    # Rest crowbar cleanly flat on the floor in front of the low filing cabinet (no floating/CRT clip)
    pickup_hitbox('crowbar', 'office', crowbar, (118.45, 4.12, .063), (.28, .72, .26))
    build_hull_outline('Highlight_office_key', key, 'office', 'key', inflate=0.006)
    build_hull_outline('Highlight_office_crowbar', crowbar, 'office', 'crowbar', inflate=0.009)

    # Existing door is the room return target; it stays closed as a transition.
    target(objects['Door solid leaf'], 'room_return', 'office')
    build_rect_rim_outline('Highlight_office_return', (117.75, 0.86, 1.13), 1.14, 2.22, 'X', 'office', 'room_return')

    marker('office_inside', (118.6, .9, .7))
    # 進大門後右側第一條走廊底部的左側牆 (DarkWall__26_, Y=-21.94, 面向 +Y 走廊)
    marker('office_door_outside', (21.20, -20.30, 3.99), rot_z=0.0)
    # 玩家出生於正門口內側，面向大廳南方 (-Y, rot_z=pi)
    marker('delta_start', (44.20, -14.50, 3.98), rot_z=math.pi)
    door = build_office_door_prop('Office entrance', (21.20, -21.86, 4.36), rot_z=0.0)
    target(door, 'office_door', 'delta')
    build_rect_rim_outline('Highlight_delta_office_door', (21.20, -21.77, 4.36), 1.28, 2.24, 'Y', 'delta', 'office_door')
    return objects


def build_power(asset_root):
    # Identical geometry to digit-2 variant; this revision has flicker-tube materials.
    objects = import_room(asset_root / '遊戲場景二配電室.blend', 'power', (160, 0, 0))
    target(objects['Steel entrance door'], 'room_return', 'power')
    build_rect_rim_outline('Highlight_power_return', (157.71, 0.86, 1.18), 1.26, 2.36, 'X', 'power', 'room_return')

    fuse = objects['Quest_Fuse']
    installed = fuse.copy()
    installed.data = fuse.data.copy()
    installed.name = 'Fuse installed in socket'
    bpy.context.scene.collection.objects.link(installed)
    installed.location = (160.595, 3.63, 0.96)
    installed.rotation_euler = (0.0, 0.0, 1.57079632679)
    installed.game.physics_type = 'NO_COLLISION'
    property_value(installed, 'escape_fuse_inserted', 'inserted')
    room_member(installed, 'power')

    fuse.location = (159.09, 1.62, 0.24)
    fuse.scale *= 1.35
    fuse.game.physics_type = 'STATIC'
    fuse.game.collision_bounds_type = 'BOX'
    target(fuse, 'fuse', 'power')
    property_value(fuse, 'escape_pickup', 'fuse')
    pickup_hitbox('fuse', 'power', [fuse], (159.09, 1.62, 0.24), (.46, .36, .26))
    build_hull_outline('Highlight_power_fuse', [fuse], 'power', 'fuse', inflate=0.008)

    for name in ('Generator_Fuse_Socket', 'Generator_Fuse_Service_Panel'):
        if name in objects:
            sock = target(objects[name], 'power_panel', 'power')
            sock.game.physics_type = 'STATIC'
            sock.game.collision_bounds_type = 'TRIANGLE_MESH'
    # 不可見射線感應框 (escape_hitbox 確保 UPBGE 執行期完全隱藏，完整露出原有瓷質保險絲座與銅夾建模)
    socket_panel = block('Fuse socket interaction panel', (160.61, 3.63, 0.96),
                         (.10, .42, .52), (.18, .22, .25, 1))
    target(socket_panel, 'power_panel', 'power')
    property_value(socket_panel, 'escape_hitbox', 'power_panel')
    socket_panel.hide_render = True
    build_rect_rim_outline('Highlight_power_panel', (160.58, 3.63, 0.96), 0.42, 0.52, 'X', 'power', 'power_panel', thickness=0.025, depth=0.03)

    marker('power_inside', (158.8, .85, .7))
    # 移至地下室西南角實牆 (BrickLightWall__358_, X=21.27)，藏在廢車後方距樓梯 19.1m
    marker('power_door_outside', (22.80, -28.50, -1.90), rot_z=-math.pi / 2)
    door = build_power_door_prop('Power room entrance', (21.36, -28.50, -1.48), rot_z=-math.pi / 2)
    target(door, 'power_door', 'delta')
    build_rect_rim_outline('Highlight_delta_power_door', (21.46, -28.50, -1.48), 1.34, 2.28, 'X', 'delta', 'power_door')

    # 未通電時顯示暗紅故障指示燈；插上保險絲恢復供電後由綠燈覆蓋點亮
    fault_lamp = build_pilot_lamp_prop('Power fault indicator', (160.60, 3.63, 1.26), lit=False)
    room_member(fault_lamp, 'power')
    indicator = build_pilot_lamp_prop('Power restored indicator', (160.594, 3.63, 1.26), lit=True)
    property_value(indicator, 'escape_power_indicator', 'on')
    room_member(indicator, 'power')
    return objects


def build_lab(asset_root):
    objects = import_room(asset_root / '遊戲場景三lab.blend', 'lab', (200, 0, 0))
    inside_door = target(objects['Closed classroom door'], 'room_return', 'lab')
    inside_door.game.physics_type = 'STATIC'
    inside_door.game.collision_bounds_type = 'TRIANGLE_MESH'
    build_rect_rim_outline('Highlight_lab_return', (198.30, -0.01, 1.15), 0.98, 2.30, 'Y', 'lab', 'room_return')

    sheet = objects.get('Quest_Question_Sheet')
    if sheet is not None:
        exam_path = Path(__file__).resolve().parent / 'exam_paper.png'
        if exam_path.is_file():
            exam_img = bpy.data.images.get('Delta Exam Paper')
            if exam_img is None:
                exam_img = bpy.data.images.load(str(exam_path))
                exam_img.name = 'Delta Exam Paper'
                exam_img.use_fake_user = True
                exam_img.pack()
            for mat in sheet.data.materials:
                if mat and mat.use_nodes:
                    for node in mat.node_tree.nodes:
                        if node.type == 'TEX_IMAGE':
                            node.image = exam_img
        sheet.game.physics_type = 'STATIC'
        sheet.game.collision_bounds_type = 'BOX'
        target(sheet, 'exam_paper', 'lab')
    exam_hitbox = block('exam_paper interaction hitbox', (199.56, 1.98, 0.84), (0.42, 0.52, 0.14))
    target(exam_hitbox, 'exam_paper', 'lab')
    property_value(exam_hitbox, 'escape_hitbox', 'exam_paper')
    exam_hitbox.hide_render = True
    build_rect_rim_outline(
        'Highlight_lab_exam_paper', (199.56, 1.98, 0.805),
        0.31, 0.43, 'Z', 'lab', 'exam_paper', thickness=0.012, depth=0.012,
    )

    marker('lab_inside', (198.3, .8, .7))
    # 正門口對面南側牆的既有真實教室門 ClassroomDoor__1__3.001 (46.47, -49.30, 4.23)
    marker('lab_door_outside', (46.47, -47.60, 3.99), rot_z=0.0)
    door = block('Lab entrance', (46.47, -49.12, 4.23), (1.16, .16, 2.04), (.22, .25, .29, 1))
    door.hide_render = True
    target(door, 'lab_door', 'delta')
    property_value(door, 'escape_hitbox', 'lab_door')
    barrier = build_lab_barricade_prop('Lab entrance barricade', (46.47, -49.02, 4.23))
    target(barrier, 'lab_door', 'delta')
    property_value(barrier, 'escape_lab_barrier', 'closed')
    build_rect_rim_outline('Highlight_delta_lab_door', (46.47, -49.04, 4.23), 1.14, 2.04, 'Y', 'delta', 'lab_door')
    return objects


def build_usb(objects):
    usb = objects['Quest_TA_USB']
    # 保持 USB 插在助教電腦主機正面的 TA_USB_Socket 插槽上，並略微放大以利第一人稱辨識拔除
    usb.scale *= 1.85
    # 強化 USB 讀取 LED 自發光，進門即可清楚看到插在主機上的 USB
    for mat in usb.data.materials:
        if mat and mat.name == 'USB_READ_LED' and mat.use_nodes:
            bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf and 'Emission Color' in bsdf.inputs:
                bsdf.inputs['Emission Color'].default_value = (0.15, 1.0, 0.48, 1.0)
                bsdf.inputs['Emission Strength'].default_value = 4.5
    usb.game.physics_type = 'NO_COLLISION'
    # 精準定位於助教主機正面插槽 (200.82, 2.153, 1.065) 並向前突出方便瞄準拔下
    pickup_hitbox('usb', 'lab', [usb], (200.82, 2.10, 1.065), (.30, .28, .28))
    build_hull_outline('Highlight_lab_usb', [usb], 'lab', 'usb', inflate=0.006)
    build_rect_rim_outline('Highlight_lab_usb_rim', (200.82, 2.11, 1.065), 0.16, 0.12, 'Y', 'lab', 'usb', thickness=0.015, depth=0.02)

    # 助教電腦主機正面電源 LED 指示燈（完整露出原本的光碟機、散熱孔、電源鍵與 USB 插槽，不放遮擋方塊）
    led_mat = _pbr_mat('Prop_TA_Power_LED', (0.15, 0.95, 0.40, 1.0), roughness=0.2,
                       emission=(0.18, 1.0, 0.45, 1.0), emission_strength=4.0)
    bm = bmesh.new()
    _add_cylinder(bm, (0.0, 0.0, 0.0), 0.006, 0.008, 10, 0, (math.pi / 2, 0.0, 0.0))
    led_obj = _make_mesh_obj('TA PC power LED', bm, [led_mat], location=(200.872, 2.133, 1.140), physics='NO_COLLISION')
    room_member(led_obj, 'lab')


def _load_packed_texture(name, path):
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(str(path))
        img.name = name
        img.use_fake_user = True
        img.pack()
    return img


def _cash_tex_mat(name, image, roughness=0.72, metallic=0.05, bump_strength=0.08, emission_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if emission_strength > 0.0 and 'Emission Color' in bsdf.inputs:
        links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission_strength

    coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 42.0
    noise.inputs['Detail'].default_value = 3.0
    links.new(coord.outputs['Object'], noise.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    bump.inputs['Distance'].default_value = 0.002
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def _cash_edge_mat(name, emission_strength=0.28):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.88
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    coord = nodes.new('ShaderNodeTexCoord')
    wave = nodes.new('ShaderNodeTexWave')
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Y'
    wave.inputs['Scale'].default_value = 18.0
    wave.inputs['Distortion'].default_value = 0.8
    links.new(coord.outputs['UV'], wave.inputs['Vector'])

    ramp = nodes.new('ShaderNodeValToRGB')
    elems = ramp.color_ramp.elements
    elems[0].position, elems[0].color = 0.20, (0.36, 0.42, 0.48, 1.0)
    elems[1].position, elems[1].color = 0.72, (0.82, 0.84, 0.82, 1.0)
    links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    if emission_strength > 0.0 and 'Emission Color' in bsdf.inputs:
        links.new(ramp.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission_strength

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.25
    bump.inputs['Distance'].default_value = 0.003
    links.new(wave.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def build_cash_stack_prop(name, location, rot_z=0.38):
    """Build a detailed 18-bill bound NT$1000 cash stack with fanned loose bills and bank strap."""
    import random
    ui_dir = Path(__file__).resolve().parent
    bill_img = _load_packed_texture('Delta Cash Bill Tex', ui_dir / 'cash_bill_tex.png')
    band_img = _load_packed_texture('Delta Cash Band Tex', ui_dir / 'cash_band_tex.png')
    mat_face = _cash_tex_mat(
        'Prop_Cash_Bill_Face', bill_img, roughness=0.72, metallic=0.05,
        bump_strength=0.08, emission_strength=0.55,
    )
    mat_edge = _cash_edge_mat('Prop_Cash_Stack_Edge', emission_strength=0.28)
    mat_band = _cash_tex_mat(
        'Prop_Cash_Band', band_img, roughness=0.68, metallic=0.0,
        bump_strength=0.06, emission_strength=0.48,
    )

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    rng = random.Random(42)

    bill_l, bill_w, bill_t = 0.40, 0.19, 0.0036
    num_slices = 18

    def _add_bill_slice(cx, cy, cz, yaw_rad, curl_corners=False):
        res = bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Diagonal((bill_l, bill_w, bill_t, 1.0)),
        )
        verts = res['verts']
        if curl_corners:
            for v in verts:
                if v.co.x > 0.085 and v.co.z > 0.0:
                    v.co.z += 0.0060 * ((v.co.x - 0.085) / (bill_l * 0.5))
                if v.co.x < -0.105 and v.co.z > 0.0:
                    v.co.z += 0.0035 * ((-0.105 - v.co.x) / (bill_l * 0.5))
        vset = set(verts)
        for f in bm.faces:
            if not all(v in vset for v in f.verts):
                continue
            if abs(f.normal.z) > 0.5:
                f.material_index = 0
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = (co.x / bill_l + 0.5, co.y / bill_w + 0.5)
            else:
                f.material_index = 1
                for loop in f.loops:
                    co = loop.vert.co
                    u = (co.x + co.y) * 2.0
                    v = (co.z / max(bill_t, 1e-4)) + 0.5
                    loop[uv_layer].uv = (u, v)
        xf = Matrix.Translation((cx, cy, cz)) @ Euler((0.0, 0.0, yaw_rad)).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=xf, verts=verts)

    # Two fanned loose bills resting beneath the main bundle
    _add_bill_slice(-0.026, 0.020, bill_t * 0.5, math.radians(15.0))
    _add_bill_slice(0.030, -0.024, bill_t * 1.5, math.radians(-12.0))

    # Main 18-bill stack resting cleanly atop the loose bills
    stack_base_z = bill_t * 2.0
    for i in range(num_slices):
        jx = rng.uniform(-0.0024, 0.0024)
        jy = rng.uniform(-0.0022, 0.0022)
        jyaw = math.radians(rng.uniform(-1.3, 1.3))
        cz = stack_base_z + (i + 0.5) * bill_t
        _add_bill_slice(jx, jy, cz, jyaw, curl_corners=(i >= num_slices - 2))

    # Bank currency strap wrapping tightly around the middle of the main stack
    band_w = 0.095
    band_y = bill_w + 0.008
    band_z_min = stack_base_z - 0.002
    band_z_max = stack_base_z + num_slices * bill_t + 0.0038
    band_h = band_z_max - band_z_min
    band_cz = 0.5 * (band_z_min + band_z_max)
    res_band = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0.0, 0.0, band_cz)) @ Matrix.Diagonal((band_w, band_y, band_h, 1.0)),
    )
    bverts = set(res_band['verts'])
    for f in bm.faces:
        if not all(v in bverts for v in f.verts):
            continue
        f.material_index = 2
        for loop in f.loops:
            co = loop.vert.co
            u = co.y / band_y + 0.5
            v = co.x / band_w + 0.5
            loop[uv_layer].uv = (u, v)

    obj = _make_mesh_obj(
        name, bm, [mat_face, mat_edge, mat_band],
        location=location, rot_z=rot_z, physics='NO_COLLISION',
    )
    return obj


def build_cash_easter_egg():
    """Place the cash stack pickup at the bottom landing of the 1F dead-end downward staircase."""
    # Landing floor sits at Z=0.314 inside X=[54.2, 56.5], Y=[-14.4, -12.3]
    cash_obj = build_cash_stack_prop('Quest_Cash_Stack', (55.15, -13.35, 0.314), rot_z=0.38)
    room_member(cash_obj, 'delta')
    hitbox = pickup_hitbox('cash', 'delta', [cash_obj], (55.15, -13.35, 0.355), (0.64, 0.54, 0.32))
    room_member(hitbox, 'delta')
    build_hull_outline('Highlight_delta_cash', [cash_obj], 'delta', 'cash', inflate=0.007)
    fill = add_subtle_fill_light(
        'Dead_End_Stair_Cash_Fill', (55.35, -13.35, 1.85),
        energy=3.2, color=(0.94, 0.94, 0.98), cutoff=5.5,
    )
    room_member(fill, 'delta')


def setup_ghost_fade_materials():
    """Wire ShaderNodeObjectInfo.Alpha into Ghost_Visual materials for smooth 1.0s fade-out."""
    gv = bpy.data.objects.get('Ghost_Visual')
    if gv is None or gv.type != 'MESH':
        return
    gv.color = (1.0, 1.0, 1.0, 1.0)
    for mat in gv.data.materials:
        if mat is None:
            continue
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        if any(n.type == 'OBJECT_INFO' and n.name == 'GhostFadeObjInfo' for n in nodes):
            continue
        obj_info = nodes.new('ShaderNodeObjectInfo')
        obj_info.name = 'GhostFadeObjInfo'

        bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is not None and 'Alpha' in bsdf.inputs:
            if hasattr(mat, 'surface_render_method'):
                mat.surface_render_method = 'DITHERED'
            if hasattr(mat, 'blend_method'):
                mat.blend_method = 'HASHED'
            alpha_in = bsdf.inputs['Alpha']
            if alpha_in.is_linked:
                prev_sock = alpha_in.links[0].from_socket
                links.remove(alpha_in.links[0])
                mult = nodes.new('ShaderNodeMath')
                mult.operation = 'MULTIPLY'
                links.new(prev_sock, mult.inputs[0])
                links.new(obj_info.outputs['Alpha'], mult.inputs[1])
                links.new(mult.outputs['Value'], alpha_in)
            else:
                links.new(obj_info.outputs['Alpha'], alpha_in)
        else:
            out_node = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None)
            if out_node is not None and out_node.inputs['Surface'].is_linked:
                prev_sock = out_node.inputs['Surface'].links[0].from_socket
                links.remove(out_node.inputs['Surface'].links[0])
                transp = nodes.new('ShaderNodeBsdfTransparent')
                mix = nodes.new('ShaderNodeMixShader')
                links.new(obj_info.outputs['Alpha'], mix.inputs['Fac'])
                links.new(transp.outputs['BSDF'], mix.inputs[1])
                links.new(prev_sock, mix.inputs[2])
                links.new(mix.outputs['Shader'], out_node.inputs['Surface'])


def build_exit():
    # 台達館北側正門玻璃出入口 SM_Bld_Wall_Glass_Door_01__1__1 (44.23, -12.36)
    door = block('Designated escape exit', (44.23, -12.46, 4.45), (2.36, .16, 2.36),
                 (.10, .27, .23, 1))
    door.hide_render = True
    target(door, 'exit', 'delta')
    property_value(door, 'escape_hitbox', 'exit')
    build_exit_lightbox_prop('Main exit lightbox', (44.23, -12.50, 5.95))
    build_rect_rim_outline('Highlight_delta_exit', (44.23, -12.52, 4.45), 2.36, 2.36, 'Y', 'delta', 'exit', thickness=0.05)

    # 移除隱形樓梯欄杆空氣牆，以及樓梯間、地下室與側門無意義之 EXIT 招牌與綠光燈（僅保留正門逃脫燈箱）
    for remove_name in (
        'Stairwell_Railing_Guard',
        'V5_EXIT_Garage', 'V5_EXIT_Garage_Glow',
        'V5_EXIT_Basement_Entry', 'V5_EXIT_Basement_Entry_Glow',
        'V5_EXIT_Middle_Door', 'V5_EXIT_Middle_Door_Glow',
        'V5_EXIT_Main', 'V5_EXIT_Main_Glow',
        'SM_Prop_Sign_Exit_01__2_',
        'SM_Prop_Sign_Exit_01__3_',
        'SM_Prop_Sign_Exit_01__2__1',
    ):
        rm_obj = bpy.data.objects.get(remove_name)
        if rm_obj is not None:
            bpy.data.objects.remove(rm_obj, do_unlink=True)

    # 僅保留地下室北側車道斜坡的鏽化鐵捲門，防止玩家沿車道走出地圖邊界
    build_shutter_seal_prop('Basement exterior ramps sealed', (26.0, -6.6, -.5), (8.2, .45, 5.2), axis='Y')


def build_perimeter_glass_guards():
    """Build floor-to-ceiling invisible STATIC collision guards across 1F exterior glass walls and open doorways."""
    bm = bmesh.new()
    # (center_xyz, size_xyz) covering Z=[3.20, 6.35] so jumping players cannot clear lower 1.32m sills
    segments = (
        # NE cash-staircase north glass wall (X=52.20..68.30, Y=-11.96)
        ((60.25, -11.96, 4.775), (16.10, 0.28, 3.15)),
        # NE cash-staircase east glass wall & door (X=68.10, Y=-16.80..-11.82)
        ((68.10, -14.31, 4.775), (0.28, 4.98, 3.15)),
        # Main lobby north-west glass wall (west of exit, X=37.20..43.00, Y=-12.22)
        ((40.10, -12.22, 4.775), (5.80, 0.28, 3.15)),
        # Main lobby north-east glass wall (east of exit, X=45.46..51.30, Y=-12.22)
        ((48.38, -12.22, 4.775), (5.84, 0.28, 3.15)),
        # Backing wall strictly behind Designated escape exit (Y=[-12.54,-12.38]), leaving interior raycasts clear
        ((44.23, -12.20, 4.775), (2.46, 0.28, 3.15)),
        # NW north facade glass wall (X=18.70..28.70, Y=-11.80)
        ((23.70, -11.80, 4.775), (10.00, 0.28, 3.15)),
        # East exterior side doorway (Y=-47.47)
        ((66.71, -47.47, 4.775), (0.28, 2.50, 3.15)),
        # West exterior side doorway (Y=-47.47)
        ((19.45, -47.47, 4.775), (0.28, 2.50, 3.15)),
        # SE south double-window behind janitor cart (X=59.02..61.72, Y=-59.88..-59.48)
        ((60.37, -59.68, 4.775), (2.70, 0.40, 3.15)),
        # SW symmetric south double-window (X=25.28..27.98, Y=-59.88..-59.48)
        ((26.63, -59.68, 4.775), (2.70, 0.40, 3.15)),
        # Thin 1F interior display partition BrickLightWall__86_ (0.044m thick, tunnels without backing)
        ((48.30, -20.47, 4.30), (0.32, 3.98, 2.20)),
        # Thin 1F exterior west wall DarkWall__15__1 (0.036m thick) backing outside X=19.45
        ((19.36, -56.265, 4.775), (0.28, 7.13, 3.15)),
        # Thin 1F exterior east wall DarkWall__38_ (0.036m thick) backing outside X=66.86
        ((66.98, -18.905, 4.775), (0.28, 3.69, 3.15)),
        # B1 exterior ramp north shutter seal (wide + full-height to block side bypass & climb-over)
        ((26.00, -6.60, 0.40), (9.60, 0.56, 7.20)),
        # B1 exterior ramp west retaining wall guard (closes west void gap at X<21.9)
        ((21.75, -9.35, 0.40), (0.65, 5.60, 7.20)),
        # B1 exterior ramp east wall guard (stops jump-over on upper ramp east edge)
        ((30.25, -8.30, 0.40), (0.42, 3.70, 7.20)),
    )
    for center, size in segments:
        _add_box(bm, center, size)

    guard = _make_mesh_obj(
        'Perimeter_Glass_Guards', bm, [],
        location=(0.0, 0.0, 0.0), physics='STATIC', bounds='TRIANGLE_MESH',
    )
    guard.game.use_collision_bounds = False
    guard.hide_render = True
    property_value(guard, 'escape_hitbox', 'perimeter_glass_guard')
    room_member(guard, 'delta')
    return guard


def rebuild_stairwell_collision_guards():
    """Rebuild Stairwell_Collision_Guards with only real solid walls so mid-level landing & flights are unobstructed."""
    old = bpy.data.objects.get('Stairwell_Collision_Guards')
    if old is not None:
        old_mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_mesh is not None and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    # Only solid walls that physically exist in the main 1F<->B1 stairwell plus ceiling guards:
    # (x0, x1, y0, y1, z0, z1)
    boxes = (
        # Center divider between Flight 1 & Flight 2 (1F/mid)
        (37.22, 37.46, -24.98, -22.48, 0.31, 6.22),
        # West stairwell outer wall (B1..1F)
        (34.54, 34.90, -27.25, -21.92, -2.65, 6.22),
        # South stairwell outer wall — B1/mid-level extends to X=41.04
        (34.54, 41.04, -27.28, -26.86, -2.65, 3.26),
        # South stairwell outer wall — 1F ends flush with DarkWall__37_ at X=39.48
        (34.54, 39.48, -27.28, -26.86, 3.26, 6.22),
        # North wall of 1F->2F sealed stairs — flush with DarkWall__43_/46_ (X<=39.37)
        (37.22, 39.37, -24.93, -24.60, 3.26, 6.22),
        # Vertical extension directly above V4_Upstairs_Entrance_Closed (X=[39.01,39.19], Y=[-26.82,-24.92])
        (39.01, 39.19, -26.82, -24.92, 3.26, 6.22),
        # Main stairwell top ceiling guard slab (prevents ceiling clip when jumping on stairs)
        (34.54, 39.48, -27.28, -22.00, 6.17, 6.38),
        # NE cash stairwell top ceiling guard slab
        (53.90, 61.60, -14.85, -11.95, 6.17, 6.38),
    )
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in boxes:
        _add_box(bm, (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)), (x1 - x0, y1 - y0, z1 - z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    guard = _make_mesh_obj(
        'Stairwell_Collision_Guards', bm, [],
        location=(0.0, 0.0, 0.0), physics='STATIC', bounds='TRIANGLE_MESH',
    )
    guard.game.use_collision_bounds = False
    guard.hide_render = True
    return guard


def build_subspace_boundary_guards():
    """Build thick invisible STATIC boundary guards inside office, power, and lab sub-spaces."""
    specs = {
        'office': (
            # Uniform drop-ceiling slab (prevents jumping through ceiling tiles at Z=2.82)
            (117.40, 122.60, -0.20, 10.20, 2.82, 3.22),
            # East window wall solid backing (closes all thin window panes & transoms)
            (122.38, 122.72, -0.20, 10.20, -0.10, 3.22),
            # West filing cabinets solid enclosures (prevents walking inside hollow cabinets)
            (117.65, 118.22, 3.82, 4.68, 0.00, 1.08),
            (117.65, 118.22, 4.90, 5.93, 0.00, 1.95),
            (117.65, 118.22, 6.13, 7.16, 0.00, 1.95),
            (117.65, 118.22, 7.38, 8.41, 0.00, 1.65),
        ),
        'power': (
            # Solid ceiling slab (prevents jumping head into ceiling at Z=3.36)
            (157.40, 162.60, -0.20, 7.40, 3.32, 3.72),
            # Switchboard bank solid enclosure (prevents walking inside open switchboards #2-#4)
            (157.58, 158.37, 1.71, 6.48, 0.00, 2.35),
        ),
        'lab': (
            # Uniform drop-ceiling slab (closes uneven tile collision gaps at Z=2.93)
            (196.15, 203.85, -0.20, 10.40, 2.93, 3.33),
            # West window wall solid backing (closes all thin window panes & transoms)
            (196.02, 196.38, -0.20, 10.40, -0.10, 3.33),
            # South entrance door backing (keeps interior raycast on Closed classroom door clear)
            (197.70, 198.90, -0.22, -0.09, 0.00, 2.45),
        ),
    }
    for room, boxes in specs.items():
        bm = bmesh.new()
        for x0, x1, y0, y1, z0, z1 in boxes:
            _add_box(bm, (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)), (x1 - x0, y1 - y0, z1 - z0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        guard = _make_mesh_obj(
            f'{room}::Boundary_Guards', bm, [],
            location=(0.0, 0.0, 0.0), physics='STATIC', bounds='TRIANGLE_MESH',
        )
        guard.game.use_collision_bounds = False
        guard.hide_render = True
        property_value(guard, 'escape_hitbox', f'{room}_boundary_guard')
        room_member(guard, room)


def adjust_atrium_stone_benches(drop_z=0.32):
    """Lower upper stone planter benches so headroom clears character step_height (0.30m) for smooth walking yet bumps head on jump."""
    for name in ('Cube.001', 'Cube__2_', 'Cube__4_', 'Cube__5_'):
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != 'MESH' or not obj.data:
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        mw = obj.matrix_world
        mw_inv = mw.inverted()
        for v in obj.data.vertices:
            wp = mw @ v.co
            if wp.z > 4.0:
                wp.z -= drop_z
                v.co = mw_inv @ wp
        obj.data.update()


def patch_stairwell_floor_hole():
    """Patch the missing 1F floor strip directly south of the main stairwell wall (X=[34.78,37.30], Y=[-27.56,-27.06])."""
    mat_concrete = bpy.data.materials.get('REAL_Damp_Concrete')
    mat_timber = bpy.data.materials.get('REAL_Worn_Timber')
    if mat_concrete is None:
        mat_concrete = _pbr_mat('V10_Fallback_Concrete', (0.20, 0.21, 0.22, 1.0), roughness=0.9)
    if mat_timber is None:
        mat_timber = mat_concrete

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    def _add_floor_strip(x0, x1, y0, y1, z0, z1, mat_idx, uv_fn):
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)
        cz = 0.5 * (z0 + z1)
        res = bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1.0)),
        )
        vset = set(res['verts'])
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = uv_fn(co.x, co.y)

    # Flush top surface at Z=3.262 matching SM_Bld_Stairs_Carpet_02__5_ polygons
    _add_floor_strip(
        34.933, 37.300, -27.560, -27.060, 3.222, 3.262, 0,
        lambda x, y: ((x - 34.933) / 2.947 + 11.620, (y + 29.724) / 2.947 - 8.957),
    )
    _add_floor_strip(
        34.780, 34.933, -27.560, -27.060, 3.222, 3.262, 1,
        lambda x, y: ((x - 34.796) / 1.960 + 17.360, (y + 28.486) / 1.960 - 13.305),
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_mesh_obj(
        'V10_Stairwell_Floor_Patch', bm, [mat_concrete, mat_timber],
        location=(0.0, 0.0, 0.0), physics='STATIC', bounds='TRIANGLE_MESH',
    )


def patch_stairwell_mid_wall_hole():
    """Patch the 1.01m visual hole in the stairwell mid-level south wall (X=[39.98,41.06], Y=[-27.173,-27.012], Z=[0.314,3.270])."""
    mat_plaster = bpy.data.materials.get('REAL_Peeling_Plaster')
    if mat_plaster is None:
        mat_plaster = _pbr_mat('V11_Fallback_Plaster', (0.35, 0.34, 0.30, 1.0), roughness=0.9)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    x0, x1 = 39.980, 41.060
    y0, y1 = -27.173, -27.012
    z0, z1 = 0.314, 3.270
    res = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)))
        @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1.0)),
    )
    vset = set(res['verts'])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = 0
            for loop in f.loops:
                co = loop.vert.co
                u = (co.x - 40.013) / 2.948 + 13.343
                v = 0.775 - (co.z - 0.986) / 2.952
                loop[uv_layer].uv = (u, v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_mesh_obj(
        'V11_Stairwell_Mid_Wall_Patch', bm, [mat_plaster],
        location=(0.0, 0.0, 0.0), physics='STATIC', bounds='TRIANGLE_MESH',
    )


def cleanup_stairwell_stray_railing():
    """Remove duplicate V5_Return_Walkway_Guards.001 and trim the meaningless east wall-pressed railing while keeping the north balcony guardrail."""
    dup = bpy.data.objects.get('V5_Return_Walkway_Guards.001')
    if dup is not None:
        dup_mesh = dup.data
        bpy.data.objects.remove(dup, do_unlink=True)
        if dup_mesh is not None and dup_mesh.users == 0:
            bpy.data.meshes.remove(dup_mesh)

    guard = bpy.data.objects.get('V5_Return_Walkway_Guards')
    if guard is not None and guard.type == 'MESH' and guard.data:
        if guard.data.users > 1:
            guard.data = guard.data.copy()
        bm = bmesh.new()
        bm.from_mesh(guard.data)
        mw = guard.matrix_world
        dead_verts = [v for v in bm.verts if (mw @ v.co).y < -22.5]
        if dead_verts:
            bmesh.ops.delete(bm, geom=dead_verts, context='VERTS')
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(guard.data)
            guard.data.update()
        bm.free()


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


def consolidate_delta_static_meshes():
    """Merge delta main-space static meshes into spatial chunks and tag delta members for culling."""
    # 將 1F 全部天花板／2F 樓板由 NO_COLLISION 轉為 STATIC，確保從凸起物跳起時正確碰撞天花板
    for obj in list(bpy.context.scene.objects):
        if obj.type != 'MESH' or not obj.data or len(obj.data.polygons) == 0:
            continue
        if obj.game.physics_type != 'NO_COLLISION':
            continue
        if obj.name.startswith(('SM_Bld_Ceiling_', 'SM_Bld_Floor_Concrete_')):
            pts = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
            z_min = min(p.z for p in pts)
            z_max = max(p.z for p in pts)
            if -0.5 <= z_min <= 7.0 and (z_max - z_min) <= 0.40:
                obj.game.physics_type = 'STATIC'
        elif obj.name in ('SM_Bld_Stairs_Carpet_02', 'SM_Bld_Stairs_Carpet_02__1_'):
            obj.game.physics_type = 'STATIC'
        elif obj.name.startswith(('window', 'glass_02_4', 'BrickLightWall')):
            pts = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
            z_min = min(p.z for p in pts)
            z_max = max(p.z for p in pts)
            if z_min < 6.15 and z_max > 3.20:
                obj.game.physics_type = 'STATIC'

    keep_names = {
        'Navmesh', 'Stairwell_Collision_Guards', 'Perimeter_Glass_Guards',
        'Ghost', 'Ghost_Visual', 'Ghost_Upper_Hitbox', 'player', 'Reticle_UI',
        'Delta Intro Surface', 'Basement exterior ramps sealed',
        'Main exit lightbox', 'Office door indicator lamp', 'Power door indicator lamp',
    }
    batches = {}
    to_remove = []
    for obj in list(bpy.context.scene.objects):
        if obj.type != 'MESH':
            continue
        if 'escape_room_member' in obj.game.properties or len(obj.game.properties) > 0:
            continue
        if obj.parent is not None or obj.modifiers or obj.animation_data is not None:
            continue
        if obj.game.sensors or obj.game.controllers or obj.game.components:
            continue
        if obj.game.physics_type not in ('STATIC', 'NO_COLLISION'):
            continue
        if obj.hide_render or obj.hide_viewport or obj.name in keep_names:
            continue
        if not obj.data or len(obj.data.polygons) == 0:
            continue
        pts = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        cy = sum(p.y for p in pts) / 8.0
        cz = sum(p.z for p in pts) / 8.0
        if cz < 1.5:
            bucket = 'B1'
        elif cz >= 6.4:
            bucket = 'Upper'
        elif cy >= -30.0:
            bucket = '1F_North'
        else:
            bucket = '1F_South'
        batches.setdefault((bucket, obj.game.physics_type), []).append((obj, obj.matrix_world.copy()))
        to_remove.append(obj)

    for (bucket, phys), batch in batches.items():
        suffix = 'Collision' if phys == 'STATIC' else 'Visual'
        _merge_static_batch(f'delta::Static_{bucket}_{suffix}', 'delta', batch, phys)

    if to_remove:
        bpy.data.batch_remove(to_remove)

    for name in (
        'Office entrance', 'Power room entrance', 'Main exit lightbox',
        'Basement exterior ramps sealed', 'Office door indicator lamp',
        'Power door indicator lamp',
    ):
        prop_obj = bpy.data.objects.get(name)
        if prop_obj is not None and 'escape_room_member' not in prop_obj.game.properties:
            room_member(prop_obj, 'delta')

    for obj in bpy.context.scene.objects:
        if obj.type == 'LIGHT' and 'escape_room_member' not in obj.game.properties and obj.parent is None:
            room_member(obj, 'delta')


def optimize_eevee_and_lights():
    """Tune Eevee Next settings and trim shadow-casting lights for smooth real-time FPS."""
    scene = bpy.context.scene
    ee = scene.eevee
    ee.use_fast_gi = False
    ee.taa_samples = 1
    ee.use_taa_reprojection = False
    ee.shadow_resolution_scale = 0.5
    ee.shadow_step_count = 2
    ee.volumetric_samples = 8
    try:
        ee.shadow_pool_size = '256'
    except Exception:
        pass
    scene.game_settings.vsync = 'OFF'

    hero_shadows = {
        'V3_Entry',
        'V3_Interior_00', 'V3_Interior_03', 'V3_Interior_06', 'V3_Interior_10',
        'V3_Interior_14', 'V3_Interior_17', 'V3_Interior_21', 'V3_Interior_23',
        'V3_Garage_00', 'V3_Garage_01', 'V3_Garage_02',
        'office::First fluorescent',
        'power::Weak ceiling fluorescent',
        'lab::Weak fluorescent centre',
        'lab::TA desk lamp practical',
    }
    for obj in scene.objects:
        if obj.type != 'LIGHT':
            continue
        d = obj.data
        if 'escape_handheld_light' in obj.game.properties:
            d.use_shadow = False
            continue
        if obj.name in hero_shadows:
            d.use_shadow = True
            if hasattr(d, 'shadow_maximum_resolution'):
                d.shadow_maximum_resolution = 0.025
        else:
            d.use_shadow = False
            if d.type != 'SUN':
                d.use_custom_distance = True
                if obj.name.startswith('V3_Interior_'):
                    d.cutoff_distance = 5.8
                elif obj.name.startswith('V3_Garage_'):
                    d.cutoff_distance = 10.0
                elif obj.name == 'V5_Courtyard_Fill':
                    d.cutoff_distance = 12.0
                elif obj.name.startswith(('V4_Stair_Light_', 'V5_Middle_', 'V5_Lower_Fill', 'V5_EXIT_Garage_Glow')):
                    d.cutoff_distance = 7.5
                elif obj.name.startswith(('office::', 'power::', 'lab::')):
                    d.cutoff_distance = 8.0


HANDHELD_SPECS = {
    'key': (1.55, (72.0, 22.0, -42.0), (0.19, -0.13, -0.35)),
    'crowbar': (0.58, (18.0, 14.0, 38.0), (0.20, -0.15, -0.40)),
    'fuse': (0.52, (16.0, 12.0, -48.0), (0.19, -0.13, -0.36)),
    'usb': (1.10, (52.0, 18.0, -32.0), (0.19, -0.13, -0.34)),
    'cash': (0.40, (42.0, 16.0, -38.0), (0.19, -0.14, -0.34)),
}


def build_handheld_items():
    """Build camera-parented 3D handheld models from pickup meshes for first-person display."""
    cam = bpy.data.objects.get('player_camera_firstperson')
    if cam is None:
        return
    pickups = {}
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH' and 'escape_pickup' in obj.game.properties and 'escape_hitbox' not in obj.game.properties:
            item_id = obj.game.properties['escape_pickup'].value
            pickups.setdefault(item_id, []).append(obj)

    for item_id, parts in pickups.items():
        if item_id not in HANDHELD_SPECS:
            continue
        scale_val, rot_deg, local_pos = HANDHELD_SPECS[item_id]
        mats = []
        mat_idx = {}
        bm = bmesh.new()
        temp_meshes = []
        for src in parts:
            me = src.data
            if not me or len(me.polygons) == 0:
                continue
            me_copy = me.copy()
            temp_meshes.append(me_copy)
            if me_copy.uv_layers and me_copy.uv_layers.active:
                active_uv = me_copy.uv_layers.active
                if active_uv.name != 'UVMap':
                    existing = me_copy.uv_layers.get('UVMap')
                    if existing is not None and existing is not active_uv:
                        existing.name = '_old_uv'
                    active_uv.name = 'UVMap'
            me_copy.transform(src.matrix_world)
            for poly in me_copy.polygons:
                idx = poly.material_index
                mat = me_copy.materials[idx] if idx < len(me_copy.materials) else None
                if mat not in mat_idx:
                    mat_idx[mat] = len(mats)
                    mats.append(mat)
                poly.material_index = mat_idx[mat]
            bm.from_mesh(me_copy)
        if temp_meshes:
            bpy.data.batch_remove(temp_meshes)
        if len(bm.verts) == 0:
            bm.free()
            continue
        coords = [v.co for v in bm.verts]
        center = Vector((
            (min(c.x for c in coords) + max(c.x for c in coords)) * 0.5,
            (min(c.y for c in coords) + max(c.y for c in coords)) * 0.5,
            (min(c.z for c in coords) + max(c.z for c in coords)) * 0.5,
        ))
        for v in bm.verts:
            v.co = (v.co - center) * scale_val

        mesh = bpy.data.meshes.new(f'Handheld_{item_id}_Mesh')
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        for mat in mats:
            mesh.materials.append(mat)

        hh_obj = bpy.data.objects.new(f'Handheld_{item_id}', mesh)
        bpy.context.scene.collection.objects.link(hh_obj)
        hh_obj.parent = cam
        hh_obj.location = local_pos
        hh_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        hh_obj.game.physics_type = 'NO_COLLISION'
        property_value(hh_obj, 'escape_handheld_item', item_id)
        property_value(hh_obj, 'handheld_base_pos', f'{local_pos[0]},{local_pos[1]},{local_pos[2]}')

    light_data = bpy.data.lights.new('Handheld_Item_Fill_Light', type='POINT')
    light_data.energy = 0.6
    light_data.color = (0.95, 0.96, 1.0)
    light_data.use_shadow = False
    light_data.use_custom_distance = True
    light_data.cutoff_distance = 0.85
    light_data.shadow_soft_size = 0.08
    light_obj = bpy.data.objects.new('Handheld_Item_Fill_Light', light_data)
    bpy.context.scene.collection.objects.link(light_obj)
    light_obj.parent = cam
    light_obj.location = (0.14, -0.04, -0.18)
    property_value(light_obj, 'escape_handheld_light', '1')


def sanitize_scene_meshes():
    """Remove loose vertices and clamp out-of-range material indices to prevent UPBGE mesh conversion crashes."""
    seen = set()
    cleaned_meshes = 0
    removed_verts = 0
    clamped_polys = 0
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or not obj.data or obj.data in seen:
            continue
        me = obj.data
        seen.add(me)
        if len(me.polygons) == 0:
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            removed_verts += len(loose)
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
            bm.normal_update()
            bm.to_mesh(me)
            cleaned_meshes += 1
        bm.free()
        max_idx = max(0, len(me.materials) - 1)
        for poly in me.polygons:
            if poly.material_index < 0 or poly.material_index > max_idx:
                poly.material_index = 0
                clamped_polys += 1
    print(f'SANITIZE_MESHES: cleaned={cleaned_meshes}, removed_loose_verts={removed_verts}, clamped_polys={clamped_polys}', flush=True)


def build(asset_root):
    build_office(Path(asset_root))
    build_power(Path(asset_root))
    lab = build_lab(Path(asset_root))
    build_usb(lab)
    build_cash_easter_egg()
    setup_ghost_fade_materials()
    build_exit()
    build_perimeter_glass_guards()
    build_subspace_boundary_guards()
    rebuild_stairwell_collision_guards()
    adjust_atrium_stone_benches()
    patch_stairwell_floor_hole()
    patch_stairwell_mid_wall_hole()
    cleanup_stairwell_stray_railing()
    build_intro_surface()
    calibrate_dark_area_lighting()
    build_handheld_items()
    consolidate_delta_static_meshes()
    optimize_eevee_and_lights()
    sanitize_scene_meshes()
