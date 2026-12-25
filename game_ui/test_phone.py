import unittest

from game_ui.escape_flow import EscapeRound
from game_ui.phone import Phone, message


class PhoneTests(unittest.TestCase):
    def setUp(self):
        self.game = EscapeRound()
        self.phone = Phone()

    def clue(self, *targets):
        for target in targets:
            self.game.interact(target)
        return ''.join(message(self.game.view()))

    def test_reordered_collection_and_early_power(self):
        self.assertIn('鑰匙', self.clue('office_door', 'crowbar'))
        self.assertIn('B1', self.clue('key'))
        self.game.reset()
        self.assertIn('撬棍', self.clue('office_door', 'key'))
        self.assertIn('保險絲', self.clue('room_return', 'power_door'))
        self.assertIn('插座', self.clue('fuse'))
        self.assertIn('系辦', self.clue('power_panel'))
        self.assertIn('實驗室', self.clue('room_return', 'office_door', 'crowbar'))

    def test_routes(self):
        self.clue('office_door', 'crowbar', 'key', 'room_return', 'power_door',
                  'fuse', 'power_panel', 'room_return')
        self.game.select_item('crowbar')
        lab = self.clue('lab_door')
        self.assertIn('考卷', lab)
        self.assertIn('USB', lab)
        self.assertIn('正門', self.clue('usb'))
        self.game.submit_exam('NO')
        self.assertIn('不用 USB', self.clue())

    def test_switching_items_does_not_repeat_notifications(self):
        self.phone.update(self.game.view(), 0)
        self.assertTrue(self.phone.unread)
        self.phone.update(self.game.view(), 1, toggle=True)
        self.assertFalse(self.phone.unread)
        self.phone.update(self.game.view(), 2, toggle=True)
        self.assertFalse(self.phone.open)
        self.clue('office_door', 'key', 'crowbar')
        self.phone.update(self.game.view(), 3)
        self.assertTrue(self.phone.unread)
        self.assertEqual(self.phone.notice_until, 7)
        self.game.cycle_slot(1)
        before = self.game.view()
        self.phone.update(before, 6)
        self.assertEqual(self.phone.notice_until, 7)
        self.assertEqual(self.game.view(), before)

    def test_cash_notifies_without_losing_quest(self):
        self.phone.update(self.game.view(), 0, True)
        self.phone.update(self.game.view(), 1, True)
        lines = self.phone.lines
        self.phone.update(self.game.interact('cash'), 2)
        self.assertTrue(self.phone.unread)
        self.assertEqual(self.phone.lines, lines)
        self.assertTrue(self.game.complete_negotiation())
        self.phone.update(self.game.view(), 3)
        self.assertEqual(self.phone.lines, lines)
        self.assertEqual(self.phone.notice_until, 7)
