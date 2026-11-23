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
    fuse: str = 'absent'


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
        self.fuse = 'absent'
        self.lab_open = False
        self.usb = 'plugged'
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
                self.message = '需要從實驗室取得 USB 才能從正門逃脫'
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
        elif self.scene == 'power' and target == 'fuse' and self.fuse == 'absent':
            self.fuse = 'held'
            self.message = '取得保險絲，請放入指定位置'
        elif self.scene == 'power' and target == 'power_panel':
            if self.fuse in ('held', 'inserted'):
                self.fuse = 'inserted'
                self.power_on = True
                self.message = '保險絲已放入，供電已恢復'
            else:
                self.message = '需要保險絲才能恢復供電'
        elif self.scene == 'lab' and target == 'usb' and self.usb == 'plugged':
            self.usb = 'held'
            self.exit_unlocked = True
            self.message = '已從電腦拔下 USB，立即前往台達正門出口逃脫'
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
        if self.fuse == 'held':
            inventory += ('fuse',)
        if self.usb == 'held':
            inventory += ('usb',)
        if self.scene == 'power' and self.fuse == 'absent':
            pickups = ('fuse',)
        if self.scene == 'lab' and self.usb == 'plugged':
            pickups = ('usb',)
        objective = ('前往系辦取得鑰匙與撬棍' if not ({'key', 'crowbar'} <= self.items)
                     else '使用鑰匙前往位於地下室的配電室，放入保險絲恢復供電')
        if self.power_on and 'crowbar' in self.items:
            objective = '返回一樓，使用撬棍開啟實驗室入口'
        if self.lab_open:
            objective = '在實驗室從助教電腦主機拔下 USB'
        if self.exit_unlocked:
            objective = '已持有 USB，立即返回台達正門出口逃脫'
        return RoundView(self.scene, self.spawn, inventory, pickups, objective, self.message,
                         self.power_unlocked, self.power_on, self.lab_open,
                         self.usb, self.exit_unlocked, self.outcome, self.fuse)

    def highlight_state(self, target):
        """Return 'ready' (warm yellow/white glow), 'locked' (red glow), or None (no glow)."""
        if self.outcome is not None or not target:
            return None
        if self.scene == 'delta':
            if target == 'office_door':
                return 'ready'
            if target == 'power_door':
                return 'ready' if (self.power_unlocked or 'key' in self.items) else 'locked'
            if target == 'lab_door':
                return 'ready' if (self.lab_open or not self.lab_requirements()) else 'locked'
            if target == 'exit':
                return 'ready' if self.exit_unlocked else 'locked'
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
                return 'ready' if self.fuse == 'held' else 'locked'
        if self.scene == 'lab':
            if target == 'usb':
                return 'ready' if self.usb == 'plugged' else None
        return None

    def lab_requirements(self):
        return tuple(condition for condition, ready in
                     (('恢復供電', self.power_on), ('撬棍', 'crowbar' in self.items))
                     if not ready)

    def prompt(self, target):
        if self.outcome is not None:
            return ''
        if self.scene == 'delta' and target == 'exit':
            return 'E 使用 USB 從正門逃脫' if self.exit_unlocked else 'E 正門出口（需要實驗室的 USB）'
        if self.scene == 'power' and target == 'fuse' and self.fuse == 'absent':
            return 'E 拾取保險絲'
        if self.scene == 'lab' and target == 'usb' and self.usb == 'plugged':
            return 'E 從電腦拔下 USB'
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
            if self.power_on:
                return 'E 保險絲座（供電已恢復）'
            return 'E 放入保險絲恢復供電' if self.fuse == 'held' else 'E 保險絲座（需要保險絲）'
        if self.scene in ('power', 'lab') and target == 'room_return':
            return 'E 返回台達'
        if self.scene == 'office':
            if target == 'room_return':
                return 'E 返回台達'
            if target in self.view().available_pickups:
                return 'E 拾取' + {'key': '鑰匙', 'crowbar': '撬棍'}[target]
        return ''
