"""Explicit UDP camera simulator for native diagnostics; never a webcam pass."""
import argparse
import json
import socket
import time

parser = argparse.ArgumentParser()
parser.add_argument('--session', required=True)
parser.add_argument('--parent-pid')
args = parser.parse_args()
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('127.0.0.1', 39512))
sock.setblocking(False)
barrier, sequence, opened, silent = '', 0, True, False
last_ping = time.monotonic()
try:
    while time.monotonic() - last_ping < 8:
        try:
            packet = json.loads(sock.recvfrom(4096)[0].decode())
        except BlockingIOError:
            packet = {}
        if packet.get('session') == args.session:
            command = packet.get('cmd')
            if command == 'quit': break
            if command == 'ping':
                barrier = packet.get('barrier', '')
                last_ping = time.monotonic()
            if command == 'diagnostic_closed': opened = False
            if command == 'diagnostic_silence': silent = True
        sequence += 1
        if not silent:
            sock.sendto(json.dumps({'session':args.session,'seq':sequence,'barrier':barrier,
                'status':'ready','frame':True,'eyes_open':opened,'face_detected':opened}).encode(), ('127.0.0.1',39511))
        time.sleep(.025)
finally:
    sock.close()
