"""Title, objective, and round results for the Delta UPBGE test scene."""

from collections import OrderedDict
import math

import bge
import intro
import escape_runtime
import round_camera
from phone import Phone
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

# Rectangles use a 1280 × 720 reference canvas with a top-left origin.
BUTTONS = {
    TITLE: (
        ("crosshair", (112, 281, 390, 62)),
        ("camera", (112, 349, 390, 62)),
        ("volume_menu", (112, 417, 390, 56)),
        ("difficulty_menu", (112, 485, 390, 56)),
    ),
    SUCCESS: (("menu", (112, 382, 352, 62)),),
    FAILURE: (
        ("retry", (112, 382, 352, 62)),
        ("menu", (112, 458, 352, 62)),
    ),
}

VOLUME_SLIDER_RECT = (165, 266, 276, 50)
VOLUME_CONTROLS = {
    'vol_slider': VOLUME_SLIDER_RECT,
    'vol_down': (106, 266, 52, 50),
    'vol_up': (448, 266, 52, 50),
    'vol_mute': (112, 350, 390, 62),
    'vol_test': (112, 425, 390, 62),
    'vol_close': (112, 500, 390, 62),
}
VOLUME_ROWS = ('vol_mute', 'vol_test', 'vol_close')

GHOST_SPEED_DEFAULT = 4.6
# Label, pursuit speed (m/s), minimum pursuit per blink (seconds).
STORY_LEVEL = 0
DIFFICULTIES = (
    ('故事', 3.5, .24),
    ('簡單', 3.5, .24),
    ('普通', GHOST_SPEED_DEFAULT, .36),
    ('困難', 5.2, .46),
    ('惡夢', 6.0, .58),
)
DIFFICULTY_ROWS = tuple((112, 224 + i*80, 390, 72) for i in range(len(DIFFICULTIES)))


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
    if owner.get('blink_closed', False):
        return False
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
    """Story mode shares the scare animation without ending the round."""
    owner = scene.objects[UI_NAME]
    if owner.get(PHASE) == CAPTURE or (not force and not is_playing(scene)):
        return False
    game = escape_runtime.get_round()
    if owner.get('story_mode'):
        if game.outcome is not None or game.ghost_dismissed:
            return False
        escape_runtime.save_scare_pose(scene)
    elif not game.finish(FAILURE):
        return False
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
    owner['dialog_lines'] = ['原來你是來拿系學會費的。', '早這樣說，我也不用費這麼大的勁。']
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
    owner['dialog_lines'] = ['（答案好像...不是這個...還好剛剛已經把學長打發走了）']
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
        self.art = None
        self.selection = 0
        self.pointer = None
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
        self._set_level(bge.logic.globalDict.get('delta_difficulty', 2))
        self.difficulty_menu_open = False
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
        self.blink = round_camera.Blink()
        self.phone = Phone()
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

        if self.object[PHASE] == PLAYING:
            key = getattr(bge.events, 'BKEY', None)
            simulated = key is not None and bge.logic.keyboard.inputs[key].active
            tracked = self.camera is not None and self.camera.ready and (
                self.camera.saw_closed or not self.camera.eyes_open)
            minimum = DIFFICULTIES[self.level][2]
            self.object['blink_closed'] = self.blink.pursuit(
                bge.logic.getRealTime(), simulated, tracked, minimum)

    def eyelid_amount(self):
        measured = self.camera.eyelids if self.camera and self.camera.ready else 0.
        return max(measured, self.blink.amount)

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

        if phase in (SUCCESS, FAILURE):
            self.result_index = 0
            self.pointer = self.mouse_canvas_pos()
        if phase != PLAYING:
            self.phone.open = False
            self.blink = round_camera.Blink()
            self.object['blink_closed'] = False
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
            visible = playing
            reticle.setVisible(visible, True)
        escape_runtime.sync_handheld(self.scene, playing or phase == NEGOTIATE_APPROACH)
        bge.render.showMouse(phase in (TITLE, SUCCESS, FAILURE, EXAM_PAPER))
        self.displayed_phase = phase

    def _enter_success(self):
        self.object[PHASE] = SUCCESS
        self.sync_phase()
        self.sync_audio()
        if getattr(self, 'audio', None) is not None:
            self.audio.play_sfx('escape')

    def reset_round(self):
        self.phone = Phone()
        escape_runtime.reset(self.scene)

    def activate(self, action):
        if action == 'volume_menu' and self.object[PHASE] == TITLE:
            self.audio.play_sfx('ui_click')
            self.volume_menu_open = True
            self.volume_index = 0
            self.pointer = self.mouse_canvas_pos()
            self.dragging_volume = False
            self.difficulty_menu_open = False
            return
        if action == 'difficulty_menu' and self.object[PHASE] == TITLE:
            self.audio.play_sfx('ui_click')
            self.difficulty_menu_open = True
            self.pending_level = self.level
            self.pointer = self.mouse_canvas_pos()
            self.volume_menu_open = False
            self.dragging_volume = False
            return
        if self.difficulty_menu_open and action in ('apply', 'cancel'):
            if action == 'apply':
                self._set_level(self.pending_level)
            self.audio.play_sfx('ui_click')
            self.difficulty_menu_open = False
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
            self.difficulty_menu_open = False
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
            self.difficulty_menu_open = False
            self.reset_round()
            self.object['capture_started'] = 0.0
            self.object['escape_fade_started'] = 0.0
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
            for action, (bx, by, bw, bh) in VOLUME_CONTROLS.items():
                if bx <= x < bx + bw and by <= y < by + bh:
                    return action
            return None
        if phase == TITLE and self.difficulty_menu_open:
            for action, (bx, by, bw, bh) in enumerate(DIFFICULTY_ROWS):
                if bx <= x < bx + bw and by <= y < by + bh:
                    return action
            return None
        for action, (bx, by, bw, bh) in BUTTONS[phase]:
            if bx <= x < bx + bw and by <= y < by + bh:
                return action
        return None

    def _set_volume_from_canvas_x(self, x):
        sx, _sy, sw, _sh = VOLUME_SLIDER_RECT
        ratio = max(0.0, min(1.0, (x - sx) / sw))
        self.audio.set_master_volume(ratio)
        self.sync_audio()

    def _set_level(self, level):
        self.level = level
        self.object['story_mode'] = level == STORY_LEVEL
        self.difficulty_name, self.ghost_speed, _ = DIFFICULTIES[level]
        bge.logic.globalDict['delta_difficulty'] = level
        bge.logic.globalDict['ghost_pursuit_speed'] = self.ghost_speed
        self.object['ghost_pursuit_speed'] = self.ghost_speed

    def _difficulty_input(self, keys, mouse):
        def pressed(name):
            key = getattr(bge.events, name, None)
            return key in keys and keys[key].activated

        pointer = self.mouse_canvas_pos()
        if mouse.activated or pointer != self.pointer:
            self.pointer = pointer
            hovered = self.hovered_button(TITLE)
            if hovered is not None:
                self.pending_level = hovered
            if mouse.activated:
                self.activate('cancel' if hovered is None else 'apply')
                return
        step = int(pressed('DOWNARROWKEY')) - int(pressed('UPARROWKEY'))
        self.pending_level = (self.pending_level + step) % len(DIFFICULTIES)
        if pressed('ENTERKEY'):
            self.activate('apply')
        elif pressed('BACKSPACEKEY'):
            self.activate('cancel')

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
                if self.resume_phase == OPENING_INTRO:
                    for name in ('opening_stage_started', 'dialog_opened_at', 'dialog_line_started'):
                        self.object[name] += pause_duration
                self.object[PHASE] = self.resume_phase
                escape_runtime.set_gameplay_paused(self.scene, self.resume_phase == OPENING_INTRO)
            self.sync_phase()
            return
        if self.object[PHASE] == CAPTURE:
            if bge.logic.getRealTime() - self.object['capture_started'] >= CAPTURE_SECONDS:
                if self.object.get('story_mode'):
                    escape_runtime.recover_from_scare(self.scene)
                    self.enter_play()
                else:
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
            if self.object[PHASE] == PLAYING:
                tab = getattr(bge.events, 'TABKEY', None)
                toggle = tab is not None and keys[tab].activated
                self.phone.update(escape_runtime.get_round().view(), bge.logic.getRealTime(), toggle)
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
                        if self.object.get('story_mode'):
                            escape_runtime.save_scare_pose(self.scene)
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
        if phase == TITLE and self.difficulty_menu_open:
            self._difficulty_input(keys, left_mouse)
            return

        def pressed(name):
            key = getattr(bge.events, name, None)
            return key in keys and keys[key].activated

        direction = int(pressed('DOWNARROWKEY')) - int(pressed('UPARROWKEY'))
        pointer = self.mouse_canvas_pos()
        moved = pointer != self.pointer
        self.pointer = pointer
        hover = self.hovered_button(phase)
        if phase == TITLE and self.volume_menu_open:
            if pressed('BACKSPACEKEY'):
                self.activate('vol_close')
                return
            if moved and hover in VOLUME_ROWS:
                self.volume_index = VOLUME_ROWS.index(hover)
            self.volume_index = (self.volume_index + direction) % len(VOLUME_ROWS)
            if left_mouse.activated:
                self.dragging_volume = hover == 'vol_slider'
                if hover and not self.dragging_volume:
                    self.activate(hover)
            if self.dragging_volume:
                if left_mouse.active or left_mouse.activated:
                    self._set_volume_from_canvas_x(pointer[0])
                else:
                    self.dragging_volume = False
            elif pressed('LEFTARROWKEY'):
                self.activate('vol_down')
            elif pressed('RIGHTARROWKEY'):
                self.activate('vol_up')
            elif pressed('ENTERKEY'):
                self.activate(VOLUME_ROWS[self.volume_index])
            return

        rows = BUTTONS[phase]
        index = self.selection if phase == TITLE else self.result_index
        if moved and hover:
            index = next(i for i, row in enumerate(rows) if row[0] == hover)
        index = (index + direction) % len(rows)
        if phase == TITLE:
            self.selection = index
        else:
            self.result_index = index
        if pressed('ENTERKEY'):
            self.activate(rows[index][0])
        elif left_mouse.activated and hover:
            self.activate(hover)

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

    def _draw_dialog_box(self, speaker, line, show_prompt=False, elapsed=None):
        font = self.art.font
        shown = typewriter_text(line, elapsed) if elapsed is not None else line
        import field_hud
        for i in range(24):
            self.rectangle((-4096, 480+i*10, 9472, 10), (.005,.008,.009,.72*i/23))
        self._draw_centered_text(speaker, 640, 558, 20, self.art.display, field_hud.RUST)
        size = min(28, 1090/max(len(line),1))
        self._draw_centered_text(shown, 641, 610, size, font, field_hud.INK)
        self._draw_centered_text(shown, 640, 608, size, font, field_hud.BONE)
        if show_prompt and shown == line:
            self._draw_centered_text('左鍵繼續', 640, 661, 17, font, field_hud.SMOKE)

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

        if self.art is None:
            from story_art import StoryArt
            self.art = StoryArt()
            self.art.load()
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
                amount = self.eyelid_amount() if self.object[PHASE] == PLAYING else 0.
                if amount:
                    import field_hud
                    field_hud.draw_eyelids(self, amount)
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
        if phase == TITLE:
            if self.difficulty_menu_open:
                self.art.draw(lambda: self.art.difficulty(self, DIFFICULTIES, DIFFICULTY_ROWS))
                return
            if self.volume_menu_open:
                hover = self.hovered_button(TITLE)
                active = hover if hover in ('vol_down', 'vol_up') else VOLUME_ROWS[self.volume_index]
                self.art.draw(lambda: self.art.volume(self, VOLUME_CONTROLS, active))
                return
            rows = BUTTONS[TITLE]
            self.art.draw(lambda: self.art.title(self, rows, rows[self.selection][0]))
            return
        if phase in (WAITING, CAMERA_FAULT):
            if phase == CAMERA_FAULT:
                title, actions = '攝影機連線中斷', '[ R ]  重新連線      [ M ]  回主選單'
            else:
                title, actions = '正在連接攝影機…', '[ M ]  回主選單'
            self.art.draw(lambda: self.art.notice(self, title, actions))
            return
        if phase == CAPTURE:
            return
        if phase == ESCAPE_FADE:
            started = self.object.get('escape_fade_started', bge.logic.getRealTime())
            progress = max(0.0, min(1.0, (bge.logic.getRealTime() - started) / ESCAPE_FADE_SECONDS))
            alpha = progress * progress * (3.0 - 2.0 * progress)
            self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, alpha))
            return
        if phase in (INTRO, OUTRO):
            if phase == INTRO and self.intro_error:
                self.art.draw(lambda: self.art.notice(self, '開場影片無法播放', '[ Enter ]  回主選單'))
            elif self.movie is not None:
                for border in ((-4096, -4096, 4096, 9472), (1280, -4096, 4096, 9472),
                               (0, -4096, 1280, 4096), (0, 720, 1280, 4096)):
                    self.rectangle(border, (0, 0, 0, 1))
                self._draw_centered_text('長按空白鍵跳過', 1111, 667, 18, self.art.font, (.01,.01,.01,1))
                self._draw_centered_text('長按空白鍵跳過', 1110, 665, 18, self.art.font)
                if self.movie.held_since is not None:
                    held = bge.logic.getRealTime() - self.movie.held_since
                    self.rectangle((1046, 674, 128*min(1., held/intro.HOLD_TO_SKIP), 2), (1.,.32,.22,1))
            else:
                self.rectangle((-4096, -4096, 9472, 8912), (0, 0, 0, 1))
            return
        if phase == OPENING_INTRO:
            now = bge.logic.getRealTime()
            elapsed = now - self.object.get('dialog_line_started', now)
            stage = self.object.get('opening_stage', 'line_0')
            if stage == 'line_0':
                self._draw_dialog_box('你', OPENING_LINES[0], show_prompt=True, elapsed=elapsed)
            elif stage == 'line_1':
                self._draw_dialog_box('你', OPENING_LINES[1], show_prompt=True, elapsed=elapsed)
            elif stage in ('look_away', 'snap_back'):
                self._draw_dialog_box('你', OPENING_LINES[2], show_prompt=False, elapsed=elapsed)
            elif stage == 'line_3':
                self._draw_dialog_box('你', OPENING_LINES[3], show_prompt=True, elapsed=elapsed)
            else:
                self._draw_dialog_box('你', OPENING_LINES[4], show_prompt=True, elapsed=elapsed)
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
            idx = self.object.get('dialog_index', 0)
            line = lines[idx] if 0 <= idx < len(lines) else ''
            self._draw_dialog_box(self.object.get('dialog_speaker', ''), line, show_prompt=True, elapsed=elapsed)
            return
        if phase == EXAM_WRONG:
            elapsed = bge.logic.getRealTime() - self.object.get('exam_wrong_started', bge.logic.getRealTime())
            if elapsed <= EXAM_WRONG_TEXT_DURATION:
                self._draw_dialog_box('你', '（答案好像...不是這個）', show_prompt=False, elapsed=elapsed)
            return
        if phase == EXAM_PAPER:
            import field_hud
            self.rectangle((-4096, -4096, 9472, 8912), (.008,.01,.012,.86))
            tex = self.exam_texture()
            if tex is not None:
                self.image(tex, EXAM_RECT)
            mx, my = self.mouse_canvas_pos()
            for rect in (EXAM_YES_RECT, EXAM_NO_RECT):
                if self._in_rect(mx, my, rect):
                    rx, ry, rw, rh = rect
                    self.rectangle(rect, (.54,.05,.025,.18))
                    self.rectangle((rx, ry+rh, rw, 3), (.52,.045,.02,1))
                    self.image(self.art.textures['marker'], (rx+8, ry+rh/2-7, 24, 14))
            if self._in_rect(mx, my, EXAM_CLOSE_RECT):
                self.image(self.art.textures['smear'], EXAM_CLOSE_RECT)
            self._draw_centered_text('關閉  [ Q / 右鍵 ]', 640, 697, 18, self.art.font, field_hud.BONE)
            return
        if phase in (SUCCESS, FAILURE):
            outcome = 'failure' if phase == FAILURE else escape_runtime.get_round().view().ending
            rows = BUTTONS[phase]
            self.art.draw(lambda: self.art.result(self, outcome, rows, rows[self.result_index][0]))

    def _ui_font(self):
        import blf
        if not hasattr(self, 'mode_font'):
            path = self.object.get('escape_font', '')
            self.mode_font = blf.load(bge.logic.expandPath(path)) if path else 0
        return self.mode_font
