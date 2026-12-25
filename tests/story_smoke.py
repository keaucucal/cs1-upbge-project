"""Run with UPBGE artifacts/v15-story.blend -P tests/story_smoke.py. No scene saves."""
import bpy
from pathlib import Path
assert 'character.jump(' not in bpy.data.texts['character_controller_basic.py'].as_string()
def inject(name,*changes):
    text=bpy.data.texts[name+'.py']
    s=text.as_string()
    for old,new in changes:
        assert old in s, old
        s=s.replace(old,new)
    text.from_string(s)
inject('round_ui',('    def update(self):\n        self._update_step()', '''    def update(self):
        self.n = getattr(self, 'n', 0)+1
        if self.n>1200:
            print('TIMEOUT',flush=True)
            bge.logic.endGame()
            return
        try:
            self.simulate()
        except Exception:
            import traceback
            traceback.print_exc()
            bge.logic.endGame()

    def pose(self):
        cam = self.scene.active_camera
        return (self.player.worldPosition.copy(), cam.worldPosition.copy(),
                cam.worldOrientation.col[2].copy(), self.scene.objects['Ghost'].worldPosition.copy())

    def simulate(self):
        phase = self.object[PHASE]
        assert phase != "prologue"
        step = -1
        marker = (phase,step,self.object.get('opening_stage',''))
        if marker != getattr(self,'marker',None):
            self.marker = marker
            self.frames = 0
            print('CHECK',self.n,marker,tuple(self.player.worldPosition),flush=True)
        self.frames += 1
        if phase == OPENING_INTRO and self.frames == 1:
            assert (self.player.worldPosition - self.scene.objects["delta_start"].worldPosition).to_2d().length < .05
            if marker[2] == 'line_0':
                assert not hasattr(self, 'first_sighting')
                self.first_sighting = self.scene.objects['Ghost'].worldPosition.copy()
                distance = (self.first_sighting - self.player.worldPosition).to_2d().length
                print('REVEAL DISTANCE', distance, flush=True)
                assert abs(distance - 28.01) < .1
            if marker[2] == 'line_3':
                ghost = self.scene.objects['Ghost']
                moved = (ghost.worldPosition - self.first_sighting).to_2d().length
                print('TURN DISTANCE', moved, flush=True)
                assert moved > .1
                self.saw_turn = True
        if phase == PLAYING and self.frames == 1 and not getattr(self, 'review_screens', False):
            assert self.saw_turn and not self.player.get("warmup_hold")
            print("DIRECT PLAY PASS", flush=True)
        if getattr(self, 'review_screens', False):
            if phase == FAILURE and self.frames == 6:
                self.activate('retry')
                assert self.object[PHASE] == PLAYING
                assert not escape_runtime.get_round().view().inventory
                self.object[PHASE] = SUCCESS
                self.sync_phase()
            elif phase == SUCCESS and self.frames == 5:
                escape_runtime.get_round().ending = 'exam'
            elif phase == SUCCESS and self.frames == 10:
                self.activate('menu')
                assert self.object[PHASE] == TITLE
                print('RESULTS PASS', flush=True)
                bge.logic.endGame()
                return
            elif phase in (FAILURE, SUCCESS) and self.frames in (3, 8):
                name = 'exam' if self.frames == 8 else phase
                bge.render.makeScreenshot(bge.logic.expandPath('//../test-result-%s.png'%name))
            self._update_step()
            return
        if self.frames==4:
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-%s-%s.png'%(phase,step)))
        if phase == TITLE and self.frames == 5:
            self.activate('difficulty_menu')
        if phase == TITLE and self.frames == 7:
            assert self.pending_level == 2
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-difficulty.png'))
        if phase == TITLE and self.frames == 9:
            self.activate('apply')
            print('DIFFICULTY PASS', self.difficulty_name, self.ghost_speed, flush=True)
        if phase == TITLE and self.frames == 10:
            self.activate('volume_menu')
        if phase == TITLE and self.frames == 12:
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-volume.png'))
        if phase == TITLE and self.frames == 14:
            self.activate('vol_close')
            self.activate('crosshair')
        if phase == PLAYING and self.frames in (2, 25):
            assert self.phone.open and not self.phone.unread
            assert ('系辦' if self.frames == 2 else 'B1') in ''.join(self.phone.lines)
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-phone-%d.png' % self.frames))
        if phase == PLAYING and self.frames == 27:
            assert not self.phone.open
            print('PHONE PASS', flush=True)
        if phase == PLAYING and self.frames == 1:
            self.object['test_gaze'] = True
        if phase == PLAYING and self.frames == 3:
            ghost = self.scene.objects['Ghost']
            assert ghost['state'] == 'FROZEN', ghost['state']
            self.before_blink = ghost.worldPosition.copy()
            self.blink_at = bge.logic.getRealTime()
            self.object['test_blink'] = True
        if phase == PLAYING and self.frames == 4:
            self.object['test_blink'] = False
            assert self.scene.objects['Ghost']['state'] == 'PURSUIT'
        if phase == PLAYING and 4 <= self.frames < 14:
            if self.blink.amount >= .99:
                self.full_blink = True
            elif .15 < self.blink.amount < .85:
                bge.render.makeScreenshot(bge.logic.expandPath('//../test-eyelids.png'))
        if phase == PLAYING and self.frames == 14:
            ghost = self.scene.objects['Ghost']
            elapsed = bge.logic.getRealTime() - self.blink_at
            if ghost['state'] != 'FROZEN' and elapsed < 1.:
                self._update_step()
                self.frames -= 1
                return
            moved = (ghost.worldPosition - self.before_blink).to_2d().length
            print('BLINK DISTANCE', moved, ghost['state'], flush=True)
            assert self.full_blink and elapsed >= .36 and moved > .5 and ghost['state'] == 'FROZEN'
            self.object['test_gaze'] = False
        if phase==PLAYING and self.frames==3:
            assert not self.player.get('guided_back') and not self.player.get('warmup_hold')
            assert self.player.get('stamina') > .9
        if phase==PLAYING and self.frames==14:
            assert self.player.get('_player_sprinting') and self.player.get('stamina') < 1.
            assert self.scene.objects['Ghost'].get('state') in ('FROZEN','PURSUIT')
            print('SPRINT PASS',self.player.get('stamina'),flush=True)
            self.player.worldPosition = self.scene.objects['office_door_outside'].worldPosition
            # Reorient the test player at the door after the lateral sprint.
            from mathutils import Matrix
            self.player.worldOrientation = Matrix.Identity(3)
        if phase==PLAYING and self.frames==16:
            target = next(o for o in self.scene.objects if o.get('escape_target')=='office_door')
            cam = self.scene.active_camera
            cam.worldOrientation = (target.worldPosition-cam.worldPosition).to_track_quat('-Z','Y').to_matrix()
        if phase==PLAYING and self.frames==19:
            assert escape_runtime._prompt == 'E 進入系辦', escape_runtime._prompt
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-door.png'))
        if phase==PLAYING and self.frames==22:
            self.player['test_interact'] = True
        if phase==PLAYING and self.frames==23:
            self.player['test_interact'] = False
            assert escape_runtime.get_round().view().scene=='office',escape_runtime._prompt
            assert not escape_runtime.ghost_activity_allowed(self.scene)
            escape_runtime.interact(self.scene, 'key')
            escape_runtime.interact(self.scene, 'crowbar')
        if phase==PLAYING and self.frames in (26, 27, 28, 29):
            expected = {26:'crowbar', 27:'key', 28:'key', 29:'crowbar'}
            assert escape_runtime.get_round().view().selected_item == expected[self.frames]
            escape_runtime.test_key = {26:bge.events.ONEKEY, 27:bge.events.FIVEKEY,
                                       28:bge.events.TWOKEY}.get(self.frames)
            if self.frames == 29:
                print('HOTBAR PASS', flush=True)
        if phase==PLAYING and self.frames==33:
            assert escape_runtime.get_round().view().selected_item=='crowbar'
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-office.png'))
        if phase == PLAYING and self.frames in (34, 35, 36, 37):
            score = {34: .3, 35: .5, 36: .7, 37: .9}[self.frames]
            self.test_score = score
            assert abs(self.eyelid_amount() - (self.frames - 33) / 4) < .001
            bge.render.makeScreenshot(bge.logic.expandPath('//../test-lids-%d.png' % self.frames))
        if phase == PLAYING and self.frames == 38:
            self.test_score = None
            print('EYELIDS PASS', flush=True)
        if phase == PLAYING and self.frames == 40:
            print('STORY PASS / OFFICE PASS',flush=True)
        if phase == PLAYING and 40 <= self.frames < 56:
            self.preview = (EXAM_PAPER, WAITING, CAMERA_FAULT, 'movie_error')[(self.frames-40)//4]
            if self.frames % 4 == 2:
                bge.render.makeScreenshot(bge.logic.expandPath('//../test-%s.png'%self.preview))
            return
        if phase == PLAYING and self.frames == 56:
            self.preview = None
            self.review_screens = True
            escape_runtime.interact(self.scene, 'room_return')
            ghost = self.scene.objects['Ghost']
            ghost.worldPosition = self.player.worldPosition + self.scene.active_camera.worldOrientation @ __import__('mathutils').Vector((0, 0, -1.3))
            assert begin_capture(self.scene, force=True)
            self.sync_phase()
            return
        self._update_step()'''),('self.movie.update(bge.logic.getRealTime(), keys[bge.events.SPACEKEY].active)','self.movie.update(bge.logic.getRealTime(), True)'),('and left_mouse.activated:', 'and (left_mouse.activated or phase==OPENING_INTRO):'))
inject('round_ui', ('    def draw_screen(self, phase):', '''    def draw_screen(self, phase):
        phase = getattr(self, 'preview', None) or phase
        if phase == 'movie_error':
            self.intro_error = 'test'
            phase = INTRO'''))
inject('round_ui', ('toggle = tab is not None and keys[tab].activated',
    "assert tab in keys; toggle = self.frames in (1, 13, 24, 26)"))
inject('round_ui', ('        return max(measured, self.blink.amount)', '''        if getattr(self, 'test_score', None) is not None:
            measured = round_camera.eyelid_amount(dict(face_detected=True, blink_l=self.test_score, blink_r=self.test_score))
        return max(measured, self.blink.amount)'''))
inject('round_ui', ('simulated = key is not None and bge.logic.keyboard.inputs[key].active',
    "simulated = self.object.get('test_blink', False)"))
inject('ghost_pursuit_controller', ('    frozen = direct and opened', '    frozen = (direct or ui_owner.get("test_gaze", False)) and opened'))
inject('character_controller_basic',('inputs[bge.events.AKEY].values[-1]',"round_ui.is_playing(scene) and 1 <= scene.objects[round_ui.UI_NAME].components[0].frames < 14"))
inject('character_controller_basic',('        has_input =', '''        if round_ui.is_playing(scene):
            sprint_held = True
        has_input ='''))
inject('escape_runtime', ('    slot = _pressed_slot(bge.logic.keyboard.inputs)', '''    from types import SimpleNamespace
    keys = {k: SimpleNamespace(activated=k == globals().get('test_key'))
            for k in bge.logic.keyboard.inputs}
    slot = _pressed_slot(keys)'''))
inject('escape_runtime',('if valid and bge.logic.keyboard.inputs[bge.events.EKEY].activated:',"if valid and scene.objects['player'].get('test_interact'):"))
inject('character_controller_first_person_camera',('self.mouselook()', 'pass'))
exec((Path(__file__).resolve().parents[1]/'scripts/play_tutorial.py').read_text())
