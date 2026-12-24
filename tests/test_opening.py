"""Round behavior exercised with only UPBGE/audio/time boundaries replaced."""
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'game_ui'))


class Input:
    activated = False
    active = False


class Vector:
    def __init__(self, xyz=(0, 0, 0)): self.xyz = tuple(xyz)
    def __getitem__(self, index): return self.xyz[index]
    def copy(self): return Vector(self.xyz)
    def __sub__(self, other): return Vector(tuple(a-b for a,b in zip(self.xyz, other.xyz)))
    def __mul__(self, other): return Vector(tuple(a*other for a in self.xyz))


class GameObject(dict):
    worldPosition = Vector()
    worldOrientation = types.SimpleNamespace(col=[Vector(), Vector(), Vector()])
    localOrientation = Vector()
    lens = 16.5
    def setVisible(self, *args): pass
    def rayCast(self, *args): return (None, None, None)
    def suspendPhysics(self): pass
    def restorePhysics(self): pass


class Objects(dict):
    def __iter__(self): return iter(self.values())


class Player(GameObject):
    suspended = False
    def suspendPhysics(self): self.suspended = True
    def restorePhysics(self): self.suspended = False


class Video:
    status = 2
    range = (0, 42.1)
    size = (1920, 1080)
    valid = True
    def __init__(self, path): self.path = path
    def play(self): self.status = 2; return True
    def stop(self): self.status = 3


class Texture:
    gpuTexture = object()
    def __init__(self, *args): pass
    def refresh(self, *args): pass
    def close(self): pass


class Audio:
    position = 0.0
    status = 1
    def stop(self): self.status = 0


class CameraSocket:
    def __init__(self): self.queue = []; self.closed = False
    def bind(self, address): pass
    def setblocking(self, value): pass
    def sendto(self, data, address): return len(data)
    def recvfrom(self, size):
        if not self.queue: raise BlockingIOError()
        return self.queue.pop(0), ('127.0.0.1', 39512)
    def close(self): self.closed = True


class CameraProcess:
    def __init__(self): self.terminated = False
    def poll(self): return 0 if self.terminated else None
    def wait(self, timeout): self.terminated = True; return 0


class OpeningRound(unittest.TestCase):
    def setUp(self):
        self.clock = 0
        self.player = Player()
        self.owner = GameObject()
        self.ghost = GameObject()
        self.ghost.worldPosition = Vector((20, 0, 0))
        self.scene = types.SimpleNamespace(objects=Objects({'player': self.player,
            'Delta Round UI': self.owner, 'player_camera_firstperson': GameObject(),
            'REAL_Camera_Exterior': GameObject(), 'Delta Intro Surface': GameObject(),
            'Delta Intro Camera': GameObject(),
            'delta_start': GameObject(), 'Ghost': self.ghost}),
            post_draw=[], restart=lambda: None)
        self.keys = {k: Input() for k in ('space', 'enter', 'f6', 'f7', 'escape', 'menu', 'reconnect')}
        self.audio = Audio()
        self.bge = types.SimpleNamespace(
            types=types.SimpleNamespace(KX_PythonComponent=object),
            events=types.SimpleNamespace(SPACEKEY='space', ENTERKEY='enter',
                F6KEY='f6', F7KEY='f7', ESCKEY='escape', LEFTMOUSE='left', MKEY='menu', RKEY='reconnect'),
            logic=types.SimpleNamespace(globalDict={}, getCurrentScene=lambda: self.scene,
                getRealTime=lambda: self.clock, keyboard=types.SimpleNamespace(inputs=self.keys),
                mouse=types.SimpleNamespace(position=(0, 0), inputs={'left': Input()}),
                expandPath=lambda p: str(Path(__file__).resolve().parents[1] / 'assets/opening.mp4')),
            render=types.SimpleNamespace(showMouse=lambda v: None, setMousePosition=lambda *v: None,
                getWindowWidth=lambda: 1280, getWindowHeight=lambda: 720),
            texture=types.SimpleNamespace(VideoFFmpeg=Video, Texture=Texture,
                SOURCE_ERROR=-1, SOURCE_EMPTY=0, SOURCE_STOPPED=3))
        self.modules = patch.dict(sys.modules, {'bge': self.bge,
            'mathutils': types.SimpleNamespace(Euler=lambda xyz: types.SimpleNamespace(to_matrix=lambda: xyz)),
            'aud': types.SimpleNamespace(Device=lambda: types.SimpleNamespace(play=lambda s: self.audio),
                                         Sound=lambda path: object())})
        self.modules.start()
        self.file_exists = patch("pathlib.Path.is_file", return_value=True)
        self.file_exists.start()
        import intro
        import round_ui
        importlib.reload(intro)
        self.ui_module = importlib.reload(round_ui)
        self.ui = self.ui_module.RoundUI()
        self.ui.object = self.owner
        self.ui.start({'Development shortcuts': False})
        self.owner.components = [self.ui]

    def tearDown(self):
        self.ui.close_camera()
        self.file_exists.stop()
        self.modules.stop()

    def camera_boundary(self, count=1):
        import round_camera
        sockets = [CameraSocket() for _ in range(count * 2)]
        processes = [CameraProcess() for _ in range(count)]
        for boundary in (patch.object(round_camera.socket, 'socket', side_effect=sockets),
                         patch.object(round_camera.subprocess, 'Popen', side_effect=processes)):
            boundary.start()
            self.addCleanup(boundary.stop)
        self.ui.activate('camera')
        return sockets, processes

    def click_left(self):
        self.bge.logic.mouse.inputs['left'].activated = True
        self.ui.update()
        self.bge.logic.mouse.inputs['left'].activated = False

    def complete_opening_intro(self, on_tick=None):
        self.assertEqual(self.owner['round_phase'], 'opening_intro')
        self.assertEqual(self.owner['opening_stage'], 'line_0')
        self.assertTrue(self.player.suspended)
        self.clock += 0.25
        if on_tick:
            on_tick()
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'line_1')
        self.assertTrue(self.player.suspended)
        self.clock += 0.25
        if on_tick:
            on_tick()
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'look_away')
        self.assertTrue(self.player.suspended)
        # Clicking during slow look_away turn and 0.4s hold must NOT skip or advance the dialogue
        self.clock += 0.80
        if on_tick:
            on_tick()
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'look_away')
        self.clock += 0.70
        if on_tick:
            on_tick()
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'look_away')
        self.clock += 0.30
        if on_tick:
            on_tick()
        self.ui.update()
        self.assertEqual(self.owner['opening_stage'], 'snap_back')
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'snap_back')
        self.clock += 0.20
        if on_tick:
            on_tick()
        self.ui.update()
        self.assertEqual(self.owner['opening_stage'], 'line_3')
        self.assertTrue(self.player.suspended)
        self.clock += 0.25
        if on_tick:
            on_tick()
        self.click_left()
        self.assertEqual(self.owner['opening_stage'], 'line_4')
        self.assertTrue(self.player.suspended)
        self.clock += 0.25
        if on_tick:
            on_tick()
        self.click_left()

    def tracking_frame(self, receiver, sequence=1, opened=False):
        import json
        camera = self.ui.camera
        receiver.queue.append(json.dumps({'session': camera.session, 'seq': sequence,
            'status': 'ready', 'frame': True, 'barrier': camera.barrier,
            'eyes_open': opened, 'face_detected': opened}).encode())

    def test_room_return_retains_established_camera_two_second_deadline(self):
        import escape_runtime
        sockets, _ = self.camera_boundary()
        self.tracking_frame(sockets[0])
        self.ui.update()
        self.ui.movie.close(); self.ui.movie = None
        self.ui.enter_play(); self.ui.sync_phase()
        for marker in ('office_inside', 'office_door_outside'):
            self.scene.objects[marker] = GameObject()
        escape_runtime.interact(self.scene, 'office_door')
        self.clock = .5
        self.tracking_frame(sockets[0], 2, opened=False)
        self.ui.update()
        self.clock = .75
        escape_runtime.interact(self.scene, 'room_return')
        self.assertEqual(self.owner['round_phase'], 'camera_wait')
        self.clock = 2.5
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_wait')
        self.clock = 2.501
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.assertIn('2 seconds', self.owner['camera_error'])
        self.assertAlmostEqual(escape_runtime.grace_remaining(self.scene), 2)

    def test_camera_expiring_during_ui_sync_does_not_activate_result_buttons(self):
        ticks = []
        self.bge.logic.getRealTime = lambda: ticks.pop(0) if ticks else self.clock
        sockets, _ = self.camera_boundary()
        self.tracking_frame(sockets[0])
        self.ui.update()
        self.ui.movie.close(); self.ui.movie = None
        self.ui.enter_play(); self.ui.sync_phase()
        self.clock = 2.001
        ticks.extend((2, 2.001))
        self.keys['enter'].activated = True
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.assertTrue(self.player.suspended)

    def test_expired_camera_blocks_capture_before_ui_update(self):
        import escape_runtime
        sockets, _ = self.camera_boundary()
        self.tracking_frame(sockets[0])
        self.ui.update()
        self.ui.movie.close(); self.ui.movie = None
        self.ui.enter_play(); self.ui.sync_phase()
        self.clock = 2
        self.assertTrue(self.ui_module.is_playing(self.scene))
        self.clock = 2.001
        self.ghost.worldPosition = Vector((.5, 0, 0))
        # A ghost/control callback can run before the UI component this frame.
        self.assertFalse(escape_runtime.check_capture(self.scene))
        self.assertIsNone(escape_runtime.get_round().view().outcome)
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.assertTrue(self.player.suspended)
        self.assertFalse(self.ui_module.is_playing(self.scene))
        before = escape_runtime.get_round().view()
        self.assertEqual(escape_runtime.interact(self.scene, 'office_door'), before)

    def test_repeated_reconnect_failure_does_not_consume_capture_presentation(self):
        sockets, processes = self.camera_boundary(3)
        self.tracking_frame(sockets[0])
        self.ui.update()
        self.ui.movie.close(); self.ui.movie = None
        self.ui.enter_play(); self.ui.sync_phase()
        self.assertTrue(self.ui_module.begin_capture(self.scene))
        self.clock = .25
        processes[0].terminated = True
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.clock = 20
        processes[1].terminated = True
        self.ui.activate('reconnect')
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.clock = 40
        self.ui.activate('reconnect')
        self.tracking_frame(sockets[4])
        self.ui.update()
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'capture')
        self.clock = 40.94
        self.tracking_frame(sockets[4], 2)
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'capture')
        self.clock = 40.96
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'failure')

    def test_camera_timeout_boundaries_and_healthy_closed_frames(self):
        import escape_runtime
        sockets, _ = self.camera_boundary(2)
        self.clock = 10
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.clock = 10.001
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.assertIn('10 seconds', self.owner['camera_error'])
        self.ui.activate('reconnect')
        self.clock = 11
        self.tracking_frame(sockets[2], opened=False)
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.ui.movie.close(); self.ui.movie = None
        self.ui.enter_play(); self.ui.sync_phase()
        self.assertFalse(self.ui_module.eyes_open(self.scene))
        self.clock = 13
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.clock = 13.001
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.assertIn('2 seconds', self.owner['camera_error'])
        self.assertTrue(self.player.suspended)
        before = escape_runtime.get_round().view()
        self.assertEqual(escape_runtime.interact(self.scene, 'office_door'), before)
        self.assertFalse(self.ui_module.begin_capture(self.scene))

    def test_camera_mode_warms_during_intro_and_waits_for_current_frame(self):
        import round_camera
        with patch.object(round_camera.subprocess, 'Popen', side_effect=OSError('camera unavailable in boundary test')):
            self.ui.activate('camera')
        self.assertEqual(self.owner['round_mode'], 'camera')
        self.assertEqual(self.owner['round_phase'], 'camera_fault')
        self.clock = 43
        self.audio.position = 43
        self.ui.update()
        self.assertNotEqual(self.owner['round_phase'], 'playing')
        self.assertTrue(self.player.suspended)

    def test_camera_frames_keep_device_through_results_retry_and_release_on_menu(self):
        import json
        import round_camera
        class Socket:
            def __init__(self): self.queue = []; self.closed = False
            def bind(self, address): pass
            def setblocking(self, value): pass
            def sendto(self, data, address): return len(data)
            def recvfrom(self, size):
                if not self.queue: raise BlockingIOError()
                return self.queue.pop(0), ('127.0.0.1', 39512)
            def close(self): self.closed = True
        class Process:
            terminated = False
            def poll(self): return None
            def wait(self, timeout): self.terminated = True; return 0
        rx, tx, process = Socket(), Socket(), Process()
        with patch.object(round_camera.socket, 'socket', side_effect=[rx, tx]), patch.object(round_camera.subprocess, 'Popen', return_value=process):
            self.ui.activate('camera')
        camera = self.ui.camera
        def frame(seq, barrier=None, opened=False):
            rx.queue.append(json.dumps({'session':camera.session, 'seq':seq, 'status':'ready',
                'frame':True, 'barrier':barrier or camera.barrier, 'eyes_open':opened}).encode())
        rx.queue.extend([b'not-json', b'[]', json.dumps({'session':'old', 'seq':100, 'status':'ready', 'frame':True, 'barrier':camera.barrier, 'eyes_open':True}).encode(), json.dumps({'session':camera.session,'seq':0,'status':'ready','frame':False,'barrier':camera.barrier,'eyes_open':True}).encode()])
        self.ui.update()
        self.assertFalse(camera.ready)
        frame(1)
        self.clock = .1
        self.ui.update()
        self.assertFalse(self.ui_module.eyes_open(self.scene))
        self.clock = 1
        self.keys['space'].active = True
        self.ui.update()
        self.clock = 1.81
        frame(2)
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'opening_intro')
        seq = [3]
        def keep_alive():
            frame(seq[0])
            seq[0] += 1
        self.complete_opening_intro(on_tick=keep_alive)
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.player.suspended)
        self.assertFalse(process.terminated)
        self.ui_module.finish_round(self.scene, 'failure')
        old_barrier = camera.barrier
        self.ui.activate('retry')
        self.assertEqual(self.owner['round_phase'], 'camera_wait')
        self.assertTrue(self.player.suspended)
        frame(seq[0], old_barrier, True)
        seq[0] += 1
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'camera_wait')
        frame(seq[0], opened=False)
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.ui_module.eyes_open(self.scene))
        self.assertFalse(process.terminated)
        self.ui.activate('menu')
        self.assertTrue(process.terminated)
        self.assertTrue(rx.closed and tx.closed)
        self.assertEqual(self.owner['round_phase'], 'title')

    def test_camera_fault_reconnect_preserves_progress_and_remaining_exit_protection(self):
        import json
        import round_camera
        import escape_runtime
        class Socket:
            def __init__(self): self.queue = []; self.closed = False
            def bind(self, address): pass
            def setblocking(self, value): pass
            def sendto(self, data, address): return len(data)
            def recvfrom(self, size):
                if not self.queue: raise BlockingIOError()
                return self.queue.pop(0), ('127.0.0.1', 39512)
            def close(self): self.closed = True
        class Process:
            terminated = False
            def poll(self): return 0 if self.terminated else None
            def wait(self, timeout): self.terminated = True; return 0
        sockets = [Socket() for _ in range(4)]
        processes = [Process(), Process()]
        with patch.object(round_camera.socket, 'socket', side_effect=sockets), patch.object(round_camera.subprocess, 'Popen', side_effect=processes):
            self.ui.activate('camera')
            camera = self.ui.camera
            def frame(rx, cam, seq=1, barrier=None):
                rx.queue.append(json.dumps({'session':cam.session, 'seq':seq, 'status':'ready',
                    'frame':True, 'barrier':barrier or cam.barrier, 'eyes_open':False}).encode())
            frame(sockets[0], camera)
            self.ui.update()
            self.ui.movie.close(); self.ui.movie = None
            self.ui.enter_play(); self.ui.sync_phase()
            for marker in ('office_inside', 'office_door_outside'):
                self.scene.objects[marker] = GameObject()
            escape_runtime.interact(self.scene, 'office_door')
            escape_runtime.interact(self.scene, 'key')
            escape_runtime.interact(self.scene, 'room_return')
            self.assertEqual(self.owner['round_phase'], 'camera_wait')
            old_barrier = camera.barrier
            self.clock = .2
            frame(sockets[0], camera, 2)
            self.ui.update()
            self.assertEqual(self.owner['round_phase'], 'playing')
            self.clock = .9
            processes[0].terminated = True
            self.ui.update()
            self.assertEqual(self.owner['round_phase'], 'camera_fault')
            self.assertTrue(self.player.suspended)
            remaining = escape_runtime.grace_remaining(self.scene)
            self.assertGreater(remaining, 0)
            player_position = self.player.worldPosition.copy()
            self.clock = 50
            self.ui.activate('reconnect')
            replacement = self.ui.camera
            self.assertTrue(processes[0].terminated)
            self.assertEqual(self.owner['round_phase'], 'camera_wait')
            self.assertEqual(escape_runtime.grace_remaining(self.scene), remaining)
            # A delayed packet from the closed session cannot release the replacement.
            frame(sockets[2], camera, 10, old_barrier)
            self.ui.update()
            self.assertEqual(self.owner['round_phase'], 'camera_wait')
            frame(sockets[2], replacement)
            self.clock = 51
            self.ui.update()
            self.assertEqual(self.owner['round_phase'], 'playing')
            self.assertEqual(escape_runtime.get_round().view().inventory, ('key',))
            self.assertEqual(self.player.worldPosition.xyz, player_position.xyz)
            self.assertAlmostEqual(escape_runtime.grace_remaining(self.scene), remaining)
            self.assertFalse(self.ui_module.eyes_open(self.scene))
            self.ui.activate('menu')
            self.assertTrue(processes[1].terminated)

    def test_start_requires_explicit_mode_choice(self):
        self.ui.activate('start')
        self.assertEqual(self.owner['round_phase'], 'title')
        self.assertTrue(self.player.suspended)
        self.ui.activate('crosshair')
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.assertEqual(self.owner['round_mode'], 'crosshair')

    def test_start_plays_intro_then_completes_once_and_restores_movement(self):
        self.ui.activate('crosshair')
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.assertTrue(self.player.suspended)
        self.clock = 43
        self.audio.position = 43
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'opening_intro')
        self.assertTrue(self.player.suspended)
        self.assertEqual(self.audio.status, 0)
        self.assertEqual(
            self.ui_module.OPENING_LINES,
            (
                '這該不會是，會長？',
                '......他似乎沒有想要對我怎麼樣',
                '話說，台達館怎麼變成這——',
                '剛才他是不是向我走過來了',
                '我得快點離開這裡。不知為何，我總感覺要是被會長抓到就完了。',
            ),
        )
        self.complete_opening_intro()
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.player.suspended)
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'playing')

    def test_typewriter_and_chairman_ui_wording(self):
        from escape_flow import CASH_STATUS_HINT, EscapeRound
        self.assertLessEqual(self.ui_module.DIALOG_TYPEWRITER_DURATION, 0.30)
        for line in self.ui_module.OPENING_LINES:
            self.assertNotIn('鬼', line)
            s0 = self.ui_module.typewriter_text(line, 0.0)
            s1 = self.ui_module.typewriter_text(line, 0.08)
            s2 = self.ui_module.typewriter_text(line, 0.15)
            s_done = self.ui_module.typewriter_text(line, 0.30)
            self.assertTrue(1 <= len(s0) <= len(s1) <= len(s2) <= len(line))
            self.assertLess(len(s0), len(line))
            self.assertEqual(s_done, line)
        self.assertEqual(self.ui_module.typewriter_text('', 0.1), '')

        self.ui_module.enter_negotiation_dialog(self.scene)
        self.assertEqual(self.owner['dialog_speaker'], '會長')
        self.assertNotIn('鬼', CASH_STATUS_HINT)
        self.assertIn('會長', CASH_STATUS_HINT)
        game = EscapeRound()
        game.interact('cash')
        self.assertTrue(game.complete_negotiation())
        self.assertNotIn('鬼', game.view().message)
        self.assertIn('會長', game.view().message)

    def test_space_requires_continuous_hold_and_then_restores_controls(self):
        self.ui.activate('crosshair')
        self.keys['space'].active = True
        self.ui.update()
        self.clock = 0.5
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.keys['space'].active = False
        self.ui.update()
        self.clock = 1.0
        self.keys['space'].active = True
        self.ui.update()
        self.clock = 1.5
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.clock = 1.9
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'opening_intro')
        self.assertTrue(self.player.suspended)
        self.assertEqual(self.audio.status, 0)
        self.complete_opening_intro()
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.player.suspended)

    def test_retry_skips_intro_but_menu_restart_replays_it(self):
        self.bge.logic.globalDict['delta_round_ui_retry'] = True
        self.ui.start({'Development shortcuts': False})
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.player.suspended)
        self.ui.start({'Development shortcuts': False})
        self.assertEqual(self.owner['round_phase'], 'title')
        self.ui.activate('crosshair')
        self.assertEqual(self.owner['round_phase'], 'intro')

    def play_without_intro(self):
        self.bge.logic.globalDict['delta_round_ui_retry'] = True
        self.ui.start({'Development shortcuts': False})

    def complete_escape(self):
        import escape_runtime
        game = escape_runtime.get_round()
        for target in ('office_door', 'key', 'crowbar', 'room_return',
                       'power_door', 'fuse', 'power_panel', 'room_return', 'lab_door',
                       'usb', 'room_return', 'exit'):
            game.interact(target)
        return game

    def test_partial_progress_menu_restart_resets_round_and_replays_opening(self):
        import escape_runtime
        self.play_without_intro()
        game = escape_runtime.get_round()
        game.interact('office_door')
        game.interact('key')
        self.scene.restart = lambda: self.ui.start({'Development shortcuts': False})
        self.keys['menu'].activated = True
        self.ui.update()
        self.assertEqual(escape_runtime.get_round().view().inventory, ())
        self.assertFalse(escape_runtime.get_round().view().power_on)
        self.assertEqual(self.owner['round_phase'], 'title')
        self.ui.activate('crosshair')
        self.assertEqual(self.owner['round_phase'], 'intro')

    def test_escape_success_menu_restart_resets_every_completed_task(self):
        import escape_runtime
        self.play_without_intro()
        game = self.complete_escape()
        self.assertEqual(game.view().outcome, 'success')
        self.assertTrue(self.ui_module.finish_round(self.scene, 'success'))
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'success')
        self.assertTrue(self.player.suspended)
        self.ui.activate('menu')
        self.ui.start({'Development shortcuts': False})
        view = escape_runtime.get_round().view()
        self.assertEqual((view.inventory, view.usb, view.power_on, view.power_unlocked,
                          view.lab_open, view.exit_unlocked, view.outcome),
                         ((), 'plugged', False, False, False, False, None))
        self.ui.activate('crosshair')
        self.assertEqual(self.owner['round_phase'], 'intro')

    def test_failure_retry_resets_every_task_and_skips_opening(self):
        import escape_runtime
        self.play_without_intro()
        game = self.complete_escape_without_exit()
        self.assertTrue(self.ui_module.finish_round(self.scene, 'failure'))
        self.ui.update()
        self.assertTrue(self.player.suspended)
        self.ui.activate('retry')
        view = escape_runtime.get_round().view()
        self.assertEqual((view.inventory, view.usb, view.power_on, view.power_unlocked,
                          view.lab_open, view.exit_unlocked, view.outcome),
                         ((), 'plugged', False, False, False, False, None))
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertFalse(self.player.suspended)

    def complete_escape_without_exit(self):
        import escape_runtime
        game = escape_runtime.get_round()
        for target in ('office_door', 'key', 'crowbar', 'room_return',
                       'power_door', 'fuse', 'power_panel', 'room_return', 'lab_door',
                       'usb', 'room_return'):
            game.interact(target)
        return game

    def test_escape_exit_fades_plays_outro_and_allows_hold_space_skip_to_success(self):
        import escape_runtime
        self.play_without_intro()
        self.complete_escape_without_exit()
        self.clock = 10.0
        view = escape_runtime.interact(self.scene, 'exit')
        self.assertEqual(view.outcome, 'success')
        self.assertEqual(self.owner['round_phase'], 'escape_fade')
        self.assertTrue(self.player.suspended)
        self.assertFalse(escape_runtime.ghost_activity_allowed(self.scene))
        # Mid-fade still fading
        self.clock = 10.6
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'escape_fade')
        # Fade completes at 1.2s -> starts outro movie
        self.clock = 11.21
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'outro')
        self.assertIsNotNone(self.ui.movie)
        # Hold SPACE for 0.8s skips escape animation to success menu
        self.keys['space'].active = True
        self.clock = 11.3
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'outro')
        self.clock = 12.15
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'success')
        self.assertIsNone(self.ui.movie)

    def test_capture_precedes_room_or_exit_interaction_and_locks_failure_immediately(self):
        import escape_runtime
        self.play_without_intro()
        self.complete_escape_without_exit()
        self.ghost.worldPosition = Vector((.5, 0, 0))
        for target in ('exit', 'office_door'):
            view = escape_runtime.interact(self.scene, target)
            self.assertEqual((view.outcome, view.scene), ('failure', 'delta'))
        self.assertEqual(self.owner['round_phase'], 'capture')
        self.assertTrue(self.player.suspended)
        self.assertFalse(self.ui_module.finish_round(self.scene, 'success'))
        self.clock = 1.19
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'capture')
        self.clock = 1.21
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'failure')

    def test_wall_or_vertical_separation_prevents_capture(self):
        import escape_runtime
        self.play_without_intro()
        self.ghost.worldPosition = Vector((.5, 0, 1.66))
        escape_runtime.interact(self.scene, 'exit')
        self.assertIsNone(escape_runtime.get_round().view().outcome)
        self.ghost.worldPosition = Vector((.5, 0, 0))
        wall = GameObject()
        self.player.rayCast = lambda *args: (wall, None, None)
        escape_runtime.interact(self.scene, 'exit')
        self.assertIsNone(escape_runtime.get_round().view().outcome)

    def test_in_place_retry_restores_ghost_camera_and_all_progress(self):
        import escape_runtime
        self.play_without_intro()
        self.complete_escape_without_exit()
        self.ghost.worldPosition = Vector((.5, 0, 0))
        self.ghost['state'] = 'FROZEN'
        self.ghost['_stair_path_index'] = 8
        camera = self.scene.objects['player_camera_firstperson']
        camera.lens = 23.5
        escape_runtime.interact(self.scene, 'office_door')
        self.clock = 1.25
        self.ui.update()
        self.ui.activate('retry')
        self.assertEqual(self.owner['round_phase'], 'playing')
        self.assertEqual(tuple(self.ghost.worldPosition.xyz), (20, 0, 0))
        self.assertEqual(camera.lens, 16.5)
        self.assertFalse(self.player.suspended)
        self.assertEqual(escape_runtime.get_round().view().inventory, ())
        self.assertFalse(escape_runtime.get_round().view().exit_unlocked)
        self.assertNotIn('_stair_path_index', self.ghost)

    def test_office_remains_safe_and_every_return_protects_for_two_seconds(self):
        import escape_runtime
        self.play_without_intro()
        for marker in ('office_inside', 'office_door_outside'):
            self.scene.objects[marker] = GameObject()
        escape_runtime.interact(self.scene, 'office_door')
        self.ghost.worldPosition = Vector((.5, 0, 0))
        self.clock = 8
        view = escape_runtime.interact(self.scene, 'crowbar')
        self.assertEqual(view.inventory, ('crowbar',))
        view = escape_runtime.interact(self.scene, 'key')
        self.assertEqual(view.inventory, ('key', 'crowbar'))
        self.assertIsNone(view.outcome)
        escape_runtime.interact(self.scene, 'room_return')
        self.clock = 9.999
        view = escape_runtime.interact(self.scene, 'exit')
        self.assertIsNone(view.outcome)
        self.assertFalse(self.player.suspended)
        # Re-enter during protection, retain both items, and earn a new interval.
        escape_runtime.interact(self.scene, 'office_door')
        self.clock = 10
        escape_runtime.interact(self.scene, 'room_return')
        self.clock = 11.999
        self.assertIsNone(escape_runtime.interact(self.scene, 'exit').outcome)
        self.clock = 12
        self.assertEqual(escape_runtime.interact(self.scene, 'exit').outcome, 'failure')
        self.clock = 13.25
        self.ui.update()
        self.ui.activate('retry')
        self.assertEqual(escape_runtime.get_round().view().inventory, ())
        # A new round has no leftover protection after the ghost approaches.
        self.ghost.worldPosition = Vector((.5, 0, 0))
        self.assertEqual(escape_runtime.interact(self.scene, 'office_door').outcome, 'failure')

    def test_missing_movie_is_visible_error_and_never_silently_starts_play(self):
        self.file_exists.stop()
        self.bge.logic.expandPath = lambda p: '/missing/opening.mp4'
        self.ui.activate('crosshair')
        self.assertIn('Opening movie missing', self.ui.intro_error)
        self.clock = 100
        self.ui.update()
        self.assertEqual(self.owner['round_phase'], 'intro')
        self.assertTrue(self.player.suspended)

    def test_title_volume_menu_adjusts_and_persists_volume(self):
        self.assertFalse(self.ui.volume_menu_open)
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.7, places=2)
        self.ui.activate('volume_menu')
        self.assertTrue(self.ui.volume_menu_open)
        self.ui.activate('vol_down')
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.6, places=2)
        self.ui.activate('vol_down')
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.5, places=2)
        self.ui.activate('vol_up')
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.6, places=2)
        self.ui.activate('vol_mute')
        self.assertTrue(self.ui.audio.muted)
        self.assertEqual(self.ui.audio.effective_volume, 0.0)
        self.ui.activate('vol_mute')
        self.assertFalse(self.ui.audio.muted)
        # Drag slider to midpoint -> 50%
        sx, _sy, sw, _sh = self.ui_module.VOLUME_SLIDER_RECT
        self.ui._set_volume_from_canvas_x(sx + sw * 0.5)
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.5, places=2)
        self.ui.activate('vol_close')
        self.assertFalse(self.ui.volume_menu_open)
        # Persists across round restart
        self.ui.start({'Development shortcuts': False})
        self.assertAlmostEqual(self.ui.audio.master_volume, 0.5, places=2)

    def test_opening_bilingual_subtitles(self):
        cues = self.ui_module.INTRO_SUBTITLES_EN
        self.assertEqual(len(cues), 9)
        prev_end = -1.0
        for start, end, text in cues:
            self.assertLess(start, end)
            self.assertLessEqual(prev_end, start)
            self.assertTrue(text.strip())
            prev_end = end

        expected_hits = (
            (0.0, "Already 10 PM"),
            (8.0, "so late"),
            (9.0, "came back for my laptop"),
            (11.0, "association fee"),
            (15.0, "nearly broke"),
            (21.0, "short on cash"),
            (25.0, "not going to pay"),
            (28.0, "really sorry"),
            (36.0, "WHY DIDN'T YOU"),
        )
        for ts, needle in expected_hits:
            self.assertIn(needle, self.ui_module.intro_subtitle_at(ts))
        for gap_ts in (5.5, 13.6, 19.5, 32.0, 40.0):
            self.assertEqual(self.ui_module.intro_subtitle_at(gap_ts), '')

        # Movie timestamp tracking
        self.ui.activate('crosshair')
        self.assertIsNotNone(self.ui.movie)
        self.assertEqual(self.ui.movie.timestamp, 0.0)
        self.audio.position = 1.5
        self.clock = 1.5
        self.ui.movie.update(self.clock, False)
        self.assertAlmostEqual(self.ui.movie.timestamp, 1.5, places=3)

        # OPENING_LINES_EN checks
        en_lines = self.ui_module.OPENING_LINES_EN
        self.assertEqual(len(en_lines), len(self.ui_module.OPENING_LINES))
        for en_line in en_lines:
            self.assertTrue(en_line.strip())
            self.assertNotIn('Ghost', en_line)
            self.assertEqual(self.ui_module.typewriter_text(en_line, 0.30), en_line)

        # Verify INTRO rendering positions (skip top-right, EN subtitle pill below y=687)
        rects = []
        centered = []
        fake_blf = types.SimpleNamespace(
            size=lambda font, sz: None,
            dimensions=lambda font, txt: (len(txt) * 8.0, 16.0),
        )
        with patch.dict(sys.modules, {'blf': fake_blf}), \
             patch.object(self.ui, 'rectangle', side_effect=lambda r, c: rects.append((r, c))), \
             patch.object(self.ui, '_draw_centered_text', side_effect=lambda *a, **k: centered.append((a, k))), \
             patch.object(self.ui, '_ui_font', return_value=0):
            self.ui.draw_screen(self.ui_module.INTRO)

        skip_calls = [c for c in centered if c[0][0] == 'Hold SPACE to skip']
        self.assertEqual(len(skip_calls), 1)
        self.assertLess(skip_calls[0][0][2], 100)
        self.assertGreater(skip_calls[0][0][1], 900)

        sub_rects = [r for r, _c in rects if 687 < r[1] < 720]
        self.assertEqual(len(sub_rects), 1)
        self.assertTrue(any('Already 10 PM' in c[0][0] for c in centered))

        # Verify OPENING_INTRO passes both Chinese primary and English secondary lines
        dialog_calls = []
        stage_to_idx = (
            ('line_0', 0),
            ('line_1', 1),
            ('look_away', 2),
            ('snap_back', 2),
            ('line_3', 3),
            ('line_4', 4),
        )
        self.owner['dialog_line_started'] = 0.0
        with patch.object(self.ui, '_draw_dialog_box', side_effect=lambda *a, **k: dialog_calls.append((a, k))):
            for stage, idx in stage_to_idx:
                self.owner['opening_stage'] = stage
                self.ui.draw_screen(self.ui_module.OPENING_INTRO)
                args, kwargs = dialog_calls[-1]
                self.assertEqual(args[0], '你 / You')
                self.assertEqual(args[1], self.ui_module.OPENING_LINES[idx])
                self.assertEqual(kwargs.get('subtitle_en'), en_lines[idx])

        # Verify bilingual speaker helper and all remaining dialog boxes
        self.assertEqual(self.ui_module.bilingual_speaker('你'), '你 / You')
        self.assertEqual(self.ui_module.bilingual_speaker('會長'), '會長 / Chairman')

        self.ui_module.enter_negotiation_dialog(self.scene)
        self.assertEqual(self.owner['dialog_speaker'], '會長')
        self.assertEqual(len(self.owner['dialog_lines']), 2)
        self.assertEqual(len(self.owner['dialog_lines_en']), 2)
        for en_line in self.owner['dialog_lines_en']:
            self.assertEqual(self.ui_module.typewriter_text(en_line, 0.30), en_line)
        with patch.object(self.ui, '_draw_dialog_box', side_effect=lambda *a, **k: dialog_calls.append((a, k))):
            for idx in (0, 1):
                self.owner['dialog_index'] = idx
                self.ui.draw_screen(self.ui_module.DIALOG)
                args, kwargs = dialog_calls[-1]
                self.assertEqual(args[0], '會長')
                self.assertEqual(args[1], self.ui_module.NEGOTIATION_LINES[idx])
                self.assertEqual(kwargs.get('subtitle_en'), self.ui_module.NEGOTIATION_LINES_EN[idx])

        self.ui_module.enter_safe_wrong_dialog(self.scene)
        self.assertEqual(len(self.owner['dialog_lines']), 1)
        self.assertEqual(len(self.owner['dialog_lines_en']), 1)
        with patch.object(self.ui, '_draw_dialog_box', side_effect=lambda *a, **k: dialog_calls.append((a, k))):
            self.ui.draw_screen(self.ui_module.DIALOG)
            args, kwargs = dialog_calls[-1]
            self.assertEqual(args[0], '你')
            self.assertEqual(args[1], self.ui_module.SAFE_WRONG_LINES[0])
            self.assertEqual(kwargs.get('subtitle_en'), self.ui_module.SAFE_WRONG_LINES_EN[0])

        self.owner['exam_wrong_started'] = self.clock
        with patch.object(self.ui, '_draw_dialog_box', side_effect=lambda *a, **k: dialog_calls.append((a, k))):
            self.ui.draw_screen(self.ui_module.EXAM_WRONG)
            args, kwargs = dialog_calls[-1]
            self.assertEqual(args[0], '你')
            self.assertEqual(args[1], self.ui_module.EXAM_WRONG_LINE)
            self.assertEqual(kwargs.get('subtitle_en'), self.ui_module.EXAM_WRONG_LINE_EN)


if __name__ == '__main__': unittest.main()
