"""Native round/camera UDP diagnostic with an explicit external simulator."""
import json
import traceback
import bge
from mathutils import Vector
import round_ui
import round_camera


class CameraDiagnostic(bge.types.KX_PythonComponent):
    args = {}
    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'title'
        self.started = bge.logic.getRealTime()
        self.records = []
        real_popen = round_camera.subprocess.Popen
        def launch(command, **options):
            command = [PYTHON, str(ROOT / 'tests/eye_tracker_simulator.py')] + command[2:]
            return real_popen(command, **options)
        round_camera.subprocess.Popen = launch
        self.restore = lambda: setattr(round_camera.subprocess, 'Popen', real_popen)
        self.scene.onRemove.append(self.restore)

    def record(self, check):
        self.records.append({'check':check, 'simulation':True})
        OUTPUT.write_text(json.dumps(self.records, indent=2))
        print('CAMERA_NATIVE', check, flush=True)

    def update(self):
        try: self.run()
        except Exception:
            self.records.append({'error':traceback.format_exc()})
            OUTPUT.write_text(json.dumps(self.records, indent=2))
            bge.logic.endGame()

    def run(self):
        now = bge.logic.getRealTime()
        ui = self.scene.objects['Delta Round UI'].components[0]
        ghost = self.scene.objects['Ghost']
        player = self.scene.objects['player']
        camera = self.scene.objects['player_camera_firstperson']
        phase = ui.object['round_phase']
        if self.stage == 'title' and now - self.started > .4:
            assert ui.camera is None
            ui.activate('camera')
            assert ui.camera.process is not None, ui.camera.error
            self.process = ui.camera.process
            ui.movie.close(); ui.movie = None
            ui.enter_play(); ui.sync_phase()
            assert ui.object['round_phase'] == round_ui.WAITING
            self.record('title_closed_start_warms_waits')
            self.stage = 'waiting'
        elif self.stage == 'waiting' and phase == 'playing':
            for component in player.components: component.move_speed = 0
            for component in camera.components: component.active = False
            ghost.worldPosition = Vector((37.966,-20.5,3.92))
            player.worldPosition = Vector((37.966,-15.955,3.98))
            self.started = now; self.stage = 'aim'
        elif self.stage == 'aim':
            camera.worldOrientation = (ghost.worldPosition + Vector((.20,0,1.25)) - camera.worldPosition).to_track_quat('-Z','Y').to_matrix()
            if now - self.started > .5:
                assert ghost.get('state') == 'FROZEN', ghost.get('state')
                self.record('current_open_frame_and_gaze_freezes')
                ui.camera.send('diagnostic_closed')
                self.started = now; self.stage = 'closed'
        elif self.stage == 'closed':
            camera.worldOrientation = (ghost.worldPosition + Vector((.20,0,1.25)) - camera.worldPosition).to_track_quat('-Z','Y').to_matrix()
            if now - self.started > .4:
                assert not round_ui.eyes_open(self.scene)
                assert ghost.get('state') == 'PURSUIT', ghost.get('state')
                self.record('closed_frame_with_direct_gaze_resumes_pursuit')
                assert round_ui.begin_capture(self.scene)
                self.started = now; self.stage = 'capture'
        elif self.stage == 'capture' and phase == 'failure':
            assert self.process.poll() is None
            ui.activate('retry')
            assert ui.camera.process is self.process
            assert ui.object['round_phase'] == round_ui.WAITING
            self.record('capture_result_retry_keep_process_and_require_frame')
            self.started = now; self.stage = 'retry'
        elif self.stage == 'retry' and phase == 'playing':
            assert not round_ui.eyes_open(self.scene)
            assert self.process.poll() is None
            self.record('fresh_closed_noface_frame_allows_retry')
            ui.activate('menu')
            assert self.process.poll() is not None
            self.record('menu_reaps_process')
            self.record('done')
            bge.logic.endGame()
        if now - self.started > 20:
            raise AssertionError((self.stage, phase, ui.object.get('camera_error')))
