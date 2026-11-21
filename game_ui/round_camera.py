"""Round-owned external camera process and nonblocking local UDP connection."""
import atexit
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import uuid


class Camera:
    """A current-session, processed frame is required before gameplay resumes."""
    def __init__(self, script, clock=time.monotonic):
        self.clock = clock
        self.session = uuid.uuid4().hex
        self.barrier = uuid.uuid4().hex
        self.ready = False
        self.eyes_open = False
        self.error = ''
        self.sequence = -1
        self.started = clock()
        self.last_frame = None
        self.last_ping = float('-inf')
        self.process = None
        self.rx = self.tx = None
        self.closed = False
        try:
            script = Path(script)
            root = script.parent.parent
            python = root / '.eye_venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            if not script.is_file() or not python.is_file():
                raise RuntimeError('Camera dependencies missing. Run scripts/install_eye_tracker.cmd on Windows.')
            self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.rx.bind(('127.0.0.1', 39511))
            self.rx.setblocking(False)
            self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            self.process = subprocess.Popen([str(python), str(script), '--session', self.session,
                                             '--parent-pid', str(os.getpid())],
                                            cwd=str(root), stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, **flags)
            self.send('ping')
        except (OSError, RuntimeError) as error:
            self.error = str(error)
            self.close()
        if not self.closed:
            atexit.register(self.close)

    def send(self, command):
        if self.tx is not None:
            try:
                self.tx.sendto(json.dumps({'cmd': command, 'session': self.session,
                                          'barrier': self.barrier}).encode(), ('127.0.0.1', 39512))
            except OSError:
                pass
        self.last_ping = self.clock()

    def require_frame(self):
        """Invalidate queued samples; the daemon must process a frame after this ping."""
        self.barrier = uuid.uuid4().hex
        self.ready = False
        self.started = self.clock()
        self.send('ping')

    def poll(self):
        if self.error or self.closed:
            return
        now = self.clock()
        if now - self.last_ping >= .15:
            self.send('ping')
        while True:
            try:
                raw, _ = self.rx.recvfrom(4096)
            except BlockingIOError:
                break
            except OSError as error:
                self.error = str(error)
                break
            try:
                packet = json.loads(raw.decode())
                if not isinstance(packet, dict) or packet.get('session') != self.session:
                    continue
                seq = packet.get('seq')
                if type(seq) is not int or seq <= self.sequence:
                    continue
                self.sequence = seq
                if packet.get('status') == 'no_camera':
                    self.error = str(packet.get('reason', 'Camera unavailable'))
                    break
                if (packet.get('status') != 'ready' or packet.get('frame') is not True
                        or packet.get('barrier') != self.barrier
                        or type(packet.get('eyes_open')) is not bool):
                    continue
                self.eyes_open = packet['eyes_open']
                self.ready = True
                self.last_frame = now
            except (ValueError, UnicodeError, TypeError):
                continue
        if not self.error and self.process.poll() is not None:
            self.error = 'Camera process stopped'
        if not self.error and self.last_frame is None and now - self.started > 10:
            self.error = 'Camera warmup timed out (10 seconds)'
        if not self.error and self.last_frame is not None and now - self.last_frame > 2:
            self.error = 'Camera connection lost (2 seconds)'
        if self.error:
            self.ready = False

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.ready = False
        self.send('quit')
        if self.process is not None:
            try:
                self.process.wait(timeout=.35)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=.35)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=.35)
        for sock in (self.rx, self.tx):
            if sock is not None:
                sock.close()
        try:
            atexit.unregister(self.close)
        except Exception:
            pass
