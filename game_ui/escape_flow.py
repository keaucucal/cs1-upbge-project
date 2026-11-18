"""One round's public gameplay boundary; independent of scene reloads and BGE."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoundView:
    scene: str
    spawn: str
    inventory: tuple
    available_pickups: tuple
    objective: str
    message: str


class EscapeRound:
    """Own task progress once per round, rather than once per imported room."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.scene = 'delta'
        self.spawn = 'delta_start'
        self.items = set()
        self.message = ''

    def interact(self, target):
        if self.scene == 'delta' and target == 'office_door':
            self.scene, self.spawn = 'office', 'office_inside'
            self.message = '進入系辦'
        elif self.scene == 'office' and target == 'room_return':
            self.scene, self.spawn = 'delta', 'office_door_outside'
            self.message = '返回台達'
        elif self.scene == 'office' and target in ('key', 'crowbar'):
            if target not in self.items:
                self.items.add(target)
                self.message = '取得' + {'key': '鑰匙', 'crowbar': '撬棍'}[target]
        return self.view()

    def view(self):
        inventory = tuple(item for item in ('key', 'crowbar') if item in self.items)
        pickups = tuple(item for item in ('key', 'crowbar')
                        if self.scene == 'office' and item not in self.items)
        objective = ('前往系辦取得鑰匙與撬棍' if len(inventory) < 2
                     else '使用鑰匙進入配電室恢復供電')
        return RoundView(self.scene, self.spawn, inventory, pickups, objective, self.message)

    def prompt(self, target):
        if self.scene == 'delta' and target == 'office_door':
            return 'E 進入系辦'
        if self.scene == 'office':
            if target == 'room_return':
                return 'E 返回台達'
            if target in self.view().available_pickups:
                return 'E 拾取' + {'key': '鑰匙', 'crowbar': '撬棍'}[target]
        return ''
