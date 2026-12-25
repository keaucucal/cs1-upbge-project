"""Fixed-pose native capture/retry diagnostic; not a human continuous playtest."""
import json
import traceback
import bge
from mathutils import Vector
import escape_runtime
import round_ui


class CaptureDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'start'
        self.records = []
        self.started = bge.logic.getRealTime()

    def record(self, check, **details):
        self.records.append(dict(check=check, **details))
        OUTPUT.write_text(json.dumps(self.records, ensure_ascii=False, indent=2))
        print('GHOST_CAPTURE', check, details, flush=True)

    def update(self):
        try:
            self.run()
        except Exception:
            self.record('error', traceback=traceback.format_exc())
            bge.logic.endGame()

    def run(self):
        scene = self.scene
        now = bge.logic.getRealTime()
        ui = scene.objects[round_ui.UI_NAME].components[0]
        player = scene.objects['player']
        ghost = scene.objects['Ghost']
        camera = scene.objects[round_ui.GAME_CAMERA]
        if self.stage == 'start' and now - self.started > .5:
            self.initial_ghost = ghost.worldPosition.copy()
            self.initial_camera = camera.localOrientation.copy()
            self.initial_lens = camera.lens
            ui.activate('crosshair')
            ui.movie.close()
            ui.movie = None
            ui.object[round_ui.PHASE] = round_ui.PLAYING
            ui.sync_phase()
            player.worldPosition = Vector((45, -33, 3.98))
            ghost.worldPosition = Vector((45.8, -33, 3.98))
            view = escape_runtime.interact(scene, 'exit')
            assert view.outcome is None, view
            self.record('wall_blocks_proximity_capture')
            ghost.worldPosition = Vector((45.5, -33, 5.64))
            view = escape_runtime.interact(scene, 'exit')
            assert view.outcome is None, view
            self.record('vertical_separation_blocks_capture')
            ghost.worldPosition = Vector((43, -42, 3.98))
            for target in ('office_door', 'key', 'crowbar', 'room_return',
                           'power_door', 'power_panel', 'room_return', 'lab_door',
                           'usb', 'computer', 'room_return'):
                escape_runtime.interact(scene, target)
            view = escape_runtime.get_round().view()
            assert view.exit_unlocked and view.usb == 'inserted', view
            # Returning from a safe room now grants protection before capture resumes.
            self.stage, self.started = 'capture_setup', now
        elif self.stage == 'capture_setup' and escape_runtime.grace_remaining(scene) <= 0:
            player.worldPosition = Vector((43, -33, 3.98))
            ghost.worldPosition = Vector((43.5, -33, 3.98))
            ghost['state'] = 'FROZEN'
            self.capture_time = now
            view = escape_runtime.interact(scene, 'exit')
            assert view.outcome == 'failure', view
            assert ui.object[round_ui.PHASE] == round_ui.CAPTURE
            assert not round_ui.is_playing(scene)
            escape_runtime.interact(scene, 'office_door')
            assert escape_runtime.get_round().view().scene == 'delta'
            assert not round_ui.finish_round(scene, round_ui.SUCCESS)
            self.record('capture_precedes_exit_and_locks_failure', inventory=list(view.inventory))
            self.stage = 'capture'
        elif self.stage == 'capture':
            elapsed = now - self.capture_time
            if elapsed < .9:
                assert ui.object[round_ui.PHASE] == round_ui.CAPTURE
            if ui.object[round_ui.PHASE] == round_ui.FAILURE:
                assert .99 <= elapsed < 1.5, elapsed
                assert camera.lens > self.initial_lens
                self.record('capture_presentation_then_failure', elapsed=elapsed, lens=camera.lens)
                ui.activate('retry')
                view = escape_runtime.get_round().view()
                assert view.outcome is None and not view.inventory and not view.exit_unlocked
                assert view.usb == 'absent' and not view.power_on and not view.lab_open
                assert ui.object[round_ui.PHASE] == round_ui.PLAYING
                assert abs(camera.lens - self.initial_lens) < .001
                assert (ghost.worldPosition - self.initial_ghost).length < .02
                assert (player.worldPosition - scene.objects['delta_start'].worldPosition).length < .02
                assert max(abs(camera.localOrientation[r][c] - self.initial_camera[r][c])
                           for r in range(3) for c in range(3)) < .001
                self.record('retry_resets_round_poses_lens_and_skips_intro')
                self.stage = 'room_competition'
                self.started = now
        elif self.stage == 'room_competition' and now - self.started > .1:
            player.worldPosition = Vector((43, -33, 3.98))
            ghost.worldPosition = Vector((43.5, -33, 3.98))
            view = escape_runtime.interact(scene, 'office_door')
            assert view.outcome == 'failure' and view.scene == 'delta'
            self.record('capture_precedes_room_entry')
            ui.activate('menu')
            assert ui.object[round_ui.PHASE] == round_ui.TITLE
            assert not escape_runtime.get_round().view().inventory
            ui.activate('crosshair')
            assert ui.object[round_ui.PHASE] == round_ui.INTRO
            ui.movie.close()
            self.record('menu_resets_and_new_start_replays_intro')
            self.record('done')
            self.stage = 'done'
            bge.logic.endGame()
        if now - self.started > 15:
            raise AssertionError('native capture diagnostic timed out')
