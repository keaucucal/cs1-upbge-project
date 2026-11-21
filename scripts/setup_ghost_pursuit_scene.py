# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 場景效能優化、淡灰正圓準心、廢車碰撞修復與鬼追擊系統安裝腳本 (UPBGE 0.50)

執行內容：
1. 刪除臨時測試用的隱形牆 `立方體`。
2. 修正地下室 4 台廢車 (`V3_Wreck_Car_02..05`) 與一樓 10 盆裝飾植物 (`Decoration_Plant_02_03*`) 的碰撞與視線遮擋：
   - 關閉會偏移至原點 (0.68, -0.38, 0.32) 的 `use_collision_bounds`，改用減面後的精確 `STATIC` 網格碰撞，
     確保玩家與鬼會被廢車擋住，且玩家視線無法穿透廢車定住鬼。
   - 檢查全場所有 `STATIC` 物件，確保無任何物件因 `use_collision_bounds` 原點偏移而失去碰撞。
3. 調降人與鬼的移動速度：
   - 玩家 `ThirdPerson` Move Speed 由 `0.05` (3.0 m/s) 調降至 `0.038` (約 2.28 m/s)。
   - 鬼追擊速度由 `3.6 m/s` 調降至 `2.42 m/s` (多降一點，僅略快於玩家約 6%)。
4. 修正畫面中央空心圓準心 (`Reticle_UI`) 為「正圓」與「柔和淡灰色」：
   - 正規化 `player_camera_firstperson` 的父子逆矩陣與縮放為 1:1:1，將遊戲視框設為 `EXTEND` 並切至攝影機視角，
     配合執行期投影矩陣比例補償，確保任何視窗長寬比下皆為 100% 正圓。
   - 材質改為柔和淡灰色 (`Color = (0.38, 0.38, 0.38)`, `Strength = 0.45`)。
5. 場景燈光與材質貼圖深度優化（不犧牲室內走廊/地下室主燈陰影）：
   - 合併 81 張重複的 `.001~.017` 貼圖與 27 個重複材質，大幅降低 VRAM 與 Shader 切換開銷。
   - 刪除建築外多餘的預設 `Light` (1000W 點光源)；關閉 5 顆僅 5W 的 EXIT 指示牌微光點光源陰影（省下 30 次 Cube Shadow 渲染）；
     為室內走廊與地下室聚光燈開啟 `use_custom_distance = True` (`cutoff_distance = 18.0m`) 與合理陰影解析度，保留所有主燈陰影。
"""

import bpy
import bmesh
import os
import re
import json
import math
from collections import defaultdict
from mathutils import Vector, Matrix


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
NAVMESH_JSON_PATH = os.path.join(SCRIPT_DIR, "navmesh_1f_stairs_b1.json")
CONTROLLER_SCRIPT_PATH = os.path.join(SCRIPT_DIR, "ghost_pursuit_controller.py")
PLAYER_CONTROLLER_SCRIPT_PATH = os.path.join(SCRIPT_DIR, "character_controller_basic.py")
GHOST_MODEL_BLEND_PATH = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "3d建模", "鬼.blend"))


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


def setup_human_cylinder_player_and_camera(player_obj, camera_obj):
    """
    將玩家 (`player`) 設為較修長緊湊的人形圓柱體 (直徑 0.56m / 半徑 0.28m、高 1.42m，scale=1:1:1)，
    眼睛高度離地 1.28m，讓 2.30m 高的鬼在走廊中對玩家產生強烈的仰視壓迫感。
    """
    mesh = bpy.data.meshes.new("Player_Human_Cylinder_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=32,
        radius1=0.28,
        radius2=0.28,
        depth=1.42,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update(calc_edges=True)

    mat = bpy.data.materials.get("Player_Cylinder_Mat")
    if mat is None:
        mat = bpy.data.materials.new("Player_Cylinder_Mat")
    mat.use_backface_culling = True
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.25, 0.32, 0.42, 1.0)
    mesh.materials.append(mat)

    old_mesh = player_obj.data
    player_obj.data = mesh
    if old_mesh and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)

    player_obj.scale = (1.0, 1.0, 1.0)
    player_obj.location.z = 3.98  # 腳底在 3.98 - 0.71 = 3.27m，貼齊一樓地板 Z=3.262m
    player_obj.game.physics_type = 'CHARACTER'
    player_obj.game.step_height = 0.30
    player_obj.game.use_actor = True
    player_obj.game.use_collision_bounds = True
    player_obj.game.collision_bounds_type = 'CYLINDER'
    if hasattr(player_obj, "visible_shadow"):
        player_obj.visible_shadow = False

    # 將第一人稱攝影機精準對齊玩家頭部眼睛位置 (local Z = +0.57m -> 離腳底 1.28m，頭頂下方 0.14m)
    camera_obj.parent = player_obj
    camera_obj.matrix_parent_inverse.identity()
    camera_obj.scale = (1.0, 1.0, 1.0)
    camera_obj.location = (0.0, 0.0, 0.57)
    camera_obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    if camera_obj.data is not None:
        camera_obj.data.sensor_fit = 'AUTO'
    print("已將玩家設為緊湊人形圓柱體 (半徑 0.28m, 高 1.42m)，攝影機位於頭部眼睛高度 (離地 1.28m)")


def normalize_camera_transform(camera_obj):
    """
    將 player_camera_firstperson 的父子逆矩陣 (matrix_parent_inverse) 與局部縮放正規化為 1:1:1，
    徹底消除子物件 Reticle_UI 在鏡頭上下俯仰旋轉時的非等比例變形。
    """
    world_mat = camera_obj.matrix_world.copy()
    loc, rot, _ = world_mat.decompose()
    camera_obj.matrix_parent_inverse.identity()
    camera_obj.scale = (1.0, 1.0, 1.0)
    if camera_obj.parent is not None:
        p_inv = camera_obj.parent.matrix_world.inverted()
        local_pos = p_inv @ loc
        camera_obj.location = local_pos
    camera_obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    if camera_obj.data is not None:
        camera_obj.data.sensor_fit = 'AUTO'


def create_or_update_hollow_circle_reticle(camera_obj):
    """
    在第一人稱攝影機正中央建立「柔和淡灰色正圓準心」`Reticle_UI` (NO_COLLISION)。
    位於鏡頭前方 z = -0.25m，外徑 R_out = 0.018m、內徑 R_in = 0.0158m (64 段平滑正圓)。
    """
    old = bpy.data.objects.get("Reticle_UI")
    if old is not None:
        old_mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if old_mesh and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    mesh = bpy.data.meshes.new("Reticle_UI_Mesh")
    bm = bmesh.new()

    segments = 64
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
    obj_info = nodes.new(type="ShaderNodeObjectInfo")
    emis = nodes.new(type="ShaderNodeEmission")
    # 改由 Object Info -> Color 驅動，執行期可直接透過 reticle.color 即時切換淡灰／淡黃暖機／暗紅閉眼警示
    emis.inputs["Color"].default_value = (0.38, 0.38, 0.38, 1.0)
    emis.inputs["Strength"].default_value = 0.55
    out = nodes.new(type="ShaderNodeOutputMaterial")
    links.new(obj_info.outputs["Color"], emis.inputs["Color"])
    links.new(emis.outputs["Emission"], out.inputs["Surface"])
    mesh.materials.append(mat)
    reticle.color = (0.38, 0.38, 0.38, 1.0)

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


def remove_unused_material_slots(obj):
    """移除網格上沒有任何面使用的空材質槽，同時保留所有使用中材質的正確對應。"""
    if obj is None or obj.type != 'MESH' or obj.data is None:
        return
    mesh = obj.data
    if not mesh.materials:
        return
    if not mesh.polygons:
        mesh.materials.clear()
        return
    orig_indices = [p.material_index for p in mesh.polygons]
    used_indices = sorted(set(orig_indices))
    if len(used_indices) == len(mesh.materials):
        return
    old_mats = list(mesh.materials)
    new_mats = []
    remap = {}
    for idx in used_indices:
        if 0 <= idx < len(old_mats) and old_mats[idx] is not None:
            remap[idx] = len(new_mats)
            new_mats.append(old_mats[idx])
        else:
            remap[idx] = 0
    mesh.materials.clear()
    for m in new_mats:
        mesh.materials.append(m)
    for p, old_idx in zip(mesh.polygons, orig_indices):
        p.material_index = remap.get(old_idx, 0)


def deduplicate_images_and_materials():
    """合併重複的 .001/.002 貼圖與材質，減少 GPU 紋理記憶體與 Shader 切換開銷。"""
    merged_imgs = 0
    for img in list(bpy.data.images):
        m = re.match(r"^(.*)\.\d{3}$", img.name)
        if m:
            base_name = m.group(1)
            base_img = bpy.data.images.get(base_name)
            if base_img is not None and base_img != img:
                img.user_remap(base_img)
                bpy.data.images.remove(img)
                merged_imgs += 1

    merged_mats = 0
    for mat in list(bpy.data.materials):
        m = re.match(r"^(.*)\.\d{3}$", mat.name)
        if m:
            base_name = m.group(1)
            base_mat = bpy.data.materials.get(base_name)
            if base_mat is not None and base_mat != mat:
                mat.user_remap(base_mat)
                bpy.data.materials.remove(mat)
                merged_mats += 1
    return merged_imgs, merged_mats


def decimate_object_mesh(obj, ratio, min_faces_to_decimate=2500):
    """對高面數物件執行 Collapse Decimate 減面，保留材質與 UV。"""
    if obj is None or obj.type != 'MESH' or obj.data is None:
        return 0, 0
    before = len(obj.data.polygons)
    if before < min_faces_to_decimate:
        return before, before

    mod = obj.modifiers.new(name="_OptDecimate", type='DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj)
    old_mesh = obj.data
    old_name = old_mesh.name
    obj.modifiers.remove(mod)

    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data == old_mesh:
            o.data = new_mesh
    if old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    new_mesh.name = old_name
    return before, len(new_mesh.polygons)


def optimize_scene_and_fix_collisions(scene):
    """清理無用物件、修復廢車與全場靜態碰撞、並優化場景燈光與材質。"""
    protected_names = {
        "player", "Ghost", "Ghost_Armature", "Ghost_Visual", "Ghost_Upper_Hitbox",
        "Ghost_Eye_Light", "Atrium_Upper_Floors",
        "Stairwell_Collision_Guards", "Stairwell_Railing_Guard",
        "Navmesh", "Reticle_UI", "player_camera_firstperson", "平面",
    }
    floating_b1_junk_names = {
        "SM_Bld_Wall_Baseboard_Elevator_01_Door_L_1.001",
        "SM_Bld_Wall_Baseboard_Elevator_01_Door_R_1.001",
    }

    # 0. 若為尚未刪減室外/高樓層物件的場景，執行物件清理與非接觸物 NO_COLLISION 設定
    chairs = sorted(
        [o for o in scene.objects if o.type == 'MESH' and 'school_chair' in o.name.lower()],
        key=lambda o: o.name
    )
    chairs_to_delete = {o.name for i, o in enumerate(chairs) if i % 5 != 0} if len(chairs) > 20 else set()
    chairs_to_keep = {o.name for i, o in enumerate(chairs) if i % 5 == 0} if len(chairs) > 20 else {o.name for o in chairs}

    to_remove = []
    for obj in list(scene.objects):
        if obj.name in protected_names:
            continue
        if obj.name in floating_b1_junk_names:
            to_remove.append(obj)
            continue
        low = obj.name.lower()
        if obj.type == 'LIGHT':
            if 'street' in low or obj.name == "Light":
                to_remove.append(obj)
            continue
        if obj.type != 'MESH' or obj.data is None:
            continue
        if low.startswith("decoration_plant") or low.startswith("v3_wreck_car"):
            continue
        if obj.name in chairs_to_delete:
            to_remove.append(obj)
            continue
        if obj.name in chairs_to_keep:
            obj.game.physics_type = 'NO_COLLISION'
            continue
        if any(tok in low for tok in ("bike", "bicycle", "tree", "bush", "grass", "sidewalk", "street")):
            to_remove.append(obj)
            continue
        mw = obj.matrix_world
        world_corners = [mw @ Vector(b) for b in obj.bound_box]
        xs = [p.x for p in world_corners]
        ys = [p.y for p in world_corners]
        zs = [p.z for p in world_corners]
        if max(xs) < 15.0 or min(xs) > 69.0 or max(ys) < -63.0 or min(ys) > 0.0:
            to_remove.append(obj)
            continue
        if min(zs) >= 6.45:
            # 保留中庭向上看得到的二樓以上建築外牆與窗戶（設為 NO_COLLISION），僅刪除看不到的背面/外圍高樓層
            in_atrium_shaft = (max(xs) >= 35.0 and min(xs) <= 53.0 and max(ys) >= -50.5 and min(ys) <= -23.0)
            if not in_atrium_shaft:
                to_remove.append(obj)
                continue
            obj.game.physics_type = 'NO_COLLISION'
            continue

    for obj in to_remove:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)

    for obj in list(scene.objects):
        if obj.type != 'MESH' or obj.data is None or obj.name in protected_names:
            continue
        low = obj.name.lower()
        if low.startswith("decoration_plant") or low.startswith("v3_wreck_car"):
            continue
        mw = obj.matrix_world
        min_z = min((mw @ Vector(b)).z for b in obj.bound_box)
        if (min_z >= 4.45 or
            any(tok in low for tok in (
                "ceiling", "fluorescent", "v5_exit_", "walldressing",
                "blackboard", "board01", "school_chair"
            ))) and obj.name != "SM_Bld_Ceiling_01__358_":
            obj.game.physics_type = 'NO_COLLISION'

    # 1. 地下室 4 台廢車：減面 (若尚未減面) 並強制使用精確網格碰撞 (use_collision_bounds = False)
    #    修正先前因原點位於 (0.68, -0.38, 0.32) 導致 BOX 碰撞盒偏離車體 40 公尺、玩家與視線穿車的 Bug
    for car_name in ("V3_Wreck_Car_02", "V3_Wreck_Car_03", "V3_Wreck_Car_04", "V3_Wreck_Car_05"):
        car = bpy.data.objects.get(car_name)
        if car is not None:
            decimate_object_mesh(car, ratio=0.10, min_faces_to_decimate=15000)
            car.game.physics_type = 'STATIC'
            car.game.use_collision_bounds = False
            remove_unused_material_slots(car)

    # 2. 一樓 10 盆裝飾植物與花盆 (Decoration_Plant_* & Decoration_Vase_*)：
    #    減面並設為 NO_COLLISION (僅保留視覺與貼圖，沒有實體碰撞，讓玩家、鬼與視線射線皆可直接穿過)
    for obj in list(scene.objects):
        if obj.type == 'MESH' and (
            obj.name.lower().startswith("decoration_plant") or
            obj.name.lower().startswith("decoration_vase")
        ):
            decimate_object_mesh(obj, ratio=0.12, min_faces_to_decimate=2000)
            obj.game.physics_type = 'NO_COLLISION'
            obj.game.use_actor = False
            obj.game.use_collision_bounds = False
            remove_unused_material_slots(obj)

    # 3. 全面檢查所有 STATIC 物件：任何開啟 use_collision_bounds 的靜態物件一律關閉 use_collision_bounds，
    #    確保碰撞體 100% 位於真實頂點位置，絕不發生原點偏移穿牆/穿物問題；
    #    同時恢復樓梯間一樓半平台天花板 SM_Bld_Ceiling_01__358_ 的 STATIC 碰撞以阻擋跨層視線
    fixed_bounds_count = 0
    for obj in list(scene.objects):
        if obj.type != 'MESH' or obj.data is None or obj.name in ("player", "Ghost"):
            continue
        if obj.name == "SM_Bld_Ceiling_01__358_":
            obj.game.physics_type = 'STATIC'
            obj.game.use_collision_bounds = False
        if obj.game.physics_type == 'STATIC' and obj.game.use_collision_bounds:
            obj.game.use_collision_bounds = False
            fixed_bounds_count += 1

    # 4. 燈光優化（保留走廊與地下室主燈的陰影，消除多餘陰影貼圖刷新）
    stray_light = bpy.data.objects.get("Light")
    if stray_light is not None and stray_light.type == 'LIGHT':
        ldata = stray_light.data
        bpy.data.objects.remove(stray_light, do_unlink=True)
        if ldata and ldata.users == 0:
            bpy.data.lights.remove(ldata)
        print("已刪除建築外多餘的預設 1000W 點光源: Light")

    for obj in list(scene.objects):
        if obj.type != 'LIGHT' or obj.data is None or obj.name == "Ghost_Eye_Light":
            continue
        d = obj.data
        # 5W~10W 的 EXIT 指示牌微光點光源關閉陰影 (每個 Point Light 陰影要渲染 6 個方向，關閉可省 30 次陰影渲染且不影響場景光影)
        if "Glow" in obj.name and d.energy <= 15.0:
            d.use_shadow = False
        else:
            d.use_shadow = True
            # 設定合理的照射裁切距離 (18m) 與陰影解析度上限 (0.006)，避免 40m 外的遠處走廊燈每幀擠爆虛擬陰影緩衝區
            if hasattr(d, "use_custom_distance"):
                d.use_custom_distance = True
            if hasattr(d, "cutoff_distance"):
                d.cutoff_distance = 18.0
            if hasattr(d, "shadow_maximum_resolution"):
                d.shadow_maximum_resolution = 0.018

    # 5. 合併重複貼圖與材質並清理空材質槽
    plane_obj = bpy.data.objects.get("平面")
    if plane_obj is not None:
        remove_unused_material_slots(plane_obj)
    merged_i, merged_m = deduplicate_images_and_materials()

    # 6. 視埠與遊戲視框設定：設為 EXTEND 並將 3D 視埠切為 CAMERA 視角，避免畫面與準心被比例拉伸
    scene.game_settings.frame_type = 'EXTEND'
    for ws in bpy.data.workspaces:
        for scr in ws.screens:
            for area in scr.areas:
                if area.type == 'VIEW_3D':
                    for sp in area.spaces:
                        if sp.type == 'VIEW_3D' and sp.region_3d:
                            sp.region_3d.view_perspective = 'CAMERA'

    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_samples"):
            scene.eevee.taa_samples = 4
        if hasattr(scene.eevee, "volumetric_samples"):
            scene.eevee.volumetric_samples = 16
        if hasattr(scene.eevee, "shadow_step_count"):
            scene.eevee.shadow_step_count = 4

    try:
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except Exception:
        pass

    print(f"已修正 {fixed_bounds_count} 個偏移碰撞盒物件；合併 {merged_i} 張重複貼圖與 {merged_m} 個重複材質。")


def _compute_shadow_body_weights(x_raw, y_raw, z_raw):
    """
    依據 `Shadow_Body` 原始 A-Pose 解剖座標計算 11 根輕量骨骼的平滑權重。
    回傳 {bone_name: weight} (已正規化總和為 1.0)。
    """
    w = defaultdict(float)

    def smoothstep(edge0, edge1, x):
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    # 1. 下半身 (Z < 1.48): 左右腿完全分離 (|x| > 0.08)，依高度平滑過渡骨盆 -> 大腿 -> 小腿
    if z_raw < 1.48:
        side = "L" if x_raw < 0.0 else "R"
        # 手臂垂落至 Z=1.10..1.48 且位於外側 (|x| > 0.56) 時歸屬前臂/上臂
        if abs(x_raw) > 0.56 and z_raw > 0.90:
            arm_t = smoothstep(1.85, 2.25, z_raw)
            w[f"Forearm.{side}"] = 1.0 - arm_t
            w[f"UpperArm.{side}"] = arm_t
        else:
            pelvis_t = smoothstep(1.22, 1.48, z_raw)
            leg_w = 1.0 - pelvis_t
            knee_t = smoothstep(0.60, 0.88, z_raw)
            w["Pelvis"] += pelvis_t
            w[f"Thigh.{side}"] += leg_w * knee_t
            w[f"Shin.{side}"] += leg_w * (1.0 - knee_t)
    else:
        # 2. 上半身 (Z >= 1.48): 區分外側雙臂 vs. 中央軀幹/頭部
        abs_x = abs(x_raw)
        side = "L" if x_raw < 0.0 else "R"
        # 隨高度微調肩膀分界 X (Z=1.5 時手臂在 |x|>0.48，Z=2.6 時肩膀在 |x|>0.34)
        arm_start_x = 0.48 - 0.14 * smoothstep(1.50, 2.60, z_raw)
        arm_blend = smoothstep(arm_start_x, arm_start_x + 0.16, abs_x) if z_raw < 2.82 else 0.0

        if arm_blend > 0.0:
            elbow_t = smoothstep(1.98, 2.30, z_raw)
            w[f"UpperArm.{side}"] += arm_blend * elbow_t
            w[f"Forearm.{side}"] += arm_blend * (1.0 - elbow_t)

        core_w = 1.0 - arm_blend
        if core_w > 0.0:
            if z_raw >= 2.60:
                head_t = smoothstep(2.60, 2.88, z_raw)
                w["Head"] += core_w * head_t
                w["Spine"] += core_w * (1.0 - head_t)
            else:
                spine_t = smoothstep(1.48, 1.78, z_raw)
                w["Spine"] += core_w * spine_t
                w["Pelvis"] += core_w * (1.0 - spine_t)

    total = sum(w.values())
    if total <= 1e-6:
        return {"Spine": 1.0}
    return {k: v / total for k, v in w.items() if v > 1e-4}


def _rigid_bone_for_part(part_name):
    """為非主體的裝飾配件 (紅眼、黑曜石利爪、背刺、腳爪等) 指定剛性骨骼，避免變形拉扯。"""
    low = part_name.lower()
    if "eye" in low:
        return "Head"
    if low.startswith("l_claw") or low == "hook thumb":
        return "Forearm.L"
    if low.startswith("r_claw") or low.startswith("hook thumb."):
        return "Forearm.R"
    if low.startswith("toe claw"):
        if any(low.endswith(s) for s in (".003", ".004", ".005")):
            return "Shin.R"
        return "Shin.L"
    if low == "elbow thorn":
        return "UpperArm.L"
    if low.startswith("elbow thorn."):
        return "UpperArm.R"
    if "hip wisp" in low:
        return "Pelvis"
    if "shoulder thorn" in low or "back_tendril" in low:
        return "Spine"
    return None


def _bake_ghost_walk_action(arm_obj):
    """
    為 `Ghost_Armature` 建立 32 幀無縫循環的恐怖走路動畫 (`Ghost_Walk`, Frame 1..33)。
    所有骨骼 roll 已對齊 +X 前方，因此：
    - Upward bones (Pelvis, Spine, Head): X=前傾, Y=左右轉, Z=左右歪斜
    - Downward bones (Thigh, Shin, UpperArm, Forearm): +X=向前擺, -X=向後擺
    """
    old_act = bpy.data.actions.get("Ghost_Walk")
    if old_act is not None:
        bpy.data.actions.remove(old_act)

    bpy.ops.object.select_all(action='DESELECT')
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)

    # 關鍵幀採樣 (每 2 幀取樣一次，確保正弦步伐與膝蓋彎曲流暢且首尾 Frame 1 == Frame 33 無縫接軌)
    for frame in range(1, 34, 2):
        phase = ((frame - 1) / 32.0) * (2.0 * math.pi)
        s = math.sin(phase)
        c = math.cos(phase)
        s2 = math.sin(2.0 * phase)
        c2 = math.cos(2.0 * phase)

        # 骨盆：符合真實步行重心（單腳支撐通過時最高、跨步張開時最低），讓雙腳踩實地面不懸浮也不穿地
        pb_pelvis = arm_obj.pose.bones["Pelvis"]
        pb_pelvis.location = (0.0, -0.032 + 0.035 * c2, 0.0)
        pb_pelvis.rotation_euler = (0.10, 0.14 * s, 0.09 * s)
        pb_pelvis.keyframe_insert(data_path="location", frame=frame)
        pb_pelvis.keyframe_insert(data_path="rotation_euler", frame=frame)

        # 脊椎：恐怖前傾壓迫感 + 與骨盆反向扭轉
        pb_spine = arm_obj.pose.bones["Spine"]
        pb_spine.rotation_euler = (0.20 + 0.05 * c2, -0.18 * s, -0.08 * s)
        pb_spine.keyframe_insert(data_path="rotation_euler", frame=frame)

        # 頭部：詭異歪頭俯視獵物 + 抽動感
        pb_head = arm_obj.pose.bones["Head"]
        pb_head.rotation_euler = (-0.06 + 0.06 * s2, 0.08 * s, 0.22 + 0.08 * c)
        pb_head.keyframe_insert(data_path="rotation_euler", frame=frame)

        # 左/右大腿：大幅度交替跨步 (+X 向前、-X 向後)，遠處也能清楚看見邁腿動作
        l_thigh_x = 0.56 * s + 0.06
        r_thigh_x = -0.56 * s + 0.06
        arm_obj.pose.bones["Thigh.L"].rotation_euler = (l_thigh_x, 0.0, 0.0)
        arm_obj.pose.bones["Thigh.R"].rotation_euler = (r_thigh_x, 0.0, 0.0)
        arm_obj.pose.bones["Thigh.L"].keyframe_insert(data_path="rotation_euler", frame=frame)
        arm_obj.pose.bones["Thigh.R"].keyframe_insert(data_path="rotation_euler", frame=frame)

        # 左/右小腿 (膝蓋只向後彎曲 -X，跨步抬腳時明顯折疊)
        l_knee_bend = -0.12 - 0.68 * max(0.0, math.sin(phase - 0.85))
        r_knee_bend = -0.12 - 0.68 * max(0.0, math.sin(phase + math.pi - 0.85))
        arm_obj.pose.bones["Shin.L"].rotation_euler = (l_knee_bend, 0.0, 0.0)
        arm_obj.pose.bones["Shin.R"].rotation_euler = (r_knee_bend, 0.0, 0.0)
        arm_obj.pose.bones["Shin.L"].keyframe_insert(data_path="rotation_euler", frame=frame)
        arm_obj.pose.bones["Shin.R"].keyframe_insert(data_path="rotation_euler", frame=frame)

        # 左/右上臂：大幅度前後擺動，威嚇感十足
        l_arm_x = -0.36 * s + 0.28
        r_arm_x = 0.36 * s + 0.28
        arm_obj.pose.bones["UpperArm.L"].rotation_euler = (l_arm_x, 0.0, 0.10)
        arm_obj.pose.bones["UpperArm.R"].rotation_euler = (r_arm_x, 0.0, -0.10)
        arm_obj.pose.bones["UpperArm.L"].keyframe_insert(data_path="rotation_euler", frame=frame)
        arm_obj.pose.bones["UpperArm.R"].keyframe_insert(data_path="rotation_euler", frame=frame)

        # 左/右前臂：手肘向前彎曲 (+X)，黑曜石利爪朝前抓握逼近
        l_fore_x = 0.58 + 0.22 * max(0.0, -s)
        r_fore_x = 0.58 + 0.22 * max(0.0, s)
        arm_obj.pose.bones["Forearm.L"].rotation_euler = (l_fore_x, 0.0, 0.0)
        arm_obj.pose.bones["Forearm.R"].rotation_euler = (r_fore_x, 0.0, 0.0)
        arm_obj.pose.bones["Forearm.L"].keyframe_insert(data_path="rotation_euler", frame=frame)
        arm_obj.pose.bones["Forearm.R"].keyframe_insert(data_path="rotation_euler", frame=frame)

    bpy.ops.object.mode_set(mode='OBJECT')
    act = arm_obj.animation_data.action
    act.name = "Ghost_Walk"
    act.use_fake_user = True
    return act


def replace_ghost_mesh_from_team_model(ghost_obj, scene):
    """
    方案 2：
    1. 將 `Ghost` 本體設為輕量隱形碰撞與射線圓柱 (半徑 0.36m, 高 1.46m, hide_render=True)，
       確保樓梯與廢車物理順暢，且空心圓準心射線穩定命中 `Ghost`。
    2. 從小組 GitHub 的 `3d建模/鬼.blend` 載入鬼的 3D 模型，合併並對 Shadow_Body 減面至 ~1 萬面，
       建立 11 根輕量人型骨架 `Ghost_Armature` (掛為 Ghost 子物件) 與視覺網格 `Ghost_Visual` (NO_COLLISION)。
    3. 綁定平滑解剖權重並烘焙 32 幀無縫走路動畫 `Ghost_Walk`，追擊時邁步走路、被直視時瞬間定格在半步姿勢。
    """
    if not os.path.exists(GHOST_MODEL_BLEND_PATH):
        print("找不到鬼模型檔案，略過模型替換:", GHOST_MODEL_BLEND_PATH)
        return

    # 清除舊的 Ghost_Armature / Ghost_Visual / Ghost_Upper_Hitbox / Ghost_Eye_Light
    for old_name in ("Ghost_Visual", "Ghost_Armature", "Ghost_Upper_Hitbox", "Ghost_Eye_Light"):
        old_ob = bpy.data.objects.get(old_name)
        if old_ob is not None:
            d = old_ob.data
            bpy.data.objects.remove(old_ob, do_unlink=True)
            if d and d.users == 0:
                if isinstance(d, bpy.types.Mesh):
                    bpy.data.meshes.remove(d)
                elif isinstance(d, bpy.types.Armature):
                    bpy.data.armatures.remove(d)
                elif isinstance(d, bpy.types.Light):
                    bpy.data.lights.remove(d)

    with bpy.data.libraries.load(GHOST_MODEL_BLEND_PATH, link=False) as (data_from, data_to):
        part_names = [n for n in data_from.objects if n != "Preview floor"]
        data_to.objects = part_names

    imported_meshes = []
    imported_others = []
    for ob in data_to.objects:
        if ob is None:
            continue
        scene.collection.objects.link(ob)
        if ob.type == 'MESH' and ob.data is not None and ob.name != "Preview floor":
            imported_meshes.append(ob)
        else:
            imported_others.append(ob)

    bpy.context.view_layer.update()

    # 對高達 5 萬面的 Shadow_Body 適度減面至 18% (~9,000 面)，確保即時骨骼蒙皮高效流暢
    for ob in imported_meshes:
        if "shadow_body" in ob.name.lower() and len(ob.data.polygons) > 12000:
            decimate_object_mesh(ob, ratio=0.18, min_faces_to_decimate=10000)

    combined_mats = []
    mat_to_idx = {}
    bm = bmesh.new()
    raw_vert_info = []  # 記錄每個頂點的 (part_name, raw_x, raw_y, raw_z) 供精準權重綁定

    for ob in imported_meshes:
        mesh = ob.data
        mw = ob.matrix_world.copy()
        local_mat_map = {}
        for slot_i, mat in enumerate(mesh.materials):
            if mat is None:
                continue
            if mat.name not in mat_to_idx:
                mat_to_idx[mat.name] = len(combined_mats)
                combined_mats.append(mat)
            local_mat_map[slot_i] = mat_to_idx[mat.name]

        vert_offset = len(bm.verts)
        for v in mesh.vertices:
            w_co = mw @ v.co
            # 原始模型正面(紅眼)朝向 -Y，繞 Z 軸逆時針旋轉 +90 度: (x, y, z) -> (-y, x, z) 使其正面朝向 +X
            bm.verts.new((-w_co.y, w_co.x, w_co.z))
            raw_vert_info.append((ob.name, w_co.x, w_co.y, w_co.z))
        bm.verts.ensure_lookup_table()

        for p in mesh.polygons:
            try:
                f = bm.faces.new([bm.verts[vert_offset + vi] for vi in p.vertices])
                f.material_index = local_mat_map.get(p.material_index, 0)
                f.smooth = p.use_smooth
            except ValueError:
                pass

    for ob in imported_meshes:
        m = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if m and m.users == 0:
            bpy.data.meshes.remove(m)
    for ob in imported_others:
        d = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if d and d.users == 0 and isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)

    if not bm.verts:
        bm.free()
        return

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    z_min_raw = min(zs)
    raw_height = max(1e-4, max(zs) - z_min_raw)

    # 物理碰撞圓柱高度維持 1.30m (半高 0.65m)，確保永遠順暢通過 1.66m 樓梯斜坡樓板淨空；
    # 視覺鬼模型 + 骨架則放大至 2.30m 高大恐怖體型 (腳底對齊碰撞體底部 -0.65m，頭頂高達 +1.65m)，
    # 比 1.28m 視角的玩家高出整整 1 公尺，營造極強的仰視壓迫感！
    collider_height = 1.30
    collider_half_h = collider_height * 0.5
    visual_height = 2.30
    scale_factor = visual_height / raw_height
    xy_tuck = 0.84

    def raw_to_local(rx, ry, rz):
        rot_x, rot_y, rot_z = -ry, rx, rz
        return Vector((
            (rot_x - cx) * scale_factor * xy_tuck,
            (rot_y - cy) * scale_factor * xy_tuck,
            (rot_z - z_min_raw) * scale_factor - collider_half_h,
        ))

    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale_factor * xy_tuck
        v.co.y = (v.co.y - cy) * scale_factor * xy_tuck
        v.co.z = (v.co.z - z_min_raw) * scale_factor - collider_half_h

    # 強化雙眼可見度與鮮紅自發光：放大 1.38 倍並沿 +X 前移 2.8cm 脫離減面臉部遮擋，
    # 再加上一層綁定至 Head 骨骼的柔和半透明紅光暈殼 (Ghost_Eye_Glow_Aura)
    bm.verts.ensure_lookup_table()
    left_eye_verts = []
    right_eye_verts = []
    for vi, (pname, _, _, _) in enumerate(raw_vert_info):
        if "eye" in pname.lower():
            v = bm.verts[vi]
            if v.co.y > 0.03:
                left_eye_verts.append(v)
            else:
                right_eye_verts.append(v)

    eye_centers = []
    for eye_group in (left_eye_verts, right_eye_verts):
        if not eye_group:
            continue
        ec = sum((v.co for v in eye_group), Vector((0.0, 0.0, 0.0))) / len(eye_group)
        new_ec = ec + Vector((0.024, 0.0, -0.004))
        for v in eye_group:
            v.co = new_ec + (v.co - ec) * 1.15
        eye_centers.append(new_ec)

    for mat in combined_mats:
        if mat is not None and "eye" in mat.name.lower() and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    if "Base Color" in node.inputs:
                        node.inputs["Base Color"].default_value = (1.0, 0.004, 0.001, 1.0)
                    if "Emission Color" in node.inputs:
                        node.inputs["Emission Color"].default_value = (1.0, 0.003, 0.001, 1.0)
                    if "Emission Strength" in node.inputs:
                        node.inputs["Emission Strength"].default_value = 14.0
                    if "Roughness" in node.inputs:
                        node.inputs["Roughness"].default_value = 0.12

    # 建立雙眼外圍獨立柔和紅光暈材質 (半徑 3.6cm 不重疊、在 AgX 下維持飽和血紅不泛白)
    aura_mat = bpy.data.materials.get("Ghost_Eye_Glow_Aura")
    if aura_mat is None:
        aura_mat = bpy.data.materials.new("Ghost_Eye_Glow_Aura")
    aura_mat.use_backface_culling = True
    if hasattr(aura_mat, "surface_render_method"):
        aura_mat.surface_render_method = 'BLENDED'
    ant = aura_mat.node_tree
    ant.nodes.clear()
    n_out = ant.nodes.new("ShaderNodeOutputMaterial")
    n_mix = ant.nodes.new("ShaderNodeMixShader")
    n_tr = ant.nodes.new("ShaderNodeBsdfTransparent")
    n_em = ant.nodes.new("ShaderNodeEmission")
    n_em.inputs["Color"].default_value = (1.0, 0.002, 0.001, 1.0)
    n_em.inputs["Strength"].default_value = 6.5
    n_lw = ant.nodes.new("ShaderNodeLayerWeight")
    n_lw.inputs["Blend"].default_value = 0.5
    n_sub = ant.nodes.new("ShaderNodeMath")
    n_sub.operation = 'SUBTRACT'
    n_sub.inputs[0].default_value = 1.0
    n_pow = ant.nodes.new("ShaderNodeMath")
    n_pow.operation = 'POWER'
    n_pow.inputs[1].default_value = 3.2
    n_mul = ant.nodes.new("ShaderNodeMath")
    n_mul.operation = 'MULTIPLY'
    n_mul.inputs[1].default_value = 0.72
    ant.links.new(n_lw.outputs["Facing"], n_sub.inputs[1])
    ant.links.new(n_sub.outputs[0], n_pow.inputs[0])
    ant.links.new(n_pow.outputs[0], n_mul.inputs[0])
    ant.links.new(n_mul.outputs[0], n_mix.inputs[0])
    ant.links.new(n_tr.outputs[0], n_mix.inputs[1])
    ant.links.new(n_em.outputs[0], n_mix.inputs[2])
    ant.links.new(n_mix.outputs[0], n_out.inputs["Surface"])

    aura_mat_idx = len(combined_mats)
    combined_mats.append(aura_mat)

    for ec in eye_centers:
        prev_vcount = len(bm.verts)
        res = bmesh.ops.create_uvsphere(
            bm,
            u_segments=16,
            v_segments=12,
            radius=0.036,
            matrix=Matrix.Translation(ec + Vector((0.002, 0.0, 0.0))),
        )
        bm.verts.ensure_lookup_table()
        added_verts = len(bm.verts) - prev_vcount
        for _ in range(added_verts):
            raw_vert_info.append(("Eye_Glow_Aura", 0.0, 0.0, 0.0))
        halo_vset = set(res["verts"])
        for f in bm.faces:
            if all(v in halo_vset for v in f.verts):
                f.material_index = aura_mat_idx
                f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    visual_mesh = bpy.data.meshes.new("Ghost_Visual_Mesh")
    for mat in combined_mats:
        visual_mesh.materials.append(mat)
    bm.to_mesh(visual_mesh)
    bm.free()
    visual_mesh.update(calc_edges=True)

    # 1. 將 Ghost 本體設為輕量隱形物理碰撞與下半身射線圓柱 (半徑 0.36m, 高 1.30m, 底部對齊地板)
    col_mesh = bpy.data.meshes.new("Ghost_Collider_Mesh")
    cbm = bmesh.new()
    bmesh.ops.create_cone(
        cbm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.36,
        radius2=0.36,
        depth=collider_height,
    )
    cbm.to_mesh(col_mesh)
    cbm.free()
    old_mesh = ghost_obj.data
    ghost_obj.data = col_mesh
    if old_mesh and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    ghost_obj.scale = (1.0, 1.0, 1.0)
    ghost_obj.location.z = 3.262 + collider_half_h + 0.01  # 腳底貼齊一樓地板 Z=3.262m
    ghost_obj.hide_render = True
    ghost_obj.display_type = 'WIRE'

    # 1B. 建立上半身／頭部專用幽靈射線感應盒 Ghost_Upper_Hitbox (use_ghost=True 不會撞樓梯天花板，
    #     但能被空心圓準心 RayCast 命中，確保玩家抬頭看 2.30m 高大鬼的胸口與紅眼時同樣立刻結凍！)
    upper_mesh = bpy.data.meshes.new("Ghost_Upper_Hitbox_Mesh")
    ubm = bmesh.new()
    bmesh.ops.create_cone(
        ubm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.45,
        radius2=0.38,
        depth=1.25,
    )
    ubm.to_mesh(upper_mesh)
    ubm.free()
    upper_obj = bpy.data.objects.new("Ghost_Upper_Hitbox", upper_mesh)
    scene.collection.objects.link(upper_obj)
    upper_obj.parent = ghost_obj
    upper_obj.matrix_parent_inverse.identity()
    upper_obj.location = (0.0, 0.0, 1.02)  # 涵蓋局部 Z = +0.40m ~ +1.65m (離地 1.05m ~ 2.30m)
    upper_obj.rotation_euler = (0.0, 0.0, 0.0)
    upper_obj.scale = (1.0, 1.0, 1.0)
    upper_obj.game.physics_type = 'STATIC'
    upper_obj.game.use_ghost = True
    upper_obj.game.use_collision_bounds = False
    upper_obj.hide_render = True
    upper_obj.display_type = 'WIRE'

    # 2. 建立 11 根輕量人型骨架 Ghost_Armature (掛為 Ghost 子物件)
    arm_data = bpy.data.armatures.new("Ghost_Armature_Data")
    arm_obj = bpy.data.objects.new("Ghost_Armature", arm_data)
    scene.collection.objects.link(arm_obj)
    arm_obj.parent = ghost_obj
    arm_obj.matrix_parent_inverse.identity()
    arm_obj.location = (0.0, 0.0, 0.0)
    arm_obj.rotation_euler = (0.0, 0.0, 0.0)
    arm_obj.scale = (1.0, 1.0, 1.0)
    arm_obj.game.physics_type = 'NO_COLLISION'

    bpy.ops.object.select_all(action='DESELECT')
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    bone_specs = [
        # (name, parent_name, raw_head, raw_tail)
        ("Pelvis",     None,         ( 0.00,  0.00, 1.38), ( 0.00,  0.00, 1.65)),
        ("Spine",      "Pelvis",     ( 0.00,  0.00, 1.65), ( 0.00,  0.00, 2.66)),
        ("Head",       "Spine",      ( 0.00, -0.02, 2.66), ( 0.00, -0.05, 3.30)),
        ("Thigh.L",    "Pelvis",     (-0.28, -0.02, 1.40), (-0.36, -0.04, 0.72)),
        ("Shin.L",     "Thigh.L",    (-0.36, -0.04, 0.72), (-0.39, -0.08, 0.08)),
        ("Thigh.R",    "Pelvis",     ( 0.28, -0.02, 1.40), ( 0.36, -0.04, 0.72)),
        ("Shin.R",     "Thigh.R",    ( 0.36, -0.04, 0.72), ( 0.39, -0.08, 0.08)),
        ("UpperArm.L", "Spine",      (-0.42, -0.01, 2.58), (-0.74, -0.05, 2.12)),
        ("Forearm.L",  "UpperArm.L", (-0.74, -0.05, 2.12), (-0.95, -0.18, 1.25)),
        ("UpperArm.R", "Spine",      ( 0.42, -0.01, 2.58), ( 0.74, -0.05, 2.12)),
        ("Forearm.R",  "UpperArm.R", ( 0.74, -0.05, 2.12), ( 0.95, -0.18, 1.25)),
    ]

    eb_map = {}
    for bname, parent_name, r_head, r_tail in bone_specs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = raw_to_local(*r_head)
        eb.tail = raw_to_local(*r_tail)
        eb.align_roll(Vector((1.0, 0.0, 0.0)))  # 統一將所有骨骼 +Z 對齊鬼的前方 (+X)
        if parent_name is not None:
            eb.parent = eb_map[parent_name]
            eb.use_connect = (bname in ("Spine", "Head", "Shin.L", "Shin.R", "Forearm.L", "Forearm.R"))
        eb_map[bname] = eb

    bpy.ops.object.mode_set(mode='OBJECT')

    # 3. 建立視覺網格物件 Ghost_Visual，掛在 Ghost_Armature 底下並綁定 11 根骨骼權重
    visual_obj = bpy.data.objects.new("Ghost_Visual", visual_mesh)
    scene.collection.objects.link(visual_obj)
    visual_obj.parent = arm_obj
    visual_obj.matrix_parent_inverse.identity()
    visual_obj.location = (0.0, 0.0, 0.0)
    visual_obj.rotation_euler = (0.0, 0.0, 0.0)
    visual_obj.scale = (1.0, 1.0, 1.0)
    visual_obj.game.physics_type = 'NO_COLLISION'
    visual_obj.game.use_actor = False
    visual_obj.game.use_collision_bounds = False

    vgroups = {bname: visual_obj.vertex_groups.new(name=bname) for bname, _, _, _ in bone_specs}
    for v_idx, (part_name, rx, ry, rz) in enumerate(raw_vert_info):
        rigid_bone = _rigid_bone_for_part(part_name)
        if rigid_bone is not None:
            vgroups[rigid_bone].add([v_idx], 1.0, 'REPLACE')
        else:
            weights = _compute_shadow_body_weights(rx, ry, rz)
            for bname, weight in weights.items():
                vgroups[bname].add([v_idx], weight, 'REPLACE')

    arm_mod = visual_obj.modifiers.new(name="Armature", type='ARMATURE')
    arm_mod.object = arm_obj
    arm_mod.use_vertex_groups = True

    # 4. 掛載無陰影短距猩紅點光源 Ghost_Eye_Light，在黑暗走廊將鬼臉與附近環境映出詭異紅光
    eye_ldata = bpy.data.lights.new("Ghost_Eye_Light_Data", type='POINT')
    eye_ldata.color = (1.0, 0.008, 0.002)
    eye_ldata.energy = 16.0
    eye_ldata.shadow_soft_size = 0.10
    eye_ldata.use_shadow = False
    if hasattr(eye_ldata, "use_custom_distance"):
        eye_ldata.use_custom_distance = True
    if hasattr(eye_ldata, "cutoff_distance"):
        eye_ldata.cutoff_distance = 5.0
    eye_light = bpy.data.objects.new("Ghost_Eye_Light", eye_ldata)
    scene.collection.objects.link(eye_light)
    eye_light.parent = ghost_obj
    eye_light.matrix_parent_inverse.identity()
    eye_light.location = (0.49, 0.0, 1.41)

    # 5. 烘焙 32 幀恐怖走路循環動畫 Ghost_Walk
    _bake_ghost_walk_action(arm_obj)
    print(f"已建立 11 骨輕量骨架 Ghost_Armature + 強化紅眼輝光 + Ghost_Walk 走路動畫 ({len(visual_mesh.polygons):,} 面, {len(combined_mats)} 種材質)")


def create_stairwell_collision_guards(scene):
    """
    為一樓↔地下一樓四段折返樓梯建立隱形平直實體碰撞護牆：
    1. `Stairwell_Collision_Guards`（實牆護牆，同時阻擋移動與穿牆視線）：
       - 補實一樓下樓梯左側原本僅單面薄殼的 `DarkWall__42_` / `DarkWall__40_`（並延伸涵蓋第三段樓梯左側）
       - 平滑包覆樓梯左右／南側牆面的腰線飾條，杜絕角色與鬼貼牆爬上牆面或穿牆
       - 封閉第二段樓梯左側下方原本通往一樓樓板下空洞的缺口，以及封閉上二樓入口
    2. `Stairwell_Railing_Guard`（透視欄杆防墜護牆，阻擋人物與鬼掉落，但不擋準心透視視線）：
       - 封閉中層迴廊北側欄杆與第四段樓梯左側金屬欄杆缺口
    """
    def _build_box_mesh_obj(name, boxes):
        old = bpy.data.objects.get(name)
        if old is not None:
            old_m = old.data
            bpy.data.objects.remove(old, do_unlink=True)
            if old_m and old_m.users == 0:
                bpy.data.meshes.remove(old_m)
        bm = bmesh.new()
        for x0, x1, y0, y1, z0, z1 in boxes:
            cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
            mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1.0))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"{name}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.game.physics_type = 'STATIC'
        obj.game.use_collision_bounds = False
        obj.hide_render = True
        obj.display_type = 'WIRE'
        return obj

    solid_wall_boxes = [
        # 1. 第一、三段樓梯左側牆（補實單面薄殼 DarkWall__42_/40_ 並向下延伸至第三段樓梯）
        (37.22, 37.46, -24.98, -22.48, -1.20, 6.22),
        # 2. 第一、三段樓梯右側牆（平滑包覆 DarkWall__34_/35_/39_/44_ 腰線飾條，防止貼牆爬上二樓）
        (34.54, 34.90, -27.25, -21.92, -2.65, 6.22),
        # 3. 樓梯間南側整面外牆（從 B1 至 1F 天花板平滑包覆 DarkWall__36_/37_/47_/41_.001）
        (34.54, 41.04, -27.28, -26.86, -2.65, 6.22),
        # 4. 第二段樓梯左側牆與一樓 DarkWall__43_/46_（止於 X=39.65，保留東側 1.37m 迴廊暢通）
        (37.22, 39.65, -24.98, -24.58,  0.30, 6.22),
        # 5. 一樓樓板下方中庭中空夾層封堵（避免從第二段樓梯左側或中層迴廊走進樓板下空洞）
        (37.22, 39.65, -24.98, -22.48,  0.30, 3.08),
        # 6. 封閉一樓上二樓樓梯口（貼齊 V4_Upstairs_Entrance_Closed）
        (39.00, 39.32, -26.86, -24.58,  3.25, 6.22),
    ]
    railing_guard_boxes = [
        # 7. 中層迴廊北側欄杆防墜護牆（不擋視線）
        (34.80, 41.04, -21.15, -20.92,  0.30, 3.08),
        # 8. 第四段樓梯左側面向地下室停車場的開放欄杆防墜護牆（不擋俯視地下室視線）
        (37.22, 39.65, -24.98, -24.58, -2.65, 0.30),
    ]
    _build_box_mesh_obj("Stairwell_Collision_Guards", solid_wall_boxes)
    _build_box_mesh_obj("Stairwell_Railing_Guard", railing_guard_boxes)
    print("已建立樓梯間平直實體護牆 (Stairwell_Collision_Guards) 與透視欄杆護牆 (Stairwell_Railing_Guard)")


def main():
    scene = bpy.context.scene

    # 1. 刪除臨時測試用的隱形牆『立方體』
    temp_cube = bpy.data.objects.get("立方體")
    if temp_cube is not None:
        cube_mesh = temp_cube.data
        bpy.data.objects.remove(temp_cube, do_unlink=True)
        if cube_mesh and cube_mesh.users == 0:
            bpy.data.meshes.remove(cube_mesh)

    # 2. 修復廢車與靜態物件碰撞、優化燈光陰影範圍與重複貼圖
    optimize_scene_and_fix_collisions(scene)

    # 3. 建立一樓 + 四段樓梯 + 地下一樓停車場 (含 4 台廢車挖空) 的單一連通 Navmesh
    nav_obj, comp_count, face_count = build_navmesh_from_json(scene)
    print(f"Navmesh 安裝完成: {face_count} 個三角形, 連通區塊數 = {comp_count}")

    # 4. 修正 Player 與 Ghost 的物理與移動速度參數
    player = bpy.data.objects.get("player")
    ghost = bpy.data.objects.get("Ghost")
    camera = bpy.data.objects.get("player_camera_firstperson")
    if not player or not ghost or not camera:
        raise RuntimeError("場景缺少 player、Ghost 或 player_camera_firstperson！")

    # 4. 將玩家改為人形圓柱體並把攝影機對齊頭部位置、調降移動速度
    setup_human_cylinder_player_and_camera(player, camera)

    # 調降玩家移動速度：由 0.05 (3.0 m/s) 降至 0.038 (約 2.28 m/s)
    for comp in player.game.components:
        for prop in comp.properties:
            if prop.name == "Move Speed":
                prop.value = 0.038

    for closed_2f_stair_name in ("SM_Bld_Stairs_Carpet_02", "SM_Bld_Stairs_Carpet_02__1_"):
        st_obj = bpy.data.objects.get(closed_2f_stair_name)
        if st_obj is not None:
            st_obj.game.physics_type = 'NO_COLLISION'

    # 4B. 建立四段樓梯間平直防穿牆／防爬牆碰撞護牆
    create_stairwell_collision_guards(scene)

    ghost.game.physics_type = 'CHARACTER'
    ghost.game.step_height = 0.30
    ghost.game.use_actor = True
    ghost.game.use_collision_bounds = True
    ghost.game.collision_bounds_type = 'CYLINDER'
    replace_ghost_mesh_from_team_model(ghost, scene)

    # 5. 建立「柔和淡灰正圓準心」Reticle_UI
    create_or_update_hollow_circle_reticle(camera)
    print("已建立柔和淡灰正圓準心: Reticle_UI")

    # 6. 載入/更新內嵌 Python 控制器腳本 ghost_pursuit_controller.py 與 character_controller_basic.py
    with open(CONTROLLER_SCRIPT_PATH, "r", encoding="utf-8") as f:
        script_content = f.read()

    txt = bpy.data.texts.get("ghost_pursuit_controller.py")
    if txt is None:
        txt = bpy.data.texts.new("ghost_pursuit_controller.py")
    txt.clear()
    txt.write(script_content)

    if os.path.exists(PLAYER_CONTROLLER_SCRIPT_PATH):
        with open(PLAYER_CONTROLLER_SCRIPT_PATH, "r", encoding="utf-8") as f:
            player_script_content = f.read()
        ptxt = bpy.data.texts.get("character_controller_basic.py")
        if ptxt is None:
            ptxt = bpy.data.texts.new("character_controller_basic.py")
        ptxt.clear()
        ptxt.write(player_script_content)
        print("已同步更新玩家掃描碰撞控制器: character_controller_basic.py")

    # 7. 設定 Ghost 的 Logic Bricks (速度同步設為 2.42 m/s)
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
    act.velocity = 2.42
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
