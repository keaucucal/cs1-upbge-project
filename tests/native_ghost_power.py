"""Fixed-position power-room behavior in the real engine; no human-route claim."""
import json
import traceback
import bge
from mathutils import Vector
import escape_runtime
import round_ui


class PowerDiagnostic(bge.types.KX_PythonComponent):
    args = {}

    def start(self, args):
        self.scene = bge.logic.getCurrentScene()
        self.stage = 'start'
        self.records = []
        self.started = self.total_started = bge.logic.getRealTime()

    def record(self, check, **details):
        self.records.append(dict(check=check, **details))
        OUTPUT.write_text(json.dumps(self.records, ensure_ascii=False, indent=2))
        print('GHOST_POWER', check, details, flush=True)

    def action(self, identity, stand=None):
        player = self.scene.objects['player']
        camera = self.scene.objects[round_ui.GAME_CAMERA]
        if stand is not None:
            player.worldPosition = Vector(stand)
            player.worldLinearVelocity = (0, 0, 0)
        room = escape_runtime.get_round().view().scene
        target = next(o for o in self.scene.objects if o.get('escape_target') == identity
                      and o.get('escape_room') == room)
        camera.worldOrientation = (target.worldPosition - camera.worldPosition).to_track_quat('-Z', 'Y').to_matrix()
        end = camera.worldPosition - camera.worldOrientation.col[2] * 2.7
        hit, _, _ = camera.rayCast(end, camera.worldPosition, 2.7, '', 0, 0)
        assert hit is not None and hit.get('escape_target') == identity, (identity, hit)
        return escape_runtime.interact(self.scene, identity)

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
        indicator = scene.objects['Power restored indicator']
        view = escape_runtime.get_round().view()
        if self.stage == 'start' and elapsed > .5:
            ui.activate('crosshair')
            ui.movie.close()
            ui.movie = None
            ui.object[round_ui.PHASE] = round_ui.PLAYING
            ui.sync_phase()
            ghost.worldPosition = Vector((38.5, -20, 3.98))
            player.worldPosition = scene.objects['power_door_outside'].worldPosition
            self.stage, self.started = 'contact', now
        elif self.stage == 'contact' and elapsed > .25:
            assert view.scene == 'delta' and not view.power_unlocked
            assert not indicator.visible
            locked = self.action('power_door')
            assert locked.scene == 'delta' and not locked.power_unlocked and '鑰匙' in locked.message
            self.record('passive_wait_near_door_does_not_enter_and_no_key_explains_gate')
            self.action('office_door', (38, -16, 3.99))
            self.action('key', (121.8, .75, .74))
            self.action('crowbar', (119.15, 4.3, .74))
            self.action('room_return', (118.6, .9, .74))
            entered = self.action('power_door', (42, -16, 3.99))
            assert entered.scene == 'power' and entered.power_unlocked and 'key' in entered.inventory
            self.ghost_position = ghost.worldPosition.copy()
            self.stage, self.started = 'safe', now
        elif self.stage == 'safe' and elapsed > .5:
            assert view.scene == 'power' and view.outcome is None
            assert (ghost.worldPosition - self.ghost_position).length < .001
            assert not arm.isPlayingAction(0)
            assert .69 < player.worldPosition.z < .9
            powered = self.action('power_panel', (158.8, 2.25, .74))
            assert powered.power_on and '實驗室' in powered.objective and 'key' in powered.inventory
            assert indicator.visible
            self.action('power_panel')
            assert indicator.visible
            self.record('key_retained_and_real_panel_powers_indicator_in_safe_room', player_z=player.worldPosition.z)
            # Keep the ghost beside the return point; protection must hold it there.
            ghost.worldPosition = Vector((41.5, -16, 3.98))
            self.ghost_position = ghost.worldPosition.copy()
            self.action('room_return', (158.8, .85, .74))
            self.stage, self.started = 'protected', now
        elif self.stage == 'protected':
            assert view.outcome is None and view.power_on and view.power_unlocked
            assert (ghost.worldPosition - self.ghost_position).length < .001
            assert not arm.isPlayingAction(0)
            if elapsed > .4:
                assert 3.95 < player.worldPosition.z < 4.1
            if elapsed > .8:
                self.record('power_return_keeps_progress_ghost_and_correct_floor', player_z=player.worldPosition.z)
                self.action('power_door')
                assert escape_runtime.get_round().view().power_on and indicator.visible
                self.action('room_return')
                self.stage, self.started = 'repeat_protection', now
        elif self.stage == 'repeat_protection':
            if elapsed < 1.9:
                assert view.outcome is None and (ghost.worldPosition-self.ghost_position).length < .001
            if view.outcome == 'failure':
                assert 1.99 <= elapsed < 2.5, elapsed
                self.record('repeated_power_return_gets_two_seconds_then_capture', elapsed=elapsed)
                self.stage, self.started = 'failure', now
        elif self.stage == 'failure' and ui.object[round_ui.PHASE] == round_ui.FAILURE:
            ui.activate('retry')
            view = escape_runtime.get_round().view()
            assert view.inventory == () and not view.power_on and not view.power_unlocked
            assert not indicator.visible and ui.object[round_ui.PHASE] == round_ui.PLAYING
            ghost.worldPosition = Vector((38.5, -20, 3.98))
            blocked = self.action('power_door', (42, -16, 3.99))
            assert blocked.scene == 'delta' and '鑰匙' in blocked.message
            self.record('capture_retry_resets_power_unlock_inventory_and_indicator')
            self.action('office_door', (38, -16, 3.99))
            self.action('key', (121.8, .75, .74))
            self.action('room_return', (118.6, .9, .74))
            self.action('power_door', (42, -16, 3.99))
            self.action('power_panel', (158.8, 2.25, .74))
            ui.activate('menu')
            view = escape_runtime.get_round().view()
            assert view.inventory == () and not view.power_on and not view.power_unlocked and not indicator.visible
            ui.activate('crosshair')
            assert ui.object[round_ui.PHASE] == round_ui.INTRO
            self.record('powered_partial_round_menu_resets_and_replays_intro')
            ui.movie.close()
            self.record('done')
            bge.logic.endGame()
        if now - self.total_started > 20:
            raise AssertionError(('timed out', self.stage, view))
