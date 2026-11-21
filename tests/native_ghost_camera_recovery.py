"""Native fault recovery with an explicit external simulated camera, never hardware."""
import json
import traceback
import bge
from mathutils import Vector
import escape_runtime
import round_ui
import round_camera


class CameraDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'title'
        self.started = bge.logic.getRealTime()
        self.records = []
        launch = round_camera.subprocess.Popen
        def simulate(command, **options):
            return launch([PYTHON, str(ROOT / 'tests/eye_tracker_simulator.py')] + command[2:], **options)
        round_camera.subprocess.Popen = simulate
        self.scene.onRemove.append(lambda: setattr(round_camera.subprocess, 'Popen', launch))

    def record(self, check, **details):
        self.records.append({'check': check, 'simulation': True, **details})
        OUTPUT.write_text(json.dumps(self.records, indent=2))
        print('CAMERA_RECOVERY_NATIVE', check, flush=True)

    def update(self):
        try:
            self.run()
        except Exception:
            self.records.append({'error': traceback.format_exc()})
            OUTPUT.write_text(json.dumps(self.records, indent=2))
            bge.logic.endGame()

    def run(self):
        now = bge.logic.getRealTime()
        ui = self.scene.objects['Delta Round UI'].components[0]
        player = self.scene.objects['player']
        ghost = self.scene.objects['Ghost']
        camera = self.scene.objects['player_camera_firstperson']
        phase = ui.object['round_phase']
        if self.stage == 'title' and now - self.started > .4:
            assert ui.camera is None
            ui.activate('camera')
            assert ui.camera.process is not None, ui.camera.error
            ui.movie.close(); ui.movie = None
            ui.enter_play(); ui.sync_phase()
            self.stage = 'ready'; self.started = now
        elif self.stage == 'ready' and phase == 'playing':
            for component in player.components: component.move_speed = 0
            for component in camera.components: component.active = False
            ui.camera.send('diagnostic_silence')
            self.stage = 'gate_prepare'; self.started = now
        elif self.stage == 'gate_prepare' and now - self.started > .3:
            # Advance only the camera clock boundary: invoke capture before UI poll.
            # The separate silence stage below also verifies the real-time timeout.
            clock = ui.camera.clock
            ui.camera.poll()
            ghost.worldPosition = player.worldPosition + Vector((.5, 0, 0))
            try:
                ui.camera.clock = lambda: clock() + 2.001
                assert not escape_runtime.check_capture(self.scene)
                assert ui.object['round_phase'] == round_ui.CAMERA_FAULT
                assert escape_runtime.get_round().view().outcome is None
            finally:
                ui.camera.clock = clock
            self.record('expired_camera_blocks_capture_before_ui_callback')
            ghost.worldPosition = Vector((38.71, -28.58, 3.92))
            ui.activate('reconnect')
            self.stage = 'gate_reconnected'; self.started = now
        elif self.stage == 'gate_reconnected' and phase == 'playing':
            escape_runtime.interact(self.scene, 'office_door')
            escape_runtime.interact(self.scene, 'key')
            ui.camera.send('diagnostic_closed')
            self.process = ui.camera.process
            self.stage = 'room'; self.started = now
        elif self.stage == 'room' and now - self.started > .5:
            assert ui.camera.process is self.process and self.process.poll() is None
            assert not round_ui.eyes_open(self.scene)
            assert escape_runtime.get_round().view().inventory == ('key',)
            escape_runtime.interact(self.scene, 'room_return')
            assert ui.object['round_phase'] == round_ui.WAITING
            self.record('room_keeps_process_return_requires_fresh_frame')
            self.stage = 'returned'; self.started = now
        elif self.stage == 'returned' and phase == 'playing':
            assert not round_ui.eyes_open(self.scene)
            self.record('fresh_closed_noface_frame_releases_return')
            self.stage = 'protect'; self.started = now
        elif self.stage == 'protect' and now - self.started > .5:
            self.process.terminate()
            self.process.wait(timeout=1)
            self.stage = 'fault'; self.started = now
        elif self.stage == 'fault' and phase == round_ui.CAMERA_FAULT:
            assert not round_ui.is_playing(self.scene)
            self.remaining = escape_runtime.grace_remaining(self.scene)
            assert .5 < self.remaining < 1.6, self.remaining
            self.player_position = player.worldPosition.copy()
            self.ghost_position = ghost.worldPosition.copy()
            self.stage = 'paused'; self.started = now
        elif self.stage == 'paused' and now - self.started > 2.5:
            assert abs(escape_runtime.grace_remaining(self.scene) - self.remaining) < .01
            assert (player.worldPosition - self.player_position).length < .01
            assert (ghost.worldPosition - self.ghost_position).length < .01
            before = escape_runtime.get_round().view()
            assert escape_runtime.interact(self.scene, 'office_door') == before
            assert not round_ui.begin_capture(self.scene)
            self.record('fault_preserves_positions_progress_and_protection', remaining=self.remaining)
            ui.activate('reconnect')
            assert self.process.poll() is not None
            assert ui.object['round_phase'] == round_ui.WAITING
            self.process = ui.camera.process
            self.stage = 'reconnected'; self.started = now
        elif self.stage == 'reconnected' and phase == 'playing':
            assert escape_runtime.get_round().view().inventory == ('key',)
            assert abs(escape_runtime.grace_remaining(self.scene) - self.remaining) < .15
            assert (player.worldPosition - self.player_position).length < .01
            assert (ghost.worldPosition - self.ghost_position).length < .01
            self.record('reconnect_resumes_remaining_protection_without_reset')
            ui.camera.send('diagnostic_silence')
            self.stage = 'silent'; self.started = now
        elif self.stage == 'silent' and phase == round_ui.CAMERA_FAULT:
            assert self.process.poll() is None
            assert '2 seconds' in ui.object['camera_error']
            assert now - self.started > 2
            self.record('missing_packets_fault_with_live_process')
            ui.activate('reconnect')
            self.process = ui.camera.process
            self.stage = 'freshness_ready'; self.started = now
        elif self.stage == 'freshness_ready' and phase == 'playing':
            ui.camera.send('diagnostic_silence')
            self.stage = 'freshness_prepare'; self.started = now
        elif self.stage == 'freshness_prepare' and now - self.started > .3:
            ui.require_tracking_frame()
            assert ui.object['round_phase'] == round_ui.WAITING
            self.stage = 'freshness_silent'; self.started = now
        elif self.stage == 'freshness_silent' and phase == round_ui.CAMERA_FAULT:
            assert self.process.poll() is None
            assert '2 seconds' in ui.object['camera_error']
            assert now - self.started < 3
            self.record('freshness_wait_retains_runtime_two_second_deadline', wait_seconds=now-self.started)
            ui.activate('menu')
            assert self.process.poll() is not None
            assert ui.camera is None
            assert escape_runtime.get_round().view().inventory == ()
            self.record('menu_releases_process_and_resets_round')
            self.record('done')
            bge.logic.endGame()
        if now - self.started > 15:
            raise AssertionError((self.stage, phase, ui.object.get('camera_error')))
