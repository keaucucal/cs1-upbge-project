"""One round's public gameplay boundary; independent of scene reloads and BGE."""
from dataclasses import dataclass
from typing import Optional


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


class EscapeRound:
    """Own task progress once per round, rather than once per imported room."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.scene = 'delta'
        self.spawn = 'delta_start'
        self.items = set()
        self.message = ''
        self.power_unlocked = False
        self.power_on = False
        self.lab_open = False
        self.usb = 'absent'
        self.exit_unlocked = False
        self.outcome = None

    def interact(self, target):
        if self.outcome is not None:
            return self.view()
        if self.scene == 'delta' and target == 'exit':
            if self.exit_unlocked:
                self.outcome = 'success'
                self.message = '逃脫成功'
            else:
                self.message = '出口門禁尚未解除，請先完成任務'
        elif self.scene == 'delta' and target == 'lab_door':
            if self.lab_open or not self.lab_requirements():
                self.lab_open = True
                self.scene, self.spawn = 'lab', 'lab_inside'
                self.message = '進入實驗室'
            else:
                self.message = '需要' + '、'.join(self.lab_requirements()) + '才能開啟實驗室'
        elif self.scene == 'delta' and target == 'power_door':
            if self.power_unlocked or 'key' in self.items:
                self.power_unlocked = True
                self.scene, self.spawn = 'power', 'power_inside'
                self.message = '進入配電室'
            else:
                self.message = '需要鑰匙才能進入配電室'
        elif self.scene == 'delta' and target == 'office_door':
            self.scene, self.spawn = 'office', 'office_inside'
            self.message = '進入系辦'
        elif self.scene in ('office', 'power', 'lab') and target == 'room_return':
            self.scene, self.spawn = 'delta', self.scene + '_door_outside'
            self.message = '返回台達'
        elif self.scene == 'power' and target == 'power_panel':
            self.power_on = True
            self.message = '供電已恢復'
        elif self.scene == 'lab' and target == 'usb' and self.usb == 'absent':
            self.usb = 'held'
            self.message = '取得 USB，請插入電腦'
        elif self.scene == 'lab' and target == 'computer':
            if self.usb in ('held', 'inserted'):
                self.usb = 'inserted'
                self.exit_unlocked = True
                self.message = 'USB 已插入，出口門禁已解除'
            else:
                self.message = '需要 USB 才能解除出口門禁'
        elif self.scene == 'office' and target in ('key', 'crowbar'):
            if target not in self.items:
                self.items.add(target)
                self.message = '取得' + {'key': '鑰匙', 'crowbar': '撬棍'}[target]
        return self.view()

    def finish(self, outcome):
        """Lock the first result for this round, including capture before an E action."""
        if outcome not in ('success', 'failure'):
            raise ValueError(f'Unknown round outcome: {outcome}')
        if self.outcome is not None:
            return False
        self.outcome = outcome
        self.message = '逃脫成功' if outcome == 'success' else '逃脫失敗'
        return True

    def view(self):
        inventory = tuple(item for item in ('key', 'crowbar') if item in self.items)
        pickups = tuple(item for item in ('key', 'crowbar')
                        if self.scene == 'office' and item not in self.items)
        if self.usb == 'held':
            inventory += ('usb',)
        if self.scene == 'lab' and self.usb == 'absent':
            pickups = ('usb',)
        objective = ('前往系辦取得鑰匙與撬棍' if len(inventory) < 2
                     else '使用鑰匙進入配電室恢復供電')
        if self.power_on and 'crowbar' in self.items:
            objective = '使用撬棍開啟實驗室入口'
        if self.lab_open:
            objective = '在實驗室尋找 USB 並操作電腦'
        if self.exit_unlocked:
            objective = '返回台達指定出口逃脫'
        return RoundView(self.scene, self.spawn, inventory, pickups, objective, self.message,
                         self.power_unlocked, self.power_on, self.lab_open,
                         self.usb, self.exit_unlocked, self.outcome)

    def lab_requirements(self):
        return tuple(condition for condition, ready in
                     (('恢復供電', self.power_on), ('撬棍', 'crowbar' in self.items))
                     if not ready)

    def prompt(self, target):
        if self.outcome is not None:
            return ''
        if self.scene == 'delta' and target == 'exit':
            return 'E 從指定出口逃脫' if self.exit_unlocked else 'E 出口（門禁尚未解除）'
        if self.scene == 'lab' and target == 'usb' and self.usb == 'absent':
            return 'E 拾取 USB'
        if self.scene == 'lab' and target == 'computer':
            if self.usb == 'inserted':
                return 'E 電腦（出口門禁已解除）'
            return 'E 插入 USB 解除出口門禁' if self.usb == 'held' else 'E 電腦（需要 USB）'
        if self.scene == 'delta' and target == 'lab_door':
            if self.lab_open:
                return 'E 進入實驗室'
            missing = self.lab_requirements()
            return ('E 實驗室（需要' + '、'.join(missing) + '）' if missing
                    else 'E 用撬棍開啟實驗室')
        if self.scene == 'delta' and target == 'power_door':
            return ('E 進入配電室' if self.power_unlocked or 'key' in self.items
                    else 'E 進入配電室（需要鑰匙）')
        if self.scene == 'delta' and target == 'office_door':
            return 'E 進入系辦'
        if self.scene == 'power' and target == 'power_panel':
            return 'E 配電箱（供電已恢復）' if self.power_on else 'E 操作配電箱恢復供電'
        if self.scene in ('power', 'lab') and target == 'room_return':
            return 'E 返回台達'
        if self.scene == 'office':
            if target == 'room_return':
                return 'E 返回台達'
            if target in self.view().available_pickups:
                return 'E 拾取' + {'key': '鑰匙', 'crowbar': '撬棍'}[target]
        return ''
