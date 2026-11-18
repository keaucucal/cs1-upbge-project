# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 場景效能優化、空心圓準心與鬼追擊系統安裝腳本 (UPBGE 0.50 / Blender 5.0.1)

執行內容：
1. 刪除臨時測試用的隱形牆 `立方體`。
2. 場景減量與效能優化：
   - 刪除室外腳踏車、樹木/花草/街景、室外路燈，以及二樓以上 (Z >= 6.45m) 的高樓層物件 (保留一樓天花板)。
   - 教室內課桌椅保留 20% (14 張) 與黑板以維持窗外視覺氛圍，其餘刪除並設為 NO_COLLISION。
   - 對地下一樓 4 台高面數廢車 (`V3_Wreck_Car_02..05`) 與一樓 10 盆裝飾植物 (`Decoration_Plant_02_03*`) 進行網格減面 (不刪除)，
     並將廢車改為 `BOX` 方盒碰撞邊界。
   - 將天花板、高處結構 (Z >= 4.45m)、燈具與裝飾物設為 `NO_COLLISION`，大幅降低物理與射線負擔。
   - 保留室內燈光陰影 (`use_shadow = True`) 維持恐怖光影氛圍，並優化 Eevee 視埠即時取樣數與清理空材質槽。
3. 從 `navmesh_1f_stairs_b1.json` 建立 100% 單一連通 `Navmesh` (492 個三角形, 1 connected component)。
4. 在第一人稱攝影機 `player_camera_firstperson` 正中央建立無碰撞發光「空心圓準心」`Reticle_UI`。
5. 將 `ghost_pursuit_controller.py` 寫入 `.blend` 內嵌腳本並綁定至 `Ghost`。
"""

import bpy
import bmesh
import os
import json
import math
from collections import defaultdict
from mathutils import Vector


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
NAVMESH_JSON_PATH = os.path.join(SCRIPT_DIR, "navmesh_1f_stairs_b1.json")
CONTROLLER_SCRIPT_PATH = os.path.join(SCRIPT_DIR, "ghost_pursuit_controller.py")


def count_connected_components(mesh):
    if not mesh.polygons:
        return 0
    edge_faces = defaultdict(list)
    for poly in mesh.polygons:
        vs = list(poly.vertices)
        for i in range(len(vs)):
            a, b = vs[i], vs[(i + 1) % len(vs)]
            edge_faces[(a, b) if a < b else (b, a)].append(poly.index)
    adj = [set() for _ in mesh.polygons]
    for faces in edge_faces.values():
        if len(faces) > 1:
            first = faces[0]
            for other in faces[1:]:
                adj[first].add(other)
                adj[other].add(first)
    seen = set()
    components = 0
    for start in range(len(mesh.polygons)):
        if start in seen:
            continue
        components += 1
        stack = [start]
        seen.add(start)
        while stack:
            curr = stack.pop()
            for nxt in adj[curr]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
    return components


def build_navmesh_from_json(scene):
    """從隨附的 `navmesh_1f_stairs_b1.json` 建立單一連通的導航網格。"""
    existing_nav = bpy.data.objects.get("Navmesh")
    if existing_nav is not None:
        m = existing_nav.data
        bpy.data.objects.remove(existing_nav, do_unlink=True)
        if m and m.users == 0:
            bpy.data.meshes.remove(m)

    with open(NAVMESH_JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    mesh = bpy.data.meshes.new("Navmesh_Mesh")
    mesh.from_pydata(data["vertices"], [], data["polygons"])
    mesh.update(calc_edges=True)

    nav_obj = bpy.data.objects.new("Navmesh", mesh)
    nav_obj.location = tuple(data.get("location", (0.0, 0.0, 0.1)))
    scene.collection.objects.link(nav_obj)

    bpy.ops.object.select_all(action='DESELECT')
    nav_obj.select_set(True)
    bpy.context.view_layer.objects.active = nav_obj
    if hasattr(bpy.ops.mesh, "navmesh_reset"):
        bpy.ops.mesh.navmesh_reset()

    nav_obj.game.physics_type = 'NAVMESH'
    nav_obj.display_type = 'WIRE'
    nav_obj.hide_render = True
    return nav_obj, count_connected_components(mesh), len(mesh.polygons)


def create_or_update_hollow_circle_reticle(camera_obj):
    """
    在第一人稱攝影機正中央建立發光「空心圓準心」`Reticle_UI` (NO_COLLISION)。
    位於鏡頭前方 z = -0.25m，外徑 R_out = 0.018m、內徑 R_in = 0.0158m (對應 RETICLE_CONE_TAN = 0.072)。
    """
    old = bpy.data.objects.get("Reticle_UI")
    if old is not None:
        old_mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_mesh and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    mesh = bpy.data.meshes.new("Reticle_UI_Mesh")
    bm = bmesh.new()

    segments = 36
    r_in = 0.0158
    r_out = 0.0180
    inner_verts = []
    outer_verts = []
    for i in range(segments):
        ang = (2.0 * math.pi * i) / segments
        ca, sa = math.cos(ang), math.sin(ang)
        inner_verts.append(bm.verts.new((ca * r_in, sa * r_in, 0.0)))
        outer_verts.append(bm.verts.new((ca * r_out, sa * r_out, 0.0)))

    for i in range(segments):
        nxt = (i + 1) % segments
        bm.faces.new((inner_verts[i], outer_verts[i], outer_verts[nxt], inner_verts[nxt]))

    bm.to_mesh(mesh)
    bm.free()

    reticle = bpy.data.objects.new("Reticle_UI", mesh)
    bpy.context.scene.collection.objects.link(reticle)

    mat = bpy.data.materials.get("Reticle_Emission_Mat")
    if mat is None:
        mat = bpy.data.materials.new("Reticle_Emission_Mat")
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()
        emis = nodes.new(type="ShaderNodeEmission")
        emis.inputs["Color"].default_value = (0.95, 1.0, 0.95, 1.0)
        emis.inputs["Strength"].default_value = 6.0
        out = nodes.new(type="ShaderNodeOutputMaterial")
        links.new(emis.outputs["Emission"], out.inputs["Surface"])
    mesh.materials.append(mat)

    reticle.parent = camera_obj
    reticle.matrix_parent_inverse.identity()
    reticle.location = (0.0, 0.0, -0.25)
    reticle.rotation_euler = (0.0, 0.0, 0.0)
    reticle.scale = (1.0, 1.0, 1.0)
    reticle.game.physics_type = 'NO_COLLISION'
    reticle.game.use_actor = False
    reticle.game.use_collision_bounds = False
    if hasattr(reticle, "visible_shadow"):
        reticle.visible_shadow = False
    return reticle


def decimate_object_mesh(obj, ratio, min_faces_to_decimate=2500):
    """對高面數物件執行 Collapse Decimate 減面，保留材質與 UV。"""
    if obj is None or obj.type != 'MESH' or obj.data is None:
        return 0, 0
    before = len(obj.data.polygons)
    if before < min_faces_to_decimate:
        return before, before

    # 若多個物件共用同一個 Mesh data，先針對 data 減面一次即可
    mod = obj.modifiers.new(name="_OptDecimate", type='DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj)
    old_mesh = obj.data
    old_name = old_mesh.name
    obj.modifiers.remove(mod)

    # 替換所有使用 old_mesh 的物件
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data == old_mesh:
            o.data = new_mesh
    if old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    new_mesh.name = old_name
    return before, len(new_mesh.polygons)


def optimize_scene(scene):
    """依據使用者確認的規則清理無用物件、減面並優化物理與視埠設定。"""
    objs_before = len(scene.objects)
    polys_before = sum(len(o.data.polygons) for o in scene.objects if o.type == 'MESH' and o.data)

    # 1. 整理教室課桌椅：保留 20% (每 5 張留 1 張)，其餘刪除
    chairs = sorted(
        [o for o in scene.objects if o.type == 'MESH' and 'school_chair' in o.name.lower()],
        key=lambda o: o.name
    )
    chairs_to_delete = {o.name for i, o in enumerate(chairs) if i % 5 != 0}
    chairs_to_keep = {o.name for i, o in enumerate(chairs) if i % 5 == 0}

    # 2. 掃描並刪除室外景物、腳踏車、樹木與二樓以上 (Z >= 6.45m) 高樓層物件
    protected_names = {"player", "Ghost", "Navmesh", "Reticle_UI", "player_camera_firstperson", "平面"}
    to_remove = []

    for obj in list(scene.objects):
        if obj.name in protected_names:
            continue
        low = obj.name.lower()

        # 刪除室外路燈 (V3_Street_*)
        if obj.type == 'LIGHT':
            if 'street' in low:
                to_remove.append(obj)
            continue

        if obj.type != 'MESH' or obj.data is None:
            continue

        # 保留一樓裝飾盆栽 Decoration_Plant_02_03* 與地下室 4 台廢車 V3_Wreck_Car_* (後續減面)
        if low.startswith("decoration_plant") or low.startswith("v3_wreck_car"):
            continue

        if obj.name in chairs_to_delete:
            to_remove.append(obj)
            continue
        if obj.name in chairs_to_keep:
            obj.game.physics_type = 'NO_COLLISION'
            continue

        # 刪除室外腳踏車、樹木、灌木、草地、街道
        if any(tok in low for tok in ("bike", "bicycle", "tree", "bush", "grass", "sidewalk", "street")):
            to_remove.append(obj)
            continue

        mw = obj.matrix_world
        world_corners = [mw @ Vector(b) for b in obj.bound_box]
        xs = [p.x for p in world_corners]
        ys = [p.y for p in world_corners]
        zs = [p.z for p in world_corners]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)

        # 刪除二樓以上 (Z >= 6.45m) 的高樓層結構 (一樓天花板在 Z ≈ 6.18~6.22m 會完整保留)
        if min_z >= 6.45:
            to_remove.append(obj)
            continue

        # 刪除主空間可活動建築邊界外的外部景物
        if max_x < 15.0 or min_x > 69.0 or max_y < -63.0 or min_y > 0.0:
            to_remove.append(obj)
            continue

    removed_count = len(to_remove)
    for obj in to_remove:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)

    # 3. 地下室 4 台廢車減面 (保留 10% 面數) + 設為 BOX 碰撞邊界
    car_saved_polys = 0
    for car_name in ("V3_Wreck_Car_02", "V3_Wreck_Car_03", "V3_Wreck_Car_04", "V3_Wreck_Car_05"):
        car = bpy.data.objects.get(car_name)
        if car is not None:
            b_cnt, a_cnt = decimate_object_mesh(car, ratio=0.10, min_faces_to_decimate=5000)
            car_saved_polys += (b_cnt - a_cnt)
            car.game.physics_type = 'STATIC'
            car.game.use_collision_bounds = True
            car.game.collision_bounds_type = 'BOX'
            car.game.collision_margin = 0.02

    # 4. 一樓 10 盆裝飾植物減面 (保留 12% 面數) + 設為 CYLINDER 碰撞邊界
    for obj in list(scene.objects):
        if obj.type == 'MESH' and obj.name.lower().startswith("decoration_plant"):
            decimate_object_mesh(obj, ratio=0.12, min_faces_to_decimate=2000)
            obj.game.physics_type = 'STATIC'
            obj.game.use_collision_bounds = True
            obj.game.collision_bounds_type = 'CYLINDER'

    # 5. 將玩家與鬼碰不到的高處天花板、燈管、黑板、裝飾物設為 NO_COLLISION
    no_col_count = 0
    for obj in list(scene.objects):
        if obj.type != 'MESH' or obj.data is None or obj.name in protected_names:
            continue
        if obj.game.physics_type == 'NO_COLLISION':
            continue
        low = obj.name.lower()
        mw = obj.matrix_world
        zs = [(mw @ Vector(b)).z for b in obj.bound_box]
        min_z = min(zs)

        if (min_z >= 4.45 or
            any(tok in low for tok in (
                "ceiling", "fluorescent", "v5_exit_", "walldressing",
                "blackboard", "board01", "school_chair"
            ))):
            obj.game.physics_type = 'NO_COLLISION'
            no_col_count += 1

    # 6. 清理『平面』物件上的空材質槽 (消除啟動時的 5 個 empty render 效能警告)
    plane_obj = bpy.data.objects.get("平面")
    if plane_obj is not None and plane_obj.type == 'MESH' and plane_obj.data:
        plane_obj.data.materials.clear()

    # 7. 保留室內燈光陰影 (use_shadow = True)，優化 Eevee 視埠即時取樣以提升流暢度
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_samples"):
            scene.eevee.taa_samples = 4
        if hasattr(scene.eevee, "volumetric_samples"):
            scene.eevee.volumetric_samples = 24
        if hasattr(scene.eevee, "shadow_step_count"):
            scene.eevee.shadow_step_count = 4

    # 清理孤立資料塊
    try:
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except Exception:
        pass

    objs_after = len(scene.objects)
    polys_after = sum(len(o.data.polygons) for o in scene.objects if o.type == 'MESH' and o.data)
    static_polys_after = sum(
        len(o.data.polygons) for o in scene.objects
        if o.type == 'MESH' and o.data and o.game.physics_type == 'STATIC' and not o.game.use_collision_bounds
    )
    print(f"=== 效能優化統計 ===")
    print(f"物件總數: {objs_before} -> {objs_after} (移除 {removed_count} 個無用物件)")
    print(f"總網格面數: {polys_before:,} -> {polys_after:,} (減少 {polys_before - polys_after:,} 面)")
    print(f"逐三角形物理碰撞面數: 1,191,007 -> {static_polys_after:,} (並將 {no_col_count} 個非接觸裝飾/天花板設為 NO_COLLISION)")


def main():
    scene = bpy.context.scene

    # 1. 刪除臨時測試用的隱形牆『立方體』
    temp_cube = bpy.data.objects.get("立方體")
    if temp_cube is not None:
        cube_mesh = temp_cube.data
        bpy.data.objects.remove(temp_cube, do_unlink=True)
        if cube_mesh and cube_mesh.users == 0:
            bpy.data.meshes.remove(cube_mesh)
        print("已刪除臨時隱形牆: 立方體")

    # 2. 執行場景減量、廢車與盆栽減面、物理與視埠優化
    optimize_scene(scene)

    # 3. 建立一樓 + 四段樓梯 + 地下一樓停車場 (含 4 台廢車挖空) 的單一連通 Navmesh
    nav_obj, comp_count, face_count = build_navmesh_from_json(scene)
    print(f"Navmesh 安裝完成: {face_count} 個三角形, 連通區塊數 = {comp_count}")
    if comp_count != 1:
        raise RuntimeError(f"Navmesh 仍有 {comp_count} 個區塊未連通！")

    # 4. 修正 Player 與 Ghost 的物理參數
    player = bpy.data.objects.get("player")
    ghost = bpy.data.objects.get("Ghost")
    camera = bpy.data.objects.get("player_camera_firstperson")
    if not player or not ghost or not camera:
        raise RuntimeError("場景缺少 player、Ghost 或 player_camera_firstperson！")

    player.game.physics_type = 'CHARACTER'
    player.game.step_height = 0.30
    player.game.use_collision_bounds = True
    player.game.collision_bounds_type = 'CYLINDER'

    for closed_2f_stair_name in ("SM_Bld_Stairs_Carpet_02", "SM_Bld_Stairs_Carpet_02__1_"):
        st_obj = bpy.data.objects.get(closed_2f_stair_name)
        if st_obj is not None:
            st_obj.game.physics_type = 'NO_COLLISION'

    ghost.game.physics_type = 'CHARACTER'
    ghost.game.step_height = 0.30
    ghost.game.use_actor = True
    ghost.game.use_collision_bounds = True
    ghost.game.collision_bounds_type = 'CYLINDER'
    g_mesh = ghost.data
    g_bm = bmesh.new()
    g_bm.from_mesh(g_mesh)
    g_zs = [v.co.z for v in g_bm.verts]
    g_z_span = (max(g_zs) - min(g_zs)) if g_zs else 2.0
    if g_z_span > 2.1:
        scale_fix = 2.0 / g_z_span
        for v in g_bm.verts:
            v.co.z *= scale_fix
        g_bm.to_mesh(g_mesh)
        g_mesh.update()
    g_bm.free()
    ghost.scale = (0.55, 0.55, 0.55)
    ghost.location.z = 3.95

    # 5. 建立第一人稱畫面中央「空心圓準心」Reticle_UI
    create_or_update_hollow_circle_reticle(camera)
    print("已建立第一人稱空心圓準心: Reticle_UI")

    # 6. 載入/更新內嵌 Python 控制器腳本 ghost_pursuit_controller.py
    with open(CONTROLLER_SCRIPT_PATH, "r", encoding="utf-8") as f:
        script_content = f.read()

    txt = bpy.data.texts.get("ghost_pursuit_controller.py")
    if txt is None:
        txt = bpy.data.texts.new("ghost_pursuit_controller.py")
    txt.clear()
    txt.write(script_content)

    # 7. 設定 Ghost 的 Logic Bricks
    bpy.ops.object.select_all(action='DESELECT')
    ghost.select_set(True)
    bpy.context.view_layer.objects.active = ghost

    if "Always" not in ghost.game.sensors:
        bpy.ops.logic.sensor_add(type='ALWAYS', name='Always', object=ghost.name)
    sens = ghost.game.sensors["Always"]
    sens.use_pulse_true_level = True
    sens.tick_skip = 0

    if "Steering" not in ghost.game.actuators:
        bpy.ops.logic.actuator_add(type='STEERING', name='Steering', object=ghost.name)
    act = ghost.game.actuators["Steering"]
    act.mode = 'PATHFOLLOWING'
    act.target = player
    act.navmesh = nav_obj
    act.velocity = 3.6
    act.acceleration = 8.0
    act.turn_speed = 180.0
    act.distance = 1.0
    act.facing = True
    act.facing_axis = 'X'
    act.lock_z_velocity = False

    if len(ghost.game.controllers) == 0:
        bpy.ops.logic.controller_add(type='PYTHON', name='GhostPursuitPy', object=ghost.name)
    ctrl = ghost.game.controllers[0]
    ctrl.type = 'PYTHON'
    ctrl = ghost.game.controllers[0]
    ctrl.name = "GhostPursuitPy"
    ctrl.mode = 'MODULE'
    ctrl.module = "ghost_pursuit_controller.update"

    sens.link(ctrl)
    act.link(ctrl)

    if bpy.data.filepath:
        bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
        print("=== 場景更新與儲存成功 ===", bpy.data.filepath)


if __name__ == "__main__":
    main()
