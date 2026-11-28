"""Unit tests for decoupled speeds, Ctrl sprint stamina, exhaustion lock, and HUD alpha."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


def _mock_bge_and_mathutils():
    bge = types.SimpleNamespace(
        types=types.SimpleNamespace(KX_PythonComponent=object),
        events=types.SimpleNamespace(),
        logic=types.SimpleNamespace(globalDict={}),
        constraints=types.SimpleNamespace(),
    )
    mathutils = types.SimpleNamespace(
        Vector=lambda *a: a,
        Matrix=lambda *a: a,
        Euler=lambda *a: a,
    )
    return {'bge': bge, 'mathutils': mathutils}


class StaminaAndSpeedTests(unittest.TestCase):
    def setUp(self):
        self.patcher = patch.dict(sys.modules, _mock_bge_and_mathutils())
        self.patcher.start()
        import character_controller_basic
        import ghost_pursuit_controller
        self.cc = importlib.reload(character_controller_basic)
        self.gp = importlib.reload(ghost_pursuit_controller)

    def tearDown(self):
        self.patcher.stop()

    def test_independent_speeds_sprint_slightly_faster_than_ghost_faster_than_walk(self):
        self.assertEqual(self.cc.WALK_SPEED_MPS, 2.52)
        self.assertEqual(self.gp.GHOST_PURSUIT_SPEED, 4.60)
        self.assertEqual(self.cc.SPRINT_SPEED_MPS, 5.00)
        self.assertEqual(self.cc.STAMINA_DRAIN_SECONDS, 3.0)
        self.assertGreater(self.cc.SPRINT_SPEED_MPS, self.gp.GHOST_PURSUIT_SPEED)
        self.assertGreater(self.gp.GHOST_PURSUIT_SPEED, self.cc.WALK_SPEED_MPS)

        fake_player = types.SimpleNamespace(components=[types.SimpleNamespace(move_speed=0.042, base_move_speed=0.042)])
        self.assertEqual(self.gp._get_ghost_pursuit_speed(fake_player), 4.60)
        fast_player = types.SimpleNamespace(components=[types.SimpleNamespace(move_speed=0.080, base_move_speed=0.080)])
        self.assertEqual(self.gp._get_ghost_pursuit_speed(fast_player), 4.60)

        self.gp.bge.logic.globalDict['ghost_pursuit_speed'] = 6.2
        self.assertAlmostEqual(self.gp._get_ghost_pursuit_speed(fake_player), 6.2)
        self.gp.bge.logic.globalDict['ghost_pursuit_speed'] = 99.0
        self.assertEqual(self.gp._get_ghost_pursuit_speed(fake_player), self.gp.GHOST_SPEED_MAX)
        self.gp.bge.logic.globalDict['ghost_pursuit_speed'] = 0.2
        self.assertEqual(self.gp._get_ghost_pursuit_speed(fake_player), self.gp.GHOST_SPEED_MIN)

    def test_ctrl_idle_does_not_drain_stamina(self):
        st = self.cc.StaminaState()
        for _ in range(20):
            sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=False)
            self.assertFalse(sprinting)
            self.assertEqual(speed, self.cc.WALK_SPEED_MPS)
        self.assertEqual(st.value, 1.0)
        self.assertFalse(st.exhausted)

    def test_partial_drain_allows_immediate_resprint_after_delay_or_mid_regen(self):
        st = self.cc.StaminaState()
        # Drain for 1.5s (of 3.0s) -> 50% remaining, not exhausted
        for _ in range(15):
            sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=True)
            self.assertTrue(sprinting)
            self.assertEqual(speed, self.cc.SPRINT_SPEED_MPS)
        self.assertAlmostEqual(st.value, 0.5, places=4)
        self.assertFalse(st.exhausted)
        self.assertGreater(st.hud_alpha, 0.9)

        # Wait 0.8s delay + 2.0s regen -> recovers +0.20 (from 0.5 -> 0.7)
        for _ in range(8):
            st.step(0.1, wants_sprint=False, is_moving=True)
        self.assertAlmostEqual(st.value, 0.5, places=4)
        for _ in range(20):
            st.step(0.1, wants_sprint=False, is_moving=False)
        self.assertAlmostEqual(st.value, 0.7, places=4)

        # Can sprint immediately without waiting for 100%
        sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=True)
        self.assertTrue(sprinting)
        self.assertEqual(speed, self.cc.SPRINT_SPEED_MPS)

    def test_exhaustion_locks_sprint_until_100_percent_over_10_seconds(self):
        st = self.cc.StaminaState()
        # Drain completely over 3.0s
        for _ in range(30):
            st.step(0.1, wants_sprint=True, is_moving=True)
        self.assertEqual(st.value, 0.0)
        self.assertTrue(st.exhausted)
        self.assertFalse(st.sprinting)

        # Holding Ctrl while exhausted still only walks
        for _ in range(8):
            sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=True)
            self.assertFalse(sprinting)
            self.assertEqual(speed, self.cc.WALK_SPEED_MPS)
        self.assertEqual(st.value, 0.0)
        self.assertTrue(st.exhausted)

        # Regen for 9.9s (of 10s total): still < 1.0 and still exhausted
        for _ in range(99):
            sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=True)
            self.assertFalse(sprinting)
            self.assertEqual(speed, self.cc.WALK_SPEED_MPS)
            self.assertTrue(st.exhausted)
        self.assertAlmostEqual(st.value, 0.99, places=3)

        # Final 0.1s reaches 1.0 and unlocks exhaustion; next tick can sprint!
        st.step(0.1, wants_sprint=False, is_moving=True)
        self.assertEqual(st.value, 1.0)
        self.assertFalse(st.exhausted)
        sprinting, speed = st.step(0.1, wants_sprint=True, is_moving=True)
        self.assertTrue(sprinting)
        self.assertEqual(speed, self.cc.SPRINT_SPEED_MPS)

    def test_hud_alpha_fades_out_when_full_and_idle(self):
        st = self.cc.StaminaState()
        self.assertEqual(st.hud_alpha, 0.0)
        st.step(0.2, wants_sprint=True, is_moving=True)
        self.assertGreater(st.hud_alpha, 0.5)
        # Regen delay (0.8s) + recover 0.04 over 0.4s -> reaches 1.0
        for _ in range(15):
            st.step(0.1, wants_sprint=False, is_moving=False)
        self.assertEqual(st.value, 1.0)
        # Wait idle fade delay (0.6s) + fade out (0.6s)
        for _ in range(15):
            st.step(0.1, wants_sprint=False, is_moving=False)
        self.assertEqual(st.hud_alpha, 0.0)


if __name__ == '__main__':
    unittest.main()
