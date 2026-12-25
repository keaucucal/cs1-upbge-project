"""Delta Nightmare title screen. Coordinates use a 1280 x 720 top-left canvas."""
import math
import os
import time

import bge
import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix

WHITE = (.95, .94, .90, 1)
GREY = (.66, .68, .68, 1)


def layout():
    w, h = bge.render.getWindowWidth(), bge.render.getWindowHeight()
    scale = min(w / 1280, h / 720)
    return w, h, scale, (w - 1280 * scale) / 2, (h - 720 * scale) / 2


def gaze(x, y):
    dx, dy = (x - 902) / 883, (y - 346) / 883
    distance = math.sqrt(dx * dx + dy * dy + .0625)
    return 121 * dx / distance, 58 * dy / distance


class StoryArt:
    def __init__(self):
        self.textures = {}
        self.font = 0
        self.x = self.y = 0
        self.last_time = time.monotonic()

    def load(self):
        self.solid = gpu.shader.from_builtin("UNIFORM_COLOR")
        self.image = gpu.shader.from_builtin("IMAGE")
        for name in ("sclera", "iris", "mask", "marker", "handset", "wordmark", "smear"):
            self.textures[name] = gpu.texture.from_image(bpy.data.images["Delta Menu " + name])
        for path in ("/System/Library/Fonts/STHeiti Light.ttc", "C:/Windows/Fonts/msjh.ttc",
                     bpy.utils.system_resource('DATAFILES', path="fonts/Noto Sans CJK Regular.woff2")):
            if path and os.path.isfile(path):
                font = blf.load(path)
                if font >= 0:
                    self.font = font
                    break

        self.display = self.font
        for path in ("/System/Library/Fonts/STHeiti Medium.ttc", "C:/Windows/Fonts/msjhbd.ttc"):
            if os.path.isfile(path):
                face = blf.load(path)
                if face >= 0:
                    self.display = face
                    break

    def quad(self, x, y, w, h, color=None, texture=None):
        gpu.state.blend_set("ALPHA")
        shader = self.image if texture else self.solid
        shader.bind()
        data = {"pos": [(x, 720-y, 0), (x, 720-y-h, 0), (x+w, 720-y, 0), (x+w, 720-y-h, 0)]}
        if texture:
            shader.uniform_sampler("image", self.textures[texture])
            data["texCoord"] = [(0, 1), (0, 0), (1, 1), (1, 0)]
        else:
            shader.uniform_float("color", color)
        batch_for_shader(shader, "TRI_STRIP", data).draw(shader)

    def text(self, text, x, y, size=22, color=WHITE, *, center=False, display=False):
        face = self.display if display else self.font
        with gpu.matrix.push_pop():
            gpu.matrix.scale_uniform(1 / self.scale)
            blf.size(face, size * self.scale)
            offset = blf.dimensions(face, text)[0] / 2 if center else 0
            blf.position(face, round(x * self.scale - offset), round((720-y) * self.scale), 0)
            blf.color(face, *color)
            blf.draw(face, text)

    def eye_background(self, ui):
        now = time.monotonic()
        weight = 1 - math.exp(-10.5 * (now - self.last_time))
        self.last_time = now
        tx, ty = gaze(*ui.mouse_canvas_pos())
        self.x += (tx - self.x) * weight
        self.y += (ty - self.y) * weight
        self.quad(-5000, -5000, 11280, 10720, (.016, .027, .035, 1))
        self.quad(460.5, -95.5, 883, 883, texture="sclera")
        width = 265 * (1 - abs(self.x) / 1100)
        self.quad(902 + self.x * .736 - width/2, 213.5 + self.y * .736, width, 265, texture="iris")
        self.quad(460.5, -95.5, 883, 883, texture="mask")

    def title(self, ui, rows, hovered):
        self.eye_background(ui)
        self.quad(95, 78, 428, 175, texture="wordmark")
        volume = "靜音" if ui.audio.muted else f"{ui.audio.master_volume:.0%}"
        labels = {
            "crosshair": "純準心模式開始", "camera": "攝影機模式開始",
            "volume_menu": "音量設定     " + volume,
            "difficulty_menu": f"難易度     {ui.difficulty_name}",
        }
        for action, rect in rows:
            self.option(rect, labels[action], action == hovered)
        self.text("第四組    /    DELTA NIGHTMARE", 927, 665, 16, GREY)

    def difficulty(self, ui, levels, rows):
        self.eye_background(ui)
        self.text("難 易 度", 132, 172, 46, WHITE, display=True)
        self.quad(135, 198, 54, 2, (.82, .24, .15, 1))
        for i, ((name, _, _), (x, y, w, h)) in enumerate(zip(levels, rows)):
            cy = y + h/2
            active = i == ui.pending_level
            if active:
                self.quad(x-44, cy-30, w+18, 62, texture="smear")
                self.quad(x-24, cy-8, 30, 17, texture="marker")
            self.text(name, x+24, cy+11, 31, WHITE if active else (.78,.76,.71,1), display=True)

            if name == "故事":
                self.text("不會重來，受驚兩次後會長退場", x+108, cy+7, 18, WHITE)

    def option(self, rect, label, active, cold=False):
        x, y, w, h = rect
        cy = y + h/2
        if active:
            if cold:
                self.quad(x, cy-13, 3, 26, (.63,.87,.85,1))
            else:
                self.quad(x-44, cy-26, w+18, 54, texture="smear")
                self.quad(x-24, cy-8, 30, 17, texture="marker")
        self.text(label, x+24, cy+9, 26, WHITE if active else (.78,.76,.71,1), display=True)

    def volume(self, ui, controls, active):
        self.eye_background(ui)
        self.text("音 量 設 定", 132, 172, 46, WHITE, display=True)
        self.quad(135, 198, 54, 2, (.82,.24,.15,1))
        x, y, w, h = controls['vol_slider']
        cy = y + h/2
        amount = ui.audio.master_volume
        color = GREY if ui.audio.muted else (1.,.38,.25,1.)
        self.text(f"{amount:.0%}", x+w/2, cy-32, 24, color, center=True)
        self.quad(x, cy-2, w, 4, (.28,.25,.23,1))
        self.quad(x, cy-2, w*amount, 4, color)
        self.quad(x+w*amount-3, cy-10, 6, 20, WHITE)
        for action, symbol in (('vol_down','−'), ('vol_up','+')):
            bx, by, bw, bh = controls[action]
            self.text(symbol, bx+bw/2, by+bh/2+10, 32,
                      color if active == action else WHITE, center=True)
        self.option(controls['vol_mute'], '解除靜音' if ui.audio.muted else '靜音', active == 'vol_mute')
        self.option(controls['vol_test'], '試聽', active == 'vol_test')
        self.option(controls['vol_close'], '返回', active == 'vol_close')

    def notice(self, ui, title, actions):
        self.eye_background(ui)
        self.quad(-5000, -5000, 11280, 10720, (.008,.011,.013,.52))
        self.text(title, 131, 318, 37, WHITE, display=True)
        self.quad(134, 347, 54, 2, (.82,.24,.15,1))
        self.text(actions, 134, 409, 21, (.87,.8,.74,1))

    def result(self, ui, outcome, rows, active):
        cold = outcome == 'exam'
        if outcome == 'failure':
            # Leave the final capture pose visible behind the result.
            self.quad(-5000, -5000, 11280, 10720, (.095,.006,.005,.56))
            self.quad(-5000, -5000, 11280, 10720, (.009,.002,.002,.38))
            accent = (1.,.29,.2,1)
            title = '逃 脫 失 敗'
        elif cold:
            self.quad(-5000, -5000, 11280, 10720, (.016,.027,.035,1))
            self.quad(460.5, -95.5, 883, 883, texture="mask")
            self.quad(-5000, -5000, 11280, 10720, (.024,.058,.07,.54))
            # A tapered closed lid inside the same engraved ring as the title.
            points = []
            for i in range(81):
                t = i/40 - 1
                y = 374 - 68*(1-t*t)
                points.extend(((902+288*t, y), (902+288*t, y+4*(1-t*t))))
            self.solid.bind()
            self.solid.uniform_float('color', (.61,.79,.8,.72))
            batch_for_shader(self.solid, 'TRI_STRIP', {'pos': points}).draw(self.solid)
            accent = (.76,.92,.93,1)
            title = '權 限 撤 銷'
        else:
            self.eye_background(ui)
            self.quad(-5000, -5000, 11280, 10720, (.05,.004,.006,.40))
            accent = WHITE
            title = '逃 脫 成 功'
        self.text(title, 124, 288, 63, accent, display=True)
        self.quad(132, 326, 70, 2, (.64,.82,.85,1) if cold else (.82,.24,.15,1))
        for action, rect in rows:
            self.option(rect, '再試一次' if action == 'retry' else '回主選單', action == active, cold)

    def draw(self, paint):
        if not self.textures:
            self.load()
        w, h, s, left, top = layout()
        if not s:
            return
        self.scale = s
        blend, depth = gpu.state.blend_get(), gpu.state.depth_test_get()
        try:
            gpu.state.depth_test_set("NONE")
            gpu.state.blend_set("ALPHA")
            with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                gpu.matrix.load_identity()
                gpu.matrix.load_projection_matrix(Matrix(((2*s/w, 0, 0, 2*left/w-1),
                                                          (0, 2*s/h, 0, 2*top/h-1),
                                                          (0, 0, -1, 0), (0, 0, 0, 1))))
                paint()
        finally:
            gpu.state.blend_set(blend)
            gpu.state.depth_test_set(depth)
