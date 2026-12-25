"""Native fixed-pose quest and real ghost navigation checks; no human-route claim."""
import json
import traceback
import bge
from mathutils import Vector
import escape_runtime
import round_ui


class QuestDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'start'
        self.records = []
        self.started = self.total_started = bge.logic.getRealTime()
        self.last_sample = 0

    def record(self, check, **details):
        self.records.append(dict(check=check, **details))
        OUTPUT.write_text(json.dumps(self.records, ensure_ascii=False, indent=2))
        print('GHOST_QUEST', check, details, flush=True)

    def new_game(self):
        ui = self.scene.objects[round_ui.UI_NAME].components[0]
        ui.activate('menu')
        ui.activate('crosshair')
        assert ui.object[round_ui.PHASE] == round_ui.INTRO
        ui.movie.close()
        ui.movie = None
        ui.object[round_ui.PHASE] = round_ui.PLAYING
        ui.sync_phase()
        self.scene.objects['Ghost'].worldPosition = Vector((38.5, -30, 3.98))

    def action(self, identity, stand=None):
        player = self.scene.objects['player']
        camera = self.scene.objects[round_ui.GAME_CAMERA]
        if stand is not None:
            player.worldPosition = Vector(stand)
            player.worldLinearVelocity = (0, 0, 0)
        room = escape_runtime.get_round().view().scene
        candidates = [o for o in self.scene.objects if o.get('escape_target') == identity
                      and o.get('escape_room') == room]
        target = min(candidates, key=lambda o: (o.worldPosition-camera.worldPosition).length)
        camera.worldOrientation = (target.worldPosition-camera.worldPosition).to_track_quat('-Z', 'Y').to_matrix()
        end = camera.worldPosition - camera.worldOrientation.col[2] * 2.7
        hit, _, _ = camera.rayCast(end, camera.worldPosition, 2.7, '', 0, 0)
        assert hit is not None and hit.get('escape_target') == identity, (identity, hit)
        return escape_runtime.interact(self.scene, identity)

    def obtain(self, *items):
        self.action('office_door', (38, -16, 3.99))
        for identity in items:
            self.action(identity, {'key': (121.8, .75, .74), 'crowbar': (119.15, 4.3, .74)}[identity])
        self.action('room_return', (118.6, .9, .74))

    def power(self):
        self.action('power_door', (42, -16, 3.99))
        self.action('power_panel', (158.8, 2.25, .74))
        self.action('room_return', (158.8, .85, .74))

    def update(self):
        try:
            self.run()
        except Exception:
            self.record('error', traceback=traceback.format_exc(), stage=self.stage)
            bge.logic.endGame()

    def run(self):
        scene = self.scene
        now = bge.logic.getRealTime()
        elapsed = now-self.started
        ui = scene.objects[round_ui.UI_NAME].components[0]
        player, ghost = scene.objects['player'], scene.objects['Ghost']
        camera = scene.objects[round_ui.GAME_CAMERA]
        arm = scene.objects['Ghost_Armature']
        view = escape_runtime.get_round().view()
        barrier = scene.objects['Lab entrance barricade']
        inserted = scene.objects['USB inserted in computer']
        usb = next(o for o in scene.objects if o.get('escape_pickup') == 'usb')
        if self.stage == 'start' and elapsed > .5:
            self.new_game()
            for name, origin, end in (
                ('Garage outside passage sealed', (40.3, -24.1, -1.35), (41.1, -24.1, -1.35)),
                ('Basement exterior ramps sealed', (26, -7.2, -.5), (26, -6, -.5)),
            ):
                hit, _, _ = player.rayCast(Vector(end), Vector(origin), 2, '', 0, 0)
                assert hit is not None and hit.name == name, (name, hit)
            self.record('both_exterior_seals_block_native_physics_rays')
            assert self.action('exit', (33, -20, 3.99)).outcome is None
            blocked = self.action('lab_door', (45, -16, 3.99))
            assert blocked.scene == 'delta' and '供電' in blocked.message and '撬棍' in blocked.message
            self.obtain('crowbar')
            blocked = self.action('lab_door', (45, -16, 3.99))
            assert blocked.scene == 'delta' and '供電' in blocked.message and '撬棍' not in blocked.message
            self.new_game()
            self.obtain('key')
            self.power()
            blocked = self.action('lab_door', (45, -16, 3.99))
            assert blocked.scene == 'delta' and '撬棍' in blocked.message and '供電' not in blocked.message
            assert barrier.visible
            self.record('locked_exit_and_all_three_lab_missing_condition_combinations')
            self.obtain('crowbar')
            entered = self.action('lab_door', (45, -16, 3.99))
            assert entered.scene == 'lab' and entered.lab_open and 'crowbar' in entered.inventory
            assert not barrier.visible and not inserted.visible and usb.visible
            self.ghost_position = ghost.worldPosition.copy()
            self.stage, self.started = 'lab_safe', now
        elif self.stage == 'lab_safe' and elapsed > .5:
            assert (ghost.worldPosition-self.ghost_position).length < .001
            assert not arm.isPlayingAction(0) and .69 < player.worldPosition.z < .9
            blocked = self.action('computer', (200.95, 1, .74))
            assert not blocked.exit_unlocked and 'USB' in blocked.message
            held = self.action('usb', (198.3, .8, .74))
            assert held.usb == 'held' and 'usb' in held.inventory and not usb.visible
            ready = self.action('computer', (200.95, 1, .74))
            assert ready.usb == 'inserted' and ready.exit_unlocked and 'usb' not in ready.inventory
            assert inserted.visible and not usb.visible and '出口' in ready.objective
            self.action('computer')
            self.action('room_return', (198.3, .8, .74))
            self.stage, self.started = 'lab_return', now
            self.record('safe_lab_real_usb_and_computer_change_inventory_world_and_objective')
        elif self.stage == 'lab_return' and elapsed > .5:
            assert 3.95 < player.worldPosition.z < 4.1
            returned_z = player.worldPosition.z
            assert escape_runtime.grace_remaining(scene) > 1
            self.action('lab_door')
            assert escape_runtime.get_round().view().usb == 'inserted' and inserted.visible and not usb.visible
            self.action('room_return', (198.3, .8, .74))
            self.action('exit', (33, -20, 3.99))
            assert ui.object[round_ui.PHASE] == round_ui.SUCCESS
            assert not round_ui.finish_round(scene, round_ui.FAILURE)
            self.record('lab_return_retains_socket_and_open_door_designated_exit_locks_success', player_z=returned_z)
            self.new_game()
            view = escape_runtime.get_round().view()
            assert view.usb == 'absent' and not view.inventory and not view.lab_open and not view.exit_unlocked
            assert barrier.visible and not inserted.visible and not usb.visible
            # The absent USB is visible again when re-entering the new round's lab.
            self.obtain('key', 'crowbar')
            self.power()
            self.action('lab_door', (45, -16, 3.99))
            assert usb.visible and not inserted.visible
            self.action('usb', (198.3, .8, .74))
            self.action('computer', (200.95, 1, .74))
            self.action('room_return', (198.3, .8, .74))
            self.stage, self.started = 'exit_capture', now
            self.record('success_menu_new_round_restores_lab_and_usb')
        elif self.stage == 'exit_capture' and escape_runtime.grace_remaining(scene) <= 0:
            player.worldPosition = Vector((33, -20, 3.99))
            ghost.worldPosition = Vector((33.5, -20, 3.99))
            failed = self.action('exit')
            assert failed.outcome == 'failure' and ui.object[round_ui.PHASE] == round_ui.CAPTURE
            self.record('capture_beats_unlocked_designated_exit')
            self.stage, self.started = 'retry', now
        elif self.stage == 'retry' and ui.object[round_ui.PHASE] == round_ui.FAILURE:
            ui.activate('retry')
            view = escape_runtime.get_round().view()
            assert view.usb == 'absent' and not view.inventory and not view.lab_open and not view.exit_unlocked
            assert barrier.visible and not inserted.visible and ui.object[round_ui.PHASE] == round_ui.PLAYING
            self.record('capture_retry_restores_lab_and_usb_and_skips_intro')
            for component in player.components:
                component.move_speed = 0
            for component in camera.components:
                component.active = False
            camera.worldOrientation = Vector((0, 0, 1)).to_track_quat('-Z', 'Y').to_matrix()
            ghost.worldPosition = Vector((35.80, -19.50, 3.92))
            player.worldPosition = Vector((31, -15, -1.90))
            self.stage, self.started = 'descend', now
        elif self.stage in ('descend', 'ascend'):
            if now-self.last_sample > 2:
                self.last_sample = now
                print('GHOST_NAV_POSITION', self.stage, list(ghost.worldPosition), 'phase', ui.object[round_ui.PHASE], flush=True)
            if ui.object[round_ui.PHASE] == round_ui.CAPTURE:
                if self.stage == 'descend':
                    assert ghost.worldPosition.z < -1.5
                    self.record('ghost_descends_stairs_and_pursues_to_basement_capture', seconds=elapsed, position=list(ghost.worldPosition))
                    self.basement_position = ghost.worldPosition.copy()
                    self.stage, self.started = 'up_setup', now
                else:
                    assert ghost.worldPosition.z > 3.5
                    self.record('ghost_ascends_stairs_and_pursues_to_ground_floor_capture', seconds=elapsed, position=list(ghost.worldPosition))
                    self.record('done')
                    bge.logic.endGame()
            elif elapsed > 150:
                raise AssertionError(('cross-floor chase timeout', self.stage, list(ghost.worldPosition), ghost.get('_stair_idx')))
        elif self.stage == 'up_setup' and ui.object[round_ui.PHASE] == round_ui.FAILURE:
            ui.activate('retry')
            ghost.worldPosition = self.basement_position
            ghost.worldLinearVelocity = (0, 0, 0)
            player.worldPosition = Vector((35.8, -19, 3.98))
            camera.worldOrientation = Vector((0, 0, 1)).to_track_quat('-Z', 'Y').to_matrix()
            self.stage, self.started = 'ascend', now
        if now-self.total_started > 350:
            raise AssertionError(('quest diagnostic timeout', self.stage))
