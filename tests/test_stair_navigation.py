"""Unit tests for stairwell-mouth navigation and anti-spin transitions."""
import importlib
import math
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


class Vec:
    def __init__(self, xyz=(0.0, 0.0, 0.0)):
        if isinstance(xyz, Vec):
            xyz = (xyz.x, xyz.y, xyz.z)
        self.x, self.y, self.z = float(xyz[0]), float(xyz[1]), float(xyz[2])

    @property
    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def __getitem__(self, i):
        return (self.x, self.y, self.z)[i]


class FakeObj(dict):
    def __init__(self, pos=(0.0, 0.0, 0.0)):
        super().__init__()
        self.worldPosition = Vec(pos)


class FakeNavmesh:
    def __init__(self, path=None):
        self.path = path or []

    def findPath(self, start, goal):
        return [Vec(p) for p in self.path] if self.path else [Vec(goal)]


class StairNavigationTests(unittest.TestCase):
    def setUp(self):
        self.bge = types.SimpleNamespace(
            logic=types.SimpleNamespace(globalDict={}),
            events=types.SimpleNamespace(),
            constraints=types.SimpleNamespace(),
            render=types.SimpleNamespace(),
        )
        self.mathutils = types.SimpleNamespace(Vector=Vec, Matrix=object, Euler=object)
        self.mod_patch = patch.dict(sys.modules, {'bge': self.bge, 'mathutils': self.mathutils})
        self.mod_patch.start()
        import ghost_pursuit_controller as gpc
        self.gpc = importlib.reload(gpc)

    def tearDown(self):
        self.mod_patch.stop()

    def test_stairwell_volume_covers_flight1_throat_and_excludes_outside(self):
        self.assertTrue(self.gpc._is_in_stairwell_volume(36.20, -22.30, 3.26))
        self.assertFalse(self.gpc._is_in_stairwell_volume(36.20, -21.20, 3.26))
        self.assertFalse(self.gpc._is_in_stairwell_volume(36.00, -27.50, 3.26))
        self.assertFalse(self.gpc._is_in_stairwell_volume(55.50, -13.30, 1.05))

    def test_approaching_n0_from_south_atrium_detours_around_stairwell_wall(self):
        ghost = FakeObj((36.25, -28.00, 3.92))
        player = FakeObj((33.50, -17.60, -1.90))
        nav = FakeNavmesh()
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, nav)
        self.assertFalse(in_stair)
        # Detour must route outside the stairwell outer walls instead of cutting through y=-27..-22
        self.assertTrue(tgt.x < 34.4 or tgt.x > 39.6)

    def test_entering_1f_mouth_advances_straight_to_n1_without_backtracking(self):
        ghost = FakeObj((36.30, -21.70, 3.92))
        ghost['_nav_wp_cache'] = (3, 36.25, -21.20, False, 36.25, -21.20, 3.26)
        player = FakeObj((33.50, -17.60, -1.90))
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertTrue(in_stair)
        self.assertEqual(ghost['_stair_idx'], 1)
        self.assertIsNone(ghost['_nav_wp_cache'])
        self.assertEqual((tgt.x, tgt.y, tgt.z), self.gpc.STAIR_NODES_1F_TO_B1[1])

    def test_exiting_b1_to_1f_stays_in_stair_mode_until_clear_of_throat(self):
        ghost = FakeObj((36.20, -22.30, 3.92))
        ghost['_stair_idx'] = 0
        player = FakeObj((43.50, -35.00, 3.98))
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertTrue(in_stair)
        self.assertEqual(ghost['_stair_idx'], 0)
        self.assertEqual((tgt.x, tgt.y, tgt.z), self.gpc.STAIR_NODES_1F_TO_B1[0])

        # Once past y=-21.45, release to 1F NavMesh and clear stale cache
        ghost.worldPosition = Vec((36.25, -21.30, 3.92))
        ghost['_nav_wp_cache'] = (2, 36.25, -21.20, False, 36.25, -21.20, 3.26)
        tgt2, in_stair2 = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertFalse(in_stair2)
        self.assertIsNone(ghost['_stair_idx'])
        self.assertIsNotNone(ghost['_nav_wp_cache'])
        self.assertEqual(ghost['_nav_wp_cache'][1:3], (43.50, -35.00))
        self.assertIsNotNone(tgt2)

    def test_mid_flight_initialization_heading_up_skips_node_behind(self):
        ghost = FakeObj((36.00, -24.80, 2.85))
        player = FakeObj((44.20, -14.50, 3.98))
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertTrue(in_stair)
        self.assertEqual(ghost['_stair_idx'], 1)
        self.assertEqual((tgt.x, tgt.y, tgt.z), self.gpc.STAIR_NODES_1F_TO_B1[1])

    def test_pad_point_outside_boxes_uses_single_shortest_axis(self):
        # F1_OBSTACLE_AABBS[5] = (47.67, 48.92, -22.50, -17.66), m = 0.48 -> SE padded = (49.40, -22.98)
        box = (47.67, 48.92, -22.50, -17.66, False)
        # Point near south edge (wy=-22.70, dy_south=0.28) and within 0.25m of east edge (wx=48.80, dx_right=0.60)
        px, py = self.gpc._pad_point_outside_boxes(48.80, -22.70, (box,), 0.48)
        self.assertAlmostEqual(px, 48.80, places=3)  # Must NOT snap eastward to 49.40
        self.assertAlmostEqual(py, -22.98, places=3)

        # Point near east edge (wx=49.10, dx_right=0.30) and within 0.25m of south edge (wy=-22.35, dy_south=0.63)
        px2, py2 = self.gpc._pad_point_outside_boxes(49.10, -22.35, (box,), 0.48)
        self.assertAlmostEqual(px2, 49.40, places=3)
        self.assertAlmostEqual(py2, -22.35, places=3)  # Must NOT snap southward to -22.98

    def test_select_next_navmesh_waypoint_skips_start_and_passed_corner(self):
        # Ghost has already passed the SE corner (49.40, -22.98) heading west toward (36.25, -21.20)
        g_pos = Vec((49.00, -22.98, 3.92))
        nav = FakeNavmesh([
            (49.05, -22.98, 3.26),  # waypoints[0]: Detour start point (inside box margin)
            (49.40, -22.98, 3.26),  # waypoints[1]: corner behind ghost (dist=0.40 > 0.35!)
            (36.25, -21.20, 3.26),  # waypoints[2]: next goal ahead
        ])
        chosen = self.gpc._select_next_navmesh_waypoint(g_pos, 3.26, (36.25, -21.20, 3.26), nav)
        # Must move FORWARD west (never back to 49.40); detour cleanly targets SW corner (47.19, -22.98)
        self.assertLess(chosen.x, g_pos.x)
        self.assertAlmostEqual(chosen.x, 47.19, places=2)
        self.assertAlmostEqual(chosen.y, -22.98, places=2)

    def test_exiting_1f_to_b1_stays_locked_until_clear_of_b1_exit_x(self):
        ghost = FakeObj((34.80, -17.60, -1.97))
        ghost['_stair_idx'] = 12
        player = FakeObj((29.00, -15.00, -1.90))
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertTrue(in_stair)
        self.assertEqual(ghost['_stair_idx'], 12)
        self.assertEqual((tgt.x, tgt.y, tgt.z), self.gpc.STAIR_NODES_1F_TO_B1[-1])

        # Once west of x=34.50, release to B1 NavMesh
        ghost.worldPosition = Vec((34.40, -17.60, -1.97))
        ghost['_nav_wp_cache'] = (2, 33.50, -17.60, False, 33.50, -17.60, -2.63)
        tgt2, in_stair2 = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertFalse(in_stair2)
        self.assertIsNone(ghost['_stair_idx'])
        self.assertEqual(ghost['_nav_wp_cache'][1:3], (29.00, -15.00))
        self.assertIsNotNone(tgt2)

    def test_ne_cash_stairwell_sticky_entry_and_reset(self):
        # Player inside NE cash stairwell, ghost far away east -> routes directly to cash_mouth
        ghost = FakeObj((63.50, -16.00, 3.92))
        player = FakeObj((56.00, -13.30, 3.20))
        tgt, in_stair = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertFalse(in_stair)
        self.assertFalse(ghost.get('_cash_stair_entered', False))
        self.assertAlmostEqual(tgt.x, 62.00, places=2)
        self.assertAlmostEqual(tgt.y, -13.30, places=2)

        # Ghost south of NE cash stairwell -> detours around SE padded corner (61.20, -15.18)
        ghost_s = FakeObj((55.00, -16.00, 3.92))
        tgt_s, in_stair_s = self.gpc.compute_pursuit_target(ghost_s, player, FakeNavmesh())
        self.assertFalse(in_stair_s)
        self.assertAlmostEqual(tgt_s.x, 61.20, places=2)
        self.assertAlmostEqual(tgt_s.y, -15.18, places=2)

        # Ghost reaches cash_mouth -> latches sticky entry and steers directly to player
        ghost.worldPosition = Vec((61.60, -13.30, 3.92))
        tgt2, in_stair2 = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertTrue(in_stair2)
        self.assertTrue(ghost['_cash_stair_entered'])
        self.assertAlmostEqual(tgt2.x, 56.00, places=2)

        # Player leaves NE cash stairwell -> sticky flag resets
        player.worldPosition = Vec((48.00, -15.00, 3.98))
        ghost.worldPosition = Vec((61.60, -13.30, 3.92))
        _, in_stair3 = self.gpc.compute_pursuit_target(ghost, player, FakeNavmesh())
        self.assertFalse(in_stair3)
        self.assertFalse(ghost['_cash_stair_entered'])

    def test_west_doorway_waypoint_is_centered_clear_of_south_jamb(self):
        # Approaching from west (30.50, -20.80) when Detour places waypoint on south jamb (31.85, -20.91):
        # detour must route over the jamb's north padded clearance (y=-20.34), centering inside the doorway.
        g_pos = Vec((30.50, -20.80, 3.92))
        nav = FakeNavmesh([
            (30.50, -20.80, 3.26),
            (31.85, -20.91, 3.26),
            (36.25, -21.20, 3.26),
        ])
        chosen = self.gpc._select_next_navmesh_waypoint(g_pos, 3.26, (36.25, -21.20, 3.26), nav)
        self.assertAlmostEqual(chosen.y, -20.34, places=2)
        self.assertGreaterEqual(chosen.x, 31.0)


if __name__ == '__main__':
    unittest.main()
