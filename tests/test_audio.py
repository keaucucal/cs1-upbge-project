"""Unit tests for normalized RoundAudio routing, trimming, pitch-shifted footsteps, and fade-outs."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'game_ui'))


class FakeHandle:
    def __init__(self, sound):
        self.sound = sound
        self.status = 1
        self.volume = 1.0
        self.pitch = 1.0
        self.loop_count = 0

    def stop(self):
        self.status = 0


class FakeSound:
    def __init__(self, path, limits=None, gain=1.0, rate=1.0):
        self.path = path
        self.limits = limits
        self.gain = gain
        self.rate = rate

    def limit(self, start, end):
        return FakeSound(self.path, limits=(start, end), gain=self.gain, rate=self.rate)

    def pitch(self, factor):
        return FakeSound(self.path, limits=self.limits, gain=self.gain, rate=self.rate * factor)

    def volume(self, gain):
        return FakeSound(self.path, limits=self.limits, gain=self.gain * gain, rate=self.rate)


class FakeDevice:
    def __init__(self):
        self.played = []

    def play(self, sound):
        h = FakeHandle(sound)
        self.played.append(h)
        return h


class RoundAudioTests(unittest.TestCase):
    def setUp(self):
        self.clock = 0.0
        self.device = FakeDevice()
        self.bge = types.SimpleNamespace(
            logic=types.SimpleNamespace(globalDict={}, getRealTime=lambda: self.clock),
        )
        self.aud = types.SimpleNamespace(Device=lambda: self.device, Sound=FakeSound)
        self.modules = patch.dict(sys.modules, {'bge': self.bge, 'aud': self.aud})
        self.modules.start()
        import round_audio
        self.ra = importlib.reload(round_audio)
        self.audio_dir = Path(__file__).resolve().parents[1] / '音效'
        self.audio = self.ra.RoundAudio(self.audio_dir, lambda: self.clock)

    def tearDown(self):
        self.audio.close()
        self.modules.stop()

    def test_all_thirteen_sound_files_exist_and_bake_pcm_normalization_trim_and_pitch(self):
        self.assertAlmostEqual(self.audio.master_volume, 0.70, places=2)
        self.assertEqual(len(self.ra.SOUND_SPECS), 13)
        for key, (filename, base_gain, trim_start, trim_end, pitch) in self.ra.SOUND_SPECS.items():
            self.assertTrue((self.audio_dir / filename).is_file(), f'Missing {filename}')
            snd = self.audio._load(key)
            self.assertIsNotNone(snd)
            self.assertAlmostEqual(snd.gain, base_gain, places=3)
            self.assertAlmostEqual(snd.rate, pitch, places=3)
            if trim_start > 0 or trim_end is not None:
                self.assertEqual(snd.limits, (trim_start, trim_end))
        # USB unplug strictly uses second half (after 4.0s)
        self.assertGreaterEqual(self.audio._load('usb_unplug').limits[0], 4.0)
        # Footsteps are sped up for brisk walking
        self.assertGreater(self.audio._load('player_foot').rate, 1.3)
        self.assertGreater(self.audio._load('ghost_foot').rate, 1.3)
        # Ghost footsteps trimmed past 5s leading silence into a dense loop (<= 2.5s span)
        ghost_limits = self.audio._load('ghost_foot').limits
        self.assertGreaterEqual(ghost_limits[0], 5.0)
        self.assertLessEqual(ghost_limits[1] - ghost_limits[0], 2.5)
        # Click trimmed past 2.3s leading silence
        self.assertGreaterEqual(self.audio._load('ui_click').limits[0], 2.3)

    def test_proximity_heartbeat_starts_under_15m_and_accelerates_and_louder_closer(self):
        # >= 15m: no heartbeat
        self.audio.sync_state('playing', 'delta', now=0.0, ghost_moving=False, ghost_distance=15.0)
        self.assertIsNone(self.audio.heartbeat_handle)
        self.audio.sync_state('playing', 'delta', now=1.0, ghost_moving=True, ghost_distance=18.5)
        self.assertIsNone(self.audio.heartbeat_handle)

        # 12.0m (even if ghost is frozen / not moving!): soft heartbeat at 2x base_gain (0.60)
        self.audio.sync_state('playing', 'delta', now=2.0, ghost_moving=False, ghost_distance=12.0)
        self.assertIsNotNone(self.audio.heartbeat_handle)
        self.assertEqual(self.audio.heartbeat_handle.loop_count, -1)
        self.assertAlmostEqual(self.audio.heartbeat_handle.sound.gain, 0.60, places=3)
        vol_12m = self.audio.heartbeat_handle.volume
        pitch_12m = self.audio.heartbeat_handle.pitch

        # 2.0m: significantly louder AND faster pitch!
        self.audio.sync_state('playing', 'delta', now=3.0, ghost_moving=False, ghost_distance=2.0)
        vol_2m = self.audio.heartbeat_handle.volume
        pitch_2m = self.audio.heartbeat_handle.pitch
        self.assertGreater(vol_2m, vol_12m * 2.5)
        self.assertGreater(pitch_2m, pitch_12m + 0.5)

        # Safe room -> heartbeat stops immediately
        self.audio.sync_state('playing', 'office', now=4.0, ghost_moving=False, ghost_distance=2.0)
        self.assertIsNone(self.audio.heartbeat_handle)

    def test_bgm_ducking_room_noise_and_cutscene_muting(self):
        eff = self.audio.effective_volume
        self.audio.sync_state('title', 'delta', now=0.0)
        self.assertIsNotNone(self.audio.bgm_handle)
        self.assertAlmostEqual(self.audio.bgm_handle.volume, eff, places=3)
        self.assertIsNone(self.audio.noise_handle)

        fake_movie = types.SimpleNamespace(audio=FakeHandle('opening'))
        self.audio.sync_state('intro', 'delta', now=1.0, movie=fake_movie)
        self.assertIsNone(self.audio.bgm_handle)
        self.assertAlmostEqual(fake_movie.audio.volume, 0.55 * eff, places=3)

        self.audio.sync_state('playing', 'office', now=2.0)
        self.assertAlmostEqual(self.audio.bgm_handle.volume, 0.25 * eff, places=3)
        self.assertIsNotNone(self.audio.noise_handle)
        self.assertAlmostEqual(self.audio.noise_handle.sound.gain, 1.60, places=2)

        self.audio.sync_state('playing', 'power', now=3.0)
        self.assertAlmostEqual(self.audio.bgm_handle.volume, 0.65 * eff, places=3)
        self.assertIsNone(self.audio.noise_handle)

    def test_encounter_keeps_audio_continuous(self):
        self.audio.sync_state('prologue', 'delta', player_moving=True)
        music = self.audio.bgm_handle
        self.assertIsNotNone(music)
        self.assertIsNotNone(self.audio.player_foot_handle)
        self.audio.sync_state('opening_intro', 'delta')
        self.assertIsNone(self.audio.player_foot_handle)
        self.assertIs(self.audio.bgm_handle, music)
        self.audio.sync_state('prologue', 'delta', player_moving=True)
        steps = self.audio.player_foot_handle
        self.audio.sync_state('playing', 'delta', player_moving=True)
        self.assertIs(self.audio.player_foot_handle, steps)
        self.assertIs(self.audio.bgm_handle, music)

    def test_player_and_ghost_footsteps_follow_movement_and_distance(self):
        eff = self.audio.effective_volume
        # Standing still -> no footsteps
        self.audio.sync_state('playing', 'delta', now=0.0, player_moving=False, ghost_moving=False)
        self.assertIsNone(self.audio.player_foot_handle)
        self.assertIsNone(self.audio.ghost_foot_handle)

        # Walking + ghost far away chasing -> both loop, ghost attenuated
        self.audio.sync_state('playing', 'delta', now=1.0, player_moving=True, player_sprinting=False, ghost_moving=True, ghost_distance=20.0)
        self.assertIsNotNone(self.audio.player_foot_handle)
        self.assertEqual(self.audio.player_foot_handle.loop_count, -1)
        self.assertAlmostEqual(self.audio.player_foot_handle.pitch, 1.0, places=3)
        self.assertIsNotNone(self.audio.ghost_foot_handle)
        far_vol = self.audio.ghost_foot_handle.volume

        # Sprinting -> faster footstep pitch
        self.audio.sync_state('playing', 'delta', now=1.5, player_moving=True, player_sprinting=True, ghost_moving=True, ghost_distance=20.0)
        self.assertAlmostEqual(self.audio.player_foot_handle.pitch, self.ra.PLAYER_SPRINT_FOOT_PITCH, places=3)

        # Ghost closer -> louder footsteps, and pitch scales with configured ghost speed
        self.audio.sync_state('playing', 'delta', now=2.0, player_moving=False, ghost_moving=True, ghost_distance=3.0, ghost_speed=4.6)
        self.assertIsNone(self.audio.player_foot_handle)
        self.assertGreater(self.audio.ghost_foot_handle.volume, far_vol)
        self.assertAlmostEqual(self.audio.ghost_foot_handle.volume, self.ra.ghost_distance_gain(3.0) * eff, places=3)
        self.assertAlmostEqual(self.audio.ghost_foot_handle.pitch, 1.0, places=3)

        self.audio.sync_state('playing', 'delta', now=2.5, player_moving=False, ghost_moving=True, ghost_distance=3.0, ghost_speed=6.9)
        self.assertGreater(self.audio.ghost_foot_handle.pitch, 1.3)

        # Ghost frozen or in safe room -> ghost footsteps stop immediately
        self.audio.sync_state('playing', 'office', now=3.0, player_moving=True, ghost_moving=True, ghost_distance=3.0)
        self.assertIsNotNone(self.audio.player_foot_handle)
        self.assertIsNone(self.audio.ghost_foot_handle)

    def test_volume_adjustment_and_mute_persist_and_scale_everything(self):
        self.audio.sync_state('playing', 'delta', now=0.0)
        self.audio.set_master_volume(0.5)
        self.assertAlmostEqual(self.audio.bgm_handle.volume, 0.5, places=3)
        self.assertEqual(self.bge.logic.globalDict[self.ra.VOLUME_KEY], 0.5)

        self.audio.toggle_mute()
        self.assertTrue(self.audio.muted)
        self.assertEqual(self.audio.bgm_handle.volume, 0.0)

        self.audio.adjust_volume(0.2)
        self.assertFalse(self.audio.muted)
        self.assertAlmostEqual(self.audio.master_volume, 0.7, places=2)

    def test_jumpscare_and_escape_fadeouts_stop_cleanly(self):
        eff = self.audio.effective_volume
        self.clock = 10.0
        self.assertTrue(self.audio.play_sfx('jumpscare'))
        h = self.audio.active_jumpscare[0]
        self.assertAlmostEqual(h.volume, eff, places=3)
        self.assertAlmostEqual(h.sound.gain, 0.18, places=3)
        self.audio.sync_state('capture', 'delta', now=12.25)
        self.assertLess(h.volume, eff)
        self.audio.sync_state('failure', 'delta', now=12.60)
        self.assertEqual(h.status, 0)
        self.assertIsNone(self.audio.active_jumpscare)

        self.clock = 20.0
        self.assertTrue(self.audio.play_sfx('escape'))
        eh = self.audio.active_escape[0]
        self.audio.sync_state('success', 'delta', now=21.0)
        self.assertEqual(eh.status, 1)
        self.assertIsNotNone(self.audio.active_escape)
        self.audio.sync_state('title', 'delta', now=22.0)
        self.assertEqual(eh.status, 0)
        self.assertIsNone(self.audio.active_escape)

    def test_exam_wrong_buildup_ramps_footsteps_and_heartbeat(self):
        self.audio.sync_state('exam_wrong', 'lab', now=1.0, horror_buildup=0.1)
        self.assertIsNotNone(self.audio.ghost_foot_handle)
        self.assertIsNotNone(self.audio.heartbeat_handle)
        g_low = self.audio.ghost_foot_handle.volume
        h_low = self.audio.heartbeat_handle.volume
        p_low = self.audio.heartbeat_handle.pitch

        self.audio.sync_state('exam_wrong', 'lab', now=2.5, horror_buildup=0.95)
        self.assertGreater(self.audio.ghost_foot_handle.volume, g_low * 2.0)
        self.assertGreater(self.audio.heartbeat_handle.volume, h_low * 2.0)
        self.assertGreater(self.audio.heartbeat_handle.pitch, p_low + 0.4)


if __name__ == '__main__':
    unittest.main()
