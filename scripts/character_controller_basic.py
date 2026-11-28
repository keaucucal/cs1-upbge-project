# -*- coding: utf-8 -*-
import math
import time
import bge
from mathutils import Vector
from collections import OrderedDict

WALK_SPEED_MPS = 2.52
SPRINT_SPEED_MPS = 5.00
STAMINA_DRAIN_SECONDS = 3.0
STAMINA_REGEN_DELAY = 0.8
STAMINA_REGEN_SECONDS = 10.0
STAMINA_HUD_IDLE_FADE_DELAY = 0.6
SPRINT_LENS_DELTA = -1.5


class StaminaState:
    """Pure-Python stamina & exhaustion state machine for Ctrl sprinting."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.value = 1.0
        self.exhausted = False
        self.regen_delay = 0.0
        self.sprinting = False
        self.full_idle_time = STAMINA_HUD_IDLE_FADE_DELAY
        self.hud_alpha = 0.0

    def step(self, dt, wants_sprint, is_moving,
             walk_speed=WALK_SPEED_MPS, sprint_speed=SPRINT_SPEED_MPS):
        """Advance stamina by dt seconds and return (sprinting, speed_mps)."""
        if wants_sprint and is_moving and not self.exhausted and self.value > 0.0:
            self.sprinting = True
            self.value = max(0.0, self.value - dt / STAMINA_DRAIN_SECONDS)
            self.regen_delay = STAMINA_REGEN_DELAY
            if self.value <= 1e-6:
                self.value = 0.0
                self.exhausted = True
                self.sprinting = False
        else:
            self.sprinting = False
            rem_dt = dt
            if self.regen_delay > 0.0:
                if self.regen_delay <= rem_dt + 1e-9:
                    rem_dt = max(0.0, rem_dt - self.regen_delay)
                    self.regen_delay = 0.0
                else:
                    self.regen_delay -= rem_dt
                    rem_dt = 0.0
            if rem_dt > 0.0 and self.value < 1.0:
                self.value = min(1.0, self.value + rem_dt / STAMINA_REGEN_SECONDS)
                if self.value >= 1.0:
                    self.value = 1.0
                    self.exhausted = False

        if self.value < 0.999 or self.exhausted or self.sprinting:
            self.full_idle_time = 0.0
            self.hud_alpha = min(1.0, self.hud_alpha + dt * 6.0)
        else:
            self.full_idle_time += dt
            if self.full_idle_time >= STAMINA_HUD_IDLE_FADE_DELAY:
                self.hud_alpha = max(0.0, self.hud_alpha - dt * 2.0)

        speed = sprint_speed if self.sprinting else walk_speed
        return self.sprinting, speed


class ThirdPerson(bge.types.KX_PythonComponent):
    """
    第一／第三人稱玩家移動控制器 (UPBGE 0.50)：
    使用 Bullet `character.walkDirection` 進行連續掃描碰撞移動，並支援體力條與 Ctrl 跑步機制。
    """

    args = OrderedDict([
        ("Move Speed", 0.042),
        ("Turn Speed", 0.04),
    ])

    def start(self, args):
        self.move_speed = args["Move Speed"]
        self.base_move_speed = args["Move Speed"]
        self.sprint_speed = SPRINT_SPEED_MPS
        self.turn_speed = args["Turn Speed"]
        self._last_time = time.monotonic()
        self._base_lens = None
        self.stamina = StaminaState()
        self._sync_stamina_props()

    def _sync_stamina_props(self):
        self.object['stamina'] = self.stamina.value
        self.object['stamina_exhausted'] = self.stamina.exhausted
        self.object['stamina_hud_alpha'] = self.stamina.hud_alpha

    def reset_stamina(self):
        """Reset stamina and cached camera lens for a new round."""
        self.stamina.reset()
        self._base_lens = None
        self.object['_player_moving'] = False
        self.object['_player_sprinting'] = False
        self._sync_stamina_props()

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
                self.object['_player_sprinting'] = False
                if character is not None:
                    character.walkDirection = Vector((0.0, 0.0, 0.0))
                return
        # 捕獲停用或鏡頭暖機等待期間暫停玩家移動，確保公平開局
        if self.move_speed <= 0.0 or self.object.get("warmup_hold", False):
            self.object['_player_moving'] = False
            self.object['_player_sprinting'] = False
            if character is not None:
                character.walkDirection = Vector((0.0, 0.0, 0.0))
            return

        keyboard = bge.logic.keyboard
        inputs = keyboard.inputs

        raw_x = 0.0
        raw_y = 0.0
        if inputs[bge.events.WKEY].values[-1]:
            raw_y += 1.0
        if inputs[bge.events.SKEY].values[-1]:
            raw_y -= 1.0
        if inputs[bge.events.AKEY].values[-1]:
            raw_x -= 1.0
        if inputs[bge.events.DKEY].values[-1]:
            raw_x += 1.0

        lctrl = getattr(bge.events, 'LEFTCTRLKEY', None)
        rctrl = getattr(bge.events, 'RIGHTCTRLKEY', None)
        ctrl_held = bool(
            (lctrl is not None and lctrl in inputs and inputs[lctrl].values[-1])
            or (rctrl is not None and rctrl in inputs and inputs[rctrl].values[-1])
        )
        has_input = (raw_x != 0.0 or raw_y != 0.0)
        sprinting, speed_mps = self.stamina.step(
            dt, ctrl_held, has_input,
            walk_speed=self.move_speed * 60.0,
            sprint_speed=self.sprint_speed,
        )

        step = speed_mps * dt
        local_vec = Vector((raw_x, raw_y, 0.0))
        if local_vec.length > 1e-4:
            local_vec = local_vec.normalized() * step
        on_ground = True if character is None else bool(character.onGround)
        self.object['_player_moving'] = bool(local_vec.length > 1e-4 and on_ground)
        self.object['_player_sprinting'] = bool(sprinting and on_ground)
        self._sync_stamina_props()

        cam = scene.objects.get('player_camera_firstperson')
        if cam is not None:
            if self._base_lens is None:
                self._base_lens = float(cam.lens)
            target_lens = self._base_lens + (SPRINT_LENS_DELTA if (sprinting and on_ground) else 0.0)
            blend = 1.0 - math.exp(-8.0 * dt)
            cam.lens = cam.lens + (target_lens - cam.lens) * blend

        if character is not None:
            world_vec = self.object.worldOrientation @ local_vec
            world_vec.z = 0.0
            character.walkDirection = world_vec
        else:
            self.object.applyMovement(local_vec, True)

        if inputs[bge.events.SPACEKEY].activated and character is not None:
            if character.onGround:
                character.jump()
