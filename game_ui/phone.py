"""In-world messages derived from the current round. Never mutate quest state."""


def message(view):
    if view.exam_passed:
        return ('驗證通過。祂的權限沒了。', '不用 USB，直接從正門出去。', '這次，別回頭。')
    if view.exit_unlocked:
        return ('你拔下來的那支 USB，', '就是正門在等的東西。', '回到一樓，把它拿在手上。')
    if view.lab_open:
        return ('助教的主機上還插著一支 USB。', '不想拔？看看實驗室桌上的考卷。', '上面也許能撤銷祂的權限。')
    if not view.power_on and (view.scene == 'power' or view.fuse == 'held'):
        if view.fuse == 'held':
            return ('找到了？先把保險絲拿在手上。', '地下配電室有個空的插座。', '把它裝回去。')
        return ('有人拔掉了保險絲。', '找找看，應該還在配電室裡。', '配電盤上少了一個。')
    if 'crowbar' not in view.inventory and (view.power_on or 'key' in view.inventory):
        return ('系辦裡還有一根撬棍。', '實驗室門口的木板，', '光靠手可拆不下來。')
    if 'key' not in view.inventory and not view.power_unlocked:
        if 'crowbar' in view.inventory:
            return ('撬棍先留著。', '地下配電室的鑰匙也在系辦。', '再找找。')
        return ('先去一樓系辦。', '鑰匙和撬棍都在那裡。', '快走。')
    if not view.power_on:
        return ('樓下的燈又滅了。', '拿著鑰匙去 B1 配電室。', '得先讓電力恢復。')
    return ('燈亮了。一樓實驗室還鎖著。', '拿好撬棍，把門口的木板撬開。', '我在裡面留了東西。')


class Phone:
    def __init__(self):
        self.open = False
        self.lines = ()
        self.unread = False
        self.notice_until = 0.
        self._last = None

    def update(self, view, now, toggle=False):
        if toggle:
            self.open = not self.open
        self.lines = message(view)
        current = (self.lines, view.cash, view.ghost_dismissed)
        if current != self._last:
            self._last = current
            self.notice_until = now + 4.
            self.unread = True
        if self.open:
            self.unread = False
