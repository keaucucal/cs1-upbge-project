"""Exercise two scares in the packaged story scene without saving it."""
from pathlib import Path
import bpy

ui = bpy.data.texts['round_ui.py']
source = ui.as_string()
hook = '    def update(self):\n        self._update_step()'
assert hook in source
ui.from_string(source.replace(hook, '''    def update(self):
        try:
            self.test_story()
        except Exception:
            import traceback
            traceback.print_exc()
            bge.logic.endGame()

    def test_story(self):
        self.frame = getattr(self, 'frame', 0) + 1
        assert self.frame < 1000
        game = escape_runtime.get_round()
        ghost = self.scene.objects['Ghost']
        if self.frame == 2:
            self.activate('difficulty_menu')
            self.pending_level = STORY_LEVEL
        if self.frame == 5:
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-story-difficulty.png'))
        if self.frame == 8:
            self.activate('apply')
            assert self.difficulty_name == '故事'
            self.object['round_mode'] = 'crosshair'
            self.enter_play()
            self.sync_phase()
            game.power_on = True
            self.lens = self.scene.active_camera.lens
            self.started = 0
            self.home = ghost.worldPosition.copy()
        if self.frame < 10:
            return
        assert self.object[PHASE] in (PLAYING, CAPTURE)
        if self.object[PHASE] == PLAYING:
            assert game.power_on and game.outcome is None
            assert abs(self.scene.active_camera.lens - self.lens) < .01
            assert game.story_scares == self.started, (game.story_scares, self.started)
            if game.story_scares == 1 and escape_runtime.grace_remaining(self.scene) > 0:
                ghost.worldPosition = self.home
            if game.story_scares == 2:
                assert game.ghost_dismissed and not game.exit_unlocked
                assert not escape_runtime.check_capture(self.scene)
                print('STORY DIFFICULTY PASS', flush=True)
                bge.logic.endGame()
                return
            if escape_runtime.grace_remaining(self.scene) <= 0:
                ghost.worldPosition = self.player.worldPosition
                assert escape_runtime.check_capture(self.scene)
                self.started += 1
                print('SCARE', self.started, flush=True)
        self._update_step()'''))
exec((Path(__file__).resolve().parents[1]/'scripts/play_tutorial.py').read_text())
