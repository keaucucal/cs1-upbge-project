"""Unit tests for 1F minimap projection, player facing geometry, and stair/subspace static noise."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'game_ui'))
import minimap  # noqa: E402


class MinimapTests(unittest.TestCase):
    def test_world_to_minimap_aligns_landmarks_and_south_up(self):
        pois = {pid: coords for pid, _label, coords, _col in minimap.MINIMAP_POIS}
        ex_x, ex_y = minimap.world_to_minimap(*pois['exit'])
        lab_x, lab_y = minimap.world_to_minimap(*pois['lab'])
        off_x, off_y = minimap.world_to_minimap(*pois['office'])
        sp_x, sp_y = minimap.world_to_minimap(44.20, -14.50)

        rx, ry, rw, rh = minimap.MINIMAP_RECT
        for x, y in ((ex_x, ex_y), (lab_x, lab_y), (off_x, off_y), (sp_x, sp_y)):
            self.assertGreaterEqual(x, rx)
            self.assertLessEqual(x, rx + rw)
            self.assertGreaterEqual(y, ry)
            self.assertLessEqual(y, ry + rh)

        # 180-deg rotated (South-Up): Lab near top, Exit near bottom, Office on east/right
        self.assertLess(lab_y, sp_y)
        self.assertLess(sp_y, ex_y)
        self.assertLess(ex_x, off_x)

    def test_compute_facing_dir_handles_cardinals_and_vertical_fallback(self):
        # World +Y (North, toward Exit at bottom) -> canvas (0, +1)
        dx, dy = minimap.compute_facing_dir(0.0, 1.0)
        self.assertAlmostEqual(dx, 0.0)
        self.assertAlmostEqual(dy, 1.0)

        # World -Y (South, spawn facing atrium) -> canvas (0, -1)
        dx, dy = minimap.compute_facing_dir(0.0, -1.0)
        self.assertAlmostEqual(dx, 0.0)
        self.assertAlmostEqual(dy, -1.0)

        # World +X (East) -> canvas (-1, 0)
        dx, dy = minimap.compute_facing_dir(2.0, 0.0)
        self.assertAlmostEqual(dx, -1.0)
        self.assertAlmostEqual(dy, 0.0)

        # Looking straight up/down (near-zero horizontal forward) uses rotated player fallback
        dx, dy = minimap.compute_facing_dir(0.01, -0.01, fallback_x=-1.0, fallback_y=0.0)
        self.assertAlmostEqual(dx, 1.0)
        self.assertAlmostEqual(dy, 0.0)

    def test_arrow_and_view_cone_geometry_point_along_facing(self):
        dx, dy = minimap.compute_facing_dir(1.0, 1.0)
        tri1, tri2 = minimap.build_arrow_geometry(100.0, 100.0, dx, dy)
        tip = tri1[0]
        # Tip should be ahead of center along (dx, dy)
        dot = (tip[0] - 100.0) * dx + (tip[1] - 100.0) * dy
        self.assertGreater(dot, 5.0)
        self.assertEqual(len(tri1), 3)
        self.assertEqual(len(tri2), 3)

        fan = minimap.build_view_cone_fan(100.0, 100.0, dx, dy, radius=24.0)
        self.assertGreater(len(fan), 4)
        self.assertEqual(fan[0], (100.0, 100.0))
        mid_ray = fan[len(fan) // 2]
        self.assertAlmostEqual(math.hypot(mid_ray[0] - 100.0, mid_ray[1] - 100.0), 24.0, places=4)

    def test_noise_level_clear_gradual_and_full_static(self):
        # Clear 1F zones
        self.assertEqual(minimap.compute_noise_level('delta', (44.20, -14.50, 3.98)), 0.0)  # spawn
        self.assertEqual(minimap.compute_noise_level('delta', (21.20, -20.30, 3.99)), 0.0)  # office door
        self.assertEqual(minimap.compute_noise_level('delta', (46.47, -47.60, 3.99)), 0.0)  # lab door
        self.assertEqual(minimap.compute_noise_level('delta', (44.23, -13.00, 3.98)), 0.0)  # exit
        # Outside solid south & east stairwell walls on 1F must remain clear (0.0)
        self.assertEqual(minimap.compute_noise_level('delta', (36.50, -28.00, 3.98)), 0.0)
        self.assertEqual(minimap.compute_noise_level('delta', (40.50, -24.00, 3.98)), 0.0)

        # NE dead-end cash staircase must remain clear (0.0) from landing down to cash stack
        self.assertEqual(minimap.compute_noise_level('delta', (63.00, -13.30, 3.98)), 0.0)
        self.assertEqual(minimap.compute_noise_level('delta', (61.20, -13.30, 3.98)), 0.0)
        self.assertEqual(minimap.compute_noise_level('delta', (58.00, -13.30, 2.20)), 0.0)
        self.assertEqual(minimap.compute_noise_level('delta', (55.15, -13.35, 1.02)), 0.0)

        # Passing in front of main 1F stairwell mouth: mild tiers 0 -> 1 -> 2 -> 3 (capped at 0.42)
        outside_y = (-14.5, -17.0, -19.5, -21.5)
        outside_levels = [minimap.compute_noise_level('delta', (36.10, y, 3.98)) for y in outside_y]
        outside_tiers = [minimap.noise_tier(lvl) for lvl in outside_levels]
        self.assertEqual(outside_tiers, [0, 1, 2, 3])
        self.assertEqual(outside_levels, [0.0, 0.14, 0.28, 0.42])

        # Entering the fading stairwell section: tiers 4 -> 5 while < 1.0
        n_fade_upper = minimap.compute_noise_level('delta', (36.10, -23.50, 3.45))
        n_fade_lower = minimap.compute_noise_level('delta', (36.10, -25.00, 2.85))
        self.assertEqual((n_fade_upper, n_fade_lower), (0.64, 0.84))
        self.assertEqual((minimap.noise_tier(n_fade_upper), minimap.noise_tier(n_fade_lower)), (4, 5))

        # Full static (1.0 / tier 6) past fading stairwell section, on B1, and sub-spaces
        self.assertEqual(minimap.compute_noise_level('delta', (36.10, -26.20, 2.40)), 1.0)
        self.assertEqual(minimap.compute_noise_level('delta', (36.00, -24.50, 2.20)), 1.0)
        self.assertEqual(minimap.compute_noise_level('delta', (33.50, -17.60, -1.90)), 1.0)
        for sub in ('office', 'power', 'lab'):
            self.assertEqual(minimap.compute_noise_level(sub, (118.6, 0.9, 0.74)), 1.0)

    def test_poi_markers_start_dim_dark_red_and_brighten_on_unlock(self):
        from escape_flow import EscapeRound

        def lum(rgba):
            return 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]

        game = EscapeRound()
        init_view = game.view()
        self.assertEqual(minimap.LOCKED_POI_COLOR, (0.434, 0.042, 0.042, 1.0))
        self.assertEqual(minimap.UNLOCKED_POI_COLOR, (1.00, 0.14, 0.14, 1.0))
        self.assertEqual(minimap.POI_LABEL_COLOR, (1.00, 1.00, 1.00, 0.95))
        for pid, _label, _coords, unlocked_col in minimap.MINIMAP_POIS:
            self.assertFalse(minimap.is_poi_unlocked(pid, None))
            self.assertFalse(minimap.is_poi_unlocked(pid, init_view))
            outer, mid, core, label = minimap.poi_style(pid, unlocked_col, init_view, pulse=0.5)
            # 1.4x brighter dim dark red hue for dots; white text for labels
            for col in (outer, mid, core):
                self.assertGreater(col[0], col[1] * 5.0)
                self.assertGreater(col[0], col[2] * 5.0)
                self.assertGreaterEqual(max(col[:3]), 0.40)
                self.assertLessEqual(max(col[:3]), 0.46)
                self.assertLessEqual(lum(col), 0.14)
            self.assertLessEqual(outer[3], 0.13)
            self.assertLessEqual(mid[3], 0.22)
            self.assertEqual(label, minimap.POI_LABEL_COLOR)

        # Unlock lab via crowbar + power -> lab dot shifts to bright red; label stays white; exit stays dark red
        game.interact('office_door')
        game.interact('key')
        game.interact('crowbar')
        game.interact('room_return')
        game.select_item('key')
        game.interact('power_door')
        game.interact('fuse')
        game.interact('power_panel')
        game.interact('room_return')
        game.select_item('crowbar')
        game.interact('lab_door')
        lab_view = game.view()
        self.assertTrue(minimap.is_poi_unlocked('lab', lab_view))
        self.assertFalse(minimap.is_poi_unlocked('exit', lab_view))
        self.assertFalse(minimap.is_poi_unlocked('office', lab_view))

        lab_col = dict((pid, col) for pid, _l, _c, col in minimap.MINIMAP_POIS)['lab']
        exit_col = dict((pid, col) for pid, _l, _c, col in minimap.MINIMAP_POIS)['exit']
        lab_locked = minimap.poi_style('lab', lab_col, init_view, pulse=0.5)
        lab_unlocked = minimap.poi_style('lab', lab_col, lab_view, pulse=0.5)
        for col in lab_unlocked[:3]:
            self.assertGreaterEqual(col[0], 0.95)
            self.assertGreater(col[0], col[1] * 3.0)
            self.assertGreater(col[0], col[2] * 3.0)
        self.assertGreater(lum(lab_unlocked[2]), lum(lab_locked[2]) * 3.0)
        self.assertEqual(lab_unlocked[3], minimap.POI_LABEL_COLOR)
        self.assertEqual(minimap.poi_style('exit', exit_col, lab_view, pulse=0.5)[2][:3], minimap.LOCKED_POI_COLOR[:3])

        # Unlock exit via USB -> exit dot shifts to bright red; label stays white
        game.interact('usb')
        exit_view = game.view()
        self.assertTrue(minimap.is_poi_unlocked('exit', exit_view))
        exit_unlocked = minimap.poi_style('exit', exit_col, exit_view, pulse=0.5)
        for col in exit_unlocked[:3]:
            self.assertGreaterEqual(col[0], 0.95)
            self.assertGreater(col[0], col[1] * 3.0)
            self.assertGreater(col[0], col[2] * 3.0)
        self.assertGreater(lum(exit_unlocked[2]), lum(lab_locked[2]) * 3.0)
        self.assertEqual(exit_unlocked[3], minimap.POI_LABEL_COLOR)


if __name__ == '__main__':
    unittest.main()
