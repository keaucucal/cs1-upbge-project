# -*- coding: utf-8 -*-
"""Generate 2D textures for the interactive exam paper and 3D NT$1000 cash stack."""

import math
import random
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GAME_UI_DIR = ROOT / "game_ui"
FONT_PATH = ROOT / "assets" / "fonts" / "NotoSansTC.ttf"
SCRATCH_PUZZLE = Path(
    r"C:\Users\yokan\.gemini\antigravity\brain\70fc5c94-49b6-4c7e-9f41-c1fab8255e67\scratch\puzzle.png"
)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    if FONT_PATH.is_file():
        return ImageFont.truetype(str(FONT_PATH), size)
    return ImageFont.load_default()


def _extract_puzzle_from_lab(dest: Path) -> bool:
    lab_blend = ROOT / "3d建模" / "遊戲場景三lab.blend"
    blender_exe = ROOT.parent / "upbge-0.50-windows-x64" / "blender.exe"
    if not lab_blend.is_file() or not blender_exe.is_file():
        return False
    expr = (
        "import bpy; img=bpy.data.images['puzzle.png']; "
        f"img.filepath_raw=r'{dest}'; img.file_format='PNG'; img.save()"
    )
    subprocess.run(
        [str(blender_exe), "-b", str(lab_blend), "--python-expr", expr],
        check=True,
    )
    return dest.is_file()


def generate_exam_paper() -> Path:
    out_path = GAME_UI_DIR / "exam_paper.png"
    base_candidates = [
        ROOT / "3d建模" / "textures" / "puzzle.png",
        SCRATCH_PUZZLE,
    ]
    src_img = None
    for cand in base_candidates:
        if cand.is_file():
            src_img = Image.open(cand).convert("RGBA")
            break
    if src_img is None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_png = Path(tmpdir) / "puzzle.png"
            if not _extract_puzzle_from_lab(tmp_png):
                raise FileNotFoundError("Could not locate or extract puzzle.png from lab blend")
            src_img = Image.open(tmp_png).convert("RGBA")

    draw = ImageDraw.Draw(src_img)
    # Match inner paper background RGB (213, 207, 181) over old terminal instructions
    draw.rectangle((100, 1600, 1300, 1880), fill=(213, 207, 181, 255))

    font = _load_font(44)
    text_color = (36, 40, 36, 255)
    lines = [
        (1625, "請點選 YES 或 NO 作答。"),
        (1695, "驗證通過後：撤銷會長權限並解除正門門禁。"),
        (1765, "（無需助教 USB 即可直接離館）"),
    ]
    for y, line in lines:
        draw.text((128, y), line, font=font, fill=text_color)

    src_img.save(out_path, "PNG")
    return out_path


def generate_cash_bill_texture() -> Path:
    """Create a 1024x512 RGBA NT$1000-style banknote texture with realistic guilloche & security strip."""
    w, h = 1024, 512
    rng = random.Random(1119)
    img = Image.new("RGBA", (w, h), (212, 223, 234, 255))
    px = img.load()

    # Subtle paper fiber grain & slight aged vignette
    for y in range(h):
        ny = abs(y - h * 0.5) / (h * 0.5)
        for x in range(w):
            nx = abs(x - w * 0.5) / (w * 0.5)
            vignette = max(0.0, (nx * nx + ny * ny) * 0.08)
            grain = rng.randint(-7, 7)
            r = max(0, min(255, int(212 * (1.0 - vignette) + grain)))
            g = max(0, min(255, int(223 * (1.0 - vignette) + grain)))
            b = max(0, min(255, int(234 * (1.0 - vignette) + grain)))
            px[x, y] = (r, g, b, 255)

    draw = ImageDraw.Draw(img, "RGBA")
    indigo = (24, 52, 94, 255)
    mid_blue = (53, 93, 148, 255)
    soft_blue = (126, 156, 194, 180)
    pale_tint = (182, 200, 222, 200)

    # Outer border & ornamental inner guilloche frame
    draw.rectangle((18, 18, w - 19, h - 19), outline=indigo, width=8)
    draw.rectangle((34, 34, w - 35, h - 35), outline=mid_blue, width=3)
    draw.rectangle((44, 44, w - 45, h - 45), outline=soft_blue, width=2)

    # Repeating wave pattern along inner horizontal borders
    for x in range(52, w - 52, 8):
        y_top = int(56 + 6 * math.sin(x * 0.14))
        y_bot = int(h - 56 + 6 * math.sin(x * 0.14))
        draw.ellipse((x - 3, y_top - 3, x + 3, y_top + 3), outline=mid_blue, width=1)
        draw.ellipse((x - 3, y_bot - 3, x + 3, y_bot + 3), outline=mid_blue, width=1)

    # Subtle central circular medallion & mountain/globe engraving motif
    cx, cy = 480, 265
    for rad in (145, 132, 110, 74):
        draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=soft_blue, width=2)
    for deg in range(0, 360, 15):
        ang = math.radians(deg)
        x1 = cx + math.cos(ang) * 74
        y1 = cy + math.sin(ang) * 74
        x2 = cx + math.cos(ang) * 145
        y2 = cy + math.sin(ang) * 145
        draw.line((x1, y1, x2, y2), fill=pale_tint, width=1)

    # Stylized mountain ridge & observatory dome inside medallion
    draw.polygon(
        [(360, 325), (435, 225), (490, 275), (545, 210), (605, 325)],
        fill=(165, 187, 214, 185),
        outline=mid_blue,
    )
    draw.ellipse((460, 195, 500, 235), fill=(196, 212, 230, 220), outline=indigo, width=2)

    # Metallic holographic vertical security ribbon on right-center
    sec_x0, sec_x1 = 720, 756
    for y in range(44, h - 44):
        shimmer = int(178 + 38 * math.sin(y * 0.12))
        col = (shimmer - 16, shimmer - 6, min(255, shimmer + 18), 255)
        draw.line((sec_x0, y, sec_x1, y), fill=col, width=1)
    draw.rectangle((sec_x0, 44, sec_x1, h - 44), outline=(105, 128, 158, 255), width=2)

    # Watermark oval on left
    draw.ellipse((86, 150, 260, 380), fill=(224, 232, 240, 255), outline=(168, 184, 206, 255), width=2)
    draw.ellipse((114, 185, 232, 345), outline=(188, 202, 218, 255), width=2)

    # Typography
    font_num_big = _load_font(68)
    font_num_med = _load_font(54)
    font_title = _load_font(44)
    font_sub = _load_font(26)
    font_serial = _load_font(28)

    draw.text((66, 62), "1000", font=font_num_big, fill=indigo, stroke_width=2, stroke_fill=indigo)
    draw.text((w - 228, 62), "1000", font=font_num_med, fill=indigo, stroke_width=2, stroke_fill=indigo)
    draw.text((w - 245, h - 148), "1000", font=font_num_big, fill=indigo, stroke_width=2, stroke_fill=indigo)
    draw.text((340, 62), "壹仟圓", font=font_title, fill=indigo, stroke_width=1, stroke_fill=indigo)
    draw.text((322, 114), "DELTA UNIVERSITY BANK", font=font_sub, fill=mid_blue, stroke_width=1, stroke_fill=mid_blue)
    draw.text((68, h - 108), "AB 041982 K", font=font_serial, fill=(138, 42, 42, 235), stroke_width=1, stroke_fill=(138, 42, 42, 235))
    draw.text((776, 128), "AB 041982 K", font=font_serial, fill=(138, 42, 42, 235), stroke_width=1, stroke_fill=(138, 42, 42, 235))

    # Subtle weathered fold crease down center (alpha-composited)
    draw.line((w // 2, 18, w // 2, h - 18), fill=(135, 146, 160, 75), width=3)

    out_path = GAME_UI_DIR / "cash_bill_tex.png"
    img.save(out_path, "PNG")
    return out_path


def generate_cash_band_texture() -> Path:
    """Create a 512x256 RGBA currency strap texture labeled 'NT$ 100,000' and '系學會費'."""
    w, h = 512, 256
    rng = random.Random(2026)
    img = Image.new("RGBA", (w, h), (239, 233, 216, 255))
    px = img.load()
    for y in range(h):
        for x in range(w):
            grain = rng.randint(-6, 6)
            px[x, y] = (
                max(0, min(255, 239 + grain)),
                max(0, min(255, 233 + grain)),
                max(0, min(255, 216 + grain)),
                255,
            )

    draw = ImageDraw.Draw(img, "RGBA")
    cobalt = (28, 66, 128, 255)
    gold_accent = (176, 134, 46, 255)
    draw.rectangle((0, 0, w - 1, 24), fill=cobalt)
    draw.rectangle((0, h - 25, w - 1, h - 1), fill=cobalt)
    draw.rectangle((0, 28, w - 1, 32), fill=gold_accent)
    draw.rectangle((0, h - 33, w - 1, h - 29), fill=gold_accent)

    font_main = _load_font(44)
    font_amount = _load_font(34)

    # Center text inside UV region (top face maps around center of texture)
    navy = (22, 36, 68, 255)
    crimson = (138, 30, 30, 255)
    draw.text((168, 64), "系學會費", font=font_main, fill=navy, stroke_width=2, stroke_fill=navy)
    draw.text((146, 130), "NT$ 100,000", font=font_amount, fill=crimson, stroke_width=1, stroke_fill=crimson)

    out_path = GAME_UI_DIR / "cash_band_tex.png"
    img.save(out_path, "PNG")
    return out_path


def main():
    exam = generate_exam_paper()
    bill = generate_cash_bill_texture()
    band = generate_cash_band_texture()
    print("GENERATED:", exam, bill, band)


if __name__ == "__main__":
    main()
