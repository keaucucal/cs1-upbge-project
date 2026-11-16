"""台達場景：UPBGE 0.50 碰撞設定。於 UPBGE 的 Text Editor 執行。

已針對提供的「台達場景.blend」檢查物件名稱和樓梯幾何。
不會自動存檔；執行後請另存新檔。重跑會重建本腳本的碰撞輔助物件。
不會新增玩家、開門功能或改動材質燈光。
"""
import bpy
import bmesh
import json
import math
from collections import Counter
from mathutils import Vector

TAG = 'taida_collision_v1'
COLLECTION = 'UPBGE_Collision_Helpers'
STAIR_NAMES = (
    'SM_Bld_Stairs_Carpet_01', 'SM_Bld_Stairs_Carpet_01__1_',
    'SM_Bld_Stairs_Carpet_01__2_', 'SM_Bld_Stairs_Carpet_02',
    'SM_Bld_Stairs_Carpet_02__1_', 'SM_Bld_Stairs_Carpet_02__2_',
    'SM_Bld_Stairs_Carpet_02__3_', 'SM_Bld_Stairs_Carpet_02__4_',
    'SM_Bld_Stairs_Carpet_02__5_',
    'V4_Basement_L_Flight_A', 'V4_Basement_L_Flight_B',
)
DECOR_PREFIXES = (
    'Choke_', 'paperA4_', 'paperB5_', 'dustless_', 'Text__TMP',
    'Female', 'Male', 'Decoration_Plant_',
    'SM_Env_Grass_', 'SM_Generic_Grass_Patch_',
    'SM_Bld_Ceiling_Panel_Light_',
    'SM_Prop_Card_Scanner_', 'SM_Prop_Clock_',
    'SM_Prop_Cup_', 'SM_Prop_Elevator_Button_',
    'SM_Prop_Fire_Detector_', 'SM_Prop_Sign_Exit_',
    'V3_Garage_Fluorescent_', 'V3_Interior_Fluorescent_',
    'V3_Street_Fluorescent_', 'V4_Stair_Fluorescent_',
    'V5_EXIT_', 'V5_Visible_Moon',
)
BOX_PREFIXES = (
    'school_chair', 'SM_Veh_Bike_', 'Decoration_Vase_',
    'SM_Prop_Bin_', 'TrashBox', 'SM_Prop_WaterCooler_',
    'SM_Prop_Janitor_Cart_', 'SM_Prop_Podium_',
    'V5_Fire_Hose_Cabinet',
)


def configure(obj, shape='TRIANGLE_MESH', active=True):
    g = obj.game
    g.physics_type = 'STATIC' if active else 'NO_COLLISION'
    g.use_ghost = False
    g.use_collision_compound = False
    if active:
        g.use_collision_bounds = True
        g.collision_bounds_type = shape
        g.collision_margin = 0.005
        g.collision_group = (True,) + (False,) * 15
        g.collision_mask = (True,) * 16
        g.friction = 0.6
        g.elasticity = 0.0


def remember(obj):
    key = TAG + '_original'
    if key in obj:
        return
    g = obj.game
    props = ('physics_type', 'use_ghost', 'use_collision_compound',
             'use_collision_bounds', 'collision_bounds_type',
             'collision_margin', 'friction', 'elasticity')
    data = {p: getattr(g, p) for p in props}
    data['collision_group'] = list(g.collision_group)
    data['collision_mask'] = list(g.collision_mask)
    obj[key] = json.dumps(data)


def helper(source, name, vertices, faces, collection, shape):
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    # Geometry is in the original object's local space, so edits to its
    # transform also move the helper. The parent itself has no compound body.
    obj.parent = source
    obj[TAG] = True
    obj[TAG + '_source'] = source.name
    obj.hide_render = True  # UPBGE 0.50 uses this property for Invisible.
    obj.hide_viewport = False  # Must remain evaluated for game collisions.
    obj.display_type = 'WIRE'
    obj.color = (0.1, 0.9, 0.3, 1)
    configure(obj, shape)
    return obj


def make_car_hull(source, collection):
    """Low-detail hull from 98 extreme directions, without changing display mesh."""
    import numpy as np
    coords = np.empty(len(source.data.vertices) * 3, dtype=np.float32)
    source.data.vertices.foreach_get('co', coords)
    coords = coords.reshape(-1, 3)
    dirs = np.array([(x, y, z) for x in range(-2, 3)
                     for y in range(-2, 3) for z in range(-2, 3)
                     if max(abs(x), abs(y), abs(z)) == 2], dtype=np.float32)
    chosen = sorted(set(int((coords @ d).argmax()) for d in dirs))
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(coords[i])) for i in chosen]
    bmesh.ops.convex_hull(bm, input=vs, use_existing_faces=False)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    vertices = [tuple(v.co) for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    obj = helper(source, 'COL_Car_' + source.name, vertices, faces,
                 collection, 'CONVEX_HULL')
    source.game.physics_type = 'NO_COLLISION'
    return obj


def make_stair_ramp(source, collection):
    """Fit a ramp to the inspected eight-step flights, including a top tread.

    Use undamaged horizontal treads to derive the rise direction and slope.
    Extend the foot of the ramp by one tread depth to meet the lower floor.
    Keep the original stair collision for its sides and underside.
    """
    world = [source.matrix_world @ v.co for v in source.data.vertices]
    flat = []
    for p in source.data.polygons:
        vs = [world[i] for i in p.vertices]
        normal = (vs[1] - vs[0]).cross(vs[2] - vs[0]).normalized()
        if normal.z > 0.99 and max(v.z for v in vs)-min(v.z for v in vs) < 0.002:
            flat.append(vs)
    if not flat:
        raise RuntimeError('無法辨認樓梯踏面：' + source.name)
    ztop = max(v.z for face in flat for v in face)
    zlow = min(v.z for face in flat for v in face)
    top = [v for f in flat if abs(f[0].z-ztop) < 0.002 for v in f]
    low = [v for f in flat if abs(f[0].z-zlow) < 0.002 for v in f]
    center = lambda vs: sum(vs, Vector()) / len(vs)
    delta = center(top) - center(low)
    axis = 0 if abs(delta.x) > abs(delta.y) else 1
    cross = 1 - axis
    sign = 1 if delta[axis] > 0 else -1
    slope = (ztop-zlow) / abs(delta[axis])
    if not (0.2 < slope < 1.1 and 1.2 < ztop-zlow < 1.4):
        raise RuntimeError('樓梯幾何已變動，請重新檢查：' + source.name)
    rise = (ztop-zlow) / 7.0
    zbase = zlow - rise
    t_top = min(sign*v[axis] for v in top)
    t_end = max(sign*v[axis] for v in top)
    # The main front staircase ends 5 cm before Plane_2x2_003__302_.
    # Extend its top collision tread 7 cm to bridge the existing gap.
    if source.name == 'SM_Bld_Stairs_Carpet_01':
        t_end += 0.07
    t_base = t_top - (ztop-zbase)/slope
    side0 = min(v[cross] for v in world)
    side1 = max(v[cross] for v in world)
    # 5 mm offset avoids coincident contact with the visible step edges.
    rings = [(t_base, zbase+0.005), (t_top, ztop+0.005),
             (t_end, ztop+0.005)]
    worldverts = []
    for bottom in (False, True):
        for t, z in rings:
            for side in (side0, side1):
                v = [0, 0, z - (0.10 if bottom else 0)]
                v[axis] = sign*t
                v[cross] = side
                worldverts.append(Vector(v))
    faces = [(0, 1, 3, 2), (2, 3, 5, 4),
             (6, 8, 9, 7), (8, 10, 11, 9),
             (0, 6, 7, 1), (4, 5, 11, 10),
             (0, 2, 8, 6), (2, 4, 10, 8),
             (1, 7, 9, 3), (3, 9, 11, 5)]
    inv = source.matrix_world.inverted()
    obj = helper(source, 'COL_Ramp_' + source.name,
                 [tuple(inv @ v) for v in worldverts], faces,
                 collection, 'TRIANGLE_MESH')
    info = dict(source=source.name, helper=obj.name, axis=axis, sign=sign,
                slope=slope, angle_degrees=math.degrees(math.atan(slope)),
                base_height=zbase, top_height=ztop, lower_t=t_base,
                upper_t=t_end, slope_end_t=t_top,
                width_min=side0, width_max=side1)
    obj[TAG + '_ramp_info'] = json.dumps(info)
    return info


def main():
    scene = bpy.context.scene
    if not hasattr(scene, 'game_settings'):
        raise RuntimeError('請用 UPBGE 0.5 執行，普通 Blender 沒有遊戲碰撞設定。')
    missing = [n for n in STAIR_NAMES if n not in scene.objects]
    if missing:
        raise RuntimeError('此腳本只適用提供的台達場景；缺少物件：' + ', '.join(missing))
    # Work only on our tagged helpers. No unrelated objects are removed.
    for obj in list(scene.objects):
        if obj.get(TAG):
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
    collection = bpy.data.collections.get(COLLECTION)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION)
        scene.collection.children.link(collection)
    originals = [o for o in scene.objects if not o.get(TAG)]
    counts = Counter()
    original_faces = sum(len(o.data.polygons) for o in originals if o.type == 'MESH')
    for obj in originals:
        remember(obj)
        if obj.type != 'MESH' or obj.name.startswith(DECOR_PREFIXES):
            configure(obj, active=False)
            counts['non_collision_meshes' if obj.type == 'MESH' else 'non_mesh_objects'] += 1
        elif obj.name.startswith(BOX_PREFIXES):
            configure(obj, 'BOX')
            counts['box_colliders'] += 1
        else:
            # Preserve door/window openings, landing shapes, railings, and
            # all unclassified geometry rather than enclosing them in boxes.
            configure(obj)
            counts['triangle_mesh_colliders'] += 1
    for obj in originals:
        if obj.name.startswith('V3_Wreck_Car_') and obj.type == 'MESH':
            make_car_hull(obj, collection)
            counts['triangle_mesh_colliders'] -= 1
            counts['car_hull_colliders'] += 1
            counts['non_collision_meshes'] += 1
    ramps = [make_stair_ramp(scene.objects[n], collection) for n in STAIR_NAMES]
    counts['stair_ramps'] = len(ramps)
    gs = scene.game_settings
    if TAG + '_scene_original' not in scene:
        scene[TAG + '_scene_original'] = json.dumps({p:getattr(gs,p) for p in
            ('physics_engine','physics_gravity','physics_step_sub')})
    gs.physics_engine = 'BULLET'
    gs.physics_gravity = 9.81
    gs.physics_step_sub = 2
    bpy.context.view_layer.update()
    triangle_faces = sum(len(o.data.polygons) for o in scene.objects
                         if o.type == 'MESH' and o.game.physics_type == 'STATIC'
                         and o.game.collision_bounds_type == 'TRIANGLE_MESH')
    report = {'upbge_blender_version':bpy.app.version_string,
              'original_mesh_objects':sum(o.type == 'MESH' for o in originals),
              'original_polygon_count':original_faces,
              'remaining_triangle_collision_polygons':triangle_faces,
              'counts':dict(counts), 'ramps':ramps}
    text = bpy.data.texts.get('UPBGE_Collision_Report.json') or bpy.data.texts.new('UPBGE_Collision_Report.json')
    text.clear()
    text.write(json.dumps(report, ensure_ascii=False, indent=2))
    scene[TAG] = 'Configured for UPBGE 0.50; see UPBGE_Collision_Report.json'
    print('台達場景碰撞設定完成。請另存新檔。', dict(counts))
    if not bpy.app.background:
        def draw(self, context):
            self.layout.label(text='碰撞設定完成：11 組樓梯斜坡、5 組車輛簡化碰撞。')
            self.layout.label(text='請另存新檔，並使用 Character 玩家測試。')
        bpy.context.window_manager.popup_menu(draw, title='UPBGE 碰撞設定完成', icon='CHECKMARK')
    return report


if __name__ == '__main__':
    main()
