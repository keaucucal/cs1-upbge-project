"""Gameplay HUD and phone. All geometry uses the menu's 1280 x 720 canvas."""
import math
import bge
import minimap
from escape_flow import ITEM_REGISTRY

BONE = (.96, .92, .83, 1)
SMOKE = (.75, .77, .73, 1)
RUST = (1, .34, .24, 1)
ICE = (.63, .87, .85, 1)
INK = (.012, .015, .016, .86)
ROOMS = {'office': '系辦', 'power': '配電室', 'lab': '實驗室'}


def corners(ui, x, y, w, h, color, length=10):
    lines = []
    for px, dx in ((x, length), (x+w, -length)):
        for py, dy in ((y, length), (y+h, -length)):
            lines.extend(((px+dx, py), (px, py), (px, py), (px, py+dy)))
    ui.draw_primitives('LINES', lines, color)


def caption(ui, value, x, y, size, font, color):
    ui.text(value, x+1, y+2, size, font, INK)
    ui.text(value, x, y, size, font, color)


def phone_screen(ui, view, font):
    # Reuse the cracked handset (including its frozen 10:24 clock) from the lift.
    x = 804
    ui.image(ui.art.textures['handset'], (x, 52, 422, 614))
    ui.rectangle((x+27, 163, 368, 219), (.026,.038,.04,1))
    zone = ROOMS.get(view.scene, 'B1' if ui.player.worldPosition.z < 0 else '1F')
    ui.rectangle((843, 127, 7, 7), RUST)
    caption(ui, '未知的傳送者', 863, 139, 21, font, BONE)
    caption(ui, '無訊號', 1135, 138, 15, font, RUST)
    if view.scene in ROOMS:
        state = '安全區'
    elif view.ghost_dismissed:
        state = '會長已退散'
    elif ui.scene.objects['Ghost'].get('state') in ('PROLOGUE', 'PAUSED'):
        state = '停步'
    elif ui.object.get('blink_closed'):
        state = '閉眼' if ui.blink.was_closed else '追擊中'
    elif ui.scene.objects['Ghost'].get('state') == 'FROZEN':
        state = '直視結凍'
    else:
        state = '追擊中'
    rows = (
        ('所在位置', zone),
        ('目前狀態', state),
        ('電力', '供電已恢復' if view.power_on else '供電中斷'),
        ('正門', '門禁已解除' if view.exam_passed else '已取得 USB' if view.exit_unlocked else '上鎖'),
    )
    for i, (label, value) in enumerate(rows):
        y = 205 + i * 48
        caption(ui, label, 853, y, 16, font, SMOKE)
        caption(ui, value, 1043, y, 18, font, RUST if value in ('追擊中', '閉眼') else ICE)
        if i < len(rows)-1:
            ui.rectangle((853, y+15, 318, 1), (.65,.7,.68,.16))
    caption(ui, '10:24   /   收到訊息', 843, 413, 15, font, ICE)
    for i, line in enumerate(ui.phone.lines):
        caption(ui, line, 843, 447+i*31, 19, font, BONE)
    if view.cash_hint and not view.ghost_dismissed:
        caption(ui, '拿著鈔票看向會長，按 E 談判。', 843, 542, 16, font, RUST)
    elif view.ghost_dismiss_reason == 'negotiated':
        caption(ui, '祂收下了會費。現在只剩你了。', 843, 542, 16, font, RUST)
    sound = '解除靜音' if ui.audio.muted else f'靜音  {ui.audio.master_volume:.0%}'
    caption(ui, '[ M ]  主選單     [ N ]  '+sound, 843, 585, 16, font, SMOKE)
    caption(ui, '[ TAB ]  收起手機', 843, 626, 18, font, BONE)
    caption(ui, '遊戲進行中', 1100, 626, 15, font, RUST)


def map_panel(ui, view, now, font):
    x, y, w, h = minimap.MINIMAP_FRAME_RECT
    ui.rectangle((x, y, w, h), (.008,.014,.015,.74))
    minimap.draw_minimap(ui, view)
    y += h
    ui.rectangle((x, y, w, 34), INK)
    ui.rectangle((x+10, y+6, 42, 22), (.78,.79,.74,1))
    ui.text('TAB', x+16, y+22, 14, font, (.04,.05,.05,1))
    label = '收起手機' if ui.phone.open else '查看手機'
    if ui.phone.unread:
        ui.rectangle((x+w-18, y+14, 6, 6), RUST)
        if now < ui.phone.notice_until:
            label = '查看新訊息'
    ui.text(label, x+65, y+23, 16, font, BONE)


def endurance(ui, now, font):
    p = ui.player
    fraction = min(1., max(0., p.get('stamina', 1.)))
    exhausted = p.get('stamina_exhausted', False)
    running = p.get('_player_sprinting', False)
    if not running and not exhausted and fraction >= 1.:
        return
    tone = RUST if exhausted or fraction < .26 else BONE
    label = '力竭  /  恢復中' if exhausted else '衝刺中' if running else '恢復中'
    # One scrolling trace and a notched gauge. The trace reflects exertion only.
    rate = 1.0 + (1-fraction)*.85 + .5*running
    phase = getattr(ui, '_trace_phase', 0.) + min(.1, now-getattr(ui,'_trace_time',now))*rate
    ui._trace_time, ui._trace_phase = now, phase % 1.
    pts = []
    for i in range(106):
        t = (i/88 - phase) % 1
        def spike(center, radius):
            return max(0., 1-abs(t-center)/radius)
        value = .18*spike(.25,.06)-.3*spike(.39,.035)+spike(.43,.03)-.6*spike(.48,.04)+.24*spike(.64,.09)
        pts.append((45+i, 633-value*17))
    ui.draw_primitives('LINE_STRIP', pts, RUST)
    caption(ui, label, 165, 640, 16, font, tone)
    ui.rectangle((45, 657, 240, 5), (.45,.44,.42,.43))
    if fraction:
        ui.rectangle((45, 657, 240*fraction, 5), tone)
    for i in range(1, 6):
        ui.rectangle((44+40*i,656,2,7), INK)
    caption(ui, f'{fraction:.0%}', 296, 666, 16, font, tone)


def inventory(ui, view, font):
    if not view.inventory:
        return
    right = 780 if ui.phone.open else 1235
    x0 = right - 62*len(view.inventory)
    caption(ui, '數字鍵或滾輪切換   /   '+ITEM_REGISTRY[view.selected_item]['label'], x0-151, 595, 17, font, BONE)
    for i, item in enumerate(view.inventory):
        x = x0 + 62*i
        selected = item == view.selected_item
        ui.rectangle((x,610,52,52), INK)
        if selected:
            ui.image(ui.art.textures['smear'], (x-9,649,72,22))
            ui.rectangle((x+1,611,50,50), (.32,.30,.25,.88))
            ui.rectangle((x,666,52,2), RUST)
        corners(ui, x,610,52,52, BONE if selected else SMOKE, 11 if selected else 5)
        icon = ui.item_texture(item)
        if icon is not None:
            ui.image(icon, (x+4,614,44,44))
        else:
            ui._draw_centered_text(ITEM_REGISTRY[item]['label'],x+26,641,14,font)
        ui.rectangle((x+2,612,16,18), INK)
        caption(ui, str(i+1), x+6, 626, 15, font, RUST if selected else BONE)


def draw(ui, view, prompt, toast):
    now = bge.logic.getRealTime()
    font = ui.art.font
    map_panel(ui, view, now, font)
    endurance(ui, now, font)
    if ui.phone.open:
        phone_screen(ui, view, font)
    inventory(ui, view, font)
    mode = '攝影機模式' if ui.object.get('round_mode') == 'camera' else '純準心模式'
    caption(ui, mode, 1148, 35, 14, font, SMOKE)
    if prompt or toast:
        action = prompt[2:] if prompt.startswith('E ') else prompt or toast
        label = ('[ E ]   ' if prompt else '') + action
        y = 432 if prompt else 493
        size = min(18, 290 / len(label)) if ui.phone.open else 18
        ui._draw_centered_text(label, 641, y+2, size, font, INK)
        ui._draw_centered_text(label, 640, y, size, font, BONE if prompt else RUST)


def draw_eyelids(ui, amount):
    """Curved upper and lower lids in full viewport coordinates, over the HUD."""
    t = amount
    shader = ui.shaders[0]
    shader.bind()
    for side in (1, -1):
        # The upper lid travels farther. Both meet below the centre.
        rim = []
        for i in range(41):
            x = i / 20 - 1
            seam = -.19 + .09 * x * x
            y = (1 - t) * side + t * seam - side * t * (1-t) * 1.6 * x*x
            rim.append((x, y))
        for feather, alpha in ((.095, .22), (.052, .42), (.022, .65), (0., 1.)):
            points = []
            for x, y in rim:
                points.extend(((x, side, 0.), (x, y - side * (feather * min(1., t*6) + .003*t), 0.)))
            shader.uniform_float("color", (0., 0., 0., alpha))
            ui.batch(shader, "TRI_STRIP", {"pos": points}).draw(shader)
