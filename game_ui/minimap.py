"""1F tactical minimap projection, stair/sub-space static noise, and HUD renderer."""
import math
import random

# Exact 1:1 square world bounds covering 1F (with clean margin around walls & corridors)
MAP_MIN_X = 14.8
MAP_MAX_X = 69.8
MAP_MIN_Y = -63.3
MAP_MAX_Y = -8.3
MAP_SPAN = MAP_MAX_X - MAP_MIN_X  # 55.0 m

# Top-left HUD placement in 1280 x 720 reference canvas coordinates
MINIMAP_FRAME_RECT = (14, 14, 196, 196)
MINIMAP_RECT = (16, 16, 192, 192)

# 1F Points of Interest: (id, label, (wx, wy), unlocked_rgba)
# All markers start as dim dark red (<= 1/3 brightness of the previous colors)
# and switch to these bright, high-saturation colors once unlocked via items.
LOCKED_POI_COLOR = (0.31, 0.03, 0.03, 1.0)
MINIMAP_POIS = (
    ('office', '系辦', (21.20, -21.86), (1.00, 0.76, 0.08, 1.0)),
    ('exit', '出口', (44.23, -12.46), (0.10, 1.00, 0.42, 1.0)),
    ('lab', '實驗室', (46.47, -49.12), (0.08, 0.84, 1.00, 1.0)),
)


def is_poi_unlocked(poi_id, view):
    """Return True once the given 1F scene has been unlocked through gameplay items."""
    if view is None:
        return False
    if poi_id == 'lab':
        return bool(getattr(view, 'lab_open', False))
    if poi_id == 'exit':
        return bool(getattr(view, 'exit_unlocked', False) or getattr(view, 'exam_passed', False))
    return False


def poi_style(poi_id, unlocked_col, view, pulse=0.5):
    """Return RGBA colors (outer, mid, core, label) for a minimap POI marker."""
    if is_poi_unlocked(poi_id, view):
        r, g, b = unlocked_col[0], unlocked_col[1], unlocked_col[2]
        return (
            (r, g, b, 0.24 + 0.12 * pulse),
            (r, g, b, 0.52),
            (min(1.0, r + 0.16), min(1.0, g + 0.16), min(1.0, b + 0.16), 1.0),
            (min(1.0, r * 0.65 + 0.35), min(1.0, g * 0.65 + 0.35), min(1.0, b * 0.65 + 0.35), 1.0),
        )
    r, g, b = LOCKED_POI_COLOR[0], LOCKED_POI_COLOR[1], LOCKED_POI_COLOR[2]
    return (
        (r, g, b, 0.06 + 0.03 * pulse),
        (r, g, b, 0.15),
        (r, g, b, 0.85),
        (r, min(1.0, g + 0.01), min(1.0, b + 0.01), 0.82),
    )

# 1F main stairwell mouth segment & outside approach thresholds (7.0m -> mouth)
_MAIN_STAIR_MOUTH_X0 = 35.00
_MAIN_STAIR_MOUTH_X1 = 37.20
_MAIN_STAIR_MOUTH_Y = -22.60
_MAIN_STAIR_FADE_START = 7.0

# (max_distance_m, quantized_noise_level) for mild snow when passing near main stairwell mouth
OUTSIDE_NOISE_BANDS = (
    (2.40, 0.42),
    (4.80, 0.28),
    (7.00, 0.14),
)

_TIER_SPECS = {
    1: {'specks': 20,  'speck_alpha': 0.18, 'bars': 1, 'bar_alpha': 0.05, 'static_tex_alpha': 0.00, 'veil_alpha': 0.02},
    2: {'specks': 60,  'speck_alpha': 0.26, 'bars': 1, 'bar_alpha': 0.08, 'static_tex_alpha': 0.07, 'veil_alpha': 0.05},
    3: {'specks': 130, 'speck_alpha': 0.34, 'bars': 2, 'bar_alpha': 0.11, 'static_tex_alpha': 0.15, 'veil_alpha': 0.09},
    4: {'specks': 360, 'speck_alpha': 0.64, 'bars': 4, 'bar_alpha': 0.24, 'static_tex_alpha': 0.42, 'veil_alpha': 0.24},
    5: {'specks': 680, 'speck_alpha': 0.86, 'bars': 6, 'bar_alpha': 0.34, 'static_tex_alpha': 0.72, 'veil_alpha': 0.46},
    6: {'specks': 0,   'speck_alpha': 0.00, 'bars': 8, 'bar_alpha': 0.42, 'static_tex_alpha': 0.94, 'veil_alpha': 0.92},
}

_NOISE_REFRESH_INTERVAL = 1.0 / 24.0
_noise_cache = {
    'key': (-1, -1),
    'uvs': ((0.0, 0.5), (0.0, 0.0), (0.5, 0.5), (0.5, 0.0)),
    'bars': (),
    'light_tris': (),
    'dark_tris': (),
}


def world_to_uv(wx, wy):
    """Map world (X, Y) onto 180-deg rotated (South-Up) normalized map coordinates (u in [0,1], v_top in [0,1])."""
    u = (MAP_MAX_X - float(wx)) / MAP_SPAN
    v_top = (float(wy) - MAP_MIN_Y) / MAP_SPAN
    return u, v_top


def world_to_minimap(wx, wy, rect=MINIMAP_RECT, clamp_margin=4.0):
    """Project world (X, Y) to 1280x720 canvas pixel coordinates inside rect."""
    rx, ry, rw, rh = rect
    u, v_top = world_to_uv(wx, wy)
    px = rx + u * rw
    py = ry + v_top * rh
    if clamp_margin is not None:
        px = max(rx + clamp_margin, min(rx + rw - clamp_margin, px))
        py = max(ry + clamp_margin, min(ry + rh - clamp_margin, py))
    return px, py


def compute_facing_dir(fwd_x, fwd_y, fallback_x=0.0, fallback_y=-1.0):
    """
    Convert 3D world forward vector (X, Y) into 180-deg rotated (South-Up) 2D canvas unit direction (dx, dy).
    World -Y maps to canvas -Y (up), world +Y maps to canvas +Y (down toward exit),
    and world +X maps to canvas -X (left).
    """
    length = math.hypot(fwd_x, fwd_y)
    if length < 0.08:
        length_fb = math.hypot(fallback_x, fallback_y)
        if length_fb < 1e-4:
            return 0.0, -1.0
        return -float(fallback_x) / length_fb, float(fallback_y) / length_fb
    return -float(fwd_x) / length, float(fwd_y) / length


def _dist_to_hseg(px, py, x0, x1, y):
    cx = max(x0, min(x1, px))
    return math.hypot(px - cx, py - y)


def _is_in_cash_stairwell(px, py, pz):
    """Return True when the player is on/inside the NE 1F dead-end cash staircase."""
    return 53.60 <= px <= 61.50 and -15.00 <= py <= -11.75 and pz >= 0.0


def noise_tier(noise_level):
    """Quantize noise_level [0..1] into discrete visual tiers 0..6."""
    n = float(noise_level)
    if n < 0.01:
        return 0
    if n < 0.21:
        return 1
    if n < 0.35:
        return 2
    if n < 0.53:
        return 3
    if n < 0.74:
        return 4
    if n < 0.99:
        return 5
    return 6


def compute_noise_level(scene_name, player_pos):
    """
    Return minimap static interference level in [0.0, 1.0]:
    - 0.0 on the NE dead-end cash staircase (clear signal all the way down to the cash stack).
    - Mild tiers 1..3 (0.14 -> 0.28 -> 0.42) when passing near the 1F main stairwell mouth.
    - Progressive tiers 4..5 (0.64 -> 0.84) inside the fading upper main stairwell flight.
    - 1.0 (NO SIGNAL) past the fading section, on B1, or in any sub-space ('office', 'power', 'lab').
    - 0.0 elsewhere on 1F (including behind solid stairwell outer walls).
    """
    if scene_name != 'delta' or player_pos is None:
        return 1.0

    px = float(player_pos[0])
    py = float(player_pos[1])
    pz = float(player_pos[2])

    # Keep clear minimap signal on the NE dead-end cash staircase even as Z drops below 3.83m
    if _is_in_cash_stairwell(px, py, pz):
        return 0.0

    # Fading entry flight inside the main 1F<->B1 stairwell before full NO SIGNAL cutoff
    if 34.70 <= px <= 37.35 and -25.80 <= py < -22.70 and pz >= 2.55:
        if py >= -24.25 and pz >= 3.15:
            return 0.64
        return 0.84

    # Past the fading section, descending further, or on B1
    if pz < 3.83:
        return 1.0

    # Past fading boundary inside 1F main stairwell throat
    if 34.70 <= px <= 37.35 and -27.20 <= py <= -22.70:
        return 1.0

    # Mild snow on the open northern approach to the main stairwell mouth, not behind south/east walls
    if py >= -25.20 and not (px > 39.20 and py < -22.20):
        d1 = _dist_to_hseg(px, py, _MAIN_STAIR_MOUTH_X0, _MAIN_STAIR_MOUTH_X1, _MAIN_STAIR_MOUTH_Y)
        for max_d, level in OUTSIDE_NOISE_BANDS:
            if d1 < max_d:
                return level

    return 0.0


def build_arrow_geometry(px, py, dx, dy, tip_len=7.5, wing_len=5.5, wing_half=4.8, notch_len=2.2):
    """
    Build two triangles forming a crisp Valorant/MOBA directional arrow centered at (px, py)
    pointing along unit canvas direction (dx, dy).
    Returns ((tip, left_wing, notch), (tip, notch, right_wing)).
    """
    rx, ry = -dy, dx
    tip = (px + dx * tip_len, py + dy * tip_len)
    left_wing = (px - dx * wing_len + rx * wing_half, py - dy * wing_len + ry * wing_half)
    right_wing = (px - dx * wing_len - rx * wing_half, py - dy * wing_len - ry * wing_half)
    notch = (px - dx * notch_len, py - dy * notch_len)
    return (tip, left_wing, notch), (tip, notch, right_wing)


def build_view_cone_fan(px, py, dx, dy, radius=28.0, half_angle_rad=0.56, segments=10):
    """Build a TRI_FAN point list for the player's forward view-direction FOV sector."""
    base_ang = math.atan2(dy, dx)
    pts = [(px, py)]
    for i in range(segments + 1):
        ang = base_ang - half_angle_rad + (2.0 * half_angle_rad * i) / segments
        pts.append((px + math.cos(ang) * radius, py + math.sin(ang) * radius))
    return pts


def _circle_fan(cx, cy, radius, segments=16):
    pts = [(cx, cy)]
    for i in range(segments + 1):
        ang = (2.0 * math.pi * i) / segments
        pts.append((cx + math.cos(ang) * radius, cy + math.sin(ang) * radius))
    return pts


def _extract_player_pose(ui):
    """Read player world position and canvas facing direction from the active UPBGE scene."""
    scene = getattr(ui, 'scene', None)
    if scene is None:
        return None, (0.0, -1.0)
    player = scene.objects.get('player') or getattr(ui, 'player', None)
    if player is None:
        return None, (0.0, -1.0)

    pos = player.worldPosition
    player_pos = (float(pos[0]), float(pos[1]), float(pos[2]))

    fwd_x, fwd_y = 0.0, -1.0
    fb_x, fb_y = 0.0, -1.0
    try:
        p_fwd = player.worldOrientation.col[1]
        fb_x, fb_y = float(p_fwd[0]), float(p_fwd[1])
    except Exception:
        pass

    cam = scene.objects.get('player_camera_firstperson') or getattr(scene, 'active_camera', None)
    if cam is not None:
        try:
            c_fwd = -cam.worldOrientation.col[2]
            fwd_x, fwd_y = float(c_fwd[0]), float(c_fwd[1])
        except Exception:
            fwd_x, fwd_y = fb_x, fb_y
    else:
        fwd_x, fwd_y = fb_x, fb_y

    return player_pos, compute_facing_dir(fwd_x, fwd_y, fb_x, fb_y)


def _refresh_noise_frame(now_t, noise_level):
    tier = noise_tier(noise_level)
    if tier <= 0:
        return _noise_cache['uvs'], (), (), ()
    spec = _TIER_SPECS[tier]
    bucket = int(now_t / _NOISE_REFRESH_INTERVAL)
    cache_key = (bucket, tier)
    if cache_key != _noise_cache['key']:
        _noise_cache['key'] = cache_key
        rng = random.Random((bucket * 2654435761 + tier * 97531) & 0xFFFFFFFF)
        u0 = rng.uniform(0.0, 0.5)
        v0 = rng.uniform(0.0, 0.5)
        u1 = u0 + 0.5
        v1 = v0 + 0.5
        if rng.random() < 0.5:
            u0, u1 = u1, u0
        if rng.random() < 0.5:
            v0, v1 = v1, v0
        _noise_cache['uvs'] = ((u0, v1), (u0, v0), (u1, v1), (u1, v0))

        rx, ry, rw, rh = MINIMAP_RECT
        bar_count = spec['bars']
        bars = []
        for _ in range(bar_count):
            by = ry + rng.uniform(0.0, rh - 5.0)
            bh = rng.uniform(2.0, 6.0 if tier == 6 else (4.8 if tier >= 4 else 3.2))
            bx = rx + rng.uniform(0.0, rw * 0.25)
            bw = rng.uniform(rw * 0.45, rw - (bx - rx))
            bright = rng.uniform(0.55, 0.96) if rng.random() < 0.65 else rng.uniform(0.04, 0.16)
            bars.append((bx, by, bw, bh, bright))
        _noise_cache['bars'] = tuple(bars)

        count = spec['specks']
        if count > 0:
            light_tris = []
            dark_tris = []
            for _ in range(count):
                sw = rng.uniform(2.0, 3.6)
                sh = rng.uniform(1.8, 2.8)
                sx = rx + rng.uniform(0.0, rw - sw)
                sy = ry + rng.uniform(0.0, rh - sh)
                quad = (
                    (sx, sy), (sx, sy + sh), (sx + sw, sy),
                    (sx + sw, sy), (sx, sy + sh), (sx + sw, sy + sh),
                )
                if rng.random() < 0.56:
                    light_tris.extend(quad)
                else:
                    dark_tris.extend(quad)
            _noise_cache['light_tris'] = tuple(light_tris)
            _noise_cache['dark_tris'] = tuple(dark_tris)
        else:
            _noise_cache['light_tris'] = ()
            _noise_cache['dark_tris'] = ()

    return (
        _noise_cache['uvs'],
        _noise_cache['bars'],
        _noise_cache['light_tris'],
        _noise_cache['dark_tris'],
    )


def _draw_pois(ui, now_t, view=None):
    rx, ry, rw, rh = MINIMAP_RECT
    pulse = 0.5 + 0.5 * math.sin(now_t * 3.4)
    font = ui._ui_font() if hasattr(ui, '_ui_font') else 0
    for idx, (pid, label, (wx, wy), col) in enumerate(MINIMAP_POIS):
        px, py = world_to_minimap(wx, wy, (rx, ry, rw, rh), clamp_margin=5.0)
        p_phase = 0.5 + 0.5 * math.sin(now_t * 3.4 + idx * 1.3)
        outer_r = 7.2 + 1.6 * p_phase
        mid_r = 4.6
        core_r = 2.6
        outer_col, mid_col, core_col, label_col = poi_style(pid, col, view, pulse)
        ui.draw_primitives('TRI_FAN', _circle_fan(px, py, outer_r, 16), outer_col)
        ui.draw_primitives('TRI_FAN', _circle_fan(px, py, mid_r, 14), mid_col)
        ui.draw_primitives('TRI_FAN', _circle_fan(px, py, core_r, 12), core_col)
        if hasattr(ui, 'text'):
            tx = px - 30.0 if px > rx + rw - 42.0 else px + 7.0
            ty = py + 4.0
            ui.text(label, tx + 1.0, ty + 1.0, 11, font=font, color=(0.02, 0.03, 0.04, 0.85))
            ui.text(label, tx, ty, 11, font=font, color=label_col)


def _draw_player_arrow(ui, player_pos, facing_dir):
    px, py = world_to_minimap(player_pos[0], player_pos[1], MINIMAP_RECT, clamp_margin=6.0)
    dx, dy = facing_dir

    # Layered translucent view cone indicating where the player is looking
    outer_cone = build_view_cone_fan(px, py, dx, dy, radius=29.0, half_angle_rad=0.56, segments=12)
    inner_cone = build_view_cone_fan(px, py, dx, dy, radius=19.0, half_angle_rad=0.40, segments=10)
    ui.draw_primitives('TRI_FAN', outer_cone, (0.76, 0.94, 1.00, 0.14))
    ui.draw_primitives('TRI_FAN', inner_cone, (0.86, 0.98, 1.00, 0.20))

    # Crisp dark outline + bright directional arrow
    outline_tris = build_arrow_geometry(px, py, dx, dy, tip_len=9.2, wing_len=6.8, wing_half=6.0, notch_len=2.6)
    inner_tris = build_arrow_geometry(px, py, dx, dy, tip_len=7.2, wing_len=5.2, wing_half=4.4, notch_len=2.0)
    ui.draw_primitives('TRIS', [pt for tri in outline_tris for pt in tri], (0.04, 0.06, 0.08, 0.95))
    ui.draw_primitives('TRIS', [pt for tri in inner_tris for pt in tri], (0.94, 0.99, 0.96, 1.0))


def _draw_static_interference(ui, noise_level, now_t):
    tier = noise_tier(noise_level)
    if tier <= 0:
        return
    spec = _TIER_SPECS[tier]
    uvs, bars, light_tris, dark_tris = _refresh_noise_frame(now_t, noise_level)
    rx, ry, rw, rh = MINIMAP_RECT
    static_tex = ui.static_texture() if hasattr(ui, 'static_texture') else None
    font = ui._ui_font() if hasattr(ui, '_ui_font') else 0

    if tier == 6:
        ui.rectangle(MINIMAP_RECT, (0.04, 0.05, 0.06, spec['veil_alpha']))
        if static_tex is not None and hasattr(ui, 'image_tinted'):
            ui.image_tinted(static_tex, MINIMAP_RECT, (1.0, 1.0, 1.0, spec['static_tex_alpha']), uvs=uvs)
        elif static_tex is not None:
            ui.image(static_tex, MINIMAP_RECT)
        else:
            ui.rectangle(MINIMAP_RECT, (0.45, 0.48, 0.52, 0.75))

        for bx, by, bw, bh, bright in bars:
            ui.rectangle((bx, by, bw, bh), (bright, bright, bright, spec['bar_alpha']))

        blink = 0.65 + 0.35 * abs(math.sin(now_t * 6.5))
        ui.rectangle((rx + 40, ry + rh * 0.5 - 12, rw - 80, 24), (0.03, 0.04, 0.05, 0.86))
        if hasattr(ui, '_draw_centered_text'):
            ui._draw_centered_text('NO SIGNAL', rx + rw * 0.5, ry + rh * 0.5 + 5, 15, font,
                                   color=(0.90, 0.92, 0.94, blink))
    else:
        # Multi-stage progressive signal degradation: dark veil + CRT static texture + snow specks + glitch bars
        ui.rectangle(MINIMAP_RECT, (0.04, 0.05, 0.07, spec['veil_alpha']))
        if spec['static_tex_alpha'] > 0.0 and static_tex is not None and hasattr(ui, 'image_tinted'):
            ui.image_tinted(static_tex, MINIMAP_RECT, (1.0, 1.0, 1.0, spec['static_tex_alpha']), uvs=uvs)
        if light_tris:
            ui.draw_primitives('TRIS', light_tris, (0.92, 0.95, 0.98, spec['speck_alpha']))
        if dark_tris:
            ui.draw_primitives('TRIS', dark_tris, (0.04, 0.05, 0.07, spec['speck_alpha'] * 0.95))
        for bx, by, bw, bh, bright in bars:
            ui.rectangle((bx, by, bw, bh), (bright, bright, bright, spec['bar_alpha']))
        if tier == 5:
            flick = 0.55 + 0.45 * abs(math.sin(now_t * 8.0))
            ui.rectangle((rx + 44, ry + rh * 0.5 - 10, rw - 88, 20), (0.03, 0.04, 0.05, 0.70 * flick))
            if hasattr(ui, '_draw_centered_text'):
                ui._draw_centered_text('WEAK SIGNAL', rx + rw * 0.5, ry + rh * 0.5 + 4, 12, font,
                                       color=(0.92, 0.78, 0.46, 0.92 * flick))


def draw_minimap(ui, view):
    """Render the top-left 1F tactical minimap, POIs with inline labels, player direction arrow, and stepped static."""
    import bge
    import gpu
    gpu.state.blend_set("ALPHA")
    now_t = bge.logic.getRealTime()
    player_pos, facing_dir = _extract_player_pose(ui)
    scene_name = getattr(view, 'scene', 'delta')
    noise = compute_noise_level(scene_name, player_pos)

    p_obj = ui.scene.objects.get('player') if getattr(ui, 'scene', None) is not None else None
    if p_obj is not None:
        p_obj['minimap_noise'] = float(noise)

    # Translucent thin border (4 edge strips) + light translucent backdrop
    fx, fy, fw, fh = MINIMAP_FRAME_RECT
    border_col = (0.52, 0.56, 0.62, 0.50)
    ui.rectangle((fx, fy, fw, 2), border_col)
    ui.rectangle((fx, fy + fh - 2, fw, 2), border_col)
    ui.rectangle((fx, fy + 2, 2, fh - 4), border_col)
    ui.rectangle((fx + fw - 2, fy + 2, 2, fh - 4), border_col)
    ui.rectangle(MINIMAP_RECT, (0.03, 0.04, 0.05, 0.28))

    if noise < 0.99:
        map_tex = ui.minimap_texture() if hasattr(ui, 'minimap_texture') else None
        if map_tex is not None:
            if hasattr(ui, 'image_tinted'):
                ui.image_tinted(map_tex, MINIMAP_RECT, (1.0, 1.0, 1.0, 0.82))
            else:
                ui.image(map_tex, MINIMAP_RECT)
        _draw_pois(ui, now_t, view)
        if player_pos is not None:
            _draw_player_arrow(ui, player_pos, facing_dir)

    if noise > 0.01:
        _draw_static_interference(ui, noise, now_t)
