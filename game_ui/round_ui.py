"""Title, objective, and round results for the Delta UPBGE test scene."""

from collections import OrderedDict
import math

import bge
import intro
import escape_runtime
import round_camera
import round_audio

UI_NAME = "Delta Round UI"
PLAYER_NAME = "player"
GAME_CAMERA = "player_camera_firstperson"
TITLE_CAMERA = "REAL_Camera_Exterior"
PHASE = "round_phase"
RETRY_KEY = "delta_round_ui_retry"
TITLE, INTRO, PLAYING, SUCCESS, FAILURE = "title", "intro", "playing", "success", "failure"
OPENING_INTRO = 'opening_intro'
OPENING_LOOK_AWAY_TURN_DURATION = 1.35
OPENING_LOOK_AWAY_HOLD_DURATION = 0.40
OPENING_LOOK_AWAY_DURATION = OPENING_LOOK_AWAY_TURN_DURATION + OPENING_LOOK_AWAY_HOLD_DURATION
OPENING_SNAP_BACK_DURATION = 0.14
OPENING_GHOST_UNFREEZE_DELAY = 0.12
OPENING_DIALOG_COOLDOWN = 0.18
OPENING_LOOK_AWAY_EDGE_RATIO = 0.80
OPENING_LOOK_AWAY_YAW_RAD = math.radians(-41.0)
DIALOG_TYPEWRITER_DURATION = 0.24
OPENING_LINES = (
    '這該不會是，會長？',
    '......他似乎沒有想要對我怎麼樣',
    '話說，台達館怎麼變成這——',
    '剛才他是不是向我走過來了',
    '我得快點離開這裡。不知為何，我總感覺要是被會長抓到就完了。',
)
OPENING_LINES_EN = (
    "Wait... is that the Chairman?",
    "...He doesn't seem to be doing anything to me.",
    "Wait, how did Delta Building end up like th—",
    "Did he just move closer to me?!",
    "I need to get out of here fast. Somehow, I feel like if the Chairman catches me, it's over.",
)
DIALOG_SPEAKER_BILINGUAL = {
    '你': '你 / You',
    '會長': '會長 / Chairman',
}
NEGOTIATION_LINES = (
    '原來你是來拿系學會費的。',
    '早這樣說，我也不用費這麼大的勁。',
)
NEGOTIATION_LINES_EN = (
    "Oh, so you're here with the association fee.",
    "If you'd just said so earlier, I wouldn't have had to go through all this trouble.",
)
SAFE_WRONG_LINES = ('（答案好像...不是這個...還好剛剛已經把學長打發走了）',)
SAFE_WRONG_LINES_EN = (
    "(That doesn't seem to be the right answer... Good thing I already sent him away.)",
)
EXAM_WRONG_LINE = '（答案好像...不是這個）'
EXAM_WRONG_LINE_EN = "(That doesn't seem to be the right answer...)"


def bilingual_speaker(speaker):
    """Return a Chinese-primary / English-secondary speaker label when known."""
    return DIALOG_SPEAKER_BILINGUAL.get(speaker, speaker)
INTRO_SKIP_RECT = (972, 18, 286, 36)
INTRO_SUBTITLES_EN = (
    (0.00, 4.53, "Me (inner voice): Already 10 PM... My laptop's still in class. Let me grab it and go."),
    (7.67, 8.80, "Chairman: Hey, what brings you here so late?"),
    (8.80, 10.47, "Me: Hi... I came back for my laptop."),
    (10.47, 13.30, "Chairman: By the way, everyone paid the association fee. Why haven't you?"),
    (14.10, 18.23, "Me (inner voice): I'm nearly broke this month... and I didn't even join those events."),
    (20.70, 23.83, "Me: Sorry, I'm a bit short on cash lately, so I'll hold off for now."),
    (24.57, 26.70, "Chairman: So, you're not going to pay?"),
    (27.00, 30.13, "Me: Yeah... I'm really sorry, I just can't."),
    (35.00, 38.13, "Chairman: Everyone else paid... WHY DIDN'T YOU?!"),
)


def intro_subtitle_at(timestamp):
    """Return the English auxiliary subtitle active at `timestamp` seconds, or ''."""
    for start, end, text in INTRO_SUBTITLES_EN:
        if start <= timestamp < end:
            return text
    return ''


def typewriter_text(line, elapsed, duration=DIALOG_TYPEWRITER_DURATION):
    """Reveal dialog characters rapidly so every line finishes within 0.30s."""
    if not line:
        return ''
    eff_dur = min(duration, max(0.12, len(line) * 0.022))
    if eff_dur <= 0.0 or elapsed >= eff_dur:
        return line
    if elapsed <= 0.0:
        return line[:1]
    count = max(1, min(len(line), int(math.floor((elapsed / eff_dur) * len(line))) + 1))
    return line[:count]
WAITING = 'camera_wait'
CAMERA_FAULT = 'camera_fault'
CAPTURE = 'capture'
CAPTURE_SECONDS = 1.2
ESCAPE_FADE = 'escape_fade'
OUTRO = 'outro'
ESCAPE_FADE_SECONDS = 1.2
EXAM_PAPER = 'exam_paper'
EXAM_WRONG = 'exam_wrong'
NEGOTIATE_APPROACH = 'negotiate_approach'
DIALOG = 'dialog'
NEGOTIATE_FADE = 'negotiate_fade'
EXAM_WRONG_DURATION = 3.5
EXAM_WRONG_TEXT_DURATION = 1.9
NEGOTIATE_FADE_DURATION = 1.0
LAB_DOOR_WORLD = (198.30, -0.01, 1.25)
EXAM_RECT = (421, 42, 438, 620)
EXAM_CLOSE_RECT = (550, 672, 180, 36)
EXAM_YES_RECT = (
    421 + 438 * (130 / 1400),
    42 + 620 * (1420 / 1980),
    438 * (470 / 1400),
    620 * (130 / 1980),
)
EXAM_NO_RECT = (
    421 + 438 * (755 / 1400),
    42 + 620 * (1420 / 1980),
    438 * (470 / 1400),
    620 * (130 / 1980),
)
LABELS = ("title", "start", "objective", "success", "failure", "retry", "menu")

# Rectangles use a 1280 × 720 reference canvas with a top-left origin.
BUTTONS = {
    TITLE: (
        ("camera", (112, 386, 390, 62)),
        ("crosshair", (112, 460, 390, 62)),
        ("volume_menu", (112, 534, 390, 56)),
        ("ghost_speed_menu", (112, 602, 390, 56)),
    ),
    SUCCESS: (("menu", (509, 404, 262, 62)),),
    FAILURE: (
        ("retry", (362, 404, 262, 62)),
        ("menu", (656, 404, 262, 62)),
    ),
}

VOLUME_PANEL_RECT = (536, 386, 424, 204)
VOLUME_SLIDER_RECT = (566, 464, 364, 28)
VOLUME_CONTROLS = (
    ("vol_close", (918, 396, 32, 30)),
    ("vol_slider", VOLUME_SLIDER_RECT),
    ("vol_down", (566, 518, 76, 44)),
    ("vol_up", (652, 518, 76, 44)),
    ("vol_mute", (738, 518, 114, 44)),
    ("vol_test", (862, 518, 68, 44)),
)

GHOST_SPEED_MIN = 2.5
GHOST_SPEED_MAX = 8.0
GHOST_SPEED_DEFAULT = 4.6
GHOST_SPEED_STEP = 0.5
GHOST_SPEED_PANEL_RECT = (536, 386, 424, 204)
GHOST_SPEED_SLIDER_RECT = (566, 464, 364, 28)
GHOST_SPEED_CONTROLS = (
    ("gs_close", (918, 396, 32, 30)),
    ("gs_slider", GHOST_SPEED_SLIDER_RECT),
    ("gs_down", (566, 518, 86, 44)),
    ("gs_up", (662, 518, 86, 44)),
    ("gs_reset", (758, 518, 172, 44)),
)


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


def get_audio(scene):
    owner = scene.objects.get(UI_NAME)
    if owner is None:
        return None
    for component in getattr(owner, 'components', ()):
        if hasattr(component, 'audio') and component.audio is not None:
            return component.audio
    return None


def play_sfx(scene, key):
    audio = get_audio(scene)
    if audio is not None:
        return audio.play_sfx(key)
    return False


def begin_capture(scene, force=False):
    """Lock failure now; the capture camera is presentation after the result."""
    if not force and not is_playing(scene):
        return False
    if not escape_runtime.get_round().finish(FAILURE):
        return False
    owner = scene.objects[UI_NAME]
    owner[PHASE] = CAPTURE
    owner['capture_started'] = bge.logic.getRealTime()
    scene.objects[PLAYER_NAME].suspendPhysics()
    play_sfx(scene, 'jumpscare')
    return True


def open_exam_paper(scene):
    """Open the interactive lab exam paper overlay and show the mouse cursor."""
    if not is_playing(scene):
        return False
    owner = scene.objects[UI_NAME]
    owner[PHASE] = EXAM_PAPER
    scene.objects[PLAYER_NAME].suspendPhysics()
    return True


def begin_negotiation(scene):
    """Lock player movement and summon the ghost toward the player for cash negotiation."""
    if not is_playing(scene):
        return False
    view = escape_runtime.get_round().view()
    if view.ghost_dismissed or view.cash != 'held':
        return False
    owner = scene.objects[UI_NAME]
    owner[PHASE] = NEGOTIATE_APPROACH
    owner['negotiate_started'] = bge.logic.getRealTime()
    scene.objects[PLAYER_NAME].suspendPhysics()
    return True


def begin_opening_intro(scene):
    """Start the locked post-movie monologue looking straight at the ghost."""
    owner = scene.objects[UI_NAME]
    now = bge.logic.getRealTime()
    owner[PHASE] = OPENING_INTRO
    owner['opening_stage'] = 'line_0'
    owner['opening_stage_started'] = now
    owner['dialog_opened_at'] = now
    owner['dialog_line_started'] = now
    player = scene.objects.get(PLAYER_NAME)
    if player is not None:
        player.suspendPhysics()
    ghost = scene.objects.get('Ghost')
    cam = scene.objects.get(GAME_CAMERA)
    if cam is not None and ghost is not None:
        try:
            import ghost_pursuit_controller as gpc
            target_pos = gpc._get_ghost_head_world_pos(ghost)
            look_vec = target_pos - cam.worldPosition
            if look_vec.length > 1e-4:
                cam.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        except Exception:
            pass
    escape_runtime.set_gameplay_paused(scene, True)


def enter_negotiation_dialog(scene):
    """Hide all HUD and start the two-line cash negotiation dialogue."""
    now = bge.logic.getRealTime()
    owner = scene.objects[UI_NAME]
    owner[PHASE] = DIALOG
    owner['dialog_speaker'] = '會長'
    owner['dialog_lines'] = list(NEGOTIATION_LINES)
    owner['dialog_lines_en'] = list(NEGOTIATION_LINES_EN)
    owner['dialog_index'] = 0
    owner['dialog_next'] = NEGOTIATE_FADE
    owner['dialog_opened_at'] = now
    owner['dialog_line_started'] = now


def enter_safe_wrong_dialog(scene):
    """Play safe self-dialogue when answering exam wrong after ghost was already negotiated away."""
    now = bge.logic.getRealTime()
    owner = scene.objects[UI_NAME]
    owner[PHASE] = DIALOG
    owner['dialog_speaker'] = '你'
    owner['dialog_lines'] = list(SAFE_WRONG_LINES)
    owner['dialog_lines_en'] = list(SAFE_WRONG_LINES_EN)
    owner['dialog_index'] = 0
    owner['dialog_next'] = PLAYING
    owner['dialog_opened_at'] = now
    owner['dialog_line_started'] = now


def begin_escape(scene):
    """Lock success now; slowly fade to black then play the escape movie before the end menu."""
    if not is_playing(scene):
        return False
    game = escape_runtime.get_round()
    if game.view().outcome not in (None, SUCCESS):
        return False
    if game.view().outcome is None:
        game.finish(SUCCESS)
    owner = scene.objects[UI_NAME]
    owner[PHASE] = ESCAPE_FADE
    owner['escape_fade_started'] = bge.logic.getRealTime()
    scene.objects[PLAYER_NAME].suspendPhysics()
    escape_runtime.set_gameplay_paused(scene, True)
    audio = get_audio(scene)
    if audio is not None:
        audio.stop_oneshots()
        audio.sync_state(ESCAPE_FADE, game.view().scene)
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
        audio_dir = self.object.get('audio_dir')
        audio_path = bge.logic.expandPath(audio_dir) if audio_dir else None
        self.audio = round_audio.RoundAudio(audio_path, bge.logic.getRealTime)
        self.volume_menu_open = False
        self.dragging_volume = False
        saved_gs = bge.logic.globalDict.get('ghost_pursuit_speed', GHOST_SPEED_DEFAULT)
        self.ghost_speed = round(max(GHOST_SPEED_MIN, min(GHOST_SPEED_MAX, float(saved_gs))), 1)
        bge.logic.globalDict['ghost_pursuit_speed'] = self.ghost_speed
        self.object['ghost_pursuit_speed'] = self.ghost_speed
        self.ghost_speed_menu_open = False
        self.dragging_ghost_speed = False
        if hasattr(self.scene, 'onRemove'):
            self.scene.onRemove.append(self.close_camera)
            self.scene.onRemove.append(self.close_audio)
        self.movie = None
        self.intro_error = None
        self.shaders = None
        self.item_textures = {}
        self._exam_texture = None
        self._minimap_texture = None
        self._static_texture = None
        self._horror_buildup = None
        self._last_exam_wrong_t = None
        self.displayed_phase = None
        retry = bge.logic.globalDict.pop(RETRY_KEY, False)
        self.object[PHASE] = PLAYING if retry else TITLE
        if retry:
            self.object['round_mode'] = 'crosshair'
        self.sync_phase()
        self.sync_audio()
        self.scene.post_draw.append(self.draw)

    def close_camera(self, *args):
        if self.camera is not None:
            self.camera.close()
            self.camera = None
        self.object['camera_ready'] = False

    def close_audio(self, *args):
        if getattr(self, 'audio', None) is not None:
            self.audio.close()

    def sync_audio(self):
        if getattr(self, 'audio', None) is None:
            return
        try:
            room = escape_runtime.get_round().view().scene
        except Exception:
            room = 'delta'
        phase = self.object.get(PHASE, TITLE)
        player_moving = bool(self.player.get('_player_moving', False)) if phase == PLAYING else False
        player_sprinting = bool(self.player.get('_player_sprinting', False)) if phase == PLAYING else False
        ghost = self.scene.objects.get('Ghost')
        in_delta_play = (phase in (PLAYING, NEGOTIATE_APPROACH) and room == 'delta')
        in_opening_delta = (phase == OPENING_INTRO and room == 'delta')
        ghost_moving = bool(
            ghost is not None
            and ghost.get('state') in ('PURSUIT', 'NEGOTIATING', 'OPENING_ADVANCE')
            and (in_delta_play or in_opening_delta)
        )
        ghost_dist = None
        if ghost is not None and (in_delta_play or in_opening_delta):
            try:
                diff = ghost.worldPosition - self.player.worldPosition
                ghost_dist = (diff[0] ** 2 + diff[1] ** 2 + diff[2] ** 2) ** 0.5
            except Exception:
                ghost_dist = None
        self.audio.sync_state(
            phase, room, bge.logic.getRealTime(), self.movie,
            player_moving=player_moving, player_sprinting=player_sprinting,
            ghost_moving=ghost_moving, ghost_distance=ghost_dist,
            ghost_speed=getattr(self, 'ghost_speed', GHOST_SPEED_DEFAULT),
            horror_buildup=(getattr(self, '_horror_buildup', None) if phase == EXAM_WRONG else None),
        )

    def poll_camera(self):
        if self.object.get(PHASE) in (
            ESCAPE_FADE, OUTRO, SUCCESS,
            EXAM_PAPER, EXAM_WRONG, NEGOTIATE_APPROACH, DIALOG, NEGOTIATE_FADE,
        ):
            return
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

        if phase in (ESCAPE_FADE, OUTRO, SUCCESS):
            self.close_camera()
        self.scene.active_camera = self.scene.objects[
            TITLE_CAMERA if phase == TITLE else ("Delta Intro Camera" if phase in (INTRO, OUTRO) else GAME_CAMERA)
        ]
        if playing:
            self.player.restorePhysics()
            center_mouse()
        else:
            self.player.suspendPhysics()
        reticle = self.scene.objects.get('Reticle_UI')
        if reticle is not None:
            reticle.setVisible(playing, True)
        escape_runtime.sync_handheld(self.scene, playing or phase == NEGOTIATE_APPROACH)
        bge.render.showMouse(phase in (TITLE, SUCCESS, FAILURE, EXAM_PAPER))
        self.displayed_phase = phase

    def _enter_success(self):
        self.object[PHASE] = SUCCESS
        self.sync_phase()
        self.sync_audio()
        if getattr(self, 'audio', None) is not None:
            self.audio.play_sfx('escape')

    def activate(self, action):
        if action == 'volume_menu' and self.object[PHASE] == TITLE:
            self.audio.play_sfx('ui_click')
            self.volume_menu_open = not self.volume_menu_open
            self.dragging_volume = False
            self.ghost_speed_menu_open = False
            self.dragging_ghost_speed = False
            return
        if action == 'ghost_speed_menu' and self.object[PHASE] == TITLE:
            self.audio.play_sfx('ui_click')
            self.ghost_speed_menu_open = not self.ghost_speed_menu_open
            self.dragging_ghost_speed = False
            self.volume_menu_open = False
            self.dragging_volume = False
            return
        if action == 'gs_close':
            self.audio.play_sfx('ui_click')
            self.ghost_speed_menu_open = False
            self.dragging_ghost_speed = False
            return
        if action == 'gs_down':
            self._set_ghost_speed(self.ghost_speed - GHOST_SPEED_STEP)
            self.audio.play_sfx('ui_click')
            return
        if action == 'gs_up':
            self._set_ghost_speed(self.ghost_speed + GHOST_SPEED_STEP)
            self.audio.play_sfx('ui_click')
            return
        if action == 'gs_reset':
            self._set_ghost_speed(GHOST_SPEED_DEFAULT)
            self.audio.play_sfx('ui_click')
            return
        if action == 'vol_close':
            self.audio.play_sfx('ui_click')
            self.volume_menu_open = False
            self.dragging_volume = False
            return
        if action == 'vol_down':
            self.audio.adjust_volume(-0.10)
            self.audio.play_sfx('ui_click')
            self.sync_audio()
            return
        if action == 'vol_up':
            self.audio.adjust_volume(0.10)
            self.audio.play_sfx('ui_click')
            self.sync_audio()
            return
        if action == 'vol_mute':
            self.audio.toggle_mute()
            if not self.audio.muted:
                self.audio.play_sfx('ui_click')
            self.sync_audio()
            return
        if action == 'vol_test':
            self.audio.play_sfx('door')
            return
        if action in ('crosshair', 'camera') and self.object[PHASE] == TITLE:
            self.audio.play_sfx('ui_click')
            self.volume_menu_open = False
            self.dragging_volume = False
            self.ghost_speed_menu_open = False
            self.dragging_ghost_speed = False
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
                self.audio.sync_movie_volume(self.movie, INTRO)
            except Exception as error:
                self.intro_error = str(error)
                print('Opening playback error:', error)
        elif action == 'reconnect':
            if self.object[PHASE] != CAMERA_FAULT:
                return
            self.audio.play_sfx('ui_click')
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
            if getattr(self, 'audio', None) is not None:
                self.audio.stop_oneshots()
                self.audio.play_sfx('ui_click')
            self.volume_menu_open = False
            self.dragging_volume = False
            self.ghost_speed_menu_open = False
            self.dragging_ghost_speed = False
            escape_runtime.reset(self.scene)
            self.object['capture_started'] = 0.0
            self.object['escape_fade_started'] = 0.0
            self.object['opening_stage'] = ''
            self.object['opening_stage_started'] = 0.0
            self.object['dialog_opened_at'] = 0.0
            self.object['dialog_line_started'] = 0.0
            self._horror_buildup = None
            self._last_exam_wrong_t = None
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
        self.sync_audio()

    @staticmethod
    def canvas():
        width = max(1, bge.render.getWindowWidth())
        height = max(1, bge.render.getWindowHeight())
        scale = min(width / 1280, height / 720)
        return width, height, scale, (width - 1280 * scale) / 2, (height - 720 * scale) / 2

    def mouse_canvas_pos(self):
        width, height, scale, left, top = self.canvas()
        mouse_x, mouse_y = bge.logic.mouse.position
        return (mouse_x * width - left) / scale, (mouse_y * height - top) / scale

    def hovered_button(self, phase):
        x, y = self.mouse_canvas_pos()
        if phase == TITLE and self.volume_menu_open:
            for action, (bx, by, bw, bh) in VOLUME_CONTROLS:
                if bx <= x < bx + bw and by <= y < by + bh:
                    return action
        if phase == TITLE and self.ghost_speed_menu_open:
            for action, (bx, by, bw, bh) in GHOST_SPEED_CONTROLS:
                if bx <= x < bx + bw and by <= y < by + bh:
                    return action
        for action, (bx, by, bw, bh) in BUTTONS[phase]:
            if bx <= x < bx + bw and by <= y < by + bh:
                return action
        return None

    def _set_volume_from_canvas_x(self, x):
        sx, _sy, sw, _sh = VOLUME_SLIDER_RECT
        ratio = max(0.0, min(1.0, (x - sx) / sw))
        self.audio.set_master_volume(ratio)
        self.sync_audio()

    def _set_ghost_speed(self, speed):
        self.ghost_speed = round(max(GHOST_SPEED_MIN, min(GHOST_SPEED_MAX, float(speed))), 1)
        bge.logic.globalDict['ghost_pursuit_speed'] = self.ghost_speed
        self.object['ghost_pursuit_speed'] = self.ghost_speed

    def _set_ghost_speed_from_canvas_x(self, x):
        sx, _sy, sw, _sh = GHOST_SPEED_SLIDER_RECT
        ratio = max(0.0, min(1.0, (x - sx) / sw))
        self._set_ghost_speed(GHOST_SPEED_MIN + ratio * (GHOST_SPEED_MAX - GHOST_SPEED_MIN))

    def update(self):
        self._update_step()
        self.sync_audio()

    def _update_step(self):
        self.poll_camera()
        keys = bge.logic.keyboard.inputs
        if keys[bge.events.ESCKEY].activated:
            if self.movie is not None:
                self.movie.close()
                self.movie = None
            self.close_camera()
            self.close_audio()
            return
        n_key = getattr(bge.events, 'NKEY', None)
        if n_key is not None and n_key in keys and keys[n_key].activated:
            self.audio.toggle_mute()
        if self.object[PHASE] == ESCAPE_FADE:
            self.sync_phase()
            if bge.logic.getRealTime() - self.object.get('escape_fade_started', 0.0) >= ESCAPE_FADE_SECONDS:
                if self.movie is not None:
                    self.movie.close()
                    self.movie = None
                self.audio.stop_oneshots()
                try:
                    self.movie = intro.Movie(self.scene, self.object.get(
                        'escape_movie', '//../assets/escape.mov'))
                    self.audio.sync_movie_volume(self.movie, OUTRO)
                    self.object[PHASE] = OUTRO
                except Exception as error:
                    self.movie = None
                    print('Escape movie playback error:', error)
                    self._enter_success()
                    return
                self.sync_phase()
            return
        if self.object[PHASE] in (WAITING, CAMERA_FAULT):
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
        if phase == INTRO:
            if self.intro_error:
                if keys[bge.events.ENTERKEY].activated:
                    self.activate('menu')
                return
            try:
                if self.movie.update(bge.logic.getRealTime(), keys[bge.events.SPACEKEY].active):
                    self.movie = None
                    begin_opening_intro(self.scene)
                    self.sync_phase()
            except Exception as error:
                self.movie.close()
                self.movie = None
                self.intro_error = str(error)
                print('Opening playback error:', error)
            return
        if phase == OUTRO:
            if self.movie is None:
                self._enter_success()
                return
            try:
                if self.movie.update(bge.logic.getRealTime(), keys[bge.events.SPACEKEY].active):
                    self.movie = None
                    self._enter_success()
            except Exception as error:
                self.movie.close()
                self.movie = None
                print('Escape movie playback error:', error)
                self._enter_success()
            return
        if phase == OPENING_INTRO:
            now = bge.logic.getRealTime()
            stage = self.object.get('opening_stage', 'line_0')
            stage_started = self.object.get('opening_stage_started', now)
            opened = self.object.get('dialog_opened_at', now)
            left_mouse = bge.logic.mouse.inputs[bge.events.LEFTMOUSE]
            if stage == 'look_away':
                if now - stage_started >= OPENING_LOOK_AWAY_DURATION:
                    self.object['opening_stage'] = 'snap_back'
                    self.object['opening_stage_started'] = now
            elif stage == 'snap_back':
                if now - stage_started >= OPENING_SNAP_BACK_DURATION:
                    self.object['opening_stage'] = 'line_3'
                    self.object['opening_stage_started'] = now
                    self.object['dialog_opened_at'] = now
                    self.object['dialog_line_started'] = now
            elif now - opened >= OPENING_DIALOG_COOLDOWN and left_mouse.activated:
                self.audio.play_sfx('ui_click')
                if stage == 'line_0':
                    self.object['opening_stage'] = 'line_1'
                    self.object['opening_stage_started'] = now
                    self.object['dialog_opened_at'] = now
                    self.object['dialog_line_started'] = now
                elif stage == 'line_1':
                    self.object['opening_stage'] = 'look_away'
                    self.object['opening_stage_started'] = now
                    self.object['dialog_line_started'] = now
                elif stage == 'line_3':
                    self.object['opening_stage'] = 'line_4'
                    self.object['opening_stage_started'] = now
                    self.object['dialog_opened_at'] = now
                    self.object['dialog_line_started'] = now
                else:
                    escape_runtime.sync_player_camera_from_world(
                        self.player, self.scene.objects.get(GAME_CAMERA)
                    )
                    self.object['opening_stage'] = ''
                    self.object['opening_stage_started'] = 0.0
                    self.enter_play()
            self.sync_phase()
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
        if phase == EXAM_PAPER:
            left_mouse = bge.logic.mouse.inputs[bge.events.LEFTMOUSE]
            q_key = getattr(bge.events, 'QKEY', None)
            r_mouse = getattr(bge.events, 'RIGHTMOUSE', None)
            close_hit = (
                (q_key is not None and q_key in keys and keys[q_key].activated)
                or (r_mouse is not None and r_mouse in bge.logic.mouse.inputs and bge.logic.mouse.inputs[r_mouse].activated)
            )
            if close_hit:
                self.audio.play_sfx('ui_click')
                self.enter_play()
                self.sync_phase()
                return
            if left_mouse.activated:
                mx, my = self.mouse_canvas_pos()
                if self._in_rect(mx, my, EXAM_CLOSE_RECT):
                    self.audio.play_sfx('ui_click')
                    self.enter_play()
                    self.sync_phase()
                    return
                if self._in_rect(mx, my, EXAM_NO_RECT):
                    escape_runtime.get_round().submit_exam('NO')
                    self.audio.play_sfx('power_on')
                    escape_runtime.set_ghost_dismissed_visual(self.scene, True)
                    self.enter_play()
                    self.sync_phase()
                    return
                if self._in_rect(mx, my, EXAM_YES_RECT):
                    res = escape_runtime.get_round().submit_exam('YES')
                    self.audio.play_sfx('ui_click')
                    if res == 'wrong_safe':
                        enter_safe_wrong_dialog(self.scene)
                    elif res == 'wrong_jumpscare':
                        now = bge.logic.getRealTime()
                        self.object[PHASE] = EXAM_WRONG
                        self.object['exam_wrong_started'] = now
                        self._last_exam_wrong_t = now
                        self._horror_buildup = 0.0
                    self.sync_phase()
                    return
            self.sync_phase()
            return
        if phase == EXAM_WRONG:
            now = bge.logic.getRealTime()
            started = self.object.get('exam_wrong_started', now)
            elapsed = now - started
            prev_t = self._last_exam_wrong_t if self._last_exam_wrong_t is not None else now
            dt = max(0.0, min(0.05, now - prev_t))
            self._last_exam_wrong_t = now
            self._horror_buildup = max(0.0, min(1.0, (elapsed - 0.35) / (EXAM_WRONG_DURATION - 0.35)))
            cam = self.scene.objects.get(GAME_CAMERA)
            if cam is not None and dt > 0.0:
                try:
                    from mathutils import Vector
                    look_vec = Vector(LAB_DOOR_WORLD) - cam.worldPosition
                    if look_vec.length > 1e-4:
                        target_quat = look_vec.to_track_quat('-Z', 'Y')
                        cur_quat = cam.worldOrientation.to_quaternion()
                        cam.worldOrientation = cur_quat.slerp(target_quat, 1.0 - math.exp(-1.7 * dt)).to_matrix()
                except Exception:
                    pass
            if elapsed >= EXAM_WRONG_DURATION:
                self._horror_buildup = None
                self._last_exam_wrong_t = None
                self._trigger_lab_exam_jumpscare()
            self.sync_phase()
            return
        if phase == NEGOTIATE_APPROACH:
            if keys[bge.events.MKEY].activated:
                self.activate('menu')
                return
            self.sync_phase()
            return
        if phase == DIALOG:
            now = bge.logic.getRealTime()
            opened = self.object.get('dialog_opened_at', now)
            left_mouse = bge.logic.mouse.inputs[bge.events.LEFTMOUSE]
            if now - opened >= 0.18 and left_mouse.activated:
                self.audio.play_sfx('ui_click')
                lines = self.object.get('dialog_lines', [])
                idx = self.object.get('dialog_index', 0) + 1
                if idx < len(lines):
                    self.object['dialog_index'] = idx
                    self.object['dialog_opened_at'] = now
                    self.object['dialog_line_started'] = now
                else:
                    nxt = self.object.get('dialog_next', PLAYING)
                    if nxt == NEGOTIATE_FADE:
                        self.object[PHASE] = NEGOTIATE_FADE
                        self.object['negotiate_fade_started'] = now
                    else:
                        escape_runtime.sync_player_camera_from_world(
                            self.player, self.scene.objects.get(GAME_CAMERA)
                        )
                        self.enter_play()
            self.sync_phase()
            return
        if phase == NEGOTIATE_FADE:
            now = bge.logic.getRealTime()
            elapsed = now - self.object.get('negotiate_fade_started', now)
            alpha = max(0.0, 1.0 - elapsed / NEGOTIATE_FADE_DURATION)
            escape_runtime.set_ghost_alpha(self.scene, alpha)
            if elapsed >= NEGOTIATE_FADE_DURATION:
                escape_runtime.get_round().complete_negotiation()
                escape_runtime.set_ghost_dismissed_visual(self.scene, True)
                escape_runtime.sync_player_camera_from_world(
                    self.player, self.scene.objects.get(GAME_CAMERA)
                )
                self.enter_play()
            self.sync_phase()
            return

        left_mouse = bge.logic.mouse.inputs[bge.events.LEFTMOUSE]
        if phase == TITLE and self.volume_menu_open:
            if self.dragging_volume:
                if left_mouse.active:
                    x, _y = self.mouse_canvas_pos()
                    self._set_volume_from_canvas_x(x)
                    return
                self.dragging_volume = False
        if phase == TITLE and self.ghost_speed_menu_open:
            if self.dragging_ghost_speed:
                if left_mouse.active:
                    x, _y = self.mouse_canvas_pos()
                    self._set_ghost_speed_from_canvas_x(x)
                    return
                self.dragging_ghost_speed = False
        if keys[bge.events.ENTERKEY].activated:
            self.activate(BUTTONS[phase][0][0])
        elif left_mouse.activated:
            action = self.hovered_button(phase)
            if action == 'vol_slider':
                self.dragging_volume = True
                x, _y = self.mouse_canvas_pos()
                self._set_volume_from_canvas_x(x)
            elif action == 'gs_slider':
                self.dragging_ghost_speed = True
                x, _y = self.mouse_canvas_pos()
                self._set_ghost_speed_from_canvas_x(x)
            elif action:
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

    def _in_rect(self, x, y, rect):
        rx, ry, rw, rh = rect
        return rx <= x <= rx + rw and ry <= y <= ry + rh

    def _trigger_lab_exam_jumpscare(self):
        ghost = self.scene.objects.get('Ghost')
        if ghost is not None:
            ppos = self.player.worldPosition
            dx = LAB_DOOR_WORLD[0] - ppos[0]
            dy = LAB_DOOR_WORLD[1] - ppos[1]
            dist = math.hypot(dx, dy)
            ux, uy = (dx / dist, dy / dist) if dist > 1e-4 else (0.0, -1.0)
            gx = max(197.2, min(202.8, ppos[0] + ux * 1.25))
            gy = max(0.6, min(8.5, ppos[1] + uy * 1.25))
            escape_runtime.set_ghost_dismissed_visual(self.scene, False)
            try:
                from mathutils import Vector
                ghost.worldPosition = Vector((gx, gy, 0.65))
                ghost.worldOrientation = Vector((-ux, -uy, 0.0)).to_track_quat('X', 'Z').to_matrix()
            except Exception:
                pass
            ghost.suspendPhysics()
            ghost['state'] = 'CAPTURED'
            ghost['capture_timer'] = 0.0
        begin_capture(self.scene, force=True)

    def exam_texture(self):
        if getattr(self, '_exam_texture', None) is not None:
            return self._exam_texture
        import bpy
        import gpu
        img = bpy.data.images.get('Delta Exam Paper')
        if img is None:
            try:
                img = bpy.data.images.load(bge.logic.expandPath('//../game_ui/exam_paper.png'))
                img.name = 'Delta Exam Paper'
            except Exception:
                img = None
        self._exam_texture = gpu.texture.from_image(img) if img is not None else None
        return self._exam_texture

    def _draw_centered_text(self, value, center_x, y, size, font, color=(0.94, 0.95, 0.96, 1)):
        import blf
        import gpu
        from mathutils import Matrix
        width, height, scale, left, top = self.canvas()
        blf.size(font, max(12, size * scale))
        tw, _ = blf.dimensions(font, value)
        projection = Matrix(((2 / width, 0, 0, -1), (0, 2 / height, 0, -1),
                             (0, 0, -1, 0), (0, 0, 0, 1)))
        with gpu.matrix.push_pop_projection():
            gpu.matrix.load_projection_matrix(projection)
            blf.position(font, left + center_x * scale - tw * 0.5, height - top - y * scale, 0)
            blf.color(font, *color)
            blf.draw(font, value)
        gpu.state.blend_set("ALPHA")

    def _draw_dialog_box(self, speaker, line, show_prompt=False, elapsed=None, subtitle_en=''):
        speaker = bilingual_speaker(speaker)
        font = self._ui_font()
        shown = typewriter_text(line, elapsed) if elapsed is not None else line
        self.rectangle((138, 522, 1004, 154), (0.50, 0.62, 0.74, 0.72))
        self.rectangle((140, 524, 1000, 150), (0.03, 0.04, 0.06, 0.90))
        if subtitle_en:
            shown_en = typewriter_text(subtitle_en, elapsed) if elapsed is not None else subtitle_en
            if speaker:
                self.text(speaker, 176, 558, 21, font, color=(0.95, 0.82, 0.45, 1.0))
            self.text(shown, 176, 602, 27, font, color=(0.95, 0.96, 0.98, 1.0))
            self.text(shown_en, 176, 636, 17, font, color=(0.76, 0.81, 0.88, 0.92))
            if show_prompt and shown == line and shown_en == subtitle_en:
                self.text('left click', 1030, 661, 16, font, color=(0.74, 0.78, 0.84, 0.92))
        else:
            if speaker:
                self.text(speaker, 176, 560, 22, font, color=(0.95, 0.82, 0.45, 1.0))
            self.text(shown, 176, 610, 28, font, color=(0.95, 0.96, 0.98, 1.0))
            if show_prompt and shown == line:
                self.text('left click', 1030, 654, 17, font, color=(0.74, 0.78, 0.84, 0.92))

    def _draw_intro_skip_hint(self):
        self.rectangle(INTRO_SKIP_RECT, (0.0, 0.0, 0.0, 0.58))
        self._draw_centered_text(
            'Hold SPACE to skip', 1115, 43, 17, self._ui_font(), color=(0.88, 0.90, 0.93, 0.90)
        )

    def _draw_intro_subtitle(self, timestamp):
        sub = intro_subtitle_at(timestamp)
        if not sub:
            return
        import blf
        font = self._ui_font()
        _w, _h, scale, _left, _top = self.canvas()
        blf.size(font, max(12, 17 * scale))
        tw, _ = blf.dimensions(font, sub)
        box_w = min(1240.0, tw / max(1e-4, scale) + 28.0)
        self.rectangle((640.0 - box_w * 0.5, 689, box_w, 27), (0.0, 0.0, 0.0, 0.62))
        self._draw_centered_text(sub, 641, 709, 17, font, color=(0.0, 0.0, 0.0, 0.85))
        self._draw_centered_text(sub, 640, 708, 17, font, color=(0.92, 0.94, 0.97, 0.96))

    def item_texture(self, item_id):
        if item_id in self.item_textures:
            return self.item_textures[item_id]
        import bpy
        import gpu
        img = bpy.data.images.get(f'Delta Item Icon {item_id}')
        tex = gpu.texture.from_image(img) if img is not None else None
        self.item_textures[item_id] = tex
        return tex

    def _load_packed_gpu_texture(self, cache_attr, image_name, fallback_filename):
        cached = getattr(self, cache_attr, None)
        if cached is not None:
            return cached
        import bpy
        import gpu
        img = bpy.data.images.get(image_name)
        if img is None:
            try:
                img = bpy.data.images.load(bge.logic.expandPath(f'//../game_ui/{fallback_filename}'))
                img.name = image_name
            except Exception:
                img = None
        tex = gpu.texture.from_image(img) if img is not None else None
        setattr(self, cache_attr, tex)
        return tex

    def minimap_texture(self):
        return self._load_packed_gpu_texture('_minimap_texture', 'Delta Minimap 1F', 'minimap_1f.png')

    def static_texture(self):
        return self._load_packed_gpu_texture('_static_texture', 'Delta Minimap Static', 'minimap_static.png')

    def ndc_point(self, x, y):
        width, height, scale, left, top = self.canvas()
        nx = (left + x * scale) * 2 / width - 1
        ny = 1 - (top + y * scale) * 2 / height
        return (nx, ny, 0.0)

    def draw_primitives(self, mode, points, color):
        shader = self.shaders[0]
        shader.bind()
        shader.uniform_float("color", color)
        ndc_pts = tuple(self.ndc_point(px, py) for px, py in points)
        self.batch(shader, mode, {"pos": ndc_pts}).draw(shader)

    def image_tinted(self, texture, rect, color=(1.0, 1.0, 1.0, 1.0),
                     uvs=((0, 1), (0, 0), (1, 1), (1, 0))):
        if len(self.shaders) > 2 and self.shaders[2] is not None:
            shader = self.shaders[2]
            shader.bind()
            shader.uniform_sampler("image", texture)
            shader.uniform_float("color", color)
        else:
            shader = self.shaders[1]
            shader.bind()
            shader.uniform_sampler("image", texture)
        self.batch(
            shader, "TRI_STRIP",
            {"pos": self.vertices(rect), "texCoord": uvs},
        ).draw(shader)

    def image(self, texture, rect):
        shader = self.shaders[1]
        shader.bind()
        shader.uniform_sampler("image", texture)
        self.batch(
            shader, "TRI_STRIP",
            {"pos": self.vertices(rect), "texCoord": ((0, 1), (0, 0), (1, 1), (1, 0))},
        ).draw(shader)

    def draw(self):
        import bpy
        import gpu
        from gpu_extras.batch import batch_for_shader
        from mathutils import Matrix

        if self.shaders is None:
            try:
                img_color_shader = gpu.shader.from_builtin("IMAGE_COLOR")
            except Exception:
                img_color_shader = None
            self.shaders = (
                gpu.shader.from_builtin("UNIFORM_COLOR"),
                gpu.shader.from_builtin("IMAGE"),
                img_color_shader,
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

    def text(self, value, x, y, size=24, font=0, color=(0.94, 0.95, 0.96, 1)):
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
            blf.size(font, max(9, size * scale))
            blf.color(font, *color)
            blf.draw(font, value)
        gpu.state.blend_set("ALPHA")

    def draw_screen(self, phase):
        if phase in (WAITING, CAMERA_FAULT):
            self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, .9))
            self.text('Camera fault. R: reconnect | M: menu' if phase == CAMERA_FAULT
                      else 'Camera: waiting for a new tracking frame. M: menu', 80, 330)
            self.text(self.object.get('camera_error', ''), 80, 370, 18)
            return
        if phase == CAPTURE:
            return
        if phase == ESCAPE_FADE:
            started = self.object.get('escape_fade_started', bge.logic.getRealTime())
            progress = max(0.0, min(1.0, (bge.logic.getRealTime() - started) / ESCAPE_FADE_SECONDS))
            alpha = progress * progress * (3.0 - 2.0 * progress)
            self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, alpha))
            return
        if phase == OUTRO:
            if self.movie is not None:
                for border in ((-4096, -4096, 4096, 9472), (1280, -4096, 4096, 9472),
                               (0, -4096, 1280, 4096), (0, 720, 1280, 4096)):
                    self.rectangle(border, (0, 0, 0, 1))
                self.rectangle((400, 658, 480, 42), (0, 0, 0, 0.65))
                self.text('Hold SPACE to skip', 516, 687)
            else:
                self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, 1))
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
                self._draw_intro_skip_hint()
                self._draw_intro_subtitle(getattr(self.movie, 'timestamp', 0.0))
            return
        if phase == OPENING_INTRO:
            now = bge.logic.getRealTime()
            elapsed = now - self.object.get('dialog_line_started', now)
            stage = self.object.get('opening_stage', 'line_0')
            if stage == 'line_0':
                self._draw_dialog_box('你 / You', OPENING_LINES[0], show_prompt=True, elapsed=elapsed, subtitle_en=OPENING_LINES_EN[0])
            elif stage == 'line_1':
                self._draw_dialog_box('你 / You', OPENING_LINES[1], show_prompt=True, elapsed=elapsed, subtitle_en=OPENING_LINES_EN[1])
            elif stage in ('look_away', 'snap_back'):
                self._draw_dialog_box('你 / You', OPENING_LINES[2], show_prompt=False, elapsed=elapsed, subtitle_en=OPENING_LINES_EN[2])
            elif stage == 'line_3':
                self._draw_dialog_box('你 / You', OPENING_LINES[3], show_prompt=True, elapsed=elapsed, subtitle_en=OPENING_LINES_EN[3])
            else:
                self._draw_dialog_box('你 / You', OPENING_LINES[4], show_prompt=True, elapsed=elapsed, subtitle_en=OPENING_LINES_EN[4])
            return
        if phase == PLAYING:
            escape_runtime.draw_hud(self)
            return
        if phase == NEGOTIATE_APPROACH:
            escape_runtime.draw_hud(self)
            return
        if phase == NEGOTIATE_FADE:
            return
        if phase == DIALOG:
            now = bge.logic.getRealTime()
            elapsed = now - self.object.get('dialog_line_started', now)
            lines = self.object.get('dialog_lines', [])
            lines_en = self.object.get('dialog_lines_en', [])
            idx = self.object.get('dialog_index', 0)
            line = lines[idx] if 0 <= idx < len(lines) else ''
            line_en = lines_en[idx] if 0 <= idx < len(lines_en) else ''
            self._draw_dialog_box(
                self.object.get('dialog_speaker', ''),
                line, show_prompt=True, elapsed=elapsed, subtitle_en=line_en,
            )
            return
        if phase == EXAM_WRONG:
            elapsed = bge.logic.getRealTime() - self.object.get('exam_wrong_started', bge.logic.getRealTime())
            if elapsed <= EXAM_WRONG_TEXT_DURATION:
                self._draw_dialog_box(
                    '你', EXAM_WRONG_LINE,
                    show_prompt=False, elapsed=elapsed, subtitle_en=EXAM_WRONG_LINE_EN,
                )
            return
        if phase == EXAM_PAPER:
            font = self._ui_font()
            self.rectangle((-4096, -4096, 9472, 8912), (0.01, 0.015, 0.02, 0.80))
            tex = self.exam_texture()
            if tex is not None:
                self.image(tex, EXAM_RECT)
            mx, my = self.mouse_canvas_pos()
            for rect in (EXAM_YES_RECT, EXAM_NO_RECT):
                if self._in_rect(mx, my, rect):
                    rx, ry, rw, rh = rect
                    self.rectangle((rx - 3, ry - 3, rw + 6, rh + 6), (0.85, 0.62, 0.22, 0.28))
            close_col = (0.28, 0.34, 0.38, 0.96) if self._in_rect(mx, my, EXAM_CLOSE_RECT) else (0.14, 0.18, 0.22, 0.92)
            self.rectangle(EXAM_CLOSE_RECT, close_col)
            self._draw_centered_text('關閉考卷 (Q / 右鍵)', 640, 697, 19, font)
            return

        # Overscan the reference canvas so the dimmer also covers wide windows.
        self.rectangle((-4096, -4096, 9472, 8912), (0.016, 0.023, 0.031, 0.71))
        if phase == TITLE:
            self.rectangle((112, 241, 54, 4), (0.67, 0.29, 0.19, 1))
            self.label("title", 237, 311, 116)
        elif phase == SUCCESS and escape_runtime.get_round().view().ending == 'exam':
            font = self._ui_font()
            self.rectangle((580, 212, 120, 4), (0.30, 0.78, 0.65, 1))
            self._draw_centered_text('結局二：權限撤銷', 640, 290, 52, font, color=(0.96, 0.97, 0.96, 1.0))
            self._draw_centered_text(
                '你通過了實驗室權限驗證並撤銷了會長權限，在沒有追擊的情況下安全離開了台達館。',
                640, 348, 22, font, color=(0.82, 0.90, 0.88, 1.0),
            )
        else:
            accent = (0.30, 0.68, 0.58, 1) if phase == SUCCESS else (0.67, 0.29, 0.19, 1)
            self.rectangle((612, 242, 56, 4), accent)
            self.label(phase, 640, 311, 102)

        hovered = self.hovered_button(phase)
        for index, (action, rect) in enumerate(BUTTONS[phase]):
            x, y, width, height = rect
            color = (0.38, 0.18, 0.14, 1) if index == 0 else (0.14, 0.18, 0.20, 1)
            if action == 'volume_menu' and self.volume_menu_open:
                color = (0.24, 0.30, 0.34, 1)
            elif action == 'ghost_speed_menu' and self.ghost_speed_menu_open:
                color = (0.24, 0.30, 0.34, 1)
            if action == hovered:
                color = tuple(channel + 0.12 for channel in color[:3]) + (1,)
            self.rectangle(rect, color)
            if action in ('crosshair', 'camera', 'volume_menu', 'ghost_speed_menu'):
                font = self._ui_font()
                if action == 'volume_menu':
                    vol_text = '靜音' if self.audio.muted else f'{int(round(self.audio.master_volume * 100))}%'
                    self.text(f'音量設定：{vol_text}', x + 35, y + 36, 25, font)
                elif action == 'ghost_speed_menu':
                    self.text(f'會長速度：{self.ghost_speed:.1f} m/s', x + 35, y + 36, 25, font)
                else:
                    self.text('攝影機模式開始' if action == 'camera' else '純準心模式開始', x + 35, y + 40, 28, font)
            else:
                self.label(action, x + width / 2, y + height / 2, 37)

        if phase == TITLE and self.volume_menu_open:
            self._draw_volume_panel(hovered)
        elif phase == TITLE and self.ghost_speed_menu_open:
            self._draw_ghost_speed_panel(hovered)

    def _ui_font(self):
        import blf
        if not hasattr(self, 'mode_font'):
            path = self.object.get('escape_font', '')
            self.mode_font = blf.load(bge.logic.expandPath(path)) if path else 0
        return self.mode_font

    def _draw_volume_panel(self, hovered):
        font = self._ui_font()
        px, py, pw, ph = VOLUME_PANEL_RECT
        self.rectangle((px - 2, py - 2, pw + 4, ph + 4), (0.67, 0.29, 0.19, 0.75))
        self.rectangle(VOLUME_PANEL_RECT, (0.05, 0.07, 0.09, 0.94))
        pct = int(round(self.audio.master_volume * 100))
        status_txt = f'主音量：{pct}%（已靜音）' if self.audio.muted else f'主音量：{pct}%'
        self.text('音量調節', px + 26, py + 38, 26, font)
        self.text(status_txt, px + 26, py + 70, 20, font)

        sx, sy, sw, sh = VOLUME_SLIDER_RECT
        self.rectangle((sx, sy + 8, sw, sh - 16), (0.18, 0.21, 0.24, 1.0))
        fill_w = max(0, sw * self.audio.effective_volume)
        if fill_w > 0:
            self.rectangle((sx, sy + 8, fill_w, sh - 16), (0.76, 0.34, 0.20, 1.0))
        knob_x = sx + sw * self.audio.effective_volume - 7
        self.rectangle((knob_x, sy + 1, 14, sh - 2), (0.94, 0.92, 0.88, 1.0))

        labels = {
            'vol_close': ('×', 9, 23, 22),
            'vol_down': ('-10%', 14, 29, 20),
            'vol_up': ('+10%', 12, 29, 20),
            'vol_mute': ('取消靜音' if self.audio.muted else '靜音', 18 if self.audio.muted else 36, 29, 20),
            'vol_test': ('試聽', 14, 29, 20),
        }
        for action, rect in VOLUME_CONTROLS:
            if action == 'vol_slider':
                continue
            bx, by, bw, bh = rect
            base = (0.36, 0.16, 0.14, 1.0) if (action == 'vol_mute' and self.audio.muted) else (0.15, 0.19, 0.22, 1.0)
            if action == hovered:
                base = tuple(c + 0.12 for c in base[:3]) + (1.0,)
            self.rectangle(rect, base)
            txt, ox, oy, sz = labels[action]
            self.text(txt, bx + ox, by + oy, sz, font)

    def _draw_ghost_speed_panel(self, hovered):
        font = self._ui_font()
        px, py, pw, ph = GHOST_SPEED_PANEL_RECT
        self.rectangle((px - 2, py - 2, pw + 4, ph + 4), (0.67, 0.29, 0.19, 0.75))
        self.rectangle(GHOST_SPEED_PANEL_RECT, (0.05, 0.07, 0.09, 0.94))
        self.text('會長移動速度', px + 26, py + 38, 26, font)
        self.text(f'目前速度：{self.ghost_speed:.1f} m/s（走路 2.5 / 跑步 5.0）', px + 26, py + 70, 18, font)

        sx, sy, sw, sh = GHOST_SPEED_SLIDER_RECT
        ratio = max(0.0, min(1.0, (self.ghost_speed - GHOST_SPEED_MIN) / (GHOST_SPEED_MAX - GHOST_SPEED_MIN)))
        self.rectangle((sx, sy + 8, sw, sh - 16), (0.18, 0.21, 0.24, 1.0))
        fill_w = max(0, sw * ratio)
        if fill_w > 0:
            self.rectangle((sx, sy + 8, fill_w, sh - 16), (0.76, 0.34, 0.20, 1.0))
        knob_x = sx + sw * ratio - 7
        self.rectangle((knob_x, sy + 1, 14, sh - 2), (0.94, 0.92, 0.88, 1.0))

        labels = {
            'gs_close': ('×', 9, 23, 22),
            'gs_down': ('-0.5', 22, 29, 20),
            'gs_up': ('+0.5', 20, 29, 20),
            'gs_reset': (f'恢復預設 ({GHOST_SPEED_DEFAULT:.1f})', 14, 29, 19),
        }
        for action, rect in GHOST_SPEED_CONTROLS:
            if action == 'gs_slider':
                continue
            bx, by, bw, bh = rect
            base = (0.15, 0.19, 0.22, 1.0)
            if action == hovered:
                base = tuple(c + 0.12 for c in base[:3]) + (1.0,)
            self.rectangle(rect, base)
            txt, ox, oy, sz = labels[action]
            self.text(txt, bx + ox, by + oy, sz, font)
