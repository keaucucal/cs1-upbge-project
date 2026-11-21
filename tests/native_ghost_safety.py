"""Fixed-pose native safety/return diagnostic; does not replace human play."""
import json
import traceback
import bge
from mathutils import Vector
import escape_runtime
import round_ui


class SafetyDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'start'
        self.records = []
        self.started = bge.logic.getRealTime()
        self.total_started = self.started

    def record(self, check, **details):
        self.records.append(dict(check=check, **details))
        OUTPUT.write_text(json.dumps(self.records, ensure_ascii=False, indent=2))
        print('GHOST_SAFETY', check, details, flush=True)

    def action(self, identity, stand=None):
        scene = self.scene
        player = scene.objects['player']
        camera = scene.objects[round_ui.GAME_CAMERA]
        if stand is not None:
            player.worldPosition = Vector(stand)
            player.worldLinearVelocity = (0, 0, 0)
        candidates = [o for o in scene.objects if o.get('escape_target') == identity
                      and o.get('escape_room') == escape_runtime.get_round().view().scene]
        target = candidates[0]
        camera.worldOrientation = (target.worldPosition - camera.worldPosition).to_track_quat('-Z', 'Y').to_matrix()
        end = camera.worldPosition - camera.worldOrientation.col[2] * 2.7
        hit, _, _ = camera.rayCast(end, camera.worldPosition, 2.7, '', 0, 0)
        assert hit is not None and hit.get('escape_target') == identity, (identity, hit)
        return escape_runtime.interact(scene, identity)

    def update(self):
        try:
            self.run()
        except Exception:
            self.record('error', traceback=traceback.format_exc())
            bge.logic.endGame()

    def run(self):
        scene = self.scene
        now = bge.logic.getRealTime()
        elapsed = now - self.started
        ui = scene.objects[round_ui.UI_NAME].components[0]
        player = scene.objects['player']
        ghost = scene.objects['Ghost']
        arm = scene.objects['Ghost_Armature']
        view = escape_runtime.get_round().view()
        if self.stage == 'start' and elapsed > .5:
            ui.activate('crosshair')
            ui.movie.close()
            ui.movie = None
            ui.object[round_ui.PHASE] = round_ui.PLAYING
            ui.sync_phase()
            ghost.worldPosition = Vector((38.5, -20, 3.98))
            player.worldPosition = scene.objects['office_door_outside'].worldPosition
            self.stage, self.started = 'contact', now
        elif self.stage == 'contact' and elapsed > .25:
            assert view.scene == 'delta', view
            self.record('standing_near_entry_does_not_teleport')
            self.action('office_door')
            self.ghost_position = ghost.worldPosition.copy()
            self.stage, self.started = 'safe', now
        elif self.stage == 'safe' and elapsed > .5:
            assert view.scene == 'office' and view.outcome is None, view
            assert (ghost.worldPosition - self.ghost_position).length < .001
            assert not arm.isPlayingAction(0)
            assert .69 < player.worldPosition.z < .9, player.worldPosition[:]
            self.record('office_stops_ghost_and_animation_without_stopping_player', player_z=player.worldPosition.z)
            self.action('crowbar', (119.15, 4.3, .74))
            self.action('key', (121.8, .75, .74))
            assert escape_runtime.get_round().view().inventory == ('key', 'crowbar')
            # A ghost already waiting near the return point stays where it was.
            ghost.worldPosition = Vector((37.5, -16, 3.98))
            self.ghost_position = ghost.worldPosition.copy()
            self.action('room_return', (118.6, .9, .74))
            self.stage, self.started = 'protected', now
        elif self.stage == 'protected':
            assert view.outcome is None, view
            assert (ghost.worldPosition - self.ghost_position).length < .001
            assert not arm.isPlayingAction(0)
            if elapsed > .4:
                assert 3.95 < player.worldPosition.z < 4.1, player.worldPosition[:]
            if elapsed > 1.0:
                self.record('first_return_preserves_items_and_ghost_with_safe_floor_height', player_z=player.worldPosition.z)
                self.action('office_door')
                view = escape_runtime.get_round().view()
                assert not view.available_pickups and view.inventory == ('key', 'crowbar')
                self.action('room_return')
                self.stage, self.started = 'second_protection', now
        elif self.stage == 'second_protection':
            if elapsed < 1.9:
                assert view.outcome is None, view
                assert (ghost.worldPosition - self.ghost_position).length < .001
                assert not arm.isPlayingAction(0)
            if view.outcome == 'failure':
                assert 1.99 <= elapsed < 2.5, elapsed
                self.record('repeated_return_gets_full_two_second_protection_then_capture', elapsed=elapsed)
                self.stage, self.started = 'failure', now
        elif self.stage == 'failure' and ui.object[round_ui.PHASE] == round_ui.FAILURE:
            ui.activate('retry')
            view = escape_runtime.get_round().view()
            assert view.inventory == () and view.scene == 'delta'
            assert set(view.available_pickups) == set()
            assert ui.object[round_ui.PHASE] == round_ui.PLAYING
            ghost.worldPosition = Vector((38.5, -20, 3.98))
            self.action('office_door', (38, -16, 3.99))
            assert set(escape_runtime.get_round().view().available_pickups) == {'key', 'crowbar'}
            self.record('retry_resets_inventory_room_pickups_and_protection')
            self.action('room_return')
            camera = scene.objects[round_ui.GAME_CAMERA]
            camera.worldOrientation = Vector((0, 0, 1)).to_track_quat('-Z', 'Y').to_matrix()
            self.ghost_position = ghost.worldPosition.copy()
            self.stage, self.started = 'resume_chase', now
        elif self.stage == 'resume_chase':
            assert view.outcome is None, view
            if elapsed < 1.9:
                assert (ghost.worldPosition - self.ghost_position).length < .001
            if elapsed > 2.3:
                moved = (ghost.worldPosition - self.ghost_position).length
                assert moved > .2, moved
                assert arm.isPlayingAction(0)
                self.record('protection_ends_and_navigation_animation_resume', moved=moved)
                self.record('done')
                self.stage = 'done'
                bge.logic.endGame()
        if now - self.total_started > 20:
            raise AssertionError('native safety diagnostic timed out')
