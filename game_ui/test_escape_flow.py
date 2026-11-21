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


class LabFlowTests(unittest.TestCase):
    def test_lab_lists_both_missing_first_open_conditions(self):
        game = EscapeRound()
        self.assertIn('供電', game.prompt('lab_door'))
        self.assertIn('撬棍', game.prompt('lab_door'))
        game.interact('lab_door')
        self.assertEqual(game.view().scene, 'delta')
        self.assertFalse(game.view().lab_open)
        self.assertIn('供電', game.view().message)
        self.assertIn('撬棍', game.view().message)

    def test_lab_explains_only_remaining_condition(self):
        for with_power in (False, True):
            with self.subTest(with_power=with_power):
                game = EscapeRound()
                game.interact('office_door')
                game.interact('key' if with_power else 'crowbar')
                game.interact('room_return')
                if with_power:
                    game.interact('power_door')
                    game.interact('power_panel')
                    game.interact('room_return')
                game.interact('lab_door')
                self.assertEqual(game.view().scene, 'delta')
                self.assertFalse(game.view().lab_open)
                missing, present = ('撬棍', '供電') if with_power else ('供電', '撬棍')
                self.assertIn(missing, game.view().message)
                self.assertNotIn(present, game.view().message)
                self.assertIn(missing, game.prompt('lab_door'))
                self.assertNotIn(present, game.prompt('lab_door'))

    def test_open_lab_keeps_crowbar_and_survives_returns_until_new_round(self):
        game = EscapeRound()
        game.interact('office_door')
        game.interact('key')
        game.interact('crowbar')
        game.interact('room_return')
        game.interact('power_door')
        game.interact('power_panel')
        game.interact('room_return')
        self.assertIn('開啟', game.prompt('lab_door'))
        game.interact('lab_door')
        self.assertEqual(game.view().scene, 'lab')
        self.assertEqual(game.view().spawn, 'lab_inside')
        self.assertTrue(game.view().lab_open)
        self.assertEqual(game.view().inventory, ('key', 'crowbar'))
        self.assertIn('USB', game.view().objective)
        game.interact('room_return')
        self.assertEqual(game.view().spawn, 'lab_door_outside')
        self.assertEqual(game.prompt('lab_door'), 'E 進入實驗室')
        game.interact('lab_door')
        self.assertTrue(game.view().lab_open)
        self.assertEqual(game.view().scene, 'lab')
        game.reset()
        self.assertFalse(game.view().lab_open)
        game.interact('lab_door')
        self.assertEqual(game.view().scene, 'delta')


class EscapeFlowTests(unittest.TestCase):
    def test_capture_locks_failure_before_exit_or_room_interaction(self):
        game = self.reach_lab()
        for target in ('usb', 'computer', 'room_return'):
            game.interact(target)
        self.assertTrue(game.finish('failure'))
        game.interact('exit')
        game.interact('office_door')
        self.assertEqual((game.view().outcome, game.view().scene), ('failure', 'delta'))
        self.assertFalse(game.finish('success'))

    def reach_lab(self):
        game = EscapeRound()
        for target in ('office_door', 'key', 'crowbar', 'room_return',
                       'power_door', 'power_panel', 'room_return', 'lab_door'):
            game.interact(target)
        return game

    def test_computer_requires_usb(self):
        game = self.reach_lab()
        self.assertIn('USB', game.prompt('computer'))
        game.interact('computer')
        self.assertFalse(game.view().exit_unlocked)
        self.assertEqual(game.view().usb, 'absent')
        self.assertIn('USB', game.view().message)

    def test_usb_is_picked_up_once_inserted_and_stays_at_computer(self):
        game = self.reach_lab()
        self.assertIn('usb', game.view().available_pickups)
        game.interact('usb')
        game.interact('usb')
        self.assertEqual(game.view().usb, 'held')
        self.assertEqual(game.view().inventory, ('key', 'crowbar', 'usb'))
        self.assertNotIn('usb', game.view().available_pickups)
        game.interact('computer')
        game.interact('computer')
        self.assertEqual(game.view().usb, 'inserted')
        self.assertEqual(game.view().inventory, ('key', 'crowbar'))
        self.assertTrue(game.view().exit_unlocked)
        self.assertIn('出口', game.view().objective)
        game.interact('room_return')
        game.interact('lab_door')
        self.assertEqual(game.view().usb, 'inserted')
        self.assertNotIn('usb', game.view().available_pickups)
        self.assertIn('已解除', game.prompt('computer'))

    def test_only_unlocked_designated_exit_finishes_and_new_round_resets_everything(self):
        game = EscapeRound()
        game.interact('exit')
        self.assertIsNone(game.view().outcome)
        self.assertIn('門禁', game.view().message)
        game = self.reach_lab()
        game.interact('usb')
        game.interact('computer')
        game.interact('exit')
        self.assertIsNone(game.view().outcome)
        game.interact('room_return')
        self.assertIn('逃脫', game.prompt('exit'))
        game.interact('exit')
        game.interact('office_door')
        self.assertEqual(game.view().outcome, 'success')
        self.assertEqual(game.view().scene, 'delta')
        game.reset()
        view = game.view()
        self.assertIsNone(view.outcome)
        self.assertFalse(view.exit_unlocked)
        self.assertEqual(view.usb, 'absent')
        self.assertEqual(view.inventory, ())
        self.assertFalse(view.power_on)
        self.assertFalse(view.power_unlocked)
        self.assertFalse(view.lab_open)


if __name__ == '__main__':
    unittest.main()
