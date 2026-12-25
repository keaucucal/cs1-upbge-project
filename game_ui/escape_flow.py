"""One round's public gameplay boundary; independent of scene reloads and BGE."""
from dataclasses import dataclass
from typing import Optional

CASH_STATUS_HINT = '持鈔票對會長按E可與之談判(無距離限制)'

ITEM_REGISTRY = {
    'key': {'label': '鑰匙', 'icon': 'key.png'},
    'crowbar': {'label': '撬棍', 'icon': 'crowbar.png'},
    'fuse': {'label': '保險絲', 'icon': 'fuse.png'},
    'usb': {'label': 'USB', 'icon': 'usb.png'},
    'cash': {'label': '鈔票', 'icon': 'cash.png'},
}


@dataclass(frozen=True)
class RoundView:
    scene: str
    spawn: str
    inventory: tuple
    available_pickups: tuple
    objective: str
    message: str
    power_unlocked: bool
    power_on: bool
    lab_open: bool
    usb: str
    exit_unlocked: bool
    outcome: Optional[str]
    fuse: str = 'absent'
    selected_item: Optional[str] = None
    cash: str = 'absent'
    exam_passed: bool = False
    ghost_dismissed: bool = False
    ghost_dismiss_reason: Optional[str] = None
    ending: Optional[str] = None
    cash_hint: str = ''


class EscapeRound:
    """Own task progress once per round, rather than once per imported room."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.scene = 'delta'
        self.spawn = 'delta_start'
        self.items = set()
        self.hotbar = []
        self.selected_index = -1
        self.message = ''
        self.power_unlocked = False
        self.power_on = False
        self.fuse = 'absent'
        self.lab_open = False
        self.usb = 'plugged'
        self.exit_unlocked = False
        self.outcome = None
        self.cash = 'absent'
        self.exam_passed = False
        self.story_scares = 0
        self.ghost_dismissed = False
        self.ghost_dismiss_reason = None
        self.ending = None

    @property
    def selected_item(self) -> Optional[str]:
        if 0 <= self.selected_index < len(self.hotbar):
            return self.hotbar[self.selected_index]
        return None

    def _grant_item(self, item_id: str):
        if item_id not in self.hotbar:
            self.hotbar.append(item_id)
        self.selected_index = self.hotbar.index(item_id)

    def _consume_item(self, item_id: str):
        if item_id not in self.hotbar:
            return
        idx = self.hotbar.index(item_id)
        self.hotbar.pop(idx)
        if not self.hotbar:
            self.selected_index = -1
        elif self.selected_index >= len(self.hotbar):
            self.selected_index = len(self.hotbar) - 1
        elif idx < self.selected_index:
            self.selected_index -= 1

    def cycle_slot(self, delta: int) -> Optional[str]:
        if not self.hotbar:
            return None
        self.selected_index = (self.selected_index + delta) % len(self.hotbar)
        return self.selected_item

    def select_item(self, item_id: str) -> bool:
        if item_id in self.hotbar:
            self.selected_index = self.hotbar.index(item_id)
            return True
        return False

    def interact(self, target):
        if self.outcome is not None:
            return self.view()
        if self.scene == 'delta' and target == 'cash' and self.cash == 'absent':
            self.cash = 'held'
            self._grant_item('cash')
            self.message = '取得一疊鈔票'
        elif self.scene == 'delta' and target == 'exit':
            if self.exam_passed:
                self.outcome = 'success'
                self.ending = 'exam'
                self.message = '結局二：權限撤銷'
            elif self.exit_unlocked and self.selected_item == 'usb':
                self.outcome = 'success'
                self.ending = 'usb'
                self.message = '逃脫成功'
            elif self.exit_unlocked:
                self.message = '請先將 USB 拿在手上才能從正門逃脫'
            else:
                self.message = '需要從實驗室取得 USB 才能從正門逃脫'
        elif self.scene == 'delta' and target == 'lab_door':
            if self.lab_open:
                self.scene, self.spawn = 'lab', 'lab_inside'
                self.message = '進入實驗室'
            elif not self.lab_requirements():
                self.lab_open = True
                self.scene, self.spawn = 'lab', 'lab_inside'
                self.message = '用撬棍撬開木板，進入實驗室'
            else:
                self.message = '需要' + '、'.join(self.lab_requirements()) + '才能開啟實驗室'
        elif self.scene == 'delta' and target == 'power_door':
            if self.power_unlocked or self.selected_item == 'key':
                self.power_unlocked = True
                self.scene, self.spawn = 'power', 'power_inside'
                self.message = '進入配電室'
            elif 'key' in self.hotbar:
                self.message = '請先將鑰匙拿在手上才能開啟配電室'
            else:
                self.message = '需要鑰匙才能進入配電室'
        elif self.scene == 'delta' and target == 'office_door':
            self.scene, self.spawn = 'office', 'office_inside'
            self.message = '進入系辦'
        elif self.scene in ('office', 'power', 'lab') and target == 'room_return':
            self.scene, self.spawn = 'delta', self.scene + '_door_outside'
            self.message = '返回台達'
        elif self.scene == 'power' and target == 'fuse' and self.fuse == 'absent':
            self.fuse = 'held'
            self._grant_item('fuse')
            self.message = '取得保險絲，請拿在手上放入指定位置'
        elif self.scene == 'power' and target == 'power_panel':
            if self.power_on:
                self.message = '供電已恢復'
            elif self.fuse == 'held' and self.selected_item == 'fuse':
                self.fuse = 'inserted'
                self._consume_item('fuse')
                self.power_on = True
                self.message = '保險絲已放入，供電已恢復'
            elif self.fuse == 'held':
                self.message = '請先將保險絲拿在手上才能放入'
            else:
                self.message = '需要保險絲才能恢復供電'
        elif self.scene == 'lab' and target == 'usb' and self.usb == 'plugged':
            self.usb = 'held'
            self._grant_item('usb')
            self.exit_unlocked = True
            self.message = '已從電腦拔下 USB，請拿在手上前往台達正門出口逃脫'
        elif self.scene == 'office' and target in ('key', 'crowbar'):
            if target not in self.items:
                self.items.add(target)
                self._grant_item(target)
                self.message = '取得' + ITEM_REGISTRY[target]['label']
        return self.view()

    def submit_exam(self, answer: str) -> str:
        """Evaluate an exam answer ('YES' or 'NO') inside the lab."""
        if self.outcome is not None or self.scene != 'lab' or self.exam_passed:
            return 'ignored'
        if answer == 'NO':
            self.exam_passed = True
            self.ghost_dismissed = True
            if self.ghost_dismiss_reason is None:
                self.ghost_dismiss_reason = 'exam'
            self.exit_unlocked = True
            self.message = '驗證通過！會長權限已撤銷，會長已退散，無需 USB 即可離館'
            return 'passed'
        if answer == 'YES':
            if self.ghost_dismissed:
                self.message = '驗證失敗，答案錯誤'
                return 'wrong_safe'
            self.message = '驗證失敗，觸發警報'
            return 'wrong_jumpscare'
        return 'ignored'

    def survive_scare(self):
        self.story_scares += 1
        if self.story_scares >= 2:
            self.ghost_dismissed = True
            self.ghost_dismiss_reason = 'story'

    def complete_negotiation(self) -> bool:
        """Consume held cash stack and permanently dismiss the ghost for this round."""
        if self.outcome is not None or self.cash != 'held' or self.ghost_dismissed:
            return False
        self.cash = 'used'
        self._consume_item('cash')
        self.ghost_dismissed = True
        self.ghost_dismiss_reason = 'negotiated'
        self.message = '會長收下系學會費後消失了，現在可以安心尋找逃脫方法'
        return True

    def finish(self, outcome):
        """Lock the first result for this round, including capture before an E action."""
        if outcome not in ('success', 'failure'):
            raise ValueError(f'Unknown round outcome: {outcome}')
        if self.outcome is not None:
            return False
        self.outcome = outcome
        if outcome == 'success' and self.ending is None:
            self.ending = 'exam' if self.exam_passed else 'usb'
        self.message = '逃脫成功' if outcome == 'success' else '逃脫失敗'
        return True

    def view(self):
        inventory = tuple(self.hotbar)
        pickups = tuple(item for item in ('key', 'crowbar')
                        if self.scene == 'office' and item not in self.items)
        if self.scene == 'delta' and self.cash == 'absent':
            pickups = ('cash',)
        if self.scene == 'power' and self.fuse == 'absent':
            pickups = ('fuse',)
        if self.scene == 'lab' and self.usb == 'plugged':
            pickups = ('usb',)
        objective = ('前往系辦取得鑰匙與撬棍' if not ({'key', 'crowbar'} <= self.items)
                     else '使用鑰匙前往位於地下室的配電室，放入保險絲恢復供電')
        if self.power_on and 'crowbar' in self.items:
            objective = '返回一樓，手持撬棍開啟實驗室入口'
        if self.lab_open:
            objective = '在實驗室從助教電腦主機拔下 USB，或查看桌上考卷撤銷會長權限'
        if self.exit_unlocked and not self.exam_passed:
            objective = '已持有 USB，手持 USB 前往台達正門出口逃脫'
        if self.exam_passed:
            objective = '會長權限已撤銷、會長已退散，無需 USB 即可直接從台達正門離館（結局二）'
        cash_hint = CASH_STATUS_HINT if 'cash' in self.hotbar else ''
        return RoundView(
            self.scene, self.spawn, inventory, pickups, objective, self.message,
            self.power_unlocked, self.power_on, self.lab_open,
            self.usb, self.exit_unlocked, self.outcome, self.fuse, self.selected_item,
            self.cash, self.exam_passed, self.ghost_dismissed,
            self.ghost_dismiss_reason, self.ending, cash_hint,
        )

    def highlight_state(self, target):
        """Return 'ready' (warm yellow/white glow), 'locked' (red glow), or None (no glow)."""
        if self.outcome is not None or not target:
            return None
        if self.scene == 'delta':
            if target == 'cash':
                return 'ready' if self.cash == 'absent' else None
            if target == 'office_door':
                return 'ready'
            if target == 'power_door':
                return 'ready' if (self.power_unlocked or self.selected_item == 'key') else 'locked'
            if target == 'lab_door':
                return 'ready' if (self.lab_open or not self.lab_requirements()) else 'locked'
            if target == 'exit':
                return 'ready' if (self.exam_passed or (self.exit_unlocked and self.selected_item == 'usb')) else 'locked'
            return None
        if target == 'room_return' and self.scene in ('office', 'power', 'lab'):
            return 'ready'
        if self.scene == 'office' and target in ('key', 'crowbar'):
            return 'ready' if target not in self.items else None
        if self.scene == 'power':
            if target == 'fuse':
                return 'ready' if self.fuse == 'absent' else None
            if target == 'power_panel':
                if self.power_on:
                    return None
                return 'ready' if (self.fuse == 'held' and self.selected_item == 'fuse') else 'locked'
        if self.scene == 'lab':
            if target == 'usb':
                return 'ready' if self.usb == 'plugged' else None
            if target == 'exam_paper':
                return 'ready' if not self.exam_passed else None
        return None

    def lab_requirements(self):
        reqs = []
        if not self.power_on:
            reqs.append('恢復供電')
        if 'crowbar' not in self.items:
            reqs.append('撬棍')
        elif self.selected_item != 'crowbar':
            reqs.append('手持撬棍')
        return tuple(reqs)

    def prompt(self, target):
        if self.outcome is not None or self.highlight_state(target) != 'ready':
            return ''
        if self.scene == 'delta' and target == 'cash':
            return 'E 拾取鈔票'
        if self.scene == 'delta' and target == 'exit':
            return 'E 離開台達館（權限已撤銷）' if self.exam_passed else 'E 使用 USB 從正門逃脫'
        if self.scene == 'power' and target == 'fuse':
            return 'E 拾取保險絲'
        if self.scene == 'lab' and target == 'usb':
            return 'E 從電腦拔下 USB'
        if self.scene == 'lab' and target == 'exam_paper':
            return 'E 查看權限驗證考卷'
        if self.scene == 'delta' and target == 'lab_door':
            return 'E 進入實驗室' if self.lab_open else 'E 用撬棍開啟實驗室'
        if self.scene == 'delta' and target == 'power_door':
            return 'E 進入配電室'
        if self.scene == 'delta' and target == 'office_door':
            return 'E 進入系辦'
        if self.scene == 'power' and target == 'power_panel':
            return 'E 放入保險絲恢復供電'
        if self.scene in ('office', 'power', 'lab') and target == 'room_return':
            return 'E 返回台達'
        if self.scene == 'office' and target in ('key', 'crowbar'):
            return 'E 拾取' + ITEM_REGISTRY[target]['label']
        return ''
