"""UPBGE adapter for the single round interface and line-of-sight E interactions."""
import bge
import math
from mathutils import Euler
from escape_flow import EscapeRound

_round = None
_scene = None
_prompt = ''
_font = None
_initial_world = None
_grace_until = 0.0
_pause_started = None
_highlights = None
_active_highlight = None

GLOW_READY = (1.0, 0.90, 0.42, 1.0)
GLOW_LOCKED = (1.0, 0.16, 0.12, 1.0)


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


def get_round():
    if _round is None:
        raise RuntimeError('Round UI must reset escape_runtime before play')
    return _round


def reset(scene):
    global _round, _scene, _prompt, _initial_world, _grace_until, _pause_started, _highlights, _active_highlight
    _grace_until, _pause_started = 0.0, None
    camera = scene.objects['player_camera_firstperson']
    ghost = scene.objects.get('Ghost')
    if _scene is not scene:
        _highlights = None
        _active_highlight = None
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
    apply_view(scene, None)
    camera.lens = _initial_world['lens']
    if _initial_world.get('camera_position') is not None:
        camera.localPosition = _initial_world['camera_position'].copy()
    if '_capture_base_local_pos' in camera:
        del camera['_capture_base_local_pos']
    for component in getattr(camera, 'components', ()):
        component.ui_was_playing = False
    if ghost is not None:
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
            and _pause_started is None and grace_remaining(scene) <= 0.0)


def apply_view(scene, previous):
    global _grace_until
    view = get_round().view()
    _set_highlight(scene, None)
    if previous is not None and previous.scene != 'delta' and view.scene == 'delta':
        now = bge.logic.getRealTime() if _pause_started is None else _pause_started
        _grace_until = now + 2.0
    for obj in scene.objects:
        if obj.get('escape_highlight_target'):
            obj.setVisible(False, True)
            continue
        is_hitbox = bool(obj.get('escape_hitbox'))
        if is_hitbox:
            obj.setVisible(False, True)
        member_room = obj.get('escape_room_member')
        if (member_room and not obj.get('escape_pickup')
                and not obj.get('escape_usb_inserted')
                and not obj.get('escape_fuse_inserted')
                and not obj.get('escape_power_indicator')):
            in_room = (view.scene == member_room)
            obj.setVisible(in_room and not is_hitbox, True)
            if in_room:
                obj.restorePhysics()
            else:
                obj.suspendPhysics()
        if obj.get('escape_fuse_inserted'):
            obj.setVisible(view.fuse == 'inserted' and view.scene == 'power', True)
        if obj.get('escape_lab_barrier'):
            obj.setVisible(not view.lab_open, True)
            if view.lab_open:
                obj.suspendPhysics()
            else:
                obj.restorePhysics()
        if obj.get('escape_power_indicator'):
            obj.setVisible(view.power_on and view.scene == 'power', True)
        pickup = obj.get('escape_pickup')
        if pickup:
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
    global _prompt
    if check_capture(scene):
        _prompt = ''
        _set_highlight(scene, None)
        return
    game = get_round()
    camera = scene.active_camera
    start = camera.worldPosition.copy()
    end = start - camera.worldOrientation.col[2] * 2.7
    # Stop at the first physical surface; targets behind walls cannot be selected.
    obj, point, normal = camera.rayCast(end, start, 2.7, '', 0, 0)
    identity = obj.get('escape_target') if obj is not None else None
    room = obj.get('escape_room') if obj is not None else None
    valid = bool(identity and room == game.view().scene)
    _prompt = game.prompt(identity) if valid else ''
    hl_state = game.highlight_state(identity) if valid else None
    _set_highlight(scene, (room, identity, hl_state) if hl_state else None)
    if _prompt and bge.logic.keyboard.inputs[bge.events.EKEY].activated:
        interact(scene, identity)
        _prompt = ''
        _set_highlight(scene, None)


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
    names = {'key': '鑰匙', 'crowbar': '撬棍', 'fuse': '保險絲', 'usb': 'USB'}
    audio = getattr(ui, 'audio', None)
    if audio is not None:
        audio_label = 'N 靜音（已靜音）' if audio.muted else f'N 靜音（{int(round(audio.master_volume * 100))}%）'
    else:
        audio_label = ''
    lines = [(view.objective, 30, 30),
             ('持有：' + ('、'.join(names[x] for x in view.inventory) or '無'), 30, 65),
             (view.message, 30, 100), (_prompt, 470, 600), ('M 回主選單', 1060, 30),
             ('攝影機模式' if ui.object.get('round_mode') == 'camera' else '純準心模式', 1060, 65),
             (audio_label, 1060, 100)]
    ui.rectangle((16, 8, 735, 111), (.01, .02, .025, .78))
    if _prompt:
        ui.rectangle((440, 560, 800, 65), (.01, .02, .025, .80))
    for text, x, y in lines:
        if not text:
            continue
        ui.text(text, x, y, 22, font=_font)
    # The source scene owns the hollow-circle Reticle_UI.
