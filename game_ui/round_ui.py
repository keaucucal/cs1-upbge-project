"""Title, objective, and round results for the Delta UPBGE test scene."""

from collections import OrderedDict

import bge
import intro
import escape_runtime
import round_camera

UI_NAME = "Delta Round UI"
PLAYER_NAME = "player"
GAME_CAMERA = "player_camera_firstperson"
TITLE_CAMERA = "REAL_Camera_Exterior"
PHASE = "round_phase"
RETRY_KEY = "delta_round_ui_retry"
TITLE, INTRO, PLAYING, SUCCESS, FAILURE = "title", "intro", "playing", "success", "failure"
WAITING = 'camera_wait'
CAMERA_FAULT = 'camera_fault'
CAPTURE = 'capture'
CAPTURE_SECONDS = 1.0
LABELS = ("title", "start", "objective", "success", "failure", "retry", "menu")

# Rectangles use a 1280 × 720 reference canvas with a top-left origin.
BUTTONS = {
    TITLE: (("camera", (112, 386, 390, 62)), ("crosshair", (112, 460, 390, 62))),
    SUCCESS: (("menu", (509, 404, 262, 62)),),
    FAILURE: (
        ("retry", (362, 404, 262, 62)),
        ("menu", (656, 404, 262, 62)),
    ),
}


def is_playing(scene):
    owner = scene.objects[UI_NAME]
    if owner.get(PHASE) == PLAYING and owner.get('round_mode') == 'camera':
        # Engine callbacks may ask before this frame's UI update.
        for component in getattr(owner, 'components', ()):
            if hasattr(component, 'camera') and hasattr(component, 'poll_camera'):
                component.poll_camera()
    return (owner.get(PHASE) == PLAYING and
            (owner.get('round_mode') != 'camera' or
             (owner.get('camera_ready', False) and not owner.get('camera_error', ''))))


def eyes_open(scene):
    owner = scene.objects[UI_NAME]
    return owner.get('round_mode') != 'camera' or owner.get('camera_eyes_open', False)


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
    game = escape_runtime.get_round()
    if game.view().outcome not in (None, outcome):
        return False
    if game.view().outcome is None:
        game.finish(outcome)
    scene.objects[UI_NAME][PHASE] = outcome
    return True


def begin_capture(scene):
    """Lock failure now; the capture camera is presentation after the result."""
    if not is_playing(scene) or not escape_runtime.get_round().finish(FAILURE):
        return False
    owner = scene.objects[UI_NAME]
    owner[PHASE] = CAPTURE
    owner['capture_started'] = bge.logic.getRealTime()
    scene.objects[PLAYER_NAME].suspendPhysics()
    return True


class RoundUI(bge.types.KX_PythonComponent):
    args = OrderedDict([("Development shortcuts", False)])

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.player = self.scene.objects[PLAYER_NAME]
        self.debug = args["Development shortcuts"]
        escape_runtime.reset(self.scene)
        self.object['round_mode'] = bge.logic.globalDict.pop('delta_round_mode', None)
        self.camera = None
        self.resume_phase = PLAYING
        self.object['camera_ready'] = False
        self.object['camera_error'] = ''
        if hasattr(self.scene, 'onRemove'):
            self.scene.onRemove.append(self.close_camera)
        self.movie = None
        self.intro_error = None
        self.shaders = None
        self.displayed_phase = None
        retry = bge.logic.globalDict.pop(RETRY_KEY, False)
        self.object[PHASE] = PLAYING if retry else TITLE
        if retry:
            self.object['round_mode'] = 'crosshair'
        self.sync_phase()
        self.scene.post_draw.append(self.draw)

    def close_camera(self, *args):
        if self.camera is not None:
            self.camera.close()
            self.camera = None
        self.object['camera_ready'] = False

    def poll_camera(self):
        if self.camera is not None:
            self.camera.poll()
            self.object['camera_ready'] = self.camera.ready
            self.object['camera_error'] = self.camera.error
            self.object['camera_eyes_open'] = self.camera.eyes_open
            if self.camera.error and self.object.get(PHASE) != CAMERA_FAULT:
                if self.object[PHASE] != WAITING:
                    self.resume_phase = self.object[PHASE]
                    self.pause_time = bge.logic.getRealTime()
                self.object[PHASE] = CAMERA_FAULT
                self.player.suspendPhysics()
                escape_runtime.set_gameplay_paused(self.scene, True)

    def require_tracking_frame(self):
        """Hold a room return until the live daemon acknowledges a new frame."""
        if self.camera is not None:
            self.camera.require_frame()
            self.enter_play()
            self.sync_phase()

    def enter_play(self):
        self.resume_phase = PLAYING
        waiting = self.camera is not None and not self.camera.ready
        self.pause_time = bge.logic.getRealTime()
        self.object[PHASE] = WAITING if waiting else PLAYING
        escape_runtime.set_gameplay_paused(self.scene, waiting)
        if self.camera is not None and self.camera.error:
            self.poll_camera()

    def sync_phase(self):
        playing = is_playing(self.scene)
        phase = self.object[PHASE]
        if phase == self.displayed_phase:
            return

        self.scene.active_camera = self.scene.objects[
            TITLE_CAMERA if phase == TITLE else ("Delta Intro Camera" if phase == INTRO else GAME_CAMERA)
        ]
        if playing:
            self.player.restorePhysics()
            center_mouse()
        else:
            self.player.suspendPhysics()
        reticle = self.scene.objects.get('Reticle_UI')
        if reticle is not None:
            reticle.setVisible(playing, True)
        bge.render.showMouse(not playing)
        self.displayed_phase = phase

    def activate(self, action):
        if action in ('crosshair', 'camera') and self.object[PHASE] == TITLE:
            self.object['round_mode'] = action
            action = 'start'
        if action == "start":
            if self.object[PHASE] != TITLE or self.object.get('round_mode') is None:
                return
            self.object[PHASE] = INTRO
            if self.object['round_mode'] == 'camera':
                self.camera = round_camera.Camera(bge.logic.expandPath(self.object.get(
                    'eye_tracker_script', '//../scripts/eye_tracker_daemon.py')), bge.logic.getRealTime)
                self.poll_camera()
            self.intro_error = None
            try:
                self.movie = intro.Movie(self.scene, self.object.get(
                    'intro_movie', '//../../../assets/opening.mp4'))
            except Exception as error:
                self.intro_error = str(error)
                print('Opening playback error:', error)
        elif action == 'reconnect':
            if self.object[PHASE] != CAMERA_FAULT:
                return
            self.close_camera()
            self.object['camera_error'] = ''
            self.camera = round_camera.Camera(bge.logic.expandPath(self.object.get(
                'eye_tracker_script', '//../scripts/eye_tracker_daemon.py')), bge.logic.getRealTime)
            self.object[PHASE] = WAITING
            self.poll_camera()
        else:
            if action not in ('retry', 'menu'):
                return
            if action == 'retry' and self.object[PHASE] != FAILURE:
                return
            if self.movie is not None:
                self.movie.close()
                self.movie = None
            escape_runtime.reset(self.scene)
            self.object['capture_started'] = 0.0
            self.intro_error = None
            if action == 'retry':
                if self.camera is not None:
                    self.camera.require_frame()
                    self.poll_camera()
                self.enter_play()
            else:
                self.close_camera()
                self.object[PHASE] = TITLE
            if action == 'menu':
                self.object['round_mode'] = None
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
        self.poll_camera()
        if bge.logic.keyboard.inputs[bge.events.ESCKEY].activated:
            self.close_camera()
            return
        if self.object[PHASE] in (WAITING, CAMERA_FAULT):
            keys = bge.logic.keyboard.inputs
            if keys[bge.events.MKEY].activated:
                self.activate('menu')
            elif self.object[PHASE] == CAMERA_FAULT:
                if keys[bge.events.RKEY].activated:
                    self.activate('reconnect')
            elif self.camera.ready:
                pause_duration = bge.logic.getRealTime() - self.pause_time
                if self.resume_phase == CAPTURE:
                    self.object['capture_started'] += pause_duration
                self.object[PHASE] = self.resume_phase
                escape_runtime.set_gameplay_paused(self.scene, False)
            self.sync_phase()
            return
        if self.object[PHASE] == CAPTURE:
            if bge.logic.getRealTime() - self.object['capture_started'] >= CAPTURE_SECONDS:
                self.object[PHASE] = FAILURE
            self.sync_phase()
            return
        phase_before_sync = self.object[PHASE]
        phase_changed = phase_before_sync != self.displayed_phase
        self.sync_phase()
        if phase_changed or self.object[PHASE] != phase_before_sync:
            return
        phase = self.object[PHASE]
        keys = bge.logic.keyboard.inputs
        if phase == INTRO:
            if self.intro_error:
                if keys[bge.events.ENTERKEY].activated:
                    self.activate('menu')
                return
            try:
                if self.movie.update(bge.logic.getRealTime(), keys[bge.events.SPACEKEY].active):
                    self.movie = None
                    self.enter_play()
                    self.sync_phase()
            except Exception as error:
                self.movie.close()
                self.movie = None
                self.intro_error = str(error)
                print('Opening playback error:', error)
            return
        if phase == PLAYING:
            if keys[bge.events.MKEY].activated:
                self.activate('menu')
                return
            escape_runtime.update(self.scene)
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

    def text(self, value, x, y, size=24, font=0):
        import blf
        import gpu
        from mathutils import Matrix
        width, height, scale, left, top = self.canvas()
        # BLF positions are pixels; the surrounding rectangle renderer uses NDC.
        projection = Matrix(((2 / width, 0, 0, -1), (0, 2 / height, 0, -1),
                             (0, 0, -1, 0), (0, 0, 0, 1)))
        with gpu.matrix.push_pop_projection():
            gpu.matrix.load_projection_matrix(projection)
            blf.position(font, left + x * scale, height - top - y * scale, 0)
            blf.size(font, max(12, size * scale))
            blf.color(font, 0.94, 0.95, 0.96, 1)
            blf.draw(font, value)

    def draw_screen(self, phase):
        if phase in (WAITING, CAMERA_FAULT):
            self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, .9))
            self.text('Camera fault. R: reconnect | M: menu' if phase == CAMERA_FAULT
                      else 'Camera: waiting for a new tracking frame. M: menu', 80, 330)
            self.text(self.object.get('camera_error', ''), 80, 370, 18)
            return
        if phase == CAPTURE:
            return
        if phase == INTRO:
            if self.intro_error:
                self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, 1))
                self.text('Opening playback failed. Press Enter to return to menu.', 80, 330)
                self.text(self.intro_error, 80, 370, 16)
            elif self.movie is not None:
                for border in ((-4096, -4096, 4096, 9472), (1280, -4096, 4096, 9472),
                               (0, -4096, 1280, 4096), (0, 720, 1280, 4096)):
                    self.rectangle(border, (0, 0, 0, 1))
                self.rectangle((400, 658, 480, 42), (0, 0, 0, 0.65))
                self.text('Hold SPACE to skip', 516, 687)
            return
        if phase == PLAYING:
            escape_runtime.draw_hud(self)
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
            if action in ('crosshair', 'camera'):
                import blf
                if not hasattr(self, 'mode_font'):
                    self.mode_font = blf.load(bge.logic.expandPath(self.object['escape_font']))
                self.text('攝影機模式開始' if action == 'camera' else '純準心模式開始', x + 35, y + 40, 28, self.mode_font)
            else:
                self.label(action, x + width / 2, y + height / 2, 37)
