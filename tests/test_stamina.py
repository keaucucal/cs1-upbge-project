"""Unit tests for decoupled speeds, Left Shift sprint stamina, exhaustion lock, and HUD alpha."""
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

    def test_sprint_idle_does_not_drain_stamina(self):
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

        # Holding Left Shift while exhausted still only walks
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

    def test_third_person_sprints_only_with_left_shift(self):
        class FakeVec:
            def __init__(self, xyz):
                self.x, self.y, self.z = float(xyz[0]), float(xyz[1]), float(xyz[2])

            @property
            def length(self):
                return (self.x ** 2 + self.y ** 2 + self.z ** 2) ** 0.5

            def normalized(self):
                n = self.length or 1.0
                return FakeVec((self.x / n, self.y / n, self.z / n))

            def __mul__(self, s):
                return FakeVec((self.x * s, self.y * s, self.z * s))

        class FakeIdentity:
            def __matmul__(self, v):
                return FakeVec((v.x, v.y, v.z))

        key_names = (
            'WKEY', 'SKEY', 'AKEY', 'DKEY', 'SPACEKEY',
            'LEFTSHIFTKEY', 'RIGHTSHIFTKEY', 'LEFTCTRLKEY', 'RIGHTCTRLKEY',
        )
        events = types.SimpleNamespace(**{k: k for k in key_names})
        inputs = {
            k: types.SimpleNamespace(values=[False], activated=False)
            for k in key_names
        }
        character = types.SimpleNamespace(onGround=True, walkDirection=None, jump=lambda: None)
        fake_bge = types.SimpleNamespace(
            types=types.SimpleNamespace(KX_PythonComponent=object),
            events=events,
            logic=types.SimpleNamespace(
                globalDict={},
                keyboard=types.SimpleNamespace(inputs=inputs),
                getCurrentScene=lambda: types.SimpleNamespace(objects={}),
            ),
            constraints=types.SimpleNamespace(getCharacter=lambda _obj: character),
        )
        fake_mathutils = types.SimpleNamespace(Vector=FakeVec)

        with patch.dict(sys.modules, {'bge': fake_bge, 'mathutils': fake_mathutils}):
            cc = importlib.reload(self.cc)
            obj = {
                'stamina': 1.0,
                'stamina_exhausted': False,
                'stamina_hud_alpha': 0.0,
            }

            class ObjDict(dict):
                worldOrientation = FakeIdentity()

                def applyMovement(self, *_args):
                    pass

            owner = ObjDict(obj)
            comp = cc.ThirdPerson()
            comp.object = owner
            comp.start({'Move Speed': 0.042, 'Turn Speed': 0.04})

            inputs['WKEY'].values = [True]

            # Ctrl keys and Right Shift must NOT activate sprinting
            for non_sprint_key in ('LEFTCTRLKEY', 'RIGHTCTRLKEY', 'RIGHTSHIFTKEY'):
                inputs[non_sprint_key].values = [True]
                comp.update()
                self.assertFalse(owner['_player_sprinting'], f'{non_sprint_key} must not sprint')
                inputs[non_sprint_key].values = [False]

            # Left Shift MUST activate sprinting
            inputs['LEFTSHIFTKEY'].values = [True]
            comp.update()
            self.assertTrue(owner['_player_sprinting'])


if __name__ == '__main__':
    unittest.main()
