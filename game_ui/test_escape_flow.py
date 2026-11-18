import unittest
from game_ui.escape_flow import EscapeRound


class OfficeFlowTests(unittest.TestCase):
    def test_pickup_and_return_keeps_one_round_inventory(self):
        game = EscapeRound()
        self.assertEqual(game.view().scene, 'delta')
        self.assertIn('系辦', game.view().objective)
        game.interact('office_door')
        self.assertEqual(game.view().scene, 'office')
        game.interact('crowbar')
        game.interact('key')
        game.interact('key')
        self.assertEqual(game.view().inventory, ('key', 'crowbar'))
        game.interact('room_return')
        self.assertEqual(game.view().spawn, 'office_door_outside')
        game.interact('office_door')
        self.assertEqual(game.view().available_pickups, ())

    def test_unavailable_targets_cannot_teleport_or_grant_items(self):
        game = EscapeRound()
        game.interact('key')
        game.interact('room_return')
        self.assertEqual(game.view().scene, 'delta')
        self.assertEqual(game.view().inventory, ())

    def test_new_round_restores_pickups_and_start(self):
        game = EscapeRound()
        game.interact('office_door')
        game.interact('key')
        game.reset()
        self.assertEqual(game.view().scene, 'delta')
        self.assertEqual(game.view().inventory, ())
        game.interact('office_door')
        self.assertEqual(game.view().available_pickups, ('key', 'crowbar'))

    def test_prompt_is_available_only_in_matching_room(self):
        game = EscapeRound()
        self.assertEqual(game.prompt('key'), '')
        self.assertEqual(game.prompt('office_door'), 'E 進入系辦')
        game.interact('office_door')
        self.assertEqual(game.prompt('key'), 'E 拾取鑰匙')
        game.interact('key')
        self.assertEqual(game.prompt('key'), '')


class PowerFlowTests(unittest.TestCase):
    def test_power_door_requires_key_and_explains_condition(self):
        game = EscapeRound()
        self.assertIn('鑰匙', game.prompt('power_door'))
        game.interact('power_door')
        self.assertEqual(game.view().scene, 'delta')
        self.assertIn('鑰匙', game.view().message)
        self.assertFalse(game.view().power_unlocked)

    def test_key_unlocks_room_without_consumption(self):
        game = EscapeRound()
        game.interact('office_door')
        game.interact('key')
        game.interact('room_return')
        game.interact('power_door')
        self.assertEqual(game.view().scene, 'power')
        self.assertEqual(game.view().spawn, 'power_inside')
        self.assertTrue(game.view().power_unlocked)
        self.assertEqual(game.view().inventory, ('key',))
        game.interact('room_return')
        self.assertEqual(game.view().spawn, 'power_door_outside')
        game.interact('power_door')
        self.assertEqual(game.view().scene, 'power')

    def test_restored_power_survives_return_and_resets_with_new_round(self):
        game = EscapeRound()
        game.interact('power_panel')
        self.assertFalse(game.view().power_on)
        game.interact('office_door')
        game.interact('key')
        game.interact('crowbar')
        game.interact('room_return')
        game.interact('power_door')
        self.assertIn('恢復供電', game.prompt('power_panel'))
        game.interact('power_panel')
        game.interact('power_panel')
        self.assertTrue(game.view().power_on)
        self.assertIn('實驗室', game.view().objective)
        self.assertIn('已恢復', game.prompt('power_panel'))
        game.interact('room_return')
        game.interact('power_door')
        self.assertTrue(game.view().power_on)
        game.reset()
        self.assertFalse(game.view().power_on)
        self.assertFalse(game.view().power_unlocked)
        game.interact('power_door')
        self.assertEqual(game.view().scene, 'delta')
        self.assertEqual(game.view().inventory, ())


if __name__ == '__main__':
    unittest.main()
