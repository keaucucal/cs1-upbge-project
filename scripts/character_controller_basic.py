# -*- coding: utf-8 -*-
import time
import bge
from mathutils import Vector
from collections import OrderedDict


class ThirdPerson(bge.types.KX_PythonComponent):
    """
    第一／第三人稱玩家移動控制器 (UPBGE 0.50)：
    使用 Bullet `character.walkDirection` 進行連續掃描碰撞移動，避免原本 `applyMovement`
    直接瞬移穿透薄牆（如一樓下樓梯左側單面牆）或踩上牆面腰線飾條爬牆。
    """

    args = OrderedDict([
        ("Move Speed", 0.042),
        ("Turn Speed", 0.04),
    ])

    def start(self, args):
        self.move_speed = args["Move Speed"]
        self.base_move_speed = args["Move Speed"]
        self.turn_speed = args["Turn Speed"]
        self._last_time = time.monotonic()

    def update(self):
        now = time.monotonic()
        dt = max(1.0 / 120.0, min(0.10, now - self._last_time))
        self._last_time = now

        character = bge.constraints.getCharacter(self.object)
        scene = bge.logic.getCurrentScene()
        if 'Delta Round UI' in scene.objects:
            import round_ui
            if not round_ui.is_playing(scene):
                self.object['_player_moving'] = False
                if character is not None:
                    character.walkDirection = Vector((0.0, 0.0, 0.0))
                return
        # 捕獲停用或鏡頭暖機等待期間暫停玩家移動，確保公平開局
        if self.move_speed <= 0.0 or self.object.get("warmup_hold", False):
            self.object['_player_moving'] = False
            if character is not None:
                character.walkDirection = Vector((0.0, 0.0, 0.0))
            return

        keyboard = bge.logic.keyboard
        inputs = keyboard.inputs

        # 換算為與幀率無關的實際每秒公尺數 (Move Speed 0.042 對應 2.52 m/s)，避免低 FPS 時變慢走
        step = (self.move_speed * 60.0) * dt
        move_x = 0.0
        move_y = 0.0

        # W：前進；S：後退
        if inputs[bge.events.WKEY].values[-1]:
            move_y += step
        if inputs[bge.events.SKEY].values[-1]:
            move_y -= step

        # A：向左平移；D：向右平移
        if inputs[bge.events.AKEY].values[-1]:
            move_x -= step
        if inputs[bge.events.DKEY].values[-1]:
            move_x += step

        local_vec = Vector((move_x, move_y, 0.0))
        if local_vec.length > step:
            local_vec = local_vec.normalized() * step
        on_ground = True if character is None else bool(character.onGround)
        self.object['_player_moving'] = bool(local_vec.length > 1e-4 and on_ground)

        if character is not None:
            world_vec = self.object.worldOrientation @ local_vec
            world_vec.z = 0.0
            character.walkDirection = world_vec
        else:
            self.object.applyMovement(local_vec, True)

        if inputs[bge.events.SPACEKEY].activated and character is not None:
            if character.onGround:
                character.jump()
