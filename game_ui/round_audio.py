"""UPBGE game audio manager: normalized BGM, room static, footsteps, trimmed SFX, and volume control."""

from pathlib import Path
import bge

VOLUME_KEY = 'delta_master_volume'
MUTE_KEY = 'delta_audio_muted'

# Per-clip calibration measured from active trimmed segments (headphone-safe -38..-20 dBFS):
#   (filename, base_gain, trim_start_sec, trim_end_sec, pitch)
# Gains and pitch are baked via Sound.volume() / Sound.pitch() at load time so handle.volume stays in [0, 1].
SOUND_SPECS = {
    'bgm': ('全場背景音樂.mp3', 0.62, 0.0, None, 1.0),                 # -28.0 dBFS
    'room_noise': ('系辦 lab背景雜訊.mp4', 1.60, 0.0, None, 1.0),       # -37.6 dBFS (gentle eerie hum)
    'door': ('開門聲.mp4', 2.10, 0.08, 2.05, 1.0),                     # -25.7 dBFS
    'pry': ('撬門音效.mp4', 1.35, 0.42, 1.45, 1.0),                    # -24.9 dBFS
    'power_on': ('恢復供電音效.mp4', 0.55, 0.05, 0.90, 1.0),            # -24.2 dBFS
    'jumpscare': ('jump scare音效.mp4', 0.18, 2.40, 4.95, 1.0),        # -20.4 dBFS (ear-safe)
    'escape': ('逃脫音效.mp4', 0.65, 0.10, 7.50, 1.0),                 # -24.7 dBFS
    'usb_unplug': ('Windows 10 USB Cable Plug_Unplug Sound Effect_128k.mp3', 1.95, 4.10, 4.75, 1.0),  # 2nd half only
    'player_foot': ('脚步声_128k.m4a', 1.45, 0.38, 4.65, 1.45),        # 1.45x urgent brisk footsteps (-28.0 dBFS)
    'ghost_foot': ('鬼 腳步.mp3', 3.60, 8.30, 10.30, 1.45),            # dense 4-step 2.0s loop, ~2.9 steps/s at default speed
    'heartbeat': ('Heartbeat Sound Effect_128k.mp3', 0.60, 0.14, 3.89, 1.0),  # 2x gain, 3 exact 1.25s lub-dub cycles
    'pickup': ('Item Pick up (Counter Strike Source) - Sound Effect for editing_128k.mp3', 1.35, 0.21, 0.72, 1.0),
    'ui_click': ('Click Sound Effect_128k.mp3', 0.72, 2.34, 2.55, 1.0),       # trimmed 0.21s instant click
}

HEARTBEAT_MAX_DISTANCE = 15.0
HEARTBEAT_MIN_DISTANCE = 1.2
PLAYER_SPRINT_FOOT_PITCH = 1.28
GHOST_FOOT_REF_SPEED = 4.6

MOVIE_BASE_GAIN = {
    'intro': 0.55,   # opening.mp4 raw -18.9 dBFS -> -24.1 dBFS
    'outro': 1.00,   # escape.mov raw -24.5 dBFS -> -24.5 dBFS
}
DEFAULT_MASTER_VOLUME = 0.70

BGM_DUCK_BY_ROOM = {
    'delta': 1.0,
    'power': 0.65,
    'office': 0.25,
    'lab': 0.25,
}
NOISE_ROOMS = ('office', 'lab')
JUMPSCARE_FADE_START = 1.95
JUMPSCARE_FADE_END = 2.55
ESCAPE_FADE_START = 0.85
ESCAPE_FADE_END = 1.20


def clamp_volume(value):
    return max(0.0, min(1.0, round(float(value), 2)))


def ghost_distance_gain(distance):
    """Map Ghost-to-Player distance (meters) into a [0.18, 1.0] volume scale."""
    if distance is None:
        return 0.80
    return max(0.18, min(1.0, 1.0 - (float(distance) - 2.0) / 26.0))


def heartbeat_params(distance):
    """Return (volume_scale, pitch_rate) for Ghost proximity (< 10m); (0.0, 1.0) if >= 10m."""
    if distance is None or float(distance) >= HEARTBEAT_MAX_DISTANCE:
        return 0.0, 1.0
    prox = max(0.0, min(1.0, (HEARTBEAT_MAX_DISTANCE - float(distance)) / (HEARTBEAT_MAX_DISTANCE - HEARTBEAT_MIN_DISTANCE)))
    vol = 0.12 + 0.88 * (prox ** 1.35)
    pitch = 0.85 + 1.05 * prox
    return vol, pitch


class RoundAudio:
    """Own all aud.Device handles across title, gameplay, rooms, footsteps, heartbeat, capture, and escape."""

    def __init__(self, audio_dir, clock=None):
        self.audio_dir = Path(audio_dir) if audio_dir else None
        self.clock = clock or bge.logic.getRealTime
        self.device = None
        self.sounds = {}
        self.bgm_handle = None
        self.noise_handle = None
        self.player_foot_handle = None
        self.ghost_foot_handle = None
        self.heartbeat_handle = None
        self.oneshots = []
        self.active_jumpscare = None   # (handle, started_at, base_gain)
        self.active_escape = None      # (handle, started_at, base_gain)
        self.master_volume = clamp_volume(bge.logic.globalDict.get(VOLUME_KEY, DEFAULT_MASTER_VOLUME))
        self.muted = bool(bge.logic.globalDict.get(MUTE_KEY, False))
        self._last_bgm_scale = 1.0
        self._last_noise_active = False
        self._last_player_moving = False
        self._last_ghost_scale = 0.0
        self._last_heartbeat_scale = 0.0
        try:
            import aud
            self.aud = aud
            self.device = aud.Device()
        except Exception as error:
            self.aud = None
            self.device = None
            print('Audio device unavailable:', error)

    @property
    def effective_volume(self):
        return 0.0 if self.muted else self.master_volume

    def set_master_volume(self, value):
        self.master_volume = clamp_volume(value)
        if self.master_volume > 0.0 and self.muted:
            self.muted = False
        bge.logic.globalDict[VOLUME_KEY] = self.master_volume
        bge.logic.globalDict[MUTE_KEY] = self.muted
        self._apply_live_volumes()

    def adjust_volume(self, delta):
        self.set_master_volume(self.master_volume + delta)

    def toggle_mute(self):
        self.muted = not self.muted
        bge.logic.globalDict[MUTE_KEY] = self.muted
        self._apply_live_volumes()
        return self.muted

    def _load(self, key):
        if key in self.sounds:
            return self.sounds[key]
        if self.device is None or self.aud is None or self.audio_dir is None:
            return None
        spec = SOUND_SPECS.get(key)
        if spec is None:
            return None
        filename, base_gain, trim_start, trim_end, pitch = spec
        path = self.audio_dir / filename
        if not path.is_file():
            self.sounds[key] = None
            print('Audio file missing:', path)
            return None
        try:
            sound = self.aud.Sound(str(path))
            if trim_start > 0.0 or trim_end is not None:
                if hasattr(sound, 'limit'):
                    sound = sound.limit(trim_start, trim_end if trim_end is not None else -1.0)
            if pitch != 1.0 and hasattr(sound, 'pitch'):
                sound = sound.pitch(pitch)
            if base_gain != 1.0 and hasattr(sound, 'volume'):
                sound = sound.volume(base_gain)
            self.sounds[key] = sound
            return sound
        except Exception as error:
            self.sounds[key] = None
            print(f'Audio load error ({key}):', error)
            return None

    def _handle_active(self, handle):
        try:
            return handle is not None and bool(handle.status)
        except Exception:
            return False

    def _stop_handle(self, handle):
        if handle is not None:
            try:
                handle.stop()
            except Exception:
                pass

    def _ensure_loop(self, current_handle, key, volume):
        if volume <= 0.0:
            self._stop_handle(current_handle)
            return None
        if not self._handle_active(current_handle):
            sound = self._load(key)
            if sound is None:
                return None
            try:
                current_handle = self.device.play(sound)
                if current_handle is not None:
                    current_handle.loop_count = -1
            except Exception as error:
                print(f'Audio loop play error ({key}):', error)
                return None
        if current_handle is not None:
            try:
                current_handle.volume = volume
            except Exception:
                pass
        return current_handle

    def _apply_live_volumes(self):
        eff = self.effective_volume
        if self._handle_active(self.bgm_handle):
            try:
                self.bgm_handle.volume = self._last_bgm_scale * eff
            except Exception:
                pass
        if self._handle_active(self.noise_handle):
            try:
                self.noise_handle.volume = eff if self._last_noise_active else 0.0
            except Exception:
                pass
        if self._handle_active(self.player_foot_handle):
            try:
                self.player_foot_handle.volume = eff if self._last_player_moving else 0.0
            except Exception:
                pass
        if self._handle_active(self.ghost_foot_handle):
            try:
                self.ghost_foot_handle.volume = self._last_ghost_scale * eff
            except Exception:
                pass
        if self._handle_active(self.heartbeat_handle):
            try:
                self.heartbeat_handle.volume = self._last_heartbeat_scale * eff
            except Exception:
                pass

    def play_sfx(self, key):
        """Play one normalized SFX clip ('door', 'pry', 'power_on', 'usb_unplug', 'jumpscare', 'escape')."""
        if key not in SOUND_SPECS:
            return False
        sound = self._load(key)
        if sound is None or self.device is None:
            return False
        now = self.clock()
        if key == 'jumpscare':
            self._stop_handle(self.active_jumpscare[0] if self.active_jumpscare else None)
            self.active_jumpscare = None
        elif key == 'escape':
            self._stop_handle(self.active_escape[0] if self.active_escape else None)
            self.active_escape = None
        try:
            handle = self.device.play(sound)
            if handle is None:
                return False
            handle.volume = self.effective_volume
        except Exception as error:
            print(f'Audio SFX play error ({key}):', error)
            return False
        if key == 'jumpscare':
            self.active_jumpscare = (handle, now, 1.0)
        elif key == 'escape':
            self.active_escape = (handle, now, 1.0)
        else:
            self.oneshots = [h for h in self.oneshots if self._handle_active(h)]
            self.oneshots.append(handle)
        return True

    def stop_oneshots(self):
        """Immediately silence active jumpscare, escape transition, and transient SFX."""
        if self.active_jumpscare is not None:
            self._stop_handle(self.active_jumpscare[0])
            self.active_jumpscare = None
        if self.active_escape is not None:
            self._stop_handle(self.active_escape[0])
            self.active_escape = None
        for handle in self.oneshots:
            self._stop_handle(handle)
        self.oneshots = []

    def sync_movie_volume(self, movie, phase='intro'):
        """Apply normalized movie gain, master volume, and mute state to cutscene audio."""
        if movie is None or getattr(movie, 'audio', None) is None:
            return
        try:
            if movie.audio.status:
                movie.audio.volume = MOVIE_BASE_GAIN.get(phase, 1.0) * self.effective_volume
        except Exception:
            pass

    def sync_state(self, phase, room, now=None, movie=None,
                   player_moving=False, player_sprinting=False, ghost_moving=False, ghost_distance=None,
                   ghost_speed=None, horror_buildup=None):
        """Synchronize looping BGM, room static, footsteps, fade-outs, and cutscene volume."""
        now = self.clock() if now is None else now
        eff = self.effective_volume

        # 1. BGM routing by round phase & current room
        if phase == 'title':
            bgm_scale = 1.0
        elif phase == 'playing':
            bgm_scale = BGM_DUCK_BY_ROOM.get(room, 1.0)
        elif phase == 'negotiate_approach':
            bgm_scale = 0.65
        elif phase in ('exam_paper', 'dialog', 'negotiate_fade', 'opening_intro', 'prologue'):
            bgm_scale = BGM_DUCK_BY_ROOM.get(room, 0.5) * 0.65
        else:
            bgm_scale = 0.0
        self._last_bgm_scale = bgm_scale
        if bgm_scale > 0.0:
            self.bgm_handle = self._ensure_loop(self.bgm_handle, 'bgm', bgm_scale * eff)
        else:
            self._stop_handle(self.bgm_handle)
            self.bgm_handle = None

        # 2. Office / Lab ambient static noise
        noise_active = (phase in ('playing', 'exam_paper', 'exam_wrong', 'dialog') and room in NOISE_ROOMS)
        self._last_noise_active = noise_active
        if noise_active:
            noise_scale = 0.35 if phase == 'exam_wrong' else 1.0
            self.noise_handle = self._ensure_loop(self.noise_handle, 'room_noise', noise_scale * eff)
        else:
            self._stop_handle(self.noise_handle)
            self.noise_handle = None

        # 3. Brisk player footsteps while walking/sprinting on ground during active play
        p_foot = bool(phase in ('playing', 'prologue') and player_moving)
        self._last_player_moving = p_foot
        if p_foot:
            self.player_foot_handle = self._ensure_loop(self.player_foot_handle, 'player_foot', eff)
            if self.player_foot_handle is not None:
                try:
                    self.player_foot_handle.pitch = PLAYER_SPRINT_FOOT_PITCH if player_sprinting else 1.0
                except Exception:
                    pass
        else:
            self._stop_handle(self.player_foot_handle)
            self.player_foot_handle = None

        # 4. Brisk distance-attenuated ghost footsteps (pursuit, negotiation approach, or exam-wrong buildup)
        if phase == 'exam_wrong' and horror_buildup is not None:
            p = max(0.0, min(1.0, float(horror_buildup)))
            virt_foot_dist = 25.0 - 23.0 * p
            g_scale = ghost_distance_gain(virt_foot_dist)
            g_pitch = 1.0 + 0.25 * p
        elif phase in ('playing', 'negotiate_approach', 'opening_intro') and room == 'delta' and ghost_moving:
            g_scale = ghost_distance_gain(ghost_distance)
            g_pitch = 1.0 if ghost_speed is None else max(0.75, min(1.45, float(ghost_speed) / GHOST_FOOT_REF_SPEED))
        else:
            g_scale = 0.0
            g_pitch = 1.0
        self._last_ghost_scale = g_scale
        if g_scale > 0.0:
            self.ghost_foot_handle = self._ensure_loop(self.ghost_foot_handle, 'ghost_foot', g_scale * eff)
            if self.ghost_foot_handle is not None:
                try:
                    self.ghost_foot_handle.pitch = g_pitch
                except Exception:
                    pass
        else:
            self._stop_handle(self.ghost_foot_handle)
            self.ghost_foot_handle = None

        # 5. Deep proximity heartbeat when Ghost is < 15m in main space, or ramping during exam-wrong horror buildup
        if phase == 'exam_wrong' and horror_buildup is not None:
            p = max(0.0, min(1.0, float(horror_buildup)))
            virt_dist = 15.0 - 13.6 * p
            hb_scale, hb_pitch = heartbeat_params(virt_dist)
        elif phase == 'playing' and room == 'delta':
            hb_scale, hb_pitch = heartbeat_params(ghost_distance)
        else:
            hb_scale, hb_pitch = 0.0, 1.0
        self._last_heartbeat_scale = hb_scale
        if hb_scale > 0.0:
            self.heartbeat_handle = self._ensure_loop(self.heartbeat_handle, 'heartbeat', hb_scale * eff)
            if self.heartbeat_handle is not None:
                try:
                    self.heartbeat_handle.pitch = hb_pitch
                except Exception:
                    pass
        else:
            self._stop_handle(self.heartbeat_handle)
            self.heartbeat_handle = None

        # 6. Jumpscare fade-out (auto-fade near 2.55s; stop if leaving capture/failure)
        if self.active_jumpscare is not None:
            handle, started, gain = self.active_jumpscare
            elapsed = max(0.0, now - started)
            if phase not in ('capture', 'failure') or not self._handle_active(handle) or elapsed >= JUMPSCARE_FADE_END:
                self._stop_handle(handle)
                self.active_jumpscare = None
            else:
                fade = 1.0
                if elapsed > JUMPSCARE_FADE_START:
                    fade = max(0.0, 1.0 - (elapsed - JUMPSCARE_FADE_START) / (JUMPSCARE_FADE_END - JUMPSCARE_FADE_START))
                try:
                    handle.volume = gain * fade * eff
                except Exception:
                    pass

        # 6. Escape SFX plays upon entering SUCCESS screen; stop when leaving SUCCESS
        if self.active_escape is not None:
            handle, started, gain = self.active_escape
            if phase != 'success' or not self._handle_active(handle):
                self._stop_handle(handle)
                self.active_escape = None

        # 7. Cutscene audio volume sync
        self.sync_movie_volume(movie, phase)

    def close(self):
        self._stop_handle(self.bgm_handle)
        self.bgm_handle = None
        self._stop_handle(self.noise_handle)
        self.noise_handle = None
        self._stop_handle(self.player_foot_handle)
        self.player_foot_handle = None
        self._stop_handle(self.ghost_foot_handle)
        self.ghost_foot_handle = None
        self._stop_handle(self.heartbeat_handle)
        self.heartbeat_handle = None
        self.stop_oneshots()
