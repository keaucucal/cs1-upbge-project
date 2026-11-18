# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 場景修復與鬼追擊系統一鍵安裝腳本 (UPBGE 0.50 / Blender 5.0.1)

組員 / AI Agent 使用方式：
  blender.exe --background "<你的場景檔.blend>" --python "cs1-upbge-project/scripts/setup_ghost_pursuit_scene.py"
或在 UPBGE 0.50 開啟場景後，於 Scripting 載入本腳本按 Run Script。

執行內容：
1. 刪除先前手動測試殘留的隱形牆 `立方體`。
2. 從隨附的 `navmesh_1f_stairs_b1.json` 重建包含一樓大廳、四段樓梯與地下一樓停車場（含 4 台廢車挖空）
   的 100% 單一連通 `Navmesh` (492 個三角形, 1 connected component)，並刷新 UPBGE Detour 資料。
3. 修正 `Ghost` 與 `player` 的樓梯跨高 (`step_height = 0.30m`)、封閉二樓樓梯碰撞與 `Ghost` 等比例碰撞體。
4. 在第一人稱攝影機 `player_camera_firstperson` 正中央建立無碰撞發光準心 `Reticle_UI`。
5. 將 `ghost_pursuit_controller.py` 寫入 `.blend` 內嵌腳本並綁定至 `Ghost` 的 Python Module 控制器。
"""

import bpy
import bmesh
import os
import json
from collections import defaultdict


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
    """從隨附的 `navmesh_1f_stairs_b1.json` 建立單一連通的導航網格，不依賴外部舊 .blend 檔。"""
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


def create_or_update_reticle(camera_obj):
    """在第一人稱攝影機正中央建立發光準心 `Reticle_UI` (NO_COLLISION)。"""
    old = bpy.data.objects.get("Reticle_UI")
    if old is not None:
        old_mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_mesh and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    mesh = bpy.data.meshes.new("Reticle_UI_Mesh")
    bm = bmesh.new()
    arm_len = 0.0032
    arm_thick = 0.00045
    rects = [
        ((-arm_len, -arm_thick, 0.0), (arm_len, -arm_thick, 0.0),
         (arm_len, arm_thick, 0.0), (-arm_len, arm_thick, 0.0)),
        ((-arm_thick, -arm_len, 0.0), (arm_thick, -arm_len, 0.0),
         (arm_thick, arm_len, 0.0), (-arm_thick, arm_len, 0.0)),
    ]
    for r in rects:
        verts = [bm.verts.new(co) for co in r]
        bm.faces.new(verts)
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

    # 2. 建立一樓 + 四段樓梯 + 地下一樓停車場 (含 4 台廢車挖空) 的單一連通 Navmesh
    nav_obj, comp_count, face_count = build_navmesh_from_json(scene)
    print(f"Navmesh 安裝完成: {face_count} 個三角形, 連通區塊數 = {comp_count}")
    if comp_count != 1:
        raise RuntimeError(f"Navmesh 仍有 {comp_count} 個區塊未連通！")

    # 3. 修正 Player 與 Ghost 的物理參數 (樓梯跨高與碰撞體規格)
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

    # 4. 建立第一人稱畫面中央準心 Reticle_UI
    create_or_update_reticle(camera)
    print("已建立第一人稱中央準心: Reticle_UI")

    # 5. 載入/更新內嵌 Python 控制器腳本 ghost_pursuit_controller.py
    with open(CONTROLLER_SCRIPT_PATH, "r", encoding="utf-8") as f:
        script_content = f.read()

    txt = bpy.data.texts.get("ghost_pursuit_controller.py")
    if txt is None:
        txt = bpy.data.texts.new("ghost_pursuit_controller.py")
    txt.clear()
    txt.write(script_content)

    # 6. 設定 Ghost 的 Logic Bricks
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
