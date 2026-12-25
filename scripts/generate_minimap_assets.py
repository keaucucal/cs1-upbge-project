# -*- coding: utf-8 -*-
"""Generate 1F tactical minimap floorplan and TV static textures for Delta Building."""

import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "game_ui"))
import minimap  # noqa: E402

GAME_UI_DIR = ROOT / "game_ui"
BLEND_PATH = ROOT / "鬼_動補_1119.blend"
UPBGE_EXE = ROOT.parent / "upbge-0.50-windows-x64" / "blender.exe"

RENDER_SIZE = 1024
FINAL_SIZE = 512

# Interior obstacle boxes on 1F (from ghost_pursuit_controller.py)
F1_OBSTACLE_BOXES = (
    (34.55, 39.48, -27.09, -22.25),  # Main stairwell enclosure
    (34.93, 36.49, -35.17, -29.45),  # Atrium NW bench/planter
    (34.93, 36.49, -42.90, -36.90),  # Atrium SW bench/planter
    (51.05, 52.62, -35.17, -29.45),  # Atrium NE bench/planter
    (51.09, 52.62, -42.90, -36.90),  # Atrium SE bench/planter
    (47.67, 48.92, -22.33, -17.66),  # 1F north lobby display wall & north pillar
    (47.97, 48.66, -26.04, -25.53),  # 1F north lobby south pillar
)

# Open courtyard / atrium hollow void check (inside 1F but unwalkable central shaft)
MAIN_STAIR_BOX = (34.55, 39.48, -27.09, -22.25)
NE_STAIR_BOX = (54.20, 60.75, -14.70, -12.10)


def _w2px(wx, wy, size=RENDER_SIZE):
    u, v_top = minimap.world_to_uv(wx, wy)
    return u * (size - 1), v_top * (size - 1)


def _norm_rect(p0, p1):
    return (min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]))


def _extract_1f_geometry(out_json: Path) -> dict:
    if not BLEND_PATH.is_file() or not UPBGE_EXE.is_file():
        raise FileNotFoundError(f"Missing {BLEND_PATH} or {UPBGE_EXE}")

    py_expr = f"""
import bpy, json
from mathutils import Vector

scene = bpy.context.scene
nav = bpy.data.objects['Navmesh']
mw_nav = nav.matrix_world
f1_tris = []
ne_stair_tris = []
for poly in nav.data.polygons:
    vs = [mw_nav @ nav.data.vertices[vi].co for vi in poly.vertices]
    minz = min(v.z for v in vs)
    cx = sum(v.x for v in vs) / len(vs)
    cy = sum(v.y for v in vs) / len(vs)
    pts = [(round(v.x, 3), round(v.y, 3)) for v in vs]
    if minz >= 2.85:
        f1_tris.append(pts)
    elif 53.5 <= cx <= 63.0 and -15.5 <= cy <= -11.5 and minz >= 0.0:
        ne_stair_tris.append(pts)

# Slice real 1F STATIC meshes at Z=4.05m to get crisp architectural wall segments
slice_z = 4.05
skip_exact = {{
    'Navmesh', 'player', 'Ghost', 'Ghost_Visual', 'Ghost_Armature',
    'Ghost_Upper_Hitbox', 'Reticle_UI', 'Atrium_Upper_Floors', '平面',
    'Stairwell_Railing_Guard', 'V4_Upstairs_Entrance_Closed',
}}
wall_segs = []
for obj in scene.objects:
    if obj.type != 'MESH' or not obj.data or obj.name in skip_exact:
        continue
    low = obj.name.lower()
    if any(tok in low for tok in (
        'ceiling', 'floor', 'fluorescent', 'school_chair', 'decoration_',
        'blackboard', 'board01', 'wetfloor', 'paper', 'dustless', 'choke',
        'glass', 'window', 'stair', 'railing', 'v5_exit_',
    )):
        continue
    mw = obj.matrix_world
    pts = [mw @ Vector(b) for b in obj.bound_box]
    zs = [p.z for p in pts]
    if min(zs) > slice_z or max(zs) < slice_z:
        continue
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    if max(xs) < 13.0 or min(xs) > 72.0 or max(ys) < -64.0 or min(ys) > -5.0:
        continue
    me = obj.data
    w_verts = [mw @ v.co for v in me.vertices]
    for poly in me.polygons:
        hits = []
        v_ids = poly.vertices
        n_v = len(v_ids)
        for i in range(n_v):
            a = w_verts[v_ids[i]]
            b = w_verts[v_ids[(i + 1) % n_v]]
            za, zb = a.z - slice_z, b.z - slice_z
            if (za <= 0.0 and zb >= 0.0) or (za >= 0.0 and zb <= 0.0):
                dz = zb - za
                if abs(dz) < 1e-6:
                    continue
                t = -za / dz
                if 0.0 <= t <= 1.0:
                    hx = a.x + t * (b.x - a.x)
                    hy = a.y + t * (b.y - a.y)
                    hits.append((hx, hy))
        if len(hits) >= 2:
            p0, p1 = hits[0], hits[1]
            d2 = (p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2
            if 0.002 <= d2 <= 400.0:
                wall_segs.append((round(p0[0], 3), round(p0[1], 3), round(p1[0], 3), round(p1[1], 3)))

with open(r'{out_json}', 'w', encoding='utf-8') as f:
    json.dump({{
        'f1_tris': f1_tris,
        'ne_stair_tris': ne_stair_tris,
        'wall_segs': wall_segs,
    }}, f)
print('EXTRACTED_1F_GEOM', len(f1_tris), len(ne_stair_tris), len(wall_segs))
"""
    subprocess.run(
        [str(UPBGE_EXE), "-b", str(BLEND_PATH), "--python-expr", py_expr],
        check=True,
    )
    return json.loads(out_json.read_text(encoding="utf-8"))


def generate_floorplan() -> Path:
    with tempfile.TemporaryDirectory() as tmpdir:
        geom = _extract_1f_geometry(Path(tmpdir) / "geom_1f.json")

    # 1. Build clean solid floor mask from 1F Navmesh + NE stair + solid perimeter walls
    mask = Image.new("L", (RENDER_SIZE, RENDER_SIZE), 0)
    mask_draw = ImageDraw.Draw(mask)
    for tri in geom["f1_tris"]:
        pts = [_w2px(x, y) for x, y in tri]
        mask_draw.polygon(pts, fill=255)
    for tri in geom["ne_stair_tris"]:
        pts = [_w2px(x, y) for x, y in tri]
        mask_draw.polygon(pts, fill=255)

    # Expand walkable Navmesh slightly (~0.45m) so walls meet walkable floor cleanly without gap
    # 0.45m / 55.0m * 1024px ≈ 8.4 px -> MaxFilter(9)
    mask = mask.filter(ImageFilter.MaxFilter(9))
    mask_draw = ImageDraw.Draw(mask)

    # Cut out interior obstacle footprints cleanly (benches, lobby wall/pillars, stairwell shaft)
    for x0, x1, y0, y1 in F1_OBSTACLE_BOXES:
        p0 = _w2px(x0, y1)
        p1 = _w2px(x1, y0)
        mask_draw.rectangle(_norm_rect(p0, p1), fill=0)

    # Compute inner-edge ambient distance shading (like Valorant minimap subtle depth)
    edge_blur = mask.filter(ImageFilter.GaussianBlur(radius=9))

    # 2. Compose translucent dark-grey floorplan over semi-transparent slate backdrop
    img = Image.new("RGBA", (RENDER_SIZE, RENDER_SIZE), (12, 15, 19, 96))
    draw = ImageDraw.Draw(img, "RGBA")

    # Very faint tactical blueprint gridlines
    grid_step = RENDER_SIZE // 8
    for g in range(grid_step, RENDER_SIZE, grid_step):
        draw.line((g, 0, g, RENDER_SIZE), fill=(28, 34, 42, 58), width=1)
        draw.line((0, g, RENDER_SIZE, g), fill=(28, 34, 42, 58), width=1)

    # Paint walkable floor in translucent dark grey with subtle ambient inner-edge gradient
    base_px = img.load()
    m_px = mask.load()
    b_px = edge_blur.load()
    for py in range(RENDER_SIZE):
        for px in range(RENDER_SIZE):
            if m_px[px, py] > 128:
                shade = b_px[px, py] / 255.0
                r = int(50 + 18 * shade)
                g = int(54 + 18 * shade)
                b = int(60 + 18 * shade)
                base_px[px, py] = (r, g, b, 172)

    # Draw main stairwell with fading descending entry + NE dead-end stair zone
    for box, orient in ((MAIN_STAIR_BOX, "main"), (NE_STAIR_BOX, "ne")):
        x0, x1, y0, y1 = box
        tl, br = _norm_rect(_w2px(x0, y1), _w2px(x1, y0))[:2], _norm_rect(_w2px(x0, y1), _w2px(x1, y0))[2:]
        if orient == "main":
            # Descending flight (X=34.80..37.25, Y=-22.25 -> -26.60) fades away from 1F mouth into backdrop
            p_mouth_a = _w2px(34.80, -22.25)
            p_end_b = _w2px(37.25, -26.60)
            fx0 = min(p_mouth_a[0], p_end_b[0])
            fx1 = max(p_mouth_a[0], p_end_b[0])
            mouth_y = p_mouth_a[1]
            end_y = p_end_b[1]
            y_min = int(round(min(mouth_y, end_y)))
            y_max = int(round(max(mouth_y, end_y)))
            span_y = max(1.0, abs(end_y - mouth_y))
            stair_ov = Image.new("RGBA", (RENDER_SIZE, RENDER_SIZE), (0, 0, 0, 0))
            ov_draw = ImageDraw.Draw(stair_ov, "RGBA")
            for yi in range(y_min, y_max + 1):
                s = abs(yi - mouth_y) / span_y
                fade = max(0.0, (1.0 - s) ** 1.55)
                fr = int(12 + (58 - 12) * fade)
                fg = int(15 + (62 - 15) * fade)
                fb = int(19 + (68 - 19) * fade)
                fa = int(96 + (172 - 96) * fade)
                ov_draw.line((fx0 + 2, yi, fx1 - 2, yi), fill=(fr, fg, fb, fa), width=1)
                rail_a = int(96 + (205 - 96) * fade)
                rail_r = int(12 + (142 - 12) * fade)
                rail_g = int(15 + (148 - 15) * fade)
                rail_b = int(19 + (156 - 19) * fade)
                ov_draw.line((fx0, yi, fx0 + 2, yi), fill=(rail_r, rail_g, rail_b, rail_a), width=1)
                ov_draw.line((fx1 - 2, yi, fx1, yi), fill=(rail_r, rail_g, rail_b, rail_a), width=1)
            hi_off = -2 if end_y > mouth_y else 2
            for i in range(8):
                s = 0.08 + i * 0.12
                sy = mouth_y + (end_y - mouth_y) * s
                fade = max(0.0, (1.0 - s) ** 1.55)
                tr_a = int(96 + (195 - 96) * fade)
                tr_r = int(12 + (22 - 12) * fade)
                tr_g = int(15 + (25 - 15) * fade)
                tr_b = int(19 + (29 - 19) * fade)
                ov_draw.line((fx0 + 3, sy, fx1 - 3, sy), fill=(tr_r, tr_g, tr_b, tr_a), width=3)
                hi_a = int(96 + (135 - 96) * fade)
                hi_r = int(12 + (106 - 12) * fade)
                hi_g = int(15 + (112 - 15) * fade)
                hi_b = int(19 + (120 - 19) * fade)
                ov_draw.line((fx0 + 3, sy + hi_off, fx1 - 3, sy + hi_off), fill=(hi_r, hi_g, hi_b, hi_a), width=1)
            img = Image.alpha_composite(img, stair_ov)
            draw = ImageDraw.Draw(img, "RGBA")
            # Blocked upstairs half (separated cleanly from descending flight)
            bx0, by0, bx1, by1 = _norm_rect(_w2px(37.25, -22.25), _w2px(39.48, -27.09))
            if bx1 <= fx0 + 4:
                bx1 = max(bx0 + 1, bx1 - 2)
            elif bx0 >= fx1 - 4:
                bx0 = min(bx1 - 1, bx0 + 2)
            draw.rectangle((bx0, by0, bx1, by1), fill=(24, 28, 34, 155), outline=(124, 130, 138, 175), width=2)
        else:
            draw.rectangle((tl[0], tl[1], br[0], br[1]), fill=(40, 42, 36, 172))
            step_n = 7
            for i in range(1, step_n):
                sx = tl[0] + (br[0] - tl[0]) * (i / step_n)
                draw.line((sx, tl[1] + 4, sx, br[1] - 4), fill=(24, 26, 22, 190), width=3)
            draw.rectangle((tl[0], tl[1], br[0], br[1]), outline=(122, 120, 102, 185), width=3)

    # Interior solid obstacle blocks (benches, lobby wall/pillars)
    for x0, x1, y0, y1 in F1_OBSTACLE_BOXES[1:]:
        rect = _norm_rect(_w2px(x0, y1), _w2px(x1, y0))
        draw.rectangle(rect, fill=(26, 30, 36, 182), outline=(136, 142, 150, 200), width=3)

    # Architectural outer dark stroke then light-grey wall outline from sliced 1F walls
    px_segs = [(_w2px(x0, y0), _w2px(x1, y1)) for x0, y0, x1, y1 in geom["wall_segs"]]
    for p0, p1 in px_segs:
        draw.line((p0[0], p0[1], p1[0], p1[1]), fill=(14, 18, 22, 160), width=6)
    for p0, p1 in px_segs:
        draw.line((p0[0], p0[1], p1[0], p1[1]), fill=(142, 148, 156, 215), width=3)

    # Subtle room/landmark floor accents matching Reference 1's clean tactical look
    # Subtle highlight strip on main north exit threshold
    ex0, ex1 = _w2px(43.05, -12.25), _w2px(45.41, -12.65)
    draw.rectangle(_norm_rect(ex0, ex1), fill=(62, 104, 82, 170))

    final_img = img.resize((FINAL_SIZE, FINAL_SIZE), Image.Resampling.LANCZOS)
    out_path = GAME_UI_DIR / "minimap_1f.png"
    final_img.save(out_path, "PNG")
    return out_path


def generate_static_noise() -> Path:
    """Create a 512x512 crisp monochrome CRT/TV snow static texture with scanline modulation."""
    rng = random.Random(20261209)
    size = FINAL_SIZE
    img = Image.new("RGBA", (size, size))
    px = img.load()

    # Pre-generate row scanline jitter & dark/bright band weights
    row_bias = []
    for y in range(size):
        scan = -16 if (y % 3 == 0) else 10
        band = rng.randint(-28, 28) if rng.random() < 0.14 else 0
        row_bias.append(scan + band)

    # Generate 2x2 crisp snow blocks with alpha variation so partial interference keeps map readable
    # while full-noise dark backdrop renders dense CRT static.
    for y in range(0, size, 2):
        rb = row_bias[y]
        for x in range(0, size, 2):
            v = rng.randint(18, 245) + rb
            if rng.random() < 0.09:
                v = 252 if rng.random() < 0.55 else 8
            v = max(0, min(255, v))
            # Sparse/varying alpha: bright snow specks are dense, midtones semi-transparent
            if v >= 205 or v <= 36:
                a = rng.randint(200, 255)
            else:
                a = rng.randint(85, 185)
            # Slight cool phosphor tint
            c = (max(0, v - 4), v, min(255, v + 5), a)
            px[x, y] = c
            px[x + 1, y] = c
            px[x, y + 1] = c
            px[x + 1, y + 1] = c

    out_path = GAME_UI_DIR / "minimap_static.png"
    img.save(out_path, "PNG")
    return out_path


if __name__ == "__main__":
    p1 = generate_floorplan()
    p2 = generate_static_noise()
    print("Generated:", p1, p2)
