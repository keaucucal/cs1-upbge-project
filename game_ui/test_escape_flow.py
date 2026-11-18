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


if __name__ == '__main__':
    unittest.main()
