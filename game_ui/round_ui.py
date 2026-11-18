"""Title, objective, and round results for the Delta UPBGE test scene."""

from collections import OrderedDict

import bge

UI_NAME = "Delta Round UI"
PLAYER_NAME = "球體"
GAME_CAMERA = "REAL_Camera_Courtyard"
TITLE_CAMERA = "REAL_Camera_Exterior"
PHASE = "round_phase"
RETRY_KEY = "delta_round_ui_retry"
TITLE, PLAYING, SUCCESS, FAILURE = "title", "playing", "success", "failure"
LABELS = ("title", "start", "objective", "success", "failure", "retry", "menu")

# Rectangles use a 1280 × 720 reference canvas with a top-left origin.
BUTTONS = {
    TITLE: (("start", (112, 386, 262, 62)),),
    SUCCESS: (("menu", (509, 404, 262, 62)),),
    FAILURE: (
        ("retry", (362, 404, 262, 62)),
        ("menu", (656, 404, 262, 62)),
    ),
}


def is_playing(scene):
    return scene.objects[UI_NAME].get(PHASE) == PLAYING


def center_mouse():
    bge.render.setMousePosition(
        bge.render.getWindowWidth() // 2, bge.render.getWindowHeight() // 2
    )


def finish_round(scene, outcome):
    """Accept the first success or failure reported during active play."""
    if outcome not in (SUCCESS, FAILURE):
        raise ValueError(f"Unknown round outcome: {outcome}")
    if not is_playing(scene):
        return False
    scene.objects[UI_NAME][PHASE] = outcome
    return True


class RoundUI(bge.types.KX_PythonComponent):
    args = OrderedDict([("Development shortcuts", True)])

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.player = self.scene.objects[PLAYER_NAME]
        self.debug = args["Development shortcuts"]
        self.shaders = None
        self.displayed_phase = None
        retry = bge.logic.globalDict.pop(RETRY_KEY, False)
        self.object[PHASE] = PLAYING if retry else TITLE
        self.sync_phase()
        self.scene.post_draw.append(self.draw)

    def sync_phase(self):
        phase = self.object[PHASE]
        if phase == self.displayed_phase:
            return

        playing = phase == PLAYING
        self.scene.active_camera = self.scene.objects[
            TITLE_CAMERA if phase == TITLE else GAME_CAMERA
        ]
        if playing:
            if self.displayed_phase == TITLE:
                self.player.restorePhysics()
            center_mouse()
        else:
            self.player.suspendPhysics()
        bge.render.showMouse(not playing)
        self.displayed_phase = phase

    def activate(self, action):
        if action == "start":
            self.object[PHASE] = PLAYING
        else:
            if action == "retry":
                bge.logic.globalDict[RETRY_KEY] = True
            self.scene.restart()
        self.sync_phase()

    @staticmethod
    def canvas():
        width = max(1, bge.render.getWindowWidth())
        height = max(1, bge.render.getWindowHeight())
        scale = min(width / 1280, height / 720)
        return width, height, scale, (width - 1280 * scale) / 2, (height - 720 * scale) / 2

    def hovered_button(self, phase):
        width, height, scale, left, top = self.canvas()
        mouse_x, mouse_y = bge.logic.mouse.position
        x, y = (mouse_x * width - left) / scale, (mouse_y * height - top) / scale
        for action, (bx, by, bw, bh) in BUTTONS[phase]:
            if bx <= x < bx + bw and by <= y < by + bh:
                return action
        return None

    def update(self):
        phase_changed = self.object[PHASE] != self.displayed_phase
        self.sync_phase()
        if phase_changed:
            return
        phase = self.object[PHASE]
        keys = bge.logic.keyboard.inputs
        if phase == PLAYING:
            if self.debug:
                if keys[bge.events.F6KEY].activated:
                    finish_round(self.scene, SUCCESS)
                elif keys[bge.events.F7KEY].activated:
                    finish_round(self.scene, FAILURE)
            self.sync_phase()
            return

        if keys[bge.events.ENTERKEY].activated:
            self.activate(BUTTONS[phase][0][0])
        elif bge.logic.mouse.inputs[bge.events.LEFTMOUSE].activated:
            action = self.hovered_button(phase)
            if action:
                self.activate(action)

    def vertices(self, rect):
        width, height, scale, left, top = self.canvas()
        x, y, w, h = rect
        x0, x1 = (left + x * scale) * 2 / width - 1, (left + (x + w) * scale) * 2 / width - 1
        y0, y1 = 1 - (top + y * scale) * 2 / height, 1 - (top + (y + h) * scale) * 2 / height
        return ((x0, y0, 0), (x0, y1, 0), (x1, y0, 0), (x1, y1, 0))

    def rectangle(self, rect, color):
        shader = self.shaders[0]
        shader.bind()
        shader.uniform_float("color", color)
        self.batch(shader, "TRI_STRIP", {"pos": self.vertices(rect)}).draw(shader)

    def label(self, name, center_x, center_y, height):
        shader = self.shaders[1]
        row = LABELS.index(name)
        v0, v1 = 1 - row / len(LABELS), 1 - (row + 1) / len(LABELS)
        width = height * 640 / 112
        rect = (center_x - width / 2, center_y - height / 2, width, height)
        shader.bind()
        shader.uniform_sampler("image", self.texture)
        self.batch(
            shader, "TRI_STRIP",
            {"pos": self.vertices(rect), "texCoord": ((0, v0), (0, v1), (1, v0), (1, v1))},
        ).draw(shader)

    def draw(self):
        import bpy
        import gpu
        from gpu_extras.batch import batch_for_shader
        from mathutils import Matrix

        if self.shaders is None:
            self.shaders = (
                gpu.shader.from_builtin("UNIFORM_COLOR"), gpu.shader.from_builtin("IMAGE")
            )
            self.texture = gpu.texture.from_image(bpy.data.images["Delta UI Labels"])
            self.batch = batch_for_shader

        blend = gpu.state.blend_get()
        depth = gpu.state.depth_test_get()
        gpu.state.blend_set("ALPHA")
        gpu.state.depth_test_set("NONE")
        try:
            with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                gpu.matrix.load_identity()
                gpu.matrix.load_projection_matrix(Matrix.Identity(4))
                self.draw_screen(self.object[PHASE])
        finally:
            gpu.state.depth_test_set(depth)
            gpu.state.blend_set(blend)

    def draw_screen(self, phase):
        if phase == PLAYING:
            self.rectangle((428, 34, 424, 58), (0.025, 0.035, 0.045, 0.85))
            self.label("objective", 640, 63, 37)
            return

        # Overscan the reference canvas so the dimmer also covers wide windows.
        self.rectangle((-4096, -4096, 9472, 8912), (0.016, 0.023, 0.031, 0.71))
        if phase == TITLE:
            self.rectangle((112, 241, 54, 4), (0.67, 0.29, 0.19, 1))
            self.label("title", 237, 311, 116)
        else:
            accent = (0.30, 0.68, 0.58, 1) if phase == SUCCESS else (0.67, 0.29, 0.19, 1)
            self.rectangle((612, 242, 56, 4), accent)
            self.label(phase, 640, 311, 102)

        hovered = self.hovered_button(phase)
        for index, (action, rect) in enumerate(BUTTONS[phase]):
            x, y, width, height = rect
            color = (0.38, 0.18, 0.14, 1) if index == 0 else (0.14, 0.18, 0.20, 1)
            if action == hovered:
                color = tuple(channel + 0.12 for channel in color[:3]) + (1,)
            self.rectangle(rect, color)
            self.label(action, x + width / 2, y + height / 2, 37)
