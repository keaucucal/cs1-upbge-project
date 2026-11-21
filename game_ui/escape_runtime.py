"""UPBGE adapter for the single round interface and line-of-sight E interactions."""
import bge
from mathutils import Euler
from escape_flow import EscapeRound

_round = None
_scene = None
_prompt = ''
_font = None


def get_round():
    if _round is None:
        raise RuntimeError('Round UI must reset escape_runtime before play')
    return _round


def reset(scene):
    global _round, _scene, _prompt
    _round, _scene, _prompt = EscapeRound(), scene, ''
    apply_view(scene, None)


def apply_view(scene, previous):
    view = get_round().view()
    if previous is None or previous.scene != view.scene:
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
    previous = get_round().view()
    get_round().interact(identity)
    apply_view(scene, previous)
    if get_round().view().outcome == 'success':
        import round_ui
        round_ui.finish_round(scene, round_ui.SUCCESS)
    return get_round().view()


def update(scene):
    global _prompt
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
             (view.message, 30, 100), (_prompt, 470, 600), ('M 回主選單', 1080, 30), ('純準心模式', 1080, 65)]
    ui.rectangle((16, 8, 735, 111), (.01, .02, .025, .78))
    if _prompt:
        ui.rectangle((440, 560, 800, 65), (.01, .02, .025, .80))
    for text, x, y in lines:
        if not text:
            continue
        ui.text(text, x, y, 22, font=_font)
    # The source scene owns the hollow-circle Reticle_UI.
