"""Native automated entry/gaze diagnostic; fixed poses do not replace human play."""
import json
import traceback
import bge
from mathutils import Vector
import round_ui


class EntryDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.tick = 0
        self.stage = 'title'
        self.records = []
        self.initial = None

    def record(self, check, **details):
        self.records.append(dict(check=check, **details))
        OUTPUT.write_text(json.dumps(self.records, ensure_ascii=False, indent=2))
        print('GHOST_ENTRY', check, details, flush=True)

    def update(self):
        try:
            self.run()
        except Exception:
            self.record('error', traceback=traceback.format_exc())
            bge.logic.endGame()

    def run(self):
        self.tick += 1
        scene = self.scene
        ui = scene.objects['Delta Round UI'].components[0]
        player = scene.objects['player']
        ghost = scene.objects['Ghost']
        camera = scene.objects['player_camera_firstperson']
        now = bge.logic.getRealTime()
        if self.initial is None:
            self.initial = ghost.worldPosition.copy()
            self.started = now
        phase = ui.object['round_phase']
        if self.stage == 'title' and now - self.started > .5:
            assert phase == 'title', phase
            assert (ghost.worldPosition - self.initial).length < .02
            ui.activate('start')
            assert ui.object['round_phase'] == 'title'
            self.record('title_pauses_ghost_and_requires_mode')
            ui.activate('crosshair')
            assert ui.object['round_mode'] == 'crosshair'
            self.stage = 'intro'
        elif self.stage == 'intro':
            if phase == 'intro':
                assert (ghost.worldPosition - self.initial).length < .02
                if SKIP:
                    # Fast diagnostic mode; continuous hold is covered at the input boundary.
                    ui.movie.close()
                    ui.movie = None
                    ui.object['round_phase'] = 'playing'
                    ui.sync_phase()
            elif phase == 'playing':
                self.record('intro_to_playing', skipped=SKIP, seconds=now - self.started)
                for component in player.components:
                    component.move_speed = 0
                for component in camera.components:
                    component.active = False
                player.worldPosition = Vector((37.966, -15.955, 3.98))
                ghost.worldPosition = Vector((37.966, -20.5, 3.92))
                self.stage = 'aim'
                self.aim_ticks = 0
                self.started = now
            else:
                raise AssertionError((phase, ui.intro_error))
        elif self.stage == 'aim':
            self.aim_ticks += 1
            camera.worldOrientation = (ghost.worldPosition + Vector((0, 0, .55)) - camera.worldPosition).to_track_quat('-Z', 'Y').to_matrix()
            if now - self.started > .5 and self.aim_ticks >= 3:
                self.record('gaze_fixture_chest_ray', center_hit=bge.logic.globalDict.get('reticle_target'), player=list(player.worldPosition), ghost=list(ghost.worldPosition), camera=list(camera.worldPosition))
                assert ghost.get('state') == 'FROZEN', (ghost.get('state'), bge.logic.globalDict.get('reticle_target'))
                self.frozen = ghost.worldPosition.copy()
                self.stage = 'frozen'
                self.started = now
        elif self.stage == 'frozen':
            assert (ghost.worldPosition - self.frozen).length < .02
            if now - self.started > .5:
                self.record('direct_gaze_freezes_ghost', position=list(ghost.worldPosition))
                self.stage = 'head'
                self.aim_ticks = 0
                self.started = now
        elif self.stage == 'head':
            self.aim_ticks += 1
            camera.worldOrientation = (ghost.worldPosition + Vector((.20, 0, 1.25)) - camera.worldPosition).to_track_quat('-Z', 'Y').to_matrix()
            if now - self.started > .5 and self.aim_ticks >= 3:
                upper = scene.objects.get('Ghost_Upper_Hitbox')
                self.record('gaze_fixture_head_ray', center_hit=bge.logic.globalDict.get('reticle_target'), upper_hitbox=list(upper.worldPosition) if upper else None, ghost=list(ghost.worldPosition))
                assert ghost.get('state') == 'FROZEN', ghost.get('state')
                camera.worldOrientation = Vector((0, 0, 1)).to_track_quat('-Z', 'Y').to_matrix()
                self.stage = 'pursuit'
                self.started = now
        elif self.stage == 'pursuit' and now - self.started > .5:
            distance = (ghost.worldPosition - self.frozen).length
            assert distance > .15, distance
            self.record('lost_gaze_resumes_pursuit', moved=distance)
            # The source connected navmesh still provides a route across floors.
            path = scene.objects['Navmesh'].findPath(Vector((36, -21.55, 3.26)), Vector((35.1, -19.8, -2.63)))
            assert len(path) >= 2, list(path)
            self.record('connected_cross_floor_navmesh', points=len(path))
            ui.activate('menu')
            self.record('done')
            self.stage = 'done'
            bge.logic.endGame()
        if now - self.started > 70:
            raise AssertionError('native entry timeout')
