"""UPBGE adapter for the single round interface and line-of-sight E interactions."""
import bge
import math
import mathutils
import minimap
from escape_flow import EscapeRound, ITEM_REGISTRY

Euler = mathutils.Euler
Vector = getattr(mathutils, 'Vector', lambda xyz=(0, 0, 0): xyz)

_round = None
_scene = None
_prompt = ''
_toast_text = ''
_toast_until = 0.0
_font = None
_initial_world = None
_grace_until = 0.0
_pause_started = None
_highlights = None
_active_highlight = None
_scene_cache = None
_handheld_objs = None
_handheld_light = None
_active_handheld = None
_equip_timer = 0.0
_bob_phase = 0.0
_last_update_t = None

GLOW_READY = (1.0, 0.90, 0.42, 1.0)
GLOW_LOCKED = (1.0, 0.16, 0.12, 1.0)


def _get_handheld(scene):
    global _handheld_objs, _handheld_light
    if _handheld_objs is not None and _scene is scene:
        return _handheld_objs, _handheld_light
    objs = {}
    light = None
    for obj in scene.objects:
        item_id = obj.get('escape_handheld_item')
        if item_id:
            raw_base = obj.get('handheld_base_pos', '')
            if raw_base:
                parts = [float(v) for v in raw_base.split(',')]
                base_pos = Vector((parts[0], parts[1], parts[2]))
            else:
                base_pos = obj.localPosition.copy()
            objs[item_id] = (obj, base_pos)
            obj.setVisible(False, True)
            obj['_hh_vis'] = False
            obj['_hh_pos'] = None
        elif obj.get('escape_handheld_light'):
            light = obj
            light.setVisible(False, True)
            light['_hh_vis'] = False
            try:
                light.energy = 0.0
            except Exception:
                pass
    _handheld_objs = objs
    _handheld_light = light
    return objs, light


def sync_handheld(scene, visible, dt=0.0):
    """Show only the currently held 3D item in bottom-right view with subtle bob & switch animation."""
    global _active_handheld, _equip_timer, _bob_phase
    objs, light = _get_handheld(scene)
    selected = get_round().view().selected_item if (_round is not None and visible) else None
    if selected != _active_handheld:
        _active_handheld = selected
        if selected is not None:
            _equip_timer = 0.18
    if _equip_timer > 0.0 and dt > 0.0:
        _equip_timer = max(0.0, _equip_timer - dt)

    player = scene.objects.get('player')
    moving = bool(player.get('_player_moving', False)) if player is not None else False
    sprinting = bool(player.get('_player_sprinting', False)) if player is not None else False
    if visible and selected is not None and moving and dt > 0.0:
        _bob_phase += dt * (11.5 if sprinting else 7.2)
    elif not moving:
        _bob_phase = 0.0

    equip_drop = ((_equip_timer / 0.18) ** 2) * 0.12 if _equip_timer > 0.0 else 0.0
    bob_x = math.cos(_bob_phase) * (0.008 if sprinting else 0.0045) if (moving and visible) else 0.0
    bob_y = abs(math.sin(_bob_phase)) * (0.010 if sprinting else 0.0055) if (moving and visible) else 0.0

    for item_id, (obj, base_pos) in objs.items():
        show = bool(visible and selected == item_id)
        if obj.get('_hh_vis') != show:
            obj.setVisible(show, True)
            obj['_hh_vis'] = show
        if show:
            target_pos = (base_pos.x + bob_x, base_pos.y + bob_y - equip_drop, base_pos.z)
            if obj.get('_hh_pos') != target_pos:
                obj.localPosition = Vector(target_pos)
                obj['_hh_pos'] = target_pos

    if light is not None:
        show_light = bool(visible and selected is not None)
        if light.get('_hh_vis') != show_light:
            light.setVisible(show_light, True)
            light['_hh_vis'] = show_light
            try:
                light.energy = 0.6 if show_light else 0.0
            except Exception:
                pass


def _get_scene_cache(scene):
    global _scene_cache
    if _scene_cache is not None and _scene is scene:
        return _scene_cache
    return _build_scene_cache(scene)


def _build_scene_cache(scene):
    global _scene_cache
    cache = {
        'room_members': {},
        'hitboxes': [],
        'highlights': [],
        'fuse_inserted': [],
        'lab_barrier': [],
        'power_indicator': [],
        'pickups': [],
    }
    for obj in scene.objects:
        if obj.get('escape_highlight_target'):
            cache['highlights'].append(obj)
            continue
        is_hitbox = bool(obj.get('escape_hitbox'))
        if is_hitbox:
            cache['hitboxes'].append(obj)
        member_room = obj.get('escape_room_member')
        if (member_room and not obj.get('escape_pickup')
                and not obj.get('escape_usb_inserted')
                and not obj.get('escape_fuse_inserted')
                and not obj.get('escape_power_indicator')):
            if hasattr(obj, 'energy') and '_orig_energy' not in obj:
                try:
                    obj['_orig_energy'] = float(obj.energy)
                except Exception:
                    pass
            cache['room_members'].setdefault(member_room, []).append((obj, is_hitbox))
        if obj.get('escape_fuse_inserted'):
            cache['fuse_inserted'].append(obj)
        if obj.get('escape_lab_barrier'):
            cache['lab_barrier'].append(obj)
        if obj.get('escape_power_indicator'):
            cache['power_indicator'].append(obj)
        pickup = obj.get('escape_pickup')
        if pickup:
            cache['pickups'].append((obj, pickup, is_hitbox))
    _scene_cache = cache
    return cache


def _get_highlights(scene):
    global _highlights
    if _highlights is None or _scene is not scene:
        _highlights = {}
        for obj in scene.objects:
            target = obj.get('escape_highlight_target')
            room = obj.get('escape_highlight_room')
            if target and room:
                _highlights.setdefault((room, target), []).append(obj)
                obj.setVisible(False, True)
    return _highlights


def _set_highlight(scene, key):
    global _active_highlight
    if key == _active_highlight:
        return
    highlights = _get_highlights(scene)
    if _active_highlight is not None:
        prev_room, prev_target, _ = _active_highlight
        for obj in highlights.get((prev_room, prev_target), ()):
            obj.setVisible(False, True)
    _active_highlight = key
    if key is not None:
        room, target, state = key
        rgba = GLOW_READY if state == 'ready' else GLOW_LOCKED
        for obj in highlights.get((room, target), ()):
            try:
                obj.color = rgba
                if hasattr(obj, 'blenderObject') and obj.blenderObject is not None:
                    obj.blenderObject.color = rgba
            except Exception:
                pass
            obj.setVisible(True, True)


def is_ready():
    return _round is not None


def get_round():
    if _round is None:
        raise RuntimeError('Round UI must reset escape_runtime before play')
    return _round


def set_ghost_alpha(scene, alpha):
    """Set Ghost_Visual opacity [0..1] and scale Ghost_Eye_Light energy smoothly for fade-out."""
    a = max(0.0, min(1.0, float(alpha)))
    gv = scene.objects.get('Ghost_Visual')
    if gv is not None:
        rgba = (1.0, 1.0, 1.0, a)
        try:
            gv.color = rgba
            if hasattr(gv, 'blenderObject') and gv.blenderObject is not None:
                gv.blenderObject.color = rgba
        except Exception:
            pass
    eye = scene.objects.get('Ghost_Eye_Light')
    if eye is not None and hasattr(eye, 'energy'):
        try:
            if '_orig_eye_energy' not in eye:
                eye['_orig_eye_energy'] = float(eye.energy)
            eye.energy = eye['_orig_eye_energy'] * a
        except Exception:
            pass


def set_ghost_dismissed_visual(scene, dismissed):
    """Hide/disable or restore Ghost and all child meshes/hitboxes/lights."""
    ghost = scene.objects.get('Ghost')
    if ghost is None:
        return
    if dismissed:
        set_ghost_alpha(scene, 0.0)
        for name in ('Ghost_Armature', 'Ghost_Visual', 'Ghost_Eye_Light'):
            obj = scene.objects.get(name)
            if obj is not None:
                obj.setVisible(False, True)
        for name in ('Ghost', 'Ghost_Upper_Hitbox'):
            obj = scene.objects.get(name)
            if obj is not None:
                obj.suspendPhysics()
        ghost['state'] = 'DISMISSED'
        ghost['_round_physics_paused'] = True
    else:
        set_ghost_alpha(scene, 1.0)
        for name in ('Ghost_Armature', 'Ghost_Visual', 'Ghost_Eye_Light'):
            obj = scene.objects.get(name)
            if obj is not None:
                obj.setVisible(True, True)
        for name in ('Ghost', 'Ghost_Upper_Hitbox'):
            obj = scene.objects.get(name)
            if obj is not None:
                obj.restorePhysics()


def sync_player_camera_from_world(player, camera):
    """Align player Z-yaw and camera X-pitch smoothly to current camera world orientation."""
    if player is None or camera is None:
        return
    try:
        fwd = -camera.worldOrientation.col[2]
        if fwd.length < 1e-5:
            return
        fwd.normalize()
        yaw = math.atan2(-fwd.x, fwd.y)
        horiz = math.hypot(fwd.x, fwd.y)
        pitch = max(0.32, min(2.68, math.pi * 0.5 + math.atan2(fwd.z, horiz)))
        player.worldOrientation = Euler((0.0, 0.0, yaw)).to_matrix()
        camera.localOrientation = Euler((pitch, 0.0, 0.0)).to_matrix()
        for comp in getattr(camera, 'components', ()):
            comp.ui_was_playing = False
    except Exception:
        pass


def reset(scene):
    global _round, _scene, _prompt, _toast_text, _toast_until, _initial_world, _grace_until, _pause_started
    global _highlights, _active_highlight, _scene_cache, _handheld_objs, _handheld_light, _active_handheld
    global _equip_timer, _bob_phase, _last_update_t
    _grace_until, _pause_started = 0.0, None
    _toast_text, _toast_until = '', 0.0
    _active_handheld, _equip_timer, _bob_phase, _last_update_t = None, 0.0, 0.0, None
    camera = scene.objects['player_camera_firstperson']
    ghost = scene.objects.get('Ghost')
    if _scene is not scene:
        _highlights = None
        _active_highlight = None
        _scene_cache = None
        _handheld_objs = None
        _handheld_light = None
        _initial_world = {
            'camera_orientation': camera.localOrientation.copy(),
            'camera_position': (camera.localPosition.copy()
                                if hasattr(camera, 'localPosition') and hasattr(camera.localPosition, 'copy')
                                else None),
            'lens': camera.lens,
            'ghost_position': ghost.worldPosition.copy() if ghost is not None else None,
            'ghost_orientation': ghost.worldOrientation.copy() if ghost is not None and hasattr(ghost.worldOrientation, 'copy') else None,
        }
    _round, _scene, _prompt = EscapeRound(), scene, ''
    _set_highlight(scene, None)
    sync_handheld(scene, False, 0.0)
    apply_view(scene, None)
    camera.lens = _initial_world['lens']
    if _initial_world.get('camera_position') is not None:
        camera.localPosition = _initial_world['camera_position'].copy()
    if '_capture_base_local_pos' in camera:
        del camera['_capture_base_local_pos']
    for component in getattr(camera, 'components', ()):
        component.ui_was_playing = False
    if ghost is not None:
        set_ghost_dismissed_visual(scene, False)
        ghost.restorePhysics()
        ghost.worldPosition = _initial_world['ghost_position']
        if _initial_world['ghost_orientation'] is not None:
            ghost.worldOrientation = _initial_world['ghost_orientation']
        ghost.worldLinearVelocity = (0, 0, 0)
        ghost.worldAngularVelocity = (0, 0, 0)
        for key in list(ghost.getPropertyNames()) if hasattr(ghost, 'getPropertyNames') else list(ghost):
            if key.startswith('_') or key in ('capture_timer', 'is_direct_gaze', 'state'):
                del ghost[key]
        ghost['state'] = 'PAUSED'
        ghost['capture_timer'] = 0.0
    player = scene.objects['player']
    player['captured'] = False
    player['stamina'] = 1.0
    player['stamina_exhausted'] = False
    player['stamina_hud_alpha'] = 0.0
    player['_player_sprinting'] = False
    player['_player_moving'] = False
    for component in getattr(player, 'components', ()):
        if hasattr(component, 'reset_stamina'):
            component.reset_stamina()
    bge.logic.globalDict.pop('player_captured', None)
    try:
        bge.constraints.getCharacter(player).walkDirection = (0, 0, 0)
    except (AttributeError, TypeError):
        pass


def grace_remaining(scene):
    """Remaining active gameplay seconds of protection after a safe-room return."""
    now = bge.logic.getRealTime() if _pause_started is None else _pause_started
    return max(0.0, _grace_until - now)


def set_gameplay_paused(scene, paused):
    """Preserve the remaining protection while a device fault suspends play."""
    global _grace_until, _pause_started
    now = bge.logic.getRealTime()
    if paused and _pause_started is None:
        _pause_started = now
        ghost = scene.objects.get('Ghost')
        if ghost is not None:
            ghost.suspendPhysics()
            ghost['_round_physics_paused'] = True
    elif not paused and _pause_started is not None:
        _grace_until += now - _pause_started
        _pause_started = None


def ghost_activity_allowed(scene):
    import round_ui
    return (round_ui.is_playing(scene) and get_round().view().scene == 'delta'
            and _pause_started is None and grace_remaining(scene) <= 0.0
            and not get_round().view().ghost_dismissed)


def apply_view(scene, previous):
    global _grace_until
    view = get_round().view()
    _set_highlight(scene, None)
    if previous is not None and previous.scene != 'delta' and view.scene == 'delta':
        now = bge.logic.getRealTime() if _pause_started is None else _pause_started
        _grace_until = now + 2.0
    cache = _get_scene_cache(scene)
    for obj in cache['highlights']:
        obj.setVisible(False, True)
    for obj in cache['hitboxes']:
        obj.setVisible(False, True)
    for member_room, items in cache['room_members'].items():
        in_room = (view.scene == member_room)
        for obj, is_hitbox in items:
            obj.setVisible(in_room and not is_hitbox, True)
            if '_orig_energy' in obj:
                try:
                    obj.energy = obj['_orig_energy'] if in_room else 0.0
                except Exception:
                    pass
            if in_room:
                obj.restorePhysics()
            else:
                obj.suspendPhysics()
    for obj in cache['fuse_inserted']:
        obj.setVisible(view.fuse == 'inserted' and view.scene == 'power', True)
    for obj in cache['lab_barrier']:
        obj.setVisible((not view.lab_open) and (view.scene == 'delta'), True)
        if view.lab_open or view.scene != 'delta':
            obj.suspendPhysics()
        else:
            obj.restorePhysics()
    for obj in cache['power_indicator']:
        obj.setVisible(view.power_on and view.scene == 'power', True)
    for obj, pickup, is_hitbox in cache['pickups']:
        visible = pickup in view.available_pickups
        obj.setVisible(visible and not is_hitbox, True)
        if visible:
            obj.restorePhysics()
        else:
            obj.suspendPhysics()
    if previous is None or previous.scene != view.scene:
        ghost = scene.objects.get('Ghost')
        if previous is not None and ghost is not None:
            # Freeze the body before the physics step even if its controller ran first.
            ghost.suspendPhysics()
            ghost['_round_physics_paused'] = True
        if view.ghost_dismissed:
            set_ghost_dismissed_visual(scene, True)
        player = scene.objects['player']
        player.worldPosition = scene.objects[view.spawn].worldPosition
        player.worldLinearVelocity = (0, 0, 0)
        player.worldAngularVelocity = (0, 0, 0)
        player.worldOrientation = scene.objects[view.spawn].worldOrientation
        camera = scene.objects['player_camera_firstperson']
        if view.spawn == 'delta_start':
            # 開局面向大廳並斜向下 45° 看地板，避免出生當下直視鬼導致鬼僵住
            camera.localOrientation = Euler((0.78539816339, 0, 0)).to_matrix()
        elif _initial_world and _initial_world.get('camera_orientation') is not None:
            ori = _initial_world['camera_orientation']
            camera.localOrientation = ori.copy() if hasattr(ori, 'copy') else ori
        else:
            camera.localOrientation = Euler((1.57079632679, 0, 0)).to_matrix()


def interact(scene, identity):
    """Apply one targeted E action and synchronize the world and result screen."""
    import round_ui
    if not round_ui.is_playing(scene) or check_capture(scene):
        return get_round().view()
    previous = get_round().view()
    after = get_round().interact(identity)
    if not previous.lab_open and after.lab_open:
        round_ui.play_sfx(scene, 'pry')
    elif previous.scene != after.scene:
        round_ui.play_sfx(scene, 'door')
    if not previous.power_on and after.power_on:
        round_ui.play_sfx(scene, 'power_on')
    if previous.usb != 'held' and after.usb == 'held':
        round_ui.play_sfx(scene, 'usb_unplug')
    if set(after.inventory) - set(previous.inventory) - {'usb'}:
        round_ui.play_sfx(scene, 'pickup')
    apply_view(scene, previous)
    if previous.scene != 'delta' and after.scene == 'delta':
        ui = scene.objects['Delta Round UI']
        for component in getattr(ui, 'components', ()):
            if hasattr(component, 'require_tracking_frame'):
                component.require_tracking_frame()
    if after.outcome == 'success':
        round_ui.begin_escape(scene)
    return after


def check_capture(scene):
    """Check proximity and an unobstructed body-to-body ray before any E action."""
    import round_ui
    if not ghost_activity_allowed(scene):
        return False
    ghost = scene.objects.get('Ghost')
    if ghost is None:
        return False
    player = scene.objects['player']
    distance = ghost.worldPosition - player.worldPosition
    if math.hypot(distance[0], distance[1]) > .92 or abs(distance[2]) > 1.65:
        return False
    hit, _, _ = player.rayCast(ghost.worldPosition, player.worldPosition, 0, '', 0, 0)
    while hit is not None and hit is not ghost:
        parent = getattr(hit, 'parent', None)
        if parent is None:
            return False
        hit = parent
    return round_ui.begin_capture(scene)


def update(scene):
    global _prompt, _toast_text, _toast_until, _equip_timer, _last_update_t
    now = bge.logic.getRealTime()
    dt = 0.0 if _last_update_t is None else max(0.0, min(0.05, now - _last_update_t))
    _last_update_t = now
    if check_capture(scene):
        _prompt = ''
        _toast_text = ''
        _set_highlight(scene, None)
        sync_handheld(scene, False, 0.0)
        return
    game = get_round()
    mouse_inputs = bge.logic.mouse.inputs
    wheel_up = getattr(bge.events, 'WHEELUPMOUSE', None)
    wheel_down = getattr(bge.events, 'WHEELDOWNMOUSE', None)
    delta = 0
    if wheel_up is not None and wheel_up in mouse_inputs and mouse_inputs[wheel_up].activated:
        delta -= 1
    if wheel_down is not None and wheel_down in mouse_inputs and mouse_inputs[wheel_down].activated:
        delta += 1
    if delta != 0:
        prev_sel = game.view().selected_item
        new_sel = game.cycle_slot(delta)
        if new_sel != prev_sel:
            _equip_timer = 0.18

    camera = scene.active_camera
    view = game.view()
    if view.scene == 'delta' and not view.ghost_dismissed and view.selected_item == 'cash':
        ghost = scene.objects.get('Ghost')
        player = scene.objects.get('player')
        if ghost is not None and player is not None and ghost.get('state') != 'DISMISSED':
            try:
                import ghost_pursuit_controller as gpc
                center_hit, _, _ = gpc.cast_reticle_ray(camera, player)
                if gpc.check_hollow_circle_direct_gaze(camera, player, ghost, center_hit):
                    _prompt = 'E 與會長談判'
                    _set_highlight(scene, None)
                    if bge.logic.keyboard.inputs[bge.events.EKEY].activated:
                        import round_ui
                        _prompt = ''
                        _toast_text = ''
                        round_ui.begin_negotiation(scene)
                        sync_handheld(scene, True, dt)
                        return
                    sync_handheld(scene, True, dt)
                    return
            except Exception:
                pass

    start = camera.worldPosition.copy()
    end = start - camera.worldOrientation.col[2] * 2.7
    # Stop at the first physical surface; targets behind walls cannot be selected.
    obj, point, normal = camera.rayCast(end, start, 2.7, '', 0, 0)
    identity = obj.get('escape_target') if obj is not None else None
    room = obj.get('escape_room') if obj is not None else None
    valid = bool(identity and room == view.scene)
    _prompt = game.prompt(identity) if valid else ''
    hl_state = game.highlight_state(identity) if valid else None
    _set_highlight(scene, (room, identity, hl_state) if hl_state else None)
    if valid and bge.logic.keyboard.inputs[bge.events.EKEY].activated:
        if identity == 'exam_paper' and hl_state == 'ready':
            import round_ui
            round_ui.play_sfx(scene, 'ui_click')
            round_ui.open_exam_paper(scene)
            _toast_text = ''
            _prompt = ''
            _set_highlight(scene, None)
            sync_handheld(scene, False, dt)
            return
        after = interact(scene, identity)
        if hl_state == 'locked':
            _toast_text = after.message
            _toast_until = now + 2.5
        else:
            _toast_text = ''
            _prompt = ''
            _set_highlight(scene, None)
    sync_handheld(scene, True, dt)


def draw_hud(ui):
    import blf
    global _font
    if _font is None:
        _font = 0
        # Bundled font path is supplied by the scene builder for Chinese HUD text.
        path = ui.object.get('escape_font', '')
        if path:
            _font = blf.load(bge.logic.expandPath(path))
    width, height, scale, left, top = ui.canvas()
    view = get_round().view()
    now = bge.logic.getRealTime()
    center_msg = _prompt if _prompt else (_toast_text if now < _toast_until else '')
    audio = getattr(ui, 'audio', None)
    if audio is not None:
        audio_label = 'N 靜音（已靜音）' if audio.muted else f'N 靜音（{int(round(audio.master_volume * 100))}%）'
    else:
        audio_label = ''
    lines = [(view.objective, 236, 38),
             (view.message, 236, 72),
             (center_msg, 470, 600),
             ('M 回主選單', 1060, 30),
             ('攝影機模式' if ui.object.get('round_mode') == 'camera' else '純準心模式', 1060, 65),
             (audio_label, 1060, 100)]
    if view.cash_hint:
        ui.rectangle((222, 14, 740, 112), (.01, .02, .025, .78))
        ui.text(view.cash_hint, 236, 106, 20, font=_font, color=(0.98, 0.90, 0.60, 1.0))
    else:
        ui.rectangle((222, 14, 740, 80), (.01, .02, .025, .78))
    if center_msg:
        ui.rectangle((440, 560, 800, 65), (.01, .02, .025, .80))
    for text, x, y in lines:
        if not text:
            continue
        ui.text(text, x, y, 22, font=_font)

    minimap.draw_minimap(ui, view)

    # Semi-transparent stamina bar: grey border, white fill when active, deep crimson when exhausted
    player = ui.scene.objects.get('player') or getattr(ui, 'player', None)
    if player is not None:
        hud_alpha = float(player.get('stamina_hud_alpha', 0.0))
        if hud_alpha > 0.01:
            stamina = max(0.0, min(1.0, float(player.get('stamina', 1.0))))
            exhausted = bool(player.get('stamina_exhausted', False))
            bar_x, bar_y, bar_w, bar_h = 500, 636, 280, 10
            ui.rectangle((bar_x - 2, bar_y - 2, bar_w + 4, bar_h + 4), (0.58, 0.60, 0.64, 0.55 * hud_alpha))
            ui.rectangle((bar_x, bar_y, bar_w, bar_h), (0.04, 0.05, 0.06, 0.42 * hud_alpha))
            if stamina > 0.001:
                fill_col = (0.62, 0.08, 0.08, 0.72 * hud_alpha) if exhausted else (0.96, 0.96, 0.96, 0.68 * hud_alpha)
                ui.rectangle((bar_x, bar_y, bar_w * stamina, bar_h), fill_col)
            if exhausted:
                ui.text('體力耗盡', bar_x + bar_w + 10, bar_y + 10, 16, font=_font, color=(0.82, 0.22, 0.20, 0.85 * hud_alpha))

    # Dynamic bottom-center Minecraft-style hotbar (hidden until at least 1 item is collected)
    if view.inventory:
        slot_size, gap = 52, 6
        n_slots = len(view.inventory)
        total_w = n_slots * slot_size + (n_slots - 1) * gap
        start_x = (1280 - total_w) / 2
        bar_y = 656
        for idx, item_id in enumerate(view.inventory):
            sx = start_x + idx * (slot_size + gap)
            selected = (item_id == view.selected_item)
            border_col = (0.96, 0.96, 0.96, 0.92) if selected else (0.55, 0.58, 0.62, 0.52)
            bg_col = (0.06, 0.08, 0.10, 0.74) if selected else (0.02, 0.03, 0.04, 0.58)
            pad = 3 if selected else 2
            ui.rectangle((sx - pad, bar_y - pad, slot_size + pad * 2, slot_size + pad * 2), border_col)
            ui.rectangle((sx, bar_y, slot_size, slot_size), bg_col)
            tex = ui.item_texture(item_id) if hasattr(ui, 'item_texture') else None
            if tex is not None:
                ui.image(tex, (sx + 5, bar_y + 5, slot_size - 10, slot_size - 10))
            else:
                meta = ITEM_REGISTRY.get(item_id, {})
                ui.text(meta.get('label', item_id), sx + 6, bar_y + 32, 15, font=_font)
        if view.selected_item in ITEM_REGISTRY:
            sel_label = ITEM_REGISTRY[view.selected_item]['label']
            ui.text(sel_label, start_x + total_w + 12, bar_y + 34, 18, font=_font, color=(0.92, 0.94, 0.96, 0.92))
    # The source scene owns the hollow-circle Reticle_UI.
