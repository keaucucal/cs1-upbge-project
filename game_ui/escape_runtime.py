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


def get_round():
    if _round is None:
        raise RuntimeError('Round UI must reset escape_runtime before play')
    return _round


def reset(scene):
    global _round, _scene, _prompt, _initial_world, _grace_until, _pause_started
    _grace_until, _pause_started = 0.0, None
    camera = scene.objects['player_camera_firstperson']
    ghost = scene.objects.get('Ghost')
    if _scene is not scene:
        _initial_world = {
            'camera_orientation': camera.localOrientation.copy(),
            'lens': camera.lens,
            'ghost_position': ghost.worldPosition.copy() if ghost is not None else None,
            'ghost_orientation': ghost.worldOrientation.copy() if ghost is not None and hasattr(ghost.worldOrientation, 'copy') else None,
        }
    _round, _scene, _prompt = EscapeRound(), scene, ''
    apply_view(scene, None)
    camera.localOrientation = _initial_world['camera_orientation']
    camera.lens = _initial_world['lens']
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
    if previous is not None and previous.scene != 'delta' and view.scene == 'delta':
        now = bge.logic.getRealTime() if _pause_started is None else _pause_started
        _grace_until = now + 2.0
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
        camera.localOrientation = Euler((1.57, 0, 3.14159265359)).to_matrix()
    for obj in scene.objects:
        if obj.get('escape_usb_inserted'):
            obj.setVisible(view.usb == 'inserted', True)
        if obj.get('escape_lab_barrier'):
            obj.setVisible(not view.lab_open, True)
            if view.lab_open:
                obj.suspendPhysics()
            else:
                obj.restorePhysics()
        if obj.get('escape_power_indicator'):
            obj.setVisible(view.power_on, True)
        pickup = obj.get('escape_pickup')
        if pickup:
            visible = pickup in view.available_pickups
            obj.setVisible(visible and not obj.get('escape_hitbox'), True)
            if visible:
                obj.restorePhysics()
            else:
                obj.suspendPhysics()


def interact(scene, identity):
    """Apply one targeted E action and synchronize the world and result screen."""
    import round_ui
    if not round_ui.is_playing(scene) or check_capture(scene):
        return get_round().view()
    previous = get_round().view()
    get_round().interact(identity)
    apply_view(scene, previous)
    if previous.scene != 'delta' and get_round().view().scene == 'delta':
        ui = scene.objects['Delta Round UI']
        for component in getattr(ui, 'components', ()):
            component.require_tracking_frame()
    if get_round().view().outcome == 'success':
        import round_ui
        round_ui.finish_round(scene, round_ui.SUCCESS)
    return get_round().view()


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
        return
    game = get_round()
    camera = scene.active_camera
    start = camera.worldPosition.copy()
    end = start - camera.worldOrientation.col[2] * 2.7
    # Stop at the first physical surface; targets behind walls cannot be selected.
    obj, point, normal = camera.rayCast(end, start, 2.7, '', 0, 0)
    identity = obj.get('escape_target') if obj is not None else None
    room = obj.get('escape_room') if obj is not None else None
    _prompt = game.prompt(identity) if identity and room == game.view().scene else ''
    if _prompt and bge.logic.keyboard.inputs[bge.events.EKEY].activated:
        interact(scene, identity)
        _prompt = ''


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
    names = {'key': '鑰匙', 'crowbar': '撬棍', 'usb': 'USB'}
    lines = [(view.objective, 30, 30),
             ('持有：' + ('、'.join(names[x] for x in view.inventory) or '無'), 30, 65),
             (view.message, 30, 100), (_prompt, 470, 600), ('M 回主選單', 1080, 30), ('攝影機模式' if ui.object.get('round_mode') == 'camera' else '純準心模式', 1080, 65)]
    ui.rectangle((16, 8, 735, 111), (.01, .02, .025, .78))
    if _prompt:
        ui.rectangle((440, 560, 800, 65), (.01, .02, .025, .80))
    for text, x, y in lines:
        if not text:
            continue
        ui.text(text, x, y, 22, font=_font)
    # The source scene owns the hollow-circle Reticle_UI.
