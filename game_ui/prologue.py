"""A protected first encounter in the main scene."""
import aud
import bge
from mathutils import Vector, Matrix

ICE = (.75, .91, .86, 1)
INK = (.005, .009, .012, .95)
PAPER = (.97, .94, .88, 1)
EMBER = (1, .39, .29, 1)


class Prologue:
    def __init__(self, menu, player, ghost, camera, audio):
        self.ui = menu
        self.audio = aud.Device()
        self.mix = audio
        ghost.restorePhysics()
        ghost['_round_physics_paused'] = False
        # Keep the scene's spawn points and frame the ghost just off center.
        direction = ghost.worldPosition - player.worldPosition
        direction.z = 0
        facing = direction.to_track_quat('Y', 'Z').to_matrix()
        player.worldOrientation = Matrix.Rotation(-.14, 3, 'Z') @ facing
        camera.localOrientation = Matrix.Rotation(1.57079633, 3, 'X')
        player["warmup_hold"] = True
        ghost.worldOrientation = (-direction).to_track_quat('X', 'Z').to_matrix()
        self.goto(2)
        self.visual = bge.logic.getCurrentScene().objects["Ghost_Visual"]
        self.visual.setVisible(True)
        self.tracker = bge.logic.getCurrentScene().objects["Delta Round UI"].get("round_mode") == "camera"
        self.gaze = self.frozen = False
        self.cue = ""
        self.awaiting_intro = False
        self.armed = False
        self.reticle = bge.logic.getCurrentScene().objects.get('Reticle_UI')
        self.show_reticle(True)

    def show_reticle(self, visible):
        if self.reticle is not None:
            self.reticle.setVisible(visible, True)

    def resume_after_intro(self):
        self.awaiting_intro = False
        if self.tracker:
            self.goto(3)
        else:
            self.back_from = None
            self.goto(5)

    def goto(self, step):
        self.step = step
        self.age = self.hold = 0.

    def tone(self, hz, duration, volume):
        sound = aud.Sound.sine(hz).limit(0, duration)
        sound = sound.fadein(0, .012).fadeout(duration * .25, duration * .75)
        if not self.mix.muted:
            self.audio.play(sound.volume(volume * self.mix.master_volume))

    def close(self, player):
        self.visual.setVisible(True)
        self.show_reticle(True)
        player["warmup_hold"] = False
        player["guided_back"] = False

    def tick(self, scene, player, ghost, camera, gaze, eyes, tracker, dt):
        self.age += dt
        self.gaze = gaze
        self.frozen = gaze and eyes
        pos = player.worldPosition.copy()

        if self.step == 2:
            self.hold = self.hold + dt if self.frozen else 0.
            if self.hold >= .65:
                self.tone(480, .34, .10)
                self.awaiting_intro = True
        elif self.step == 3:
            if self.frozen:
                self.armed = True
            if self.armed and gaze and not eyes:
                self.jump_from = ghost.worldPosition.copy()
                toward = pos - self.jump_from
                toward.z = 0
                self.stride = toward.normalized() * min(1.55, max(0., toward.length - 6.5))
                self.tone(58, .65, .48)
                self.goto(4)
        elif self.step == 4:
            ghost.worldPosition = self.jump_from + self.stride * min(1, self.age / .19)
            if self.age >= 1.15 and self.frozen:
                self.back_from = None
                self.goto(5)
        if self.step == 5:
            if self.back_from is None:
                self.back_from = pos.copy()
                self.away = (pos - ghost.worldPosition).to_2d().normalized()
            if self.frozen and (pos - self.back_from).to_2d().dot(self.away) >= 1.2:
                self.tone(740, .24, .13)
                return False

        player["guided_back"] = self.step == 5
        player["warmup_hold"] = not (self.step == 5 and self.frozen)
        self.tracker = tracker
        if self.step >= 2 and not gaze:
            offset = ghost.worldPosition + Vector((0, 0, .62)) - camera.worldPosition
            local = camera.worldOrientation.transposed() @ offset
            if local.z >= 0 or abs(local.x) > abs(local.y):
                self.cue = "向右轉" if local.x >= 0 else "向左轉"
            else:
                self.cue = "往上看" if local.y > 0 else "往下看"
        return True

    def caption(self, text, y, size, color, alpha=1.):
        for offset, shade in ((2, INK), (0, color)):
            self.ui.text(text, 640+offset, y+offset, size, (*shade[:3], shade[3]*alpha), center=True)

    def draw(self):
        q, t = self.ui.quad, self.ui.text
        i = self.step
        if i == 2:
            t("[ T ]  跳過", 1110, 57, 16, PAPER)
        if i == 4 and self.age < .42:
            q(-3000, -3000, 7000, 7000, (.24, .015, .01, .72*(1-self.age/.42)))
            for n in range(6):
                q(0, (self.age*900+117*n)%720, 1280, n+1, (.88,.68,.59,.11))
        if not self.gaze:
            hint = self.cue if self.age > 3 else ("用滑鼠將準心對準會長" if i == 2 else "看著祂")
        elif not self.frozen:
            hint = "睜眼"
        elif i == 3:
            hint = "眨眼一次，或輕按 [ B ]"
        elif i == 5:
            hint = "看著祂，按住 [ S ] 後退"
        else:
            return
        self.caption(hint, 631, 21, ICE, min(1., self.age * 5))
