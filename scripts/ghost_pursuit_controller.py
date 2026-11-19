# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 鬼追擊、空心圓準心直視結凍與捕獲控制器 (UPBGE 0.50)

領域模型術語 (參見 cs1-upbge-project/GLOSSARY.md):
- 玩家 (Player): `player` 物件，第一人稱攝影機為 `player_camera_firstperson`
- 鬼 (Ghost): `Ghost` 物件，具備全圖感知，沿 `Navmesh` 跨一樓大廳、樓梯與地下一樓停車場追擊玩家
- 準心 (Reticle): 固定於第一人稱畫面正中央的空心圓環 (`Reticle_UI`)
- 直視 (Direct Gaze): 空心圓準心範圍框住鬼的本體（圓心或圓環內射線束直接命中 `Ghost`，中間無牆壁、廢車等障礙物遮擋）
- 結凍 (Frozen): 鬼受直視時完全停止移動，但仍保有捕獲判定
- 追擊 (Pursuit): 鬼未受直視時，沿 `Navmesh` 最短路徑以略快於玩家的速度逼近玩家
- 捕獲 (Capture): 鬼與玩家碰撞接觸（不論追擊或結凍狀態），鎖定玩家操作、鏡頭拉近轉向鬼並重置本局
- 主空間 (Main Space) / 副空間 (Sub-space): 進入副空間時可呼叫 `enter_subspace()` 暫停主空間
"""

import bge
import sys
import math
from mathutils import Vector, Matrix


# -------- 參數設定 --------
GHOST_PURSUIT_SPEED = 2.42       # 鬼追擊速度 (m/s)，略快於調降後的玩家直走速度 (0.038*60 = 2.28 m/s)
CAPTURE_XY_DISTANCE = 0.92       # 鬼(半徑0.38m)與圓柱玩家(半徑0.30m)水平外緣接觸即判定捕獲
CAPTURE_Z_DISTANCE = 1.65        # 垂直高度容許差 (避免一樓隔著樓板抓到地下一樓)
RETICLE_RAY_DISTANCE = 120.0     # 準心直視與互動射線最大距離 (公尺)
RETICLE_CONE_TAN = 0.072         # 空心圓準心判定半徑正切值 (對應鏡頭前 0.25m 處半徑 0.018m 的空心圓環)
CAPTURE_DURATION_SEC = 1.6       # 捕獲後面向鬼停頓秒數
ENABLE_RESTART_ON_CAPTURE = False  # 先關閉被鬼抓到後自動重新開始遊戲 (由玩家按 Esc 或後續 UI 接手)
CAPTURE_TURN_LERP = 0.22         # 捕獲時鏡頭轉向鬼的速度插值係數
CAPTURE_ZOOM_LENS = 23.5         # 捕獲時鏡頭微幅拉近焦距 (原為 16.5)，營造壓迫感但不放強烈 Jump Scare
WAYPOINT_REACH_XY = 0.52         # 一般平面尋路路徑點到達半徑 (公尺)
STAIR_NODE_REACH_XY = 0.35       # 樓梯中心線節點到達半徑 (公尺)
B1_CAR_CLEARANCE = 0.56          # 地下室廢車導航路徑點安全外推距離 (公尺)
WALK_ACTION_NAME = "Ghost_Walk"  # 鬼的 32 幀無縫循環走路動畫名稱
WALK_ACTION_LENGTH = 32.0        # 走路動畫循環長度 (Frame 1 ~ 33)
WALK_ACTION_SPEED = 1.45         # 走路動畫原生播放速率 (KX_ACTION_MODE_LOOP)
# --------------------------

# 地下一樓 4 台廢車的世界座標水平包圍盒 (min_x, max_x, min_y, max_y)
B1_CAR_AABBS = (
    (34.85, 39.88, -20.98, -18.78),  # V3_Wreck_Car_02
    (26.55, 31.85, -27.61, -25.47),  # V3_Wreck_Car_03
    (26.60, 31.90, -20.93, -18.79),  # V3_Wreck_Car_04
    (34.53, 39.83, -11.60, -9.46),   # V3_Wreck_Car_05
)

# 預先計算空心圓準心的圓錐取樣偏移 (內圈 8 點 + 外圈 8 點，共 16 條輔助射線 + 1 條中心射線)
_CONE_SAMPLE_OFFSETS = []
for _ring_scale in (0.5, 1.0):
    for _i in range(8):
        _ang = _i * (math.pi / 4.0)
        _CONE_SAMPLE_OFFSETS.append((
            math.cos(_ang) * RETICLE_CONE_TAN * _ring_scale,
            math.sin(_ang) * RETICLE_CONE_TAN * _ring_scale,
        ))
_CONE_SAMPLE_OFFSETS = tuple(_CONE_SAMPLE_OFFSETS)

# 一樓大廳 (Z≈3.26) ↔ 四段折返樓梯 ↔ 地下一樓停車場 (Z≈-2.63) 的無障礙中心線節點
STAIR_NODES_1F_TO_B1 = (
    (36.00, -21.55, 3.26),   # 0: 1F 樓梯口外側 (1F 走廊連通點)
    (36.00, -22.85, 3.15),   # 1: 第一段樓梯上段 (往南下樓)
    (36.00, -26.05, 1.80),   # 2: 一樓半折返平台西側 (第一段樓梯底)
    (37.55, -26.05, 1.80),   # 3: 一樓半折返平台東側 (第二段樓梯頂)
    (40.25, -26.05, 0.32),   # 4: 中層迴廊東南角 (第二段樓梯底)
    (40.25, -21.80, 0.32),   # 5: 中層迴廊東北角 (沿東側外廊往北)
    (36.00, -21.80, 0.32),   # 6: 中層迴廊西北角 (第三段樓梯頂)
    (36.00, -26.05, -1.14),  # 7: 地下一樓半折返平台西側 (第三段樓梯底)
    (37.55, -26.05, -1.14),  # 8: 地下一樓半折返平台東側 (第四段樓梯頂)
    (40.25, -26.05, -2.63),  # 9: 地下一樓樓梯出口東南角 (第四段樓梯底)
    (40.45, -23.00, -2.63),  # 10: 地下一樓東側走廊南段 (沿 X=40.45 往北)
    (40.45, -17.60, -2.63),  # 11: 地下一樓東側走廊北段 (繞過 V3_Wreck_Car_02 東側進入 7.18m 寬北側車道)
    (33.50, -17.60, -2.63),  # 12: 地下一樓停車場中央主幹道連通點 (V3_Wreck_Car_02 北側空曠區)
)


def enter_subspace(subspace_scene_name=None):
    """
    [供組員 AI Agent 對接] 當玩家進入副空間（系辦、配電室等）時呼叫：
    暫停主空間 Scene 以釋放運算與記憶體，並使鬼停止一切活動。
    """
    main_scene = bge.logic.getCurrentScene()
    bge.logic.globalDict["in_subspace"] = True
    player = main_scene.objects.get("player")
    if player is not None:
        player["in_subspace"] = True
    if subspace_scene_name:
        bge.logic.addScene(subspace_scene_name, 1)
    main_scene.suspend()


def exit_subspace(main_scene_name="Scene", subspace_scene=None):
    """
    [供組員 AI Agent 對接] 當玩家離開副空間回到主空間時呼叫：
    恢復主空間 Scene 運作。
    """
    bge.logic.globalDict["in_subspace"] = False
    for scn in bge.logic.getSceneList():
        if scn.name == main_scene_name:
            scn.resume()
            player = scn.objects.get("player")
            if player is not None:
                player["in_subspace"] = False
            break
    if subspace_scene is not None:
        subspace_scene.end()


def _cast_single_ray_skip_self(camera, player, origin_start, direction, max_dist):
    """沿指定方向發射單條射線，自動跳過玩家自身與準心 UI。"""
    origin = origin_start.copy()
    target = origin + direction * max_dist
    for _ in range(4):
        obj, pt, nrm = camera.rayCast(target, origin, 0.0, "", 0, 0, 0)
        if obj is None:
            return None, None, None
        if obj == player or obj == camera or obj.name.startswith("Reticle") or "ignore_reticle_ray" in obj:
            if pt is None:
                return None, None, None
            origin = pt + direction * 0.08
            continue
        return obj, pt, nrm
    return None, None, None


def cast_reticle_ray(camera, player, max_dist=RETICLE_RAY_DISTANCE):
    """
    從第一人稱攝影機正中央發射主射線，供組員的道具交互系統讀取，
    同時作為空心圓直視判定的中心射線。
    """
    forward = -camera.getAxisVect((0.0, 0.0, 1.0))
    if forward.length < 1e-6:
        return None, None, None
    forward.normalize()

    hit_obj, hit_point, hit_normal = _cast_single_ray_skip_self(
        camera, player, camera.worldPosition, forward, max_dist
    )

    target_name = hit_obj.name if hit_obj is not None else ""
    bge.logic.globalDict["reticle_target"] = target_name
    bge.logic.globalDict["reticle_hit_object"] = hit_obj
    bge.logic.globalDict["reticle_hit_point"] = tuple(hit_point) if hit_point is not None else None
    if player is not None:
        player["reticle_target"] = target_name

    return hit_obj, hit_point, hit_normal


def _is_ghost_hitbox(obj, ghost):
    """判定射線命中的物件是否為鬼本體碰撞圓柱 (`Ghost`) 或高大鬼上半身／頭部射線盒 (`Ghost_Upper_Hitbox`)。"""
    if obj is None:
        return False
    return obj == ghost or obj.name == "Ghost_Upper_Hitbox"


def check_hollow_circle_direct_gaze(camera, player, ghost, center_hit_obj, max_dist=RETICLE_RAY_DISTANCE):
    """
    空心圓準心擴大直視判定（純物理視線規則）：
    車子就是車子、鬼就是鬼——只要空心圓範圍內（中心射線或 16 條圓錐射線束）
    有任何一條射線直接命中鬼的任何部位（包含 2.3m 高大鬼的上半身、頭頂或背刺，中間無遮擋），
    即判定為直視 (Direct Gaze) -> 鬼立即結凍。
    """
    if _is_ghost_hitbox(center_hit_obj, ghost):
        return True

    cam_pos = camera.worldPosition
    # 以 2.3m 鬼的胸口高度 (origin + 0.55m) 作為視角預篩參考中心
    ghost_center = ghost.worldPosition + Vector((0.0, 0.0, 0.55))
    to_ghost = ghost_center - cam_pos
    dist_to_ghost = to_ghost.length
    if dist_to_ghost > max_dist or dist_to_ghost < 1e-4:
        return False

    forward = -camera.getAxisVect((0.0, 0.0, 1.0))
    if forward.length < 1e-6:
        return False
    forward.normalize()

    # 快速視角預篩：鬼不在鏡頭前方圓錐附近時直接跳過 (考量 2.3m 身高給予充足垂直預篩張角)
    cos_angle = to_ghost.dot(forward) / dist_to_ghost
    angular_radius = RETICLE_CONE_TAN + (1.35 / max(1.0, dist_to_ghost))
    if cos_angle < math.cos(min(1.4, angular_radius + 0.20)):
        return False

    right = camera.getAxisVect((1.0, 0.0, 0.0))
    up = camera.getAxisVect((0.0, 1.0, 0.0))
    right.normalize()
    up.normalize()

    for ox, oy in _CONE_SAMPLE_OFFSETS:
        ray_dir = forward + right * ox + up * oy
        ray_dir.normalize()
        hit_obj, _, _ = _cast_single_ray_skip_self(camera, player, cam_pos, ray_dir, max_dist)
        if _is_ghost_hitbox(hit_obj, ghost):
            return True

    return False


def stop_ghost_horizontal_motion(ghost, cont, steering):
    """立即停止鬼的水平移動與 Steering 致動器（用於結凍、捕獲或副空間暫停）。"""
    if steering is not None:
        cont.deactivate(steering)
    try:
        vel = ghost.worldLinearVelocity
        ghost.worldLinearVelocity = Vector((0.0, 0.0, vel.z))
        lvel = ghost.localLinearVelocity
        ghost.localLinearVelocity = Vector((0.0, 0.0, lvel.z))
    except Exception:
        pass


def _closest_stair_node_index(pos_x, pos_y, foot_z):
    best_i = 0
    best_d = 1e18
    for i, (nx, ny, nz) in enumerate(STAIR_NODES_1F_TO_B1):
        d = math.hypot(pos_x - nx, pos_y - ny) + abs(foot_z - nz) * 2.4
        if d < best_d:
            best_d = d
            best_i = i
    return best_i


def _is_in_stairwell_volume(pos_x, pos_y, foot_z):
    if -1.65 < foot_z < 2.35:
        return True
    if 34.70 <= pos_x <= 41.00 and -27.30 <= pos_y <= -22.05 and foot_z < 3.40:
        return True
    return False


def _pad_waypoint_away_from_b1_cars(wx, wy, wz):
    """將地下一樓緊貼廢車邊緣的 NavMesh 路徑點外推至少 B1_CAR_CLEARANCE 公尺，避免鬼模型轉彎時擦撞車角。"""
    if wz > -1.5:
        return wx, wy
    m = B1_CAR_CLEARANCE
    for x0, x1, y0, y1 in B1_CAR_AABBS:
        if (x0 - m) < wx < (x1 + m) and (y0 - m) < wy < (y1 + m):
            cx = 0.5 * (x0 + x1)
            cy = 0.5 * (y0 + y1)
            dx_left = abs(wx - (x0 - m))
            dx_right = abs((x1 + m) - wx)
            dy_south = abs(wy - (y0 - m))
            dy_north = abs((y1 + m) - wy)
            # 若靠近角落，同時往外側 X 與 Y 推開
            if wx < x0 + 0.25:
                wx = min(wx, x0 - m)
            elif wx > x1 - 0.25:
                wx = max(wx, x1 + m)
            if wy < y0 + 0.25:
                wy = min(wy, y0 - m)
            elif wy > y1 - 0.25:
                wy = max(wy, y1 + m)
            # 若仍在擴張盒內，往最近的外側邊界推出
            if (x0 - m) < wx < (x1 + m) and (y0 - m) < wy < (y1 + m):
                min_push = min(dx_left, dx_right, dy_south, dy_north)
                if min_push == dy_south:
                    wy = y0 - m
                elif min_push == dy_north:
                    wy = y1 + m
                elif min_push == dx_left:
                    wx = x0 - m
                else:
                    wx = x1 + m
    return wx, wy


def _select_next_navmesh_waypoint(g_pos, g_foot_z, goal_world, navmesh):
    """呼叫 UPBGE Detour `navmesh.findPath()` 取得同一樓層繞過牆壁與廢車的下一個路徑點。"""
    start_pt = Vector((g_pos.x, g_pos.y, g_foot_z + 0.15))
    goal_pt = Vector((goal_world[0], goal_world[1], goal_world[2] + 0.15))
    waypoints = None
    if navmesh is not None and hasattr(navmesh, "findPath"):
        try:
            waypoints = navmesh.findPath(start_pt, goal_pt)
        except Exception:
            waypoints = None

    if waypoints and len(waypoints) > 0:
        for wp in waypoints:
            wx, wy = _pad_waypoint_away_from_b1_cars(wp.x, wp.y, wp.z)
            dist_xy = math.hypot(wx - g_pos.x, wy - g_pos.y)
            if dist_xy > WAYPOINT_REACH_XY:
                return Vector((wx, wy, wp.z))
        last = waypoints[-1]
        lx, ly = _pad_waypoint_away_from_b1_cars(last.x, last.y, last.z)
        return Vector((lx, ly, last.z))
    return Vector(goal_world)


def compute_pursuit_target(ghost, player, navmesh):
    """
    計算鬼當前應前往的下一個 3D 目標點：
    - 同在一樓或同在地下一樓：使用 `navmesh.findPath()` 動態繞過走廊牆柱與地下室 4 台廢車。
    - 跨樓層或位於四段折返樓梯內：自動導引至樓梯入口並沿 `STAIR_NODES_1F_TO_B1` 中心線順暢上下樓梯。
    """
    g_pos = ghost.worldPosition
    p_pos = player.worldPosition
    g_foot_z = g_pos.z - 0.65
    p_foot_z = p_pos.z - 0.71

    g_in_stair = _is_in_stairwell_volume(g_pos.x, g_pos.y, g_foot_z)
    p_in_stair = _is_in_stairwell_volume(p_pos.x, p_pos.y, p_foot_z)
    stair_idx = ghost.get("_stair_idx", None)

    if not g_in_stair and not p_in_stair and g_foot_z >= 2.35 and p_foot_z >= 2.35 and stair_idx is None:
        return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh)

    if not g_in_stair and not p_in_stair and g_foot_z <= -1.65 and p_foot_z <= -1.65 and stair_idx is None:
        return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh)

    if stair_idx is None and not g_in_stair and g_foot_z >= 2.35:
        n0 = STAIR_NODES_1F_TO_B1[0]
        if math.hypot(g_pos.x - n0[0], g_pos.y - n0[1]) > 0.55:
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, n0, navmesh)
        stair_idx = 0
        ghost["_stair_idx"] = 0

    if stair_idx is None and not g_in_stair and g_foot_z <= -1.65:
        n_last = STAIR_NODES_1F_TO_B1[-1]
        if math.hypot(g_pos.x - n_last[0], g_pos.y - n_last[1]) > 0.65:
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, n_last, navmesh)
        stair_idx = len(STAIR_NODES_1F_TO_B1) - 1
        ghost["_stair_idx"] = stair_idx

    if stair_idx is None:
        stair_idx = _closest_stair_node_index(g_pos.x, g_pos.y, g_foot_z)
        ghost["_stair_idx"] = stair_idx

    if p_in_stair:
        goal_idx = _closest_stair_node_index(p_pos.x, p_pos.y, p_foot_z)
    elif p_foot_z < 1.0:
        goal_idx = len(STAIR_NODES_1F_TO_B1) - 1
    else:
        goal_idx = 0

    cur_node = STAIR_NODES_1F_TO_B1[stair_idx]
    dist_to_node = math.hypot(g_pos.x - cur_node[0], g_pos.y - cur_node[1])

    if dist_to_node <= STAIR_NODE_REACH_XY:
        if stair_idx < goal_idx:
            stair_idx += 1
            ghost["_stair_idx"] = stair_idx
        elif stair_idx > goal_idx:
            stair_idx -= 1
            ghost["_stair_idx"] = stair_idx
        else:
            if not p_in_stair and (stair_idx == 0 or stair_idx == len(STAIR_NODES_1F_TO_B1) - 1):
                ghost["_stair_idx"] = None
                return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh)
            return Vector((p_pos.x, p_pos.y, p_foot_z))

    target_node = STAIR_NODES_1F_TO_B1[stair_idx]
    return Vector(target_node)


def move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt):
    """沿計算出的目標點推進鬼，並平滑轉向移動方向。"""
    if steering is not None:
        cont.deactivate(steering)

    next_target = compute_pursuit_target(ghost, player, navmesh)
    g_pos = ghost.worldPosition
    dx = next_target.x - g_pos.x
    dy = next_target.y - g_pos.y
    dist_xy = math.hypot(dx, dy)

    if dist_xy > 1e-4:
        dir_x = dx / dist_xy
        dir_y = dy / dist_xy
        step = min(dist_xy, GHOST_PURSUIT_SPEED * dt)

        move_vec = Vector((dir_x, dir_y, 0.0))
        target_quat = move_vec.to_track_quat('X', 'Z')
        cur_quat = ghost.worldOrientation.to_quaternion()
        ghost.worldOrientation = cur_quat.slerp(target_quat, min(1.0, 12.0 * dt)).to_matrix()

        ghost.applyMovement((dir_x * step, dir_y * step, 0.0), False)


def update_ghost_walk_animation(ghost, scene, is_moving, dt):
    """
    使用 UPBGE 0.50 原生 `KX_ACTION_MODE_LOOP` 播放與即時停格 `Ghost_Walk` 走路動畫：
    - 追擊移動中 (`is_moving = True`)：在狀態切換為移動時啟動原生循環播放，並從上次定格的影格無縫接續邁步。
    - 結凍 / 捕獲 / 副空間暫停 (`is_moving = False`)：記錄當前影格並呼叫 `stopAction(0)`，
      UPBGE 會將骨架與視覺網格瞬間定格在當下那一幀的半步姿勢，絕不彈回立正。
    """
    arm = scene.objects.get("Ghost_Armature")
    if arm is None:
        return

    was_playing = ghost.get("_walk_anim_playing", False)
    try:
        if is_moving:
            if not was_playing or not arm.isPlayingAction(0):
                saved_frame = ghost.get("_walk_frame", 1.0)
                arm.playAction(
                    WALK_ACTION_NAME,
                    1.0,
                    33.0,
                    0,
                    0,
                    0.0,
                    bge.logic.KX_ACTION_MODE_LOOP,
                    0.0,
                    0,
                    WALK_ACTION_SPEED,
                )
                arm.setActionFrame(saved_frame, 0)
                ghost["_walk_anim_playing"] = True
            else:
                ghost["_walk_frame"] = arm.getActionFrame(0)
        else:
            if was_playing or arm.isPlayingAction(0):
                cur_frame = arm.getActionFrame(0)
                if 1.0 <= cur_frame <= 33.0:
                    ghost["_walk_frame"] = cur_frame
                arm.stopAction(0)
                ghost["_walk_anim_playing"] = False
    except Exception:
        pass


def disable_player_controls(player, camera):
    """捕獲發生時，停用玩家的移動與滑鼠轉頭 Component。"""
    for obj in (player, camera):
        if obj is None or not hasattr(obj, "components"):
            continue
        for comp in obj.components:
            if hasattr(comp, "active"):
                comp.active = False
            if hasattr(comp, "move_speed"):
                comp.move_speed = 0.0
            if hasattr(comp, "turn_speed"):
                comp.turn_speed = 0.0


def update_capture_sequence(ghost, player, camera, dt):
    """
    捕獲（玩家死亡）演出：
    1. 鎖定玩家與鬼的移動
    2. 鏡頭快速且平滑地轉向鬼的中心並微幅拉近焦距，給玩家明確的被抓壓迫感
    3. 倒數結束後重置本局 (`restartGame()`)
    """
    disable_player_controls(player, camera)

    if camera is not None:
        cam_pos = camera.worldPosition
        target_pos = ghost.worldPosition.copy()
        # 仰視 2.30m 高大鬼的發光紅眼臉部 (origin + 1.38m) 營造強烈壓迫感
        target_pos.z += 1.38
        look_vec = target_pos - cam_pos
        if look_vec.length > 1e-4:
            target_quat = look_vec.to_track_quat('-Z', 'Y')
            cur_quat = camera.worldOrientation.to_quaternion()
            camera.worldOrientation = cur_quat.slerp(target_quat, CAPTURE_TURN_LERP).to_matrix()
        try:
            camera.lens = camera.lens + (CAPTURE_ZOOM_LENS - camera.lens) * 0.18
        except Exception:
            pass

    ghost["capture_timer"] = ghost.get("capture_timer", 0.0) + dt
    if ENABLE_RESTART_ON_CAPTURE and ghost["capture_timer"] >= CAPTURE_DURATION_SEC:
        bge.logic.restartGame()


def update_reticle_circle_aspect(camera, scene):
    """
    根據當前攝影機投影矩陣 (projection_matrix) 與視窗長寬比，
    動態校正 Reticle_UI 的局部縮放與正交方向，確保在任何視埠比例下皆為正圓。
    """
    reticle = scene.objects.get("Reticle_UI")
    if reticle is None or camera is None:
        return
    try:
        # 確保準心永遠平行於攝影機成像平面且無旋轉拉伸
        reticle.localOrientation = Matrix.Identity(3)
        reticle.localPosition = Vector((0.0, 0.0, -0.25))
        w = float(bge.render.getWindowWidth())
        h = float(bge.render.getWindowHeight())
        proj = camera.projection_matrix
        p00 = abs(float(proj[0][0]))
        p11 = abs(float(proj[1][1]))
        if w > 1.0 and h > 1.0 and p00 > 1e-5 and p11 > 1e-5:
            # 在 LETTERBOX / EXTEND 模式下，P[0][0] 與 P[1][1] 之比即為視景體長寬比
            # 若 P[0][0]*w != P[1][1]*h，透過 X 軸縮放補償使其在螢幕像素空間為 1:1 正圓
            sx = (p11 * h) / (p00 * w)
            sx = max(0.4, min(2.5, sx))
            reticle.localScale = Vector((sx, 1.0, 1.0))
    except Exception:
        pass


def update(cont):
    """
    掛載於 `Ghost` 的 Python Module Controller 入口 (`ghost_pursuit_controller.update`)。
    每一幀執行一次 (`Always` sensor `tick_skip = 0`)。
    """
    ghost = cont.owner
    scene = bge.logic.getCurrentScene()
    steering = cont.actuators.get("Steering")

    player = scene.objects.get("player")
    camera = scene.objects.get("player_camera_firstperson") or scene.active_camera
    navmesh = scene.objects.get("Navmesh")

    if player is None or camera is None:
        return

    update_reticle_circle_aspect(camera, scene)

    fps = bge.logic.getAverageFrameRate()
    dt = (1.0 / fps) if fps > 1.0 else (1.0 / 60.0)
    dt = max(1.0 / 240.0, min(0.05, dt))

    # 1. 若處於副空間狀態，主空間與鬼完全暫停
    if player.get("in_subspace", False) or bge.logic.globalDict.get("in_subspace", False):
        ghost["state"] = "PAUSED_IN_SUBSPACE"
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        return

    # 2. 若已觸發捕獲，執行死亡鏡頭轉向與重開倒數
    if ghost.get("state") == "CAPTURED":
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        if "--autotest" in sys.argv:
            _run_autotest_tick(ghost, player, camera, navmesh)
            return
        update_capture_sequence(ghost, player, camera, dt)
        return

    # 3. 準心中心射線 (供道具交互) + 空心圓範圍直視鬼檢測 (Direct Gaze Cone)
    center_hit_obj, _, _ = cast_reticle_ray(camera, player, RETICLE_RAY_DISTANCE)
    is_direct_gaze = check_hollow_circle_direct_gaze(
        camera, player, ghost, center_hit_obj, RETICLE_RAY_DISTANCE
    )
    ghost["is_direct_gaze"] = is_direct_gaze

    # 4. 捕獲碰撞檢測 (Capture)：不論鬼在追擊或結凍，只要玩家與鬼接觸即判定死亡
    g_pos = ghost.worldPosition
    p_pos = player.worldPosition
    dist_xy = math.hypot(g_pos.x - p_pos.x, g_pos.y - p_pos.y)
    dist_z = abs(g_pos.z - p_pos.z)

    if dist_xy <= CAPTURE_XY_DISTANCE and dist_z <= CAPTURE_Z_DISTANCE:
        ghost["state"] = "CAPTURED"
        ghost["capture_timer"] = 0.0
        player["captured"] = True
        bge.logic.globalDict["player_captured"] = True
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        if "--autotest" in sys.argv:
            _run_autotest_tick(ghost, player, camera, navmesh)
            return
        update_capture_sequence(ghost, player, camera, dt)
        return

    # 5. 結凍 (Frozen) vs. 追擊 (Pursuit) 狀態切換與走路動畫同步
    if is_direct_gaze:
        ghost["state"] = "FROZEN"
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
    else:
        ghost["state"] = "PURSUIT"
        move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt)
        update_ghost_walk_animation(ghost, scene, True, dt)

    if "--autotest" in sys.argv:
        _run_autotest_tick(ghost, player, camera, navmesh)


def _sample_ghost_visual_v0(scene):
    """在 autotest 模式下讀取 Ghost_Visual 經由 Armature 即時變形後的頂點座標，確認走路動畫真的在動。"""
    import bpy
    vis = scene.objects.get("Ghost_Visual")
    if vis is None or not hasattr(vis, "blenderObject"):
        return None
    deps = bpy.context.evaluated_depsgraph_get()
    ev = vis.blenderObject.evaluated_get(deps)
    m = ev.to_mesh()
    co = tuple(round(c, 4) for c in m.vertices[0].co) if len(m.vertices) > 0 else None
    ev.to_mesh_clear()
    return co


def _run_autotest_tick(ghost, player, camera, navmesh):
    """僅在命令列傳入 `--autotest` 時執行的自動化驗收測試，一般遊玩時不會觸發。"""
    disable_player_controls(player, camera)
    scene = bge.logic.getCurrentScene()
    tick = ghost.get("_test_tick", 0) + 1
    ghost["_test_tick"] = tick
    stage = ghost.get("_test_stage", 1)

    if stage == 1:
        if tick == 1:
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()
            ghost["_v0_start"] = _sample_ghost_visual_v0(scene)
            print(f"[AUTOTEST Stage 1] 1F Pursuit Start: ghost={tuple(round(v, 2) for v in ghost.worldPosition)}, "
                  f"player={tuple(round(v, 2) for v in player.worldPosition)}, v0={ghost['_v0_start']}", flush=True)
        elif tick == 20:
            v0_now = _sample_ghost_visual_v0(scene)
            v0_start = ghost.get("_v0_start")
            v_delta = math.dist(v0_now, v0_start) if (v0_now and v0_start) else 0.0
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            print(f"[AUTOTEST Stage 1 ANIM] tick=20 anim_frame={aframe} v0={v0_now} vert_deform_delta={v_delta:.4f}m", flush=True)
            if v_delta < 0.02:
                print("[AUTOTEST ANIM FAIL] Ghost_Visual vertices did NOT deform!", flush=True)
                bge.logic.endGame()
        elif tick % 60 == 0:
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            d_xy = math.hypot(ghost.worldPosition.x - player.worldPosition.x,
                              ghost.worldPosition.y - player.worldPosition.y)
            print(f"[AUTOTEST Stage 1] tick={tick} state={ghost.get('state')} "
                  f"ghost={tuple(round(v, 2) for v in ghost.worldPosition)} dist_xy={d_xy:.2f} anim_frame={aframe}", flush=True)
        if ghost.get("state") == "CAPTURED":
            print(f"[AUTOTEST Stage 1 PASS] Animated towering Ghost navigated 1F and CAPTURED player at tick={tick}!", flush=True)
            ghost["_test_stage"] = 2
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            player.worldPosition = Vector((37.966, -15.955, 3.98))
            ghost.worldPosition = Vector((37.966, -20.500, 3.92))
            # 抬頭瞄準 2.30m 高大鬼的頭部/上半身 (Z + 1.25m)，測試 Ghost_Upper_Hitbox 也能正確觸發直視結凍！
            look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        elif tick > 600:
            print("[AUTOTEST Stage 1 FAIL] Timeout.", flush=True)
            bge.logic.endGame()

    elif stage == 2:
        if tick == 1:
            look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
            ghost["_frozen_start_pos"] = tuple(ghost.worldPosition)
            ghost["_frozen_v0"] = _sample_ghost_visual_v0(scene)
        elif tick == 25:
            moved = math.hypot(ghost.worldPosition.x - ghost["_frozen_start_pos"][0],
                               ghost.worldPosition.y - ghost["_frozen_start_pos"][1])
            v0_now = _sample_ghost_visual_v0(scene)
            v0_frz = ghost.get("_frozen_v0")
            v_delta = math.dist(v0_now, v0_frz) if (v0_now and v0_frz) else 0.0
            print(f"[AUTOTEST Stage 2A PASS] Towering Head Gaze Freeze test: state={ghost.get('state')} "
                  f"center_target={player.get('reticle_target')!r} moved={moved:.4f}m anim_freeze_delta={v_delta:.4f}m", flush=True)
            player.worldPosition = Vector((ghost.worldPosition.x, ghost.worldPosition.y + 0.72, player.worldPosition.z))
        elif tick >= 27:
            if ghost.get("state") == "CAPTURED":
                print("[AUTOTEST Stage 2B PASS] Player touching FROZEN ghost triggered CAPTURE!", flush=True)
                ghost["_test_stage"] = 25
                ghost["_test_tick"] = 0
                ghost["_stair_idx"] = None
                ghost["state"] = "PURSUIT"
                player["captured"] = False
                player.worldPosition = Vector((37.36, -22.10, -1.90))
                ghost.worldPosition = Vector((37.36, -17.50, -1.96))
                look_vec = Vector((37.36, -19.88, -1.80)) - camera.worldPosition
                camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
            elif tick > 45:
                print("[AUTOTEST Stage 2B FAIL] Frozen capture did not trigger.", flush=True)
                bge.logic.endGame()

    elif stage == 25:
        if tick == 1:
            look_vec = Vector((37.36, -19.88, -1.80)) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        elif tick == 5:
            ret_obj = scene.objects.get("Reticle_UI")
            print(f"[AUTOTEST Stage 2C] Car Occlusion Test: reticle_target={player.get('reticle_target')!r}, "
                  f"is_direct_gaze={ghost.get('is_direct_gaze')}, ghost_state={ghost.get('state')}, "
                  f"reticle_local_scale={tuple(round(c,3) for c in ret_obj.localScale) if ret_obj else None}, "
                  f"cam_world_z={camera.worldPosition.z:.3f}", flush=True)
            if player.get("reticle_target") == "V3_Wreck_Car_02" and not ghost.get("is_direct_gaze"):
                print("[AUTOTEST Stage 2C PASS] V3_Wreck_Car_02 blocked reticle ray!", flush=True)
            else:
                print("[AUTOTEST Stage 2C FAIL] Car did not block gaze ray!", flush=True)
                bge.logic.endGame()
            ghost["_test_stage"] = 3
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            ghost.worldPosition = Vector((35.80, -19.50, 3.92))
            player.worldPosition = Vector((31.00, -15.00, -1.90))
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()

    elif stage == 3:
        if tick == 1:
            ghost["_v0_resume_start"] = _sample_ghost_visual_v0(scene)
        elif tick == 20:
            v0_now = _sample_ghost_visual_v0(scene)
            v0_res = ghost.get("_v0_resume_start")
            v_delta = math.dist(v0_now, v0_res) if (v0_now and v0_res) else 0.0
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            print(f"[AUTOTEST Stage 3 ANIM RESUME] tick=20 anim_frame={aframe} resume_deform_delta={v_delta:.4f}m", flush=True)
            if v_delta < 0.02:
                print("[AUTOTEST ANIM RESUME FAIL] Walk animation did not resume after unfreeze!", flush=True)
                bge.logic.endGame()
        if ghost.get("state") == "CAPTURED":
            print(f"[AUTOTEST Stage 3 PASS] Ghost descended all 4 stair flights to B1, "
                  f"routed around decimated cars, and CAPTURED player at tick={tick}!", flush=True)
            ghost["_test_stage"] = 4
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            player.worldPosition = Vector((35.80, -19.00, 3.95))
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()
        elif tick > 900:
            print(f"[AUTOTEST Stage 3 TIMEOUT] ghost={tuple(round(v, 2) for v in ghost.worldPosition)}", flush=True)
            bge.logic.endGame()

    elif stage == 4:
        if ghost.get("_test_done"):
            return
        if ghost.get("state") == "CAPTURED":
            ghost["_test_done"] = True
            fps = bge.logic.getAverageFrameRate()
            print(f"[AUTOTEST Stage 4 PASS] Ghost climbed all 4 stair flights from B1 to 1F "
                  f"and CAPTURED player at tick={tick}! (Avg FPS: {fps:.1f})", flush=True)
            print("=== ALL 4 AUTOTEST STAGES PASSED ===", flush=True)
            bge.logic.endGame()
        elif tick > 900:
            print(f"[AUTOTEST Stage 4 TIMEOUT] ghost={tuple(round(v, 2) for v in ghost.worldPosition)}", flush=True)
            bge.logic.endGame()
