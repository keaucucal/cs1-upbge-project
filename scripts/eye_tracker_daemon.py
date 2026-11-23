# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 獨立背景鏡頭閉眼追蹤 Sidecar (MediaPipe Face Landmarker + UDP)

架構決策參見 docs/adr/0003-sidecar-webcam-eye-tracking-via-udp.md：
- 與 UPBGE 0.50 主行程完全隔離，避免拖慢遊戲幀率或與 OpenGL 衝突，並確保按 Esc 後即時釋放攝影機。
- 使用 MediaPipe Face Landmarker 輸出之 eyeBlinkLeft / eyeBlinkRight (0.0 全開 ~ 1.0 全閉)：
  * 雙眼同時 >= threshold (預設 0.45) 連續 >= 0.10 秒 -> 閉眼 (eyes_open = False)
  * 任一眼睜開 (< threshold) -> 立即恢復睜眼 (eyes_open = True)
  * 連續偵測不到人臉 >= 0.50 秒 -> 視為閉眼 (防遮鏡頭作弊兼防短暫歪頭誤殺)
- UDP 通訊 (127.0.0.1)：
  * 狀態推播至 UPBGE (預設 port 39511)
  * 接收 UPBGE 指令 (預設 port 39512): ping / quit / toggle_preview / set_threshold / pause_heartbeat / resume_heartbeat
- 雙保險自動關閉：收到 quit 指令、父行程 PID 結束、或超過 0.60 秒未收到遊戲 ping（非副空間暫停時），立刻釋放攝影機退出。
"""

import os
import sys
import json
import time
import socket
import argparse
import tempfile

# 避免 matplotlib 在受限環境建立快取資料夾警告並加速啟動
os.environ.setdefault("MPLCONFIGDIR", tempfile.gettempdir())
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")


class EyeState:
    """Interpret real camera samples with continuous closed-eye/no-face durations."""
    def __init__(self, threshold=.45, close_debounce=.10, no_face_grace=.50):
        self.threshold = threshold
        self.close_debounce = close_debounce
        self.no_face_grace = no_face_grace
        self.closed_since = None
        self.no_face_since = None
        self.eyes_open = True

    def sample(self, now, face_detected, left=0., right=0., threshold=None):
        threshold = self.threshold if threshold is None else threshold
        if face_detected:
            self.no_face_since = None
            if left >= threshold and right >= threshold:
                if self.closed_since is None:
                    self.closed_since = now
                if now - self.closed_since >= self.close_debounce:
                    self.eyes_open = False
            else:
                self.closed_since = None
                self.eyes_open = True
        else:
            self.closed_since = None
            if self.no_face_since is None:
                self.no_face_since = now
            if now - self.no_face_since >= self.no_face_grace:
                self.eyes_open = False
        return self.eyes_open


def _is_parent_alive(parent_pid):
    """檢查啟動此 Sidecar 的 UPBGE 父行程是否仍在運作 (Windows 專用快速系統呼叫)。"""
    if not parent_pid or parent_pid <= 0:
        return True
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            SYNCHRONIZE = 0x00100000
            WAIT_OBJECT_0 = 0x00000000
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            k32.WaitForSingleObject.restype = wintypes.DWORD
            k32.CloseHandle.argtypes = (wintypes.HANDLE,)
            k32.CloseHandle.restype = wintypes.BOOL
            handle = k32.OpenProcess(SYNCHRONIZE, False, int(parent_pid))
            if not handle:
                return False
            try:
                res = k32.WaitForSingleObject(handle, 0)
                return res != WAIT_OBJECT_0
            finally:
                k32.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(int(parent_pid), 0)
        return True
    except OSError:
        return False


def _open_webcam(camera_index):
    import cv2
    # Windows 優先使用 DirectShow (CAP_DSHOW) 加速開機與即時釋放；
    # 不強制重設硬體解析度/FPS，避免 USB 鏡頭反覆重啟閃燈與多花 1.6 秒，改由軟體端縮放至 320x240。
    backends = [cv2.CAP_DSHOW, cv2.CAP_ANY] if os.name == "nt" else [cv2.CAP_ANY]
    for backend in backends:
        cap = cv2.VideoCapture(camera_index, backend)
        if cap is not None and cap.isOpened():
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            ok, _ = cap.read()
            if ok:
                return cap
            cap.release()
    return None


def _draw_preview_frame(cv2, frame, face_detected, eyes_open, blink_l, blink_r, threshold):
    disp = cv2.flip(frame, 1)
    disp = cv2.resize(disp, (420, 315))
    if not face_detected:
        color = (0, 165, 255)  # Orange
        label = "NO FACE"
    elif eyes_open:
        color = (60, 220, 80)  # Green
        label = "EYES OPEN (FREEZE ON)"
    else:
        color = (40, 40, 240)  # Red
        label = "EYES CLOSED (GHOST MOVES!)"

    cv2.rectangle(disp, (0, 0), (420, 68), (18, 18, 18), -1)
    cv2.putText(disp, label, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2, cv2.LINE_AA)
    info = f"L:{blink_l:.2f}  R:{blink_r:.2f}  THR:{threshold:.2f}  ([ / ] tune, F9 hide)"
    cv2.putText(disp, info, (10, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (220, 220, 220), 1, cv2.LINE_AA)

    # 左右眼閉合度進度條
    for idx, (tag, val) in enumerate((("L", blink_l), ("R", blink_r))):
        y0 = 278 + idx * 16
        cv2.putText(disp, tag, (10, y0 + 11), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (230, 230, 230), 1)
        cv2.rectangle(disp, (28, y0), (390, y0 + 11), (45, 45, 45), -1)
        bar_w = int(max(0.0, min(1.0, val)) * 362)
        bar_c = (40, 40, 240) if val >= threshold else (60, 220, 80)
        cv2.rectangle(disp, (28, y0), (28 + bar_w, y0 + 11), bar_c, -1)
        thr_x = 28 + int(max(0.0, min(1.0, threshold)) * 362)
        cv2.line(disp, (thr_x, y0 - 2), (thr_x, y0 + 13), (255, 255, 255), 2)
    return disp


def main():
    parser = argparse.ArgumentParser(description="Delta Building Horror Game - Webcam Eye Tracker Daemon")
    parser.add_argument("--session", default="", help="Round connection identity; empty keeps legacy protocol")
    parser.add_argument("--status-port", type=int, default=39511)
    parser.add_argument("--cmd-port", type=int, default=39512)
    parser.add_argument("--parent-pid", type=int, default=0)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--threshold", type=float, default=0.45)
    parser.add_argument("--close-debounce", type=float, default=0.10)
    parser.add_argument("--no-face-grace", type=float, default=0.50)
    parser.add_argument("--heartbeat-timeout", type=float, default=8.0)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--standalone", action="store_true")
    parser.add_argument("--model", type=str, default="")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    model_path = args.model or os.path.join(script_dir, "models", "face_landmarker.task")

    tx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if os.name != "nt":
        rx_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        rx_sock.bind(("127.0.0.1", args.cmd_port))
        rx_sock.setblocking(False)
    except OSError:
        # 若已有舊行程佔用 cmd_port，先試著送 quit 讓舊行程退出後重綁
        bound = False
        try:
            tx_sock.sendto(b'{"cmd":"quit"}', ("127.0.0.1", args.cmd_port))
            for _ in range(5):
                time.sleep(0.1)
                try:
                    rx_sock.bind(("127.0.0.1", args.cmd_port))
                    rx_sock.setblocking(False)
                    bound = True
                    break
                except OSError:
                    pass
        except OSError:
            pass
        if not bound and args.session:
            tx_sock.sendto(json.dumps({'session': args.session, 'seq': 1,
                'status': 'no_camera', 'reason': 'Camera command port already in use'}).encode(),
                ('127.0.0.1', args.status_port))
            tx_sock.close()
            rx_sock.close()
            return

    sequence = 0
    barrier = ""

    def send_status(payload):
        nonlocal sequence
        sequence += 1
        payload.update(session=args.session, seq=sequence, barrier=barrier)
        try:
            tx_sock.sendto(json.dumps(payload).encode("utf-8"), ("127.0.0.1", args.status_port))
        except OSError:
            pass

    try:
        import cv2
    except Exception as e:
        send_status({"status": "no_camera", "reason": f"cv2_import_error:{e}", "eyes_open": True, "ts": time.time()})
        tx_sock.close()
        rx_sock.close()
        return

    if not os.path.exists(model_path):
        send_status({"status": "no_camera", "reason": "missing_model", "eyes_open": True, "ts": time.time()})
        tx_sock.close()
        rx_sock.close()
        return

    # 先嘗試開啟攝影機 (~0.3s)：若無攝影機可立刻回報降級，免浪費時間載入 MediaPipe！
    cap = _open_webcam(args.camera)
    if cap is None:
        for _ in range(3):
            send_status({"status": "no_camera", "reason": "camera_unavailable", "eyes_open": True, "ts": time.time()})
            time.sleep(0.05)
        tx_sock.close()
        rx_sock.close()
        return

    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision
    except Exception as e:
        cap.release()
        send_status({"status": "no_camera", "reason": f"mp_import_error:{e}", "eyes_open": True, "ts": time.time()})
        tx_sock.close()
        rx_sock.close()
        return

    detector = None
    preview_open = bool(args.preview or args.standalone)
    window_created = False
    window_name = "Eye Tracker Preview (F9 hide | [ / ] threshold)"

    try:
        with open(model_path, "rb") as mf:
            model_bytes = mf.read()
        options = mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=model_bytes),
            running_mode=mp_vision.RunningMode.VIDEO,
            output_face_blendshapes=True,
            num_faces=1,
            min_face_detection_confidence=0.45,
            min_face_presence_confidence=0.45,
            min_tracking_confidence=0.45,
        )
        detector = mp_vision.FaceLandmarker.create_from_options(options)

        threshold = max(0.15, min(0.85, float(args.threshold)))
        eyes_open = True
        eye_state = EyeState(threshold, args.close_debounce, args.no_face_grace)
        last_blink_l = 0.0
        last_blink_r = 0.0
        face_detected = False

        start_mono = time.monotonic()
        last_ping_time = start_mono
        received_first_ping = False
        heartbeat_paused = False
        last_ts_ms = 0

        # 立即發送一次 ready 封包解除 UPBGE 暖機等待
        send_status({
            "status": "ready",
            "frame": False,
            "face_detected": False,
            "eyes_open": True,
            "blink_l": 0.0,
            "blink_r": 0.0,
            "threshold": round(threshold, 2),
            "preview": preview_open,
            "ts": time.time(),
        })

        while True:
            now_mono = time.monotonic()

            # 1. 非阻塞讀取來自 UPBGE 的全部控制指令
            quit_requested = False
            while True:
                try:
                    raw, _ = rx_sock.recvfrom(1024)
                except BlockingIOError:
                    break
                except OSError:
                    break
                try:
                    msg = json.loads(raw.decode("utf-8"))
                except Exception:
                    continue
                if not isinstance(msg, dict) or msg.get("session", "") != args.session:
                    continue
                cmd = msg.get("cmd")
                if cmd == "ping":
                    last_ping_time = now_mono
                    received_first_ping = True
                    barrier = str(msg.get("barrier", ""))
                elif cmd == "quit":
                    quit_requested = True
                    break
                elif cmd == "toggle_preview":
                    preview_open = not preview_open
                elif cmd == "set_threshold":
                    delta = float(msg.get("delta", 0.0))
                    threshold = max(0.15, min(0.85, round(threshold + delta, 2)))
                elif cmd == "pause_heartbeat":
                    heartbeat_paused = True
                elif cmd == "resume_heartbeat":
                    heartbeat_paused = False
                    last_ping_time = now_mono

            if quit_requested:
                break

            # 2. 檢查父行程與心跳逾時（按 Esc 或遊戲異常關閉後立刻退出釋放鏡頭）
            if not args.standalone:
                if args.parent_pid > 0 and not _is_parent_alive(args.parent_pid):
                    break
                if not heartbeat_paused:
                    timeout = args.heartbeat_timeout if received_first_ping else 8.0
                    if (now_mono - last_ping_time) > timeout:
                        break

            # 3. 副空間暫停待命時維持極低耗電但不關閉攝影機（回歸主空間零暖機延遲）
            if heartbeat_paused:
                time.sleep(0.05)
                continue

            ok, frame = cap.read()
            if not ok or frame is None:
                time.sleep(0.015)
                continue

            if frame.shape[1] > 320:
                frame = cv2.resize(frame, (320, 240))
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts_ms = max(last_ts_ms + 1, int((now_mono - start_mono) * 1000))
            last_ts_ms = ts_ms

            res = detector.detect_for_video(mp_img, ts_ms)
            if res.face_blendshapes and len(res.face_blendshapes) > 0:
                face_detected = True
                bl = 0.0
                br = 0.0
                for cat in res.face_blendshapes[0]:
                    if cat.category_name == "eyeBlinkLeft":
                        bl = float(cat.score)
                    elif cat.category_name == "eyeBlinkRight":
                        br = float(cat.score)
                last_blink_l, last_blink_r = bl, br

            else:
                face_detected = False
            eyes_open = eye_state.sample(now_mono, face_detected, last_blink_l, last_blink_r, threshold)

            send_status({
                "status": "ready",
                "frame": True,
                "face_detected": face_detected,
                "eyes_open": eyes_open,
                "blink_l": round(last_blink_l, 3),
                "blink_r": round(last_blink_r, 3),
                "threshold": round(threshold, 2),
                "preview": preview_open,
                "ts": time.time(),
            })

            # 4. 選配預覽視窗 (預設隱藏不搶焦點，按 F9 隨時切換)
            if preview_open:
                disp = _draw_preview_frame(cv2, frame, face_detected, eyes_open, last_blink_l, last_blink_r, threshold)
                if not window_created:
                    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
                    cv2.resizeWindow(window_name, 420, 315)
                    window_created = True
                cv2.imshow(window_name, disp)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("["):
                    threshold = max(0.15, round(threshold - 0.05, 2))
                elif key == ord("]"):
                    threshold = min(0.85, round(threshold + 0.05, 2))
                elif key in (27, ord("q")):
                    if args.standalone:
                        break
                    preview_open = False
            elif window_created:
                cv2.destroyAllWindows()
                window_created = False

            # 穩定維持約 30 FPS 節省 CPU 給 UPBGE 遊戲引擎
            time.sleep(0.005)
    finally:
        if detector is not None:
            try:
                detector.close()
            except Exception:
                pass
        try:
            cap.release()
        except Exception:
            pass
        try:
            import cv2
            cv2.destroyAllWindows()
        except Exception:
            pass
        try:
            tx_sock.close()
            rx_sock.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
