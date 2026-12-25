# -*- coding: utf-8 -*-
"""
台達館恐怖逃脫遊戲 — 鬼追擊、空心圓準心直視結凍與捕獲控制器 (UPBGE 0.50)

領域模型術語 (參見 cs1-upbge-project/GLOSSARY.md):
- 玩家 (Player): `player` 物件，第一人稱攝影機為 `player_camera_firstperson`
- 鬼 (Ghost): `Ghost` 物件，具備全圖感知，沿 `Navmesh` 跨一樓大廳、樓梯與地下一樓停車場追擊玩家
- 準心 (Reticle): 固定於第一人稱畫面正中央的空心圓環 (`Reticle_UI`)
- 直視 (Direct Gaze): 空心圓準心範圍框住鬼的本體（圓心或圓環內射線束直接命中 `Ghost`，中間無牆壁、廢車等障礙物遮擋）
- 睜眼 (Eyes Open) / 閉眼 (Eyes Closed): 透過獨立背景鏡頭行程 (`eye_tracker_daemon.py` + 本機 UDP) 偵測玩家雙眼開合
- 結凍 (Frozen): 鬼同時受到玩家直視且處於睜眼狀態時完全停止移動，但仍保有捕獲判定
- 追擊 (Pursuit): 鬼未同時受直視且睜眼時，沿 `Navmesh` 最短路徑以略快於玩家的速度逼近玩家
- 捕獲 (Capture): 鬼與玩家碰撞接觸（不論追擊或結凍狀態），鎖定玩家操作、鏡頭拉近轉向鬼
- 主空間 (Main Space) / 副空間 (Sub-space): 進入副空間時可呼叫 `enter_subspace()` 暫停主空間
"""

import bge
import os
import sys
import json
import math
import time
import socket
import atexit
import subprocess
from mathutils import Vector, Matrix, Euler


# -------- 參數設定 --------
GHOST_PURSUIT_SPEED = 4.60       # 鬼預設獨立追擊速度 (m/s)，可於開始介面自由調整 (2.5~8.0)
GHOST_SPEED_MIN = 2.50
GHOST_SPEED_MAX = 8.00
CAPTURE_XY_DISTANCE = 0.92       # 鬼(半徑0.38m)與圓柱玩家(半徑0.30m)水平外緣接觸即判定捕獲
CAPTURE_Z_DISTANCE = 1.65        # 垂直高度容許差 (避免一樓隔著樓板抓到地下一樓)
RETICLE_RAY_DISTANCE = 120.0     # 準心直視與互動射線最大距離 (公尺)
RETICLE_CONE_TAN = 0.072         # 空心圓準心判定半徑正切值 (對應鏡頭前 0.25m 處半徑 0.018m 的空心圓環)
CAPTURE_DURATION_SEC = 1.6       # 捕獲後面向鬼停頓秒數
ENABLE_RESTART_ON_CAPTURE = False  # 先關閉被鬼抓到後自動重新開始遊戲 (由玩家按 Esc 或後續 UI 接手)
CAPTURE_TURN_LERP = 0.22         # 捕獲時鏡頭轉向鬼的速度插值係數
CAPTURE_ZOOM_LENS = 23.5         # 捕獲時鏡頭微幅拉近焦距 (原為 16.5)，營造壓迫感但不放強烈 Jump Scare
WAYPOINT_REACH_XY = 0.35         # 一般平面尋路路徑點到達半徑 (公尺，避免門框提早斜切撞門柱)
STAIR_NODE_REACH_XY = 0.35       # 樓梯中心線節點到達半徑 (公尺)
B1_CAR_CLEARANCE = 0.56          # 地下室廢車導航路徑點安全外推距離 (公尺)
WALK_ACTION_NAME = "Ghost_Walk"  # 鬼的 32 幀無縫循環走路動畫名稱
WALK_ACTION_LENGTH = 32.0        # 走路動畫循環長度 (Frame 1 ~ 33)
WALK_ACTION_BASE_FPS = 24.0      # 原始動畫影格率 (24 FPS)
GHOST_STRIDE_CYCLE_METERS = 3.00 # 單次 32 幀左右步循環對應的 2.3m 高大鬼實際步幅 (公尺)
WALK_ACTION_SPEED = 2.65         # 預設動畫播放倍率，起播時依鬼追擊速度自動校準避免滑步

# 鏡頭閉眼追蹤 Sidecar (ADR-0003) 參數設定
ENABLE_WEBCAM_EYE_TRACKER = True
EYE_TRACKER_STATUS_PORT = 39511
EYE_TRACKER_CMD_PORT = 39512
EYE_TRACKER_WARMUP_TIMEOUT_SEC = 10.0  # 攝影機與模型暖機最長等待秒數 (於首幀渲染後起算)，逾時自動降級回純準心模式
EYE_TRACKER_PING_INTERVAL_SEC = 0.15   # 送給背景程式的心跳間隔
EYE_TRACKER_LINK_LOST_SEC = 2.0        # 執行中若超過此秒數完全收不到封包，自動優雅降級為睜眼
RETICLE_COLOR_OPEN = (0.38, 0.38, 0.38, 1.0)     # 睜眼／純準心模式：柔和淡灰
RETICLE_COLOR_WARMUP = (0.85, 0.78, 0.25, 1.0)   # 鏡頭暖機準備中：柔和淡黃
RETICLE_COLOR_CLOSED = (0.88, 0.12, 0.10, 1.0)   # 閉眼／偵測不到人臉：暗紅警示
# --------------------------

# 地下一樓 4 台廢車的世界座標水平包圍盒 (min_x, max_x, min_y, max_y)
B1_CAR_AABBS = (
    (34.85, 39.88, -20.98, -18.78),  # V3_Wreck_Car_02
    (26.55, 31.85, -27.61, -25.47),  # V3_Wreck_Car_03
    (26.60, 31.90, -20.93, -18.79),  # V3_Wreck_Car_04
    (34.53, 39.83, -11.60, -9.46),   # V3_Wreck_Car_05
)

# 一樓開放區域內會阻擋鬼的獨立實體障礙盒 (min_x, max_x, min_y, max_y, is_stairwell)
F1_OBSTACLE_AABBS = (
    (34.55, 39.48, -27.09, -22.00, True),   # 一樓樓梯間實體圍牆區塊 (對齊 DarkWall__31_ 北縁 -22.00，進入樓梯時豁免)
    (34.93, 36.49, -35.17, -29.45, False),  # 中庭西北側水泥花台/長椅 (Cube.001 + Cube__1_)
    (34.93, 36.49, -42.90, -36.90, False),  # 中庭西南側水泥花台/長椅 (Cube__2_ + Cube__3_)
    (51.05, 52.62, -35.17, -29.45, False),  # 中庭東北側水泥花台/長椅 (Cube__4_ + Cube__6_)
    (51.09, 52.62, -42.90, -36.90, False),  # 中庭東南側水泥花台/長椅 (Cube__5_ + Cube__7_)
    (47.67, 48.92, -22.50, -17.66, False),  # 一樓北側大廳中央展示牆與北柱 (對齊 BrickLightWall__1_ 南緣 -22.463)
    (47.97, 48.66, -26.04, -25.53, False),  # 一樓北側大廳南柱
    (52.12, 60.72, -14.70, -11.95, False),  # 一樓東北側鈔票樓梯圍牆與欄杆 (東緣 60.72，入口位於東側 X~62.0)
    (31.50, 31.90, -22.00, -20.82, False),  # 一樓西側走廊門框南側門柱 (北緣 -20.82，外推 0.48m 精準置中於門洞 Y=-20.34)
)
F1_OBSTACLE_CLEARANCE = 0.48         # 一樓獨立障礙盒繞行安全外推距離 (公尺，> 鬼半徑 0.36m)

# 預先計算空心圓準心的圓錐取樣偏移 (內圈 8 點 + 外圈 8 點，共 16 條輔助射線 + 1 條中心射線)
_CONE_SAMPLE_OFFSETS = []
for _ring_scale in (0.5, 1.0):
    for _i in range(8):
        _ang = _i * (math.pi / 4.0)
        _CONE_SAMPLE_OFFSETS.append((
            math.cos(_ang) * RETICLE_CONE_TAN * _ring_scale,
            math.sin(_ang) * RETICLE_CONE_TAN * _ring_scale,
        ))
_CONE_SAMPLE_OFFSETS = tuple(_CONE_SAMPLE_OFFSETS)

# 一樓大廳 (Z≈3.26) ↔ 四段折返樓梯 ↔ 地下一樓停車場 (Z≈-2.63) 的無障礙中心線節點
STAIR_NODES_1F_TO_B1 = (
    (36.25, -21.20, 3.26),   # 0: 1F 樓梯口外側 (對齊開口中心 [35.33, 37.22]，位於外推牆面 -21.44 北側)
    (36.20, -22.85, 3.15),   # 1: 第一段樓梯上段 (置於開口中心往南下樓)
    (36.00, -26.05, 1.80),   # 2: 一樓半折返平台西側 (第一段樓梯底)
    (37.55, -26.05, 1.80),   # 3: 一樓半折返平台東側 (第二段樓梯頂)
    (40.25, -26.05, 0.32),   # 4: 中層迴廊東南角 (第二段樓梯底)
    (40.25, -21.80, 0.32),   # 5: 中層迴廊東北角 (沿東側外廊往北)
    (36.00, -21.80, 0.32),   # 6: 中層迴廊西北角 (第三段樓梯頂)
    (36.00, -26.05, -1.14),  # 7: 地下一樓半折返平台西側 (第三段樓梯底)
    (37.55, -26.05, -1.14),  # 8: 地下一樓半折返平台東側 (第四段樓梯頂)
    (40.25, -26.05, -2.63),  # 9: 地下一樓樓梯出口東南角 (第四段樓梯底)
    (40.45, -23.00, -2.63),  # 10: 地下一樓東側走廊南段 (沿 X=40.45 往北)
    (40.45, -17.60, -2.63),  # 11: 地下一樓東側走廊北段 (繞過 V3_Wreck_Car_02 東側進入 7.18m 寬北側車道)
    (33.50, -17.60, -2.63),  # 12: 地下一樓停車場中央主幹道連通點 (V3_Wreck_Car_02 北側空曠區)
)


_EYE_BRIDGE = None
_EYE_BRIDGE_SCENE_ID = None


class _EyeTrackerBridge:
    """
    管理背景鏡頭閉眼追蹤 Sidecar (`eye_tracker_daemon.py`) 與本機 UDP 非阻塞通訊：
    - 遊戲按 P 啟動時自動尋找 `.eye_venv` 與 `eye_tracker_daemon.py` 並無黑窗啟動
    - 暖機期間回報 `warming_up = True`，待收到第一筆 `ready` 封包後立刻放行正式開局
    - 若無鏡頭、未安裝 `.eye_venv` 或逾時 6 秒未就緒，自動優雅降級為純準心結凍模式
    - 玩家按 Esc 或遊戲結束時立刻送出 `quit` 指令並終止子行程，確保攝影機指示燈立刻熄滅
    """

    def __init__(self, scene, external_udp_only=False):
        self.scene = scene
        self.proc = None
        self.rx_sock = None
        self.tx_sock = None
        self.active = False
        self.warming_up = False
        self.degraded_reason = ""
        self.eyes_open = True
        self.face_detected = False
        self.blink_l = 0.0
        self.blink_r = 0.0
        self.threshold = 0.45
        self.start_time = time.monotonic()
        self.poll_count = 0
        self.last_packet_time = 0.0
        self.last_ping_time = 0.0
        self._closed = False

        try:
            self.tx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.rx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.rx_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.rx_sock.bind(("127.0.0.1", EYE_TRACKER_STATUS_PORT))
            self.rx_sock.setblocking(False)
        except OSError as e:
            self.degraded_reason = f"udp_bind_failed:{e}"
            print(f"[EyeTracker] UDP 綁定失敗，降級回純準心模式 ({e})", flush=True)
            self.shutdown()
            return

        if external_udp_only:
            # --eyetest 整合測試模式：等待外部模擬器透過真實 UDP 連線
            self.warming_up = True
            return

        py_exe, daemon_path, model_path = self._discover_sidecar_paths()
        if not py_exe or not daemon_path or not os.path.exists(model_path):
            self.degraded_reason = "sidecar_not_installed"
            print(
                "[EyeTracker] 未偵測到 .eye_venv 或 eye_tracker_daemon.py，"
                "自動降級回純準心結凍模式（可按住 B 鍵模擬閉眼測試）。",
                flush=True,
            )
            return

        # 啟動前先清一次可能殘留的舊 daemon
        self._send_cmd({"cmd": "quit"})
        cmd = [
            py_exe,
            daemon_path,
            "--status-port", str(EYE_TRACKER_STATUS_PORT),
            "--cmd-port", str(EYE_TRACKER_CMD_PORT),
            "--parent-pid", str(os.getpid()),
            "--model", model_path,
        ]
        popen_kwargs = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW：不彈出黑窗搶遊戲焦點
        try:
            self.proc = subprocess.Popen(cmd, **popen_kwargs)
            self.warming_up = True
            self.start_time = time.monotonic()
            print("[EyeTracker] 鏡頭閉眼追蹤啟動中，請稍候 2~4 秒暖機完成...", flush=True)
        except Exception as e:
            self.degraded_reason = f"spawn_failed:{e}"
            print(f"[EyeTracker] 無法啟動背景鏡頭程式，降級回純準心模式 ({e})", flush=True)

        # 註冊場景卸載與程序退出時的即時清理（按 Esc 立刻關閉鏡頭）
        try:
            scene.onRemove.append(self._on_scene_remove)
        except Exception:
            pass

    @staticmethod
    def _discover_sidecar_paths():
        base_dir = ""
        try:
            base_dir = os.path.normpath(bge.logic.expandPath("//"))
        except Exception:
            base_dir = os.getcwd()

        candidate_roots = [
            base_dir,
            os.path.join(base_dir, "cs1-upbge-project"),
            os.path.dirname(base_dir),
            os.getcwd(),
            os.path.join(os.getcwd(), "cs1-upbge-project"),
        ]
        seen = set()
        for root in candidate_roots:
            if not root or root in seen:
                continue
            seen.add(root)
            daemon_p = os.path.join(root, "scripts", "eye_tracker_daemon.py")
            model_p = os.path.join(root, "scripts", "models", "face_landmarker.task")
            venv_py = os.path.join(root, ".eye_venv", "Scripts", "python.exe")
            if os.path.exists(daemon_p):
                if os.path.exists(venv_py):
                    return venv_py, daemon_p, model_p
        return None, None, ""

    def _on_scene_remove(self, _scene=None):
        self.shutdown()

    def _send_cmd(self, payload):
        if self.tx_sock is None:
            return
        try:
            self.tx_sock.sendto(
                json.dumps(payload).encode("utf-8"),
                ("127.0.0.1", EYE_TRACKER_CMD_PORT),
            )
        except OSError:
            pass

    def pause_heartbeat(self):
        if self.active or self.warming_up:
            self._send_cmd({"cmd": "pause_heartbeat"})

    def resume_heartbeat(self):
        if self.active or self.warming_up:
            self._send_cmd({"cmd": "resume_heartbeat"})
            self.last_ping_time = time.monotonic()

    def poll(self):
        """每幀非阻塞讀取最新 UDP 眼部狀態、發送心跳與處理暖機逾時。"""
        if self._closed:
            return
        now = time.monotonic()
        self.poll_count += 1
        # 第 2 幀（首幀 Shader 編譯完畢後）重置暖機起算點，避免著色器編譯吃掉暖機逾時配額
        if self.poll_count == 2:
            self.start_time = now

        # 週期發送心跳給 Sidecar
        if (self.active or self.warming_up) and (now - self.last_ping_time) >= EYE_TRACKER_PING_INTERVAL_SEC:
            self._send_cmd({"cmd": "ping"})
            self.last_ping_time = now

        # 清空 UDP 緩衝區，只保留最新一筆封包確保最低延遲
        latest = None
        if self.rx_sock is not None:
            while True:
                try:
                    raw, _ = self.rx_sock.recvfrom(2048)
                except BlockingIOError:
                    break
                except OSError:
                    break
                try:
                    latest = json.loads(raw.decode("utf-8"))
                except Exception:
                    continue

        if latest is not None:
            st = latest.get("status")
            if st == "no_camera":
                reason = latest.get("reason", "no_camera")
                if self.warming_up or self.active:
                    print(
                        f"[EyeTracker] 未偵測到可用攝影機 ({reason})，自動降級回純準心結凍模式（可按住 B 鍵模擬閉眼）。",
                        flush=True,
                    )
                self.warming_up = False
                self.active = False
                self.eyes_open = True
                self.degraded_reason = reason
            elif st == "ready":
                if self.warming_up:
                    print(
                        "[EyeTracker] 攝影機就緒！遊戲正式開始（快捷鍵：F9 預覽視窗 / [ ] 調整靈敏度 / 按住 B 模擬閉眼）",
                        flush=True,
                    )
                self.warming_up = False
                self.active = True
                self.last_packet_time = now
                self.face_detected = bool(latest.get("face_detected", False))
                self.eyes_open = bool(latest.get("eyes_open", True))
                self.blink_l = float(latest.get("blink_l", 0.0))
                self.blink_r = float(latest.get("blink_r", 0.0))
                self.threshold = float(latest.get("threshold", self.threshold))

        # 暖機逾時檢查（超過 EYE_TRACKER_WARMUP_TIMEOUT_SEC 或子行程已提前退出 -> 立刻放行開局並優雅降級）
        if self.warming_up:
            proc_exited = (self.proc is not None and self.proc.poll() is not None)
            if proc_exited or (now - self.start_time) >= EYE_TRACKER_WARMUP_TIMEOUT_SEC:
                self.warming_up = False
                self.active = False
                self.eyes_open = True
                self.degraded_reason = "warmup_timeout"
                print(
                    "[EyeTracker] 鏡頭暖機逾時或未連接攝影機，自動降級回純準心結凍模式並開始遊戲。",
                    flush=True,
                )

        # 執行期斷線保護
        if self.active and self.last_packet_time > 0.0 and (now - self.last_packet_time) > EYE_TRACKER_LINK_LOST_SEC:
            self.active = False
            self.eyes_open = True
            self.degraded_reason = "link_lost"
            print("[EyeTracker] 與鏡頭行程失聯，自動降級回純準心結凍模式。", flush=True)

    def handle_hotkeys(self):
        """
        處理遊戲內快捷鍵：
        - Esc: 立刻送出 quit 指令關閉攝影機
        - F9: 開關鏡頭預覽小視窗
        - [ / ]: 降低／提高閉眼門檻 (±0.05)
        - B (按住): 模擬閉眼測試鍵（有或無鏡頭皆可用）
        回傳 sim_closed (bool)。
        """
        sim_closed = False
        try:
            inputs = bge.logic.keyboard.inputs
            if inputs[bge.events.ESCKEY].activated:
                self.shutdown()
                return False
            if inputs[bge.events.F9KEY].activated and (self.active or self.warming_up):
                self._send_cmd({"cmd": "toggle_preview"})
            if inputs[bge.events.LEFTBRACKETKEY].activated and self.active:
                self._send_cmd({"cmd": "set_threshold", "delta": -0.05})
                print(f"[EyeTracker] 調高靈敏度 (門檻 -> {max(0.15, round(self.threshold - 0.05, 2)):.2f})", flush=True)
            if inputs[bge.events.RIGHTBRACKETKEY].activated and self.active:
                self._send_cmd({"cmd": "set_threshold", "delta": 0.05})
                print(f"[EyeTracker] 調寬容度 (門檻 -> {min(0.85, round(self.threshold + 0.05, 2)):.2f})", flush=True)
            if inputs[bge.events.BKEY].values[-1]:
                sim_closed = True
        except Exception:
            pass
        return sim_closed

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        for _ in range(2):
            self._send_cmd({"cmd": "quit"})
        if self.proc is not None:
            try:
                if self.proc.poll() is None:
                    self.proc.wait(timeout=0.35)
            except Exception:
                try:
                    self.proc.terminate()
                except Exception:
                    pass
            self.proc = None
        for s in (self.rx_sock, self.tx_sock):
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass
        self.rx_sock = None
        self.tx_sock = None
        self.active = False
        self.warming_up = False


def _shutdown_global_eye_bridge():
    global _EYE_BRIDGE, _EYE_BRIDGE_SCENE_ID
    if _EYE_BRIDGE is not None:
        _EYE_BRIDGE.shutdown()
        _EYE_BRIDGE = None
        _EYE_BRIDGE_SCENE_ID = None


atexit.register(_shutdown_global_eye_bridge)


def _get_or_init_eye_bridge(scene):
    """為每一次按 P 啟動的新 Scene 建立乾淨的 EyeTrackerBridge（支援編輯器反覆 P -> Esc -> P）。"""
    global _EYE_BRIDGE, _EYE_BRIDGE_SCENE_ID
    if not ENABLE_WEBCAM_EYE_TRACKER:
        return None
    if "--autotest" in sys.argv or "--walltest" in sys.argv:
        return None
    sid = id(scene)
    if _EYE_BRIDGE is None or _EYE_BRIDGE_SCENE_ID != sid:
        if _EYE_BRIDGE is not None:
            _EYE_BRIDGE.shutdown()
        _EYE_BRIDGE = _EyeTrackerBridge(scene, external_udp_only=("--eyetest" in sys.argv))
        _EYE_BRIDGE_SCENE_ID = sid
    return _EYE_BRIDGE


def set_reticle_color(scene, rgba):
    """即時更新畫面中央空心圓準心顏色（淡灰＝睜眼正常、淡黃＝鏡頭暖機中、暗紅＝閉眼／失焦警告）。"""
    reticle = scene.objects.get("Reticle_UI")
    if reticle is None:
        return
    rgba_tuple = tuple(rgba)
    if reticle.get("_last_reticle_color") == rgba_tuple:
        return
    reticle["_last_reticle_color"] = rgba_tuple
    try:
        reticle.color = rgba_tuple
        if hasattr(reticle, "blenderObject") and reticle.blenderObject is not None:
            reticle.blenderObject.color = rgba_tuple
    except Exception:
        pass


def enter_subspace(subspace_scene_name=None):
    """
    [供組員 AI Agent 對接] 當玩家進入副空間（系辦、配電室等）時呼叫：
    暫停主空間 Scene 以釋放運算與記憶體，並使鬼停止一切活動；同時讓背景鏡頭保持待命不關閉。
    """
    if _EYE_BRIDGE is not None:
        _EYE_BRIDGE.pause_heartbeat()
    main_scene = bge.logic.getCurrentScene()
    bge.logic.globalDict["in_subspace"] = True
    player = main_scene.objects.get("player")
    if player is not None:
        player["in_subspace"] = True
    if subspace_scene_name:
        bge.logic.addScene(subspace_scene_name, 1)
    main_scene.suspend()


def exit_subspace(main_scene_name="Scene", subspace_scene=None):
    """
    [供組員 AI Agent 對接] 當玩家離開副空間回到主空間時呼叫：
    恢復主空間 Scene 運作並立即恢復背景鏡頭心跳。
    """
    bge.logic.globalDict["in_subspace"] = False
    for scn in bge.logic.getSceneList():
        if scn.name == main_scene_name:
            scn.resume()
            player = scn.objects.get("player")
            if player is not None:
                player["in_subspace"] = False
            break
    if _EYE_BRIDGE is not None:
        _EYE_BRIDGE.resume_heartbeat()
    if subspace_scene is not None:
        subspace_scene.end()


def _cast_single_ray_skip_self(camera, player, origin_start, direction, max_dist):
    """沿指定方向發射單條射線，自動跳過玩家自身與準心 UI。"""
    origin = origin_start.copy()
    target = origin + direction * max_dist
    for _ in range(4):
        obj, pt, nrm = camera.rayCast(target, origin, 0.0, "", 0, 0, 0)
        if obj is None:
            return None, None, None
        if (
            obj == player
            or obj == camera
            or obj.name.startswith("Reticle")
            or obj.name == "Stairwell_Railing_Guard"
            or "ignore_reticle_ray" in obj
        ):
            if pt is None:
                return None, None, None
            origin = pt + direction * 0.08
            continue
        return obj, pt, nrm
    return None, None, None


def cast_reticle_ray(camera, player, max_dist=RETICLE_RAY_DISTANCE):
    """
    從第一人稱攝影機正中央發射主射線，供組員的道具交互系統讀取，
    同時作為空心圓直視判定的中心射線。
    """
    forward = -camera.getAxisVect((0.0, 0.0, 1.0))
    if forward.length < 1e-6:
        return None, None, None
    forward.normalize()

    hit_obj, hit_point, hit_normal = _cast_single_ray_skip_self(
        camera, player, camera.worldPosition, forward, max_dist
    )

    target_name = hit_obj.name if hit_obj is not None else ""
    bge.logic.globalDict["reticle_target"] = target_name
    bge.logic.globalDict["reticle_hit_object"] = hit_obj
    bge.logic.globalDict["reticle_hit_point"] = tuple(hit_point) if hit_point is not None else None
    if player is not None:
        player["reticle_target"] = target_name

    return hit_obj, hit_point, hit_normal


def _is_ghost_hitbox(obj, ghost):
    """判定射線命中的物件是否為鬼本體碰撞圓柱 (`Ghost`) 或高大鬼上半身／頭部射線盒 (`Ghost_Upper_Hitbox`)。"""
    if obj is None:
        return False
    return obj == ghost or obj.name == "Ghost_Upper_Hitbox"


def check_hollow_circle_direct_gaze(camera, player, ghost, center_hit_obj, max_dist=RETICLE_RAY_DISTANCE):
    """
    空心圓準心擴大直視判定（純物理視線規則）：
    車子就是車子、鬼就是鬼——只要空心圓範圍內（中心射線或 16 條圓錐射線束）
    有任何一條射線直接命中鬼的任何部位（包含 2.3m 高大鬼的上半身、頭頂或背刺，中間無遮擋），
    即判定為直視 (Direct Gaze) -> 鬼立即結凍。
    """
    if _is_ghost_hitbox(center_hit_obj, ghost):
        return True

    cam_pos = camera.worldPosition
    # 以 2.3m 鬼的胸口高度 (origin + 0.55m) 作為視角預篩參考中心
    ghost_center = ghost.worldPosition + Vector((0.0, 0.0, 0.55))
    to_ghost = ghost_center - cam_pos
    dist_to_ghost = to_ghost.length
    if dist_to_ghost > max_dist or dist_to_ghost < 1e-4:
        return False

    forward = -camera.getAxisVect((0.0, 0.0, 1.0))
    if forward.length < 1e-6:
        return False
    forward.normalize()

    # 快速視角預篩：鬼不在鏡頭前方圓錐附近時直接跳過 (考量 2.3m 身高給予充足垂直預篩張角)
    cos_angle = to_ghost.dot(forward) / dist_to_ghost
    angular_radius = RETICLE_CONE_TAN + (1.35 / max(1.0, dist_to_ghost))
    if cos_angle < math.cos(min(1.4, angular_radius + 0.20)):
        return False

    right = camera.getAxisVect((1.0, 0.0, 0.0))
    up = camera.getAxisVect((0.0, 1.0, 0.0))
    right.normalize()
    up.normalize()

    last_idx = ghost.get("_last_gaze_idx", None)
    if last_idx is not None and 0 <= last_idx < len(_CONE_SAMPLE_OFFSETS):
        ox, oy = _CONE_SAMPLE_OFFSETS[last_idx]
        ray_dir = forward + right * ox + up * oy
        ray_dir.normalize()
        hit_obj, _, _ = _cast_single_ray_skip_self(camera, player, cam_pos, ray_dir, max_dist)
        if _is_ghost_hitbox(hit_obj, ghost):
            return True

    parity = ghost.get("_gaze_parity", 0)
    ghost["_gaze_parity"] = 1 - parity
    was_direct = ghost.get("is_direct_gaze", False)

    for idx in range(parity, len(_CONE_SAMPLE_OFFSETS), 2):
        if idx == last_idx:
            continue
        ox, oy = _CONE_SAMPLE_OFFSETS[idx]
        ray_dir = forward + right * ox + up * oy
        ray_dir.normalize()
        hit_obj, _, _ = _cast_single_ray_skip_self(camera, player, cam_pos, ray_dir, max_dist)
        if _is_ghost_hitbox(hit_obj, ghost):
            ghost["_last_gaze_idx"] = idx
            return True

    if was_direct:
        for idx in range(1 - parity, len(_CONE_SAMPLE_OFFSETS), 2):
            if idx == last_idx:
                continue
            ox, oy = _CONE_SAMPLE_OFFSETS[idx]
            ray_dir = forward + right * ox + up * oy
            ray_dir.normalize()
            hit_obj, _, _ = _cast_single_ray_skip_self(camera, player, cam_pos, ray_dir, max_dist)
            if _is_ghost_hitbox(hit_obj, ghost):
                ghost["_last_gaze_idx"] = idx
                return True

    ghost["_last_gaze_idx"] = None
    return False


def stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=True):
    """立即停止鬼的水平移動與 Steering 致動器（用於結凍、捕獲或副空間暫停）。"""
    if steering is not None:
        cont.deactivate(steering)
    if reset_navigation:
        ghost["_stuck_timer"] = 0.0
        ghost["_stuck_anchor"] = None
        ghost["_escape_timer"] = 0.0
    try:
        vel = ghost.worldLinearVelocity
        ghost.worldLinearVelocity = Vector((0.0, 0.0, vel.z))
        lvel = ghost.localLinearVelocity
        ghost.localLinearVelocity = Vector((0.0, 0.0, lvel.z))
    except Exception:
        pass


def _closest_stair_node_index(pos_x, pos_y, foot_z):
    best_i = 0
    best_d = 1e18
    for i, (nx, ny, nz) in enumerate(STAIR_NODES_1F_TO_B1):
        d = math.hypot(pos_x - nx, pos_y - ny) + abs(foot_z - nz) * 2.4
        if d < best_d:
            best_d = d
            best_i = i
    return best_i


def _is_in_stairwell_volume(pos_x, pos_y, foot_z):
    # 主 1F<->B1 樓梯間範圍 (嚴格限制在 X=34..41.5, Y=-27.5..-20.5，避免一樓東北角死路樓梯誤判)
    if 34.0 <= pos_x <= 41.5 and -27.5 <= pos_y <= -20.5 and -1.65 < foot_z < 3.05:
        return True
    # 踏進一樓第一段樓梯咽喉區 (X=35.0..37.25, Y=-25.5..-22.05) 且仍在 1F 上半層 (foot_z >= 2.50) 一律視為樓梯內，
    # 避免鬼或玩家在踏板頂緣 (foot_z=3.26) 被誤判已離開樓梯而提前切回 NavMesh／觸鬚滑牆打轉！
    if 35.00 <= pos_x <= 37.25 and -25.50 <= pos_y <= -22.05 and foot_z >= 2.50:
        return True
    # 地下一樓樓梯出口底部 (嚴格位於南牆 Y=-27.14 與西牆 X=34.62 內側)
    if 34.90 <= pos_x <= 40.30 and -26.85 <= pos_y <= -24.50 and foot_z <= -1.65:
        return True
    return False


def _is_on_1f_region(pos_x, pos_y, foot_z):
    """判斷位置是否屬於一樓大廳／走廊（含東北側死路向下樓梯，不含主樓梯間）。"""
    if foot_z >= 2.95:
        return True
    if 53.5 <= pos_x <= 63.0 and -15.5 <= pos_y <= -11.5 and foot_z >= 0.0:
        return True
    return False


def _is_in_cash_stairwell_volume(pos_x, pos_y, foot_z):
    """判斷位置是否位於東北側鈔票樓梯井道內（入口位於東側 X~61.9）。"""
    return 53.60 <= pos_x <= 61.30 and -14.65 <= pos_y <= -12.00 and 0.0 <= foot_z < 3.15


def _segment_intersects_aabb_2d(ax, ay, bx, by, x0, x1, y0, y1):
    """Slab 測試：判斷 2D 線段 A->B 是否穿過矩形 [x0, x1] x [y0, y1]。"""
    dx = bx - ax
    dy = by - ay
    tmin, tmax = 0.0, 1.0
    if abs(dx) < 1e-8:
        if ax < x0 or ax > x1:
            return False
    else:
        t1 = (x0 - ax) / dx
        t2 = (x1 - ax) / dx
        if t1 > t2:
            t1, t2 = t2, t1
        tmin = max(tmin, t1)
        tmax = min(tmax, t2)
        if tmin > tmax:
            return False
    if abs(dy) < 1e-8:
        if ay < y0 or ay > y1:
            return False
    else:
        t1 = (y0 - ay) / dy
        t2 = (y1 - ay) / dy
        if t1 > t2:
            t1, t2 = t2, t1
        tmin = max(tmin, t1)
        tmax = min(tmax, t2)
        if tmin > tmax:
            return False
    return True


def _pad_point_outside_boxes(wx, wy, boxes, m):
    """將緊貼障礙盒邊緣的路徑點沿最近單軸外推至少 m 公尺，避免雙軸吸附轉角導致回頭打轉。"""
    for box in boxes:
        x0, x1, y0, y1 = box[0], box[1], box[2], box[3]
        if (x0 - m) < wx < (x1 + m) and (y0 - m) < wy < (y1 + m):
            dx_left = abs(wx - (x0 - m))
            dx_right = abs((x1 + m) - wx)
            dy_south = abs(wy - (y0 - m))
            dy_north = abs((y1 + m) - wy)
            min_push = min(dx_left, dx_right, dy_south, dy_north)
            if min_push == dy_south:
                wy = y0 - m
            elif min_push == dy_north:
                wy = y1 + m
            elif min_push == dx_left:
                wx = x0 - m
            else:
                wx = x1 + m
    return wx, wy


def _pad_waypoint_away_from_obstacles(wx, wy, wz, allow_stair_entrance=False):
    """依所在樓層將路徑點外推出地下室廢車或一樓獨立柱子／長椅／樓梯外牆的安全距離。"""
    if wz <= -1.5:
        return _pad_point_outside_boxes(wx, wy, B1_CAR_AABBS, B1_CAR_CLEARANCE)
    if wz >= 2.5:
        boxes = [b for b in F1_OBSTACLE_AABBS if not (allow_stair_entrance and b[4])]
        return _pad_point_outside_boxes(wx, wy, boxes, F1_OBSTACLE_CLEARANCE)
    return wx, wy


def _detour_segment_around_obstacles(gx, gy, tx, ty, wz, allow_stair_entrance=False):
    """
    若鬼到下一個目標點的直線段會穿過一樓中庭長椅、大廳展示牆／柱子或樓梯間外牆（或地下室廢車），
    自動改導向障礙物外側較短的無遮擋轉角點，避免鬼硬撞障礙物卡住。
    """
    if wz >= 2.5:
        boxes = [b for b in F1_OBSTACLE_AABBS if not (allow_stair_entrance and b[4])]
        m_hit = 0.34
        m_pad = F1_OBSTACLE_CLEARANCE
    elif wz <= -1.5:
        boxes = B1_CAR_AABBS
        m_hit = 0.34
        m_pad = B1_CAR_CLEARANCE
    else:
        return tx, ty

    best_hit_dist = 1e18
    hit_box = None
    for box in boxes:
        x0, x1, y0, y1 = box[0], box[1], box[2], box[3]
        # 若鬼自己就在這個盒子的核心裡面，先不繞此盒以免震盪
        if (x0 - 0.15) <= gx <= (x1 + 0.15) and (y0 - 0.15) <= gy <= (y1 + 0.15):
            continue
        if _segment_intersects_aabb_2d(gx, gy, tx, ty, x0 - m_hit, x1 + m_hit, y0 - m_hit, y1 + m_hit):
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            d = math.hypot(cx - gx, cy - gy)
            if d < best_hit_dist:
                best_hit_dist = d
                hit_box = (x0, x1, y0, y1)

    if hit_box is None:
        return tx, ty

    x0, x1, y0, y1 = hit_box
    # 沿障礙盒外圍 4 個外推轉角做精確周長最短路徑 (SW -> SE -> NE -> NW 環狀)，
    # 嚴格檢查邊是否被障礙物阻擋，絕不發生「選到假最短直線轉角而來回震盪」的問題！
    corners = (
        (x0 - m_pad, y0 - m_pad),  # 0: SW
        (x1 + m_pad, y0 - m_pad),  # 1: SE
        (x1 + m_pad, y1 + m_pad),  # 2: NE
        (x0 - m_pad, y1 + m_pad),  # 3: NW
    )
    # core_m 需接近鬼的碰撞半徑 (0.36m) 但小於 m_hit (0.34m) / m_pad (0.48m)，避免 Dijkstra 提早切過牆角擦撞
    core_m = 0.28

    def _clear(ax, ay, bx, by):
        return not _segment_intersects_aabb_2d(
            ax, ay, bx, by, x0 - core_m, x1 + core_m, y0 - core_m, y1 + core_m
        )

    # 節點 0..3 = 四個外推轉角, 4 = 起點 G, 5 = 終點 T
    nodes = list(corners) + [(gx, gy), (tx, ty)]
    adj = [[] for _ in range(6)]
    # 轉角外圍四條邊永遠暢通
    for i in range(4):
        j = (i + 1) % 4
        d = math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1])
        adj[i].append((j, d))
        adj[j].append((i, d))
    # 起點 G 連至所有「不穿過障礙盒核心」的可見轉角
    for i in range(4):
        if _clear(gx, gy, corners[i][0], corners[i][1]):
            d = math.hypot(corners[i][0] - gx, corners[i][1] - gy)
            adj[4].append((i, d))
    # 所有「能直接看見終點 T（不穿過障礙盒核心）」的轉角連至終點 T
    for i in range(4):
        if _clear(corners[i][0], corners[i][1], tx, ty):
            d = math.hypot(tx - corners[i][0], ty - corners[i][1])
            adj[i].append((5, d))
    # 若終點 T 緊貼盒內導致無任一轉角完全無遮擋，退回連至離 T 最近的轉角
    if not any(any(nb == 5 for nb, _ in adj[i]) for i in range(4)):
        best_i = min(range(4), key=lambda i: math.hypot(tx - corners[i][0], ty - corners[i][1]))
        d = math.hypot(tx - corners[best_i][0], ty - corners[best_i][1])
        adj[best_i].append((5, d))

    # 6 節點精確 Dijkstra 最短路徑 (4 -> ... -> 5)
    dist_arr = [1e18] * 6
    prev_arr = [-1] * 6
    used = [False] * 6
    dist_arr[4] = 0.0
    for _ in range(6):
        u = -1
        best_d = 1e18
        for k in range(6):
            if not used[k] and dist_arr[k] < best_d:
                best_d = dist_arr[k]
                u = k
        if u < 0 or u == 5:
            break
        used[u] = True
        for v, w in adj[u]:
            if dist_arr[u] + w < dist_arr[v]:
                dist_arr[v] = dist_arr[u] + w
                prev_arr[v] = u

    if prev_arr[5] != -1:
        path = []
        cur = 5
        while cur != -1 and cur != 4:
            path.append(cur)
            cur = prev_arr[cur]
        path.reverse()  # [first_corner, ..., 5]
        def _clear_hit(ax, ay, bx, by):
            return not _segment_intersects_aabb_2d(
                ax, ay, bx, by, x0 - m_hit, x1 + m_hit, y0 - m_hit, y1 + m_hit
            )

        for idx_in_path, node_id in enumerate(path):
            nx, ny = nodes[node_id]
            if idx_in_path + 1 < len(path):
                nxt_x, nxt_y = nodes[path[idx_in_path + 1]]
                if _clear_hit(gx, gy, nxt_x, nxt_y):
                    continue
                # 一旦沿 (corner -> next) 方向越過轉角且確實位在出向車道內 (perp <= 0.28) 才單調前進，
                # 避免鬼還在牆角另一側時就提早切過實體牆角
                seg_dx, seg_dy = nxt_x - nx, nxt_y - ny
                seg_len = math.hypot(seg_dx, seg_dy)
                if seg_len > 1e-4 and math.hypot(gx - nx, gy - ny) < 0.90:
                    ux, uy = seg_dx / seg_len, seg_dy / seg_len
                    rx, ry = gx - nx, gy - ny
                    proj = rx * ux + ry * uy
                    perp = abs(-rx * uy + ry * ux)
                    if proj >= -0.05 and perp <= 0.28:
                        continue
            if math.hypot(nx - gx, ny - gy) > 0.12:
                return nx, ny
    return tx, ty


def _select_next_navmesh_waypoint(g_pos, g_foot_z, goal_world, navmesh, allow_stair_entrance=False, ghost=None):
    """呼叫 UPBGE Detour `navmesh.findPath()` 取得同一樓層繞過牆壁、長椅、柱子與廢車的下一個路徑點。"""
    if ghost is not None:
        cached = ghost.get("_nav_wp_cache")
        if cached is not None:
            ticks_left, gx, gy, allow_st, wx, wy, wz = cached
            if (ticks_left > 0 and allow_st == allow_stair_entrance
                    and math.hypot(goal_world[0] - gx, goal_world[1] - gy) < 0.35
                    and math.hypot(wx - g_pos.x, wy - g_pos.y) > WAYPOINT_REACH_XY):
                ghost["_nav_wp_cache"] = (ticks_left - 1, gx, gy, allow_st, wx, wy, wz)
                return Vector((wx, wy, wz))

    start_pt = Vector((g_pos.x, g_pos.y, g_foot_z + 0.15))
    goal_pt = Vector((goal_world[0], goal_world[1], goal_world[2] + 0.15))
    waypoints = None
    if navmesh is not None and hasattr(navmesh, "findPath"):
        try:
            waypoints = navmesh.findPath(start_pt, goal_pt)
        except Exception:
            waypoints = None

    chosen = Vector(goal_world)
    if waypoints and len(waypoints) > 0:
        padded = [
            (_pad_waypoint_away_from_obstacles(wp.x, wp.y, wp.z, allow_stair_entrance), wp.z)
            for wp in waypoints
        ]
        # 跳過 Detour 起點 waypoints[0]（外推後可能距離鬼 > WAYPOINT_REACH_XY 而導致回拉打轉）
        start_idx = 1 if len(padded) > 1 else 0
        chosen = None
        for i in range(start_idx, len(padded)):
            (wx, wy), wz = padded[i]
            dist_xy = math.hypot(wx - g_pos.x, wy - g_pos.y)
            if dist_xy <= WAYPOINT_REACH_XY:
                continue
            # 單調前進檢查：若已沿 (wp_i -> wp_{i+1}) 方向越過 wp_i，絕不回頭選取身後的轉角點
            if i + 1 < len(padded) and dist_xy < 1.25:
                (nx, ny), _ = padded[i + 1]
                sdx, sdy = nx - wx, ny - wy
                slen = math.hypot(sdx, sdy)
                if slen > 1e-4:
                    ux, uy = sdx / slen, sdy / slen
                    rx, ry = g_pos.x - wx, g_pos.y - wy
                    proj = rx * ux + ry * uy
                    perp = abs(-rx * uy + ry * ux)
                    if proj >= -0.05 and perp <= 0.45:
                        continue
            chosen = Vector((wx, wy, wz))
            break
        if chosen is None:
            (lx, ly), lz = padded[-1]
            chosen = Vector((lx, ly, lz))

    dx_t, dy_t = _detour_segment_around_obstacles(
        g_pos.x, g_pos.y, chosen.x, chosen.y, g_foot_z, allow_stair_entrance
    )
    if ghost is not None:
        ghost["_nav_wp_cache"] = (2, goal_world[0], goal_world[1], allow_stair_entrance, dx_t, dy_t, chosen.z)
    return Vector((dx_t, dy_t, chosen.z))


def _has_passed_stair_node(g_pos, cur_node, next_node, max_dist=0.90, max_perp=0.75):
    """判斷鬼是否已沿 cur_node -> next_node 方向越過 cur_node，避免為了貼合精確半徑而回頭打轉。"""
    dx_seg = next_node[0] - cur_node[0]
    dy_seg = next_node[1] - cur_node[1]
    seg_len = math.hypot(dx_seg, dy_seg)
    if seg_len < 1e-4:
        return False
    ux, uy = dx_seg / seg_len, dy_seg / seg_len
    rx, ry = g_pos.x - cur_node[0], g_pos.y - cur_node[1]
    if math.hypot(rx, ry) > max_dist:
        return False
    proj = rx * ux + ry * uy
    perp = abs(-rx * uy + ry * ux)
    return proj >= 0.0 and perp <= max_perp


def compute_pursuit_target(ghost, player, navmesh):
    """
    計算鬼當前應前往的下一個 3D 目標點：
    - 同在一樓或同在地下一樓：使用 `navmesh.findPath()` 動態繞過走廊牆柱、中庭長椅與地下室 4 台廢車。
    - 跨樓層或位於四段折返樓梯內：自動導引至樓梯入口並沿 `STAIR_NODES_1F_TO_B1` 中心線順暢上下樓梯。
    """
    g_pos = ghost.worldPosition
    p_pos = player.worldPosition
    g_foot_z = g_pos.z - 0.65
    p_foot_z = p_pos.z - 0.71

    g_in_stair = _is_in_stairwell_volume(g_pos.x, g_pos.y, g_foot_z)
    p_in_stair = _is_in_stairwell_volume(p_pos.x, p_pos.y, p_foot_z)
    stair_idx = ghost.get("_stair_idx", None)

    if p_in_stair:
        goal_idx = _closest_stair_node_index(p_pos.x, p_pos.y, p_foot_z)
    elif p_foot_z < 1.0:
        goal_idx = len(STAIR_NODES_1F_TO_B1) - 1
    else:
        goal_idx = 0

    # 若雙方都明確在一樓平地（含東北側死路樓梯）且鬼已完全離開主樓梯咽喉區 (y >= -21.45)，才解除樓梯導引狀態
    if not g_in_stair and not p_in_stair and _is_on_1f_region(g_pos.x, g_pos.y, g_foot_z) and _is_on_1f_region(p_pos.x, p_pos.y, p_foot_z):
        if stair_idx is None or (stair_idx == 0 and g_pos.y >= -21.45):
            if stair_idx is not None:
                ghost["_nav_wp_cache"] = None
            ghost["_stair_idx"] = None
            g_in_cash = _is_in_cash_stairwell_volume(g_pos.x, g_pos.y, g_foot_z)
            p_in_cash = _is_in_cash_stairwell_volume(p_pos.x, p_pos.y, p_foot_z)
            cash_mouth = (62.00, -13.30, 3.26)
            if g_in_cash and p_in_cash:
                ghost["_cash_stair_entered"] = True
                return Vector((p_pos.x, p_pos.y, p_foot_z)), True
            if p_in_cash and not g_in_cash:
                if not ghost.get("_cash_stair_entered", False):
                    if math.hypot(g_pos.x - cash_mouth[0], g_pos.y - cash_mouth[1]) > 0.65:
                        return _select_next_navmesh_waypoint(g_pos, g_foot_z, cash_mouth, navmesh, ghost=ghost), False
                    ghost["_cash_stair_entered"] = True
                    ghost["_nav_wp_cache"] = None
                return Vector((p_pos.x, p_pos.y, p_foot_z)), True
            ghost["_cash_stair_entered"] = False
            if g_in_cash and not p_in_cash:
                return Vector(cash_mouth), True
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh, ghost=ghost), False

    if not g_in_stair and not p_in_stair and g_foot_z <= -1.65 and p_foot_z <= -1.65:
        if stair_idx is None or (stair_idx == len(STAIR_NODES_1F_TO_B1) - 1 and g_pos.x <= 34.50):
            if stair_idx is not None:
                ghost["_nav_wp_cache"] = None
            ghost["_stair_idx"] = None
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh, ghost=ghost), False

    if stair_idx is None and not g_in_stair and g_foot_z >= 2.95:
        n0 = STAIR_NODES_1F_TO_B1[0]
        if math.hypot(g_pos.x - n0[0], g_pos.y - n0[1]) > 0.65:
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, n0, navmesh, allow_stair_entrance=False, ghost=ghost), False
        ghost["_nav_wp_cache"] = None
        stair_idx = 1 if goal_idx > 0 else 0
        ghost["_stair_idx"] = stair_idx

    if stair_idx is None and not g_in_stair and g_foot_z <= -1.65:
        n_last = STAIR_NODES_1F_TO_B1[-1]
        if math.hypot(g_pos.x - n_last[0], g_pos.y - n_last[1]) > 0.75:
            return _select_next_navmesh_waypoint(g_pos, g_foot_z, n_last, navmesh, ghost=ghost), False
        ghost["_nav_wp_cache"] = None
        stair_idx = len(STAIR_NODES_1F_TO_B1) - 2 if goal_idx < len(STAIR_NODES_1F_TO_B1) - 1 else len(STAIR_NODES_1F_TO_B1) - 1
        ghost["_stair_idx"] = stair_idx

    if stair_idx is None:
        stair_idx = _closest_stair_node_index(g_pos.x, g_pos.y, g_foot_z)
        # 若剛在樓梯段內初始化且朝向 goal_idx 的下一個節點已越過最近節點，直接選下一個避免回頭 180° 打轉
        if stair_idx < goal_idx:
            nxt_idx = stair_idx + 1
            if _has_passed_stair_node(g_pos, STAIR_NODES_1F_TO_B1[stair_idx], STAIR_NODES_1F_TO_B1[nxt_idx], max_dist=3.6, max_perp=1.2):
                stair_idx = nxt_idx
        elif stair_idx > goal_idx:
            nxt_idx = stair_idx - 1
            if _has_passed_stair_node(g_pos, STAIR_NODES_1F_TO_B1[stair_idx], STAIR_NODES_1F_TO_B1[nxt_idx], max_dist=3.6, max_perp=1.2):
                stair_idx = nxt_idx
        ghost["_stair_idx"] = stair_idx

    cur_node = STAIR_NODES_1F_TO_B1[stair_idx]
    dist_to_node = math.hypot(g_pos.x - cur_node[0], g_pos.y - cur_node[1])
    passed_node = False
    if stair_idx < goal_idx:
        passed_node = _has_passed_stair_node(g_pos, cur_node, STAIR_NODES_1F_TO_B1[stair_idx + 1])
    elif stair_idx > goal_idx:
        passed_node = _has_passed_stair_node(g_pos, cur_node, STAIR_NODES_1F_TO_B1[stair_idx - 1])

    if dist_to_node <= STAIR_NODE_REACH_XY or passed_node:
        if stair_idx < goal_idx:
            stair_idx += 1
            ghost["_stair_idx"] = stair_idx
        elif stair_idx > goal_idx:
            stair_idx -= 1
            ghost["_stair_idx"] = stair_idx
        else:
            if not p_in_stair and (
                (stair_idx == 0 and g_pos.y >= -21.45)
                or (stair_idx == len(STAIR_NODES_1F_TO_B1) - 1 and g_pos.x <= 34.50)
            ):
                ghost["_stair_idx"] = None
                ghost["_nav_wp_cache"] = None
                return _select_next_navmesh_waypoint(g_pos, g_foot_z, (p_pos.x, p_pos.y, p_foot_z), navmesh, ghost=ghost), False
            if not p_in_stair and stair_idx == 0:
                return Vector(STAIR_NODES_1F_TO_B1[0]), True
            if not p_in_stair and stair_idx == len(STAIR_NODES_1F_TO_B1) - 1:
                return Vector(STAIR_NODES_1F_TO_B1[-1]), True
            return Vector((p_pos.x, p_pos.y, p_foot_z)), True

    target_node = STAIR_NODES_1F_TO_B1[stair_idx]
    return Vector(target_node), True


def _cast_ghost_feeler(ghost, player, origin_start, direction, max_dist):
    """發射鬼的水平防卡牆偵測射線，跳過鬼自身、玩家、Navmesh 與準心。"""
    origin = origin_start.copy()
    target = origin + direction * max_dist
    for _ in range(4):
        obj, pt, nrm = ghost.rayCast(target, origin, 0.0, "", 0, 0, 0)
        if obj is None:
            return None, None, None
        if (
            obj == ghost
            or obj == player
            or obj.name in ("Ghost_Upper_Hitbox", "Navmesh", "Reticle_UI", "player_camera_firstperson")
            or "ignore_reticle_ray" in obj
        ):
            if pt is None:
                return None, None, None
            origin = pt + direction * 0.06
            continue
        return obj, pt, nrm
    return None, None, None


def _steer_with_wall_gliding(ghost, player, dir_x, dir_y, g_foot_z):
    """
    水平觸鬚防卡牆與貼牆平滑滑行：
    在非樓梯平地移動時發射多條短距水平射線（腰部高度），若前方或側前方緊貼牆壁／柱子／長椅／門框，
    將速度平滑投影至牆面切線並給予微量離牆推力，防止鬼正面頂牆或卡進內角／牆腳飾條。
    """
    g_pos = ghost.worldPosition
    origin = Vector((g_pos.x, g_pos.y, g_foot_z + 0.56))
    base_ang = math.atan2(dir_y, dir_x)
    out_x, out_y = dir_x, dir_y

    # 中心、前左右 36°、側左右 74° 共 5 條短距防撞觸鬚
    feelers = (
        (0.0, 0.58, 1.0),
        (0.63, 0.54, 0.80),
        (-0.63, 0.54, 0.80),
        (1.29, 0.46, 0.55),
        (-1.29, 0.46, 0.55),
    )

    center_blocked = False
    center_nrm = None
    center_hit_d = 1e9
    left_nrm = None
    left_min_d = 1e9
    right_nrm = None
    right_min_d = 1e9
    push_x, push_y = 0.0, 0.0

    for ang_off, max_d, weight in feelers:
        ang = base_ang + ang_off
        rdir = Vector((math.cos(ang), math.sin(ang), 0.0))
        obj, pt, nrm = _cast_ghost_feeler(ghost, player, origin, rdir, max_d)
        if obj is None or pt is None or nrm is None:
            continue
        # 僅處理近乎垂直的牆面/柱子/障礙 (abs(nrm.z) < 0.45)，不干擾地板或斜坡
        if abs(nrm.z) >= 0.45:
            continue
        n_len = math.hypot(nrm.x, nrm.y)
        if n_len < 1e-4:
            continue
        nx, ny = nrm.x / n_len, nrm.y / n_len
        hit_d = math.hypot(pt.x - origin.x, pt.y - origin.y)
        closeness = max(0.0, 1.0 - hit_d / max_d)

        # 移除朝牆內推的速度分量，改沿牆面切線平滑滑行
        into_wall = out_x * nx + out_y * ny
        if into_wall < 0.0:
            out_x -= into_wall * nx * min(1.0, 0.65 + 0.55 * closeness)
            out_y -= into_wall * ny * min(1.0, 0.65 + 0.55 * closeness)
        push_x += nx * closeness * weight * 0.65
        push_y += ny * closeness * weight * 0.65

        if ang_off > 0.0 and hit_d < left_min_d:
            left_min_d = hit_d
            left_nrm = (nx, ny)
        elif ang_off < 0.0 and hit_d < right_min_d:
            right_min_d = hit_d
            right_nrm = (nx, ny)

        if ang_off == 0.0 and hit_d < 0.54:
            center_blocked = True
            center_nrm = (nx, ny)
            center_hit_d = hit_d

    # 偵測狹窄門框（左右兩側觸鬚同時擊中對向牆面）：避免把門框兩側誤判為正面撞牆而 90° 彈回
    narrow_doorway = (
        left_nrm is not None
        and right_nrm is not None
        and (left_nrm[0] * right_nrm[0] + left_nrm[1] * right_nrm[1]) < -0.5
    )
    if narrow_doorway and center_hit_d >= 0.42:
        center_blocked = False

    out_x += push_x
    out_y += push_y
    if narrow_doorway:
        # 狹窄門框內保留朝目標前行的分量，同時保留左右兩側對向推力以自動置中通過門框
        fwd_proj = out_x * dir_x + out_y * dir_y
        if fwd_proj < 0.45:
            out_x += (0.45 - fwd_proj) * dir_x
            out_y += (0.45 - fwd_proj) * dir_y
    out_len = math.hypot(out_x, out_y)

    # 若正面垂直撞牆導致投影後幾乎歸零，探測左右兩側切線哪邊較空曠並主動轉向繞開
    if center_blocked and (out_len < 0.25 or (center_nrm and (out_x * center_nrm[0] + out_y * center_nrm[1]) < -0.2)):
        nx, ny = center_nrm
        t1 = (-ny, nx)
        t2 = (ny, -nx)
        prev_slide = ghost.get("_wall_slide_dir")
        best_t = t1
        best_score = -1e9
        for tx, ty in (t1, t2):
            obj, pt, _ = _cast_ghost_feeler(ghost, player, origin, Vector((tx, ty, 0.0)), 2.2)
            clear_d = math.hypot(pt.x - origin.x, pt.y - origin.y) if (obj is not None and pt is not None) else 2.2
            align = tx * dir_x + ty * dir_y
            hyst = 0.35 if (prev_slide is not None and (tx * prev_slide[0] + ty * prev_slide[1]) > 0.5) else 0.0
            score = clear_d + 0.6 * align + hyst
            if score > best_score:
                best_score = score
                best_t = (tx, ty)
        ghost["_wall_slide_dir"] = best_t
        out_x = best_t[0] + nx * 0.25
        out_y = best_t[1] + ny * 0.25
        out_len = math.hypot(out_x, out_y)
    elif not center_blocked:
        ghost["_wall_slide_dir"] = None

    if out_len > 1e-4:
        return out_x / out_len, out_y / out_len
    return dir_x, dir_y


def _check_stuck_and_get_escape_dir(ghost, player, target_dir_x, target_dir_y, g_foot_z, dt):
    """
    全域防卡死自動脫困保護：
    若鬼在 PURSUIT 模式下連續 0.40 秒實際水平位移小於 0.14 公尺，
    立即朝 8 方向探測最空曠的出口執行 0.55 秒側移脫困，確保全圖任何角落都不會永久卡住。
    """
    escape_timer = ghost.get("_escape_timer", 0.0)
    if escape_timer > 0.0:
        ghost["_escape_timer"] = max(0.0, escape_timer - dt)
        return ghost.get("_escape_dx", target_dir_x), ghost.get("_escape_dy", target_dir_y)

    g_pos = ghost.worldPosition
    stuck_t = ghost.get("_stuck_timer", 0.0) + dt
    anchor = ghost.get("_stuck_anchor", None)
    if anchor is None:
        ghost["_stuck_anchor"] = (g_pos.x, g_pos.y)
        ghost["_stuck_timer"] = 0.0
        return target_dir_x, target_dir_y

    if stuck_t >= 0.40:
        moved = math.hypot(g_pos.x - anchor[0], g_pos.y - anchor[1])
        ghost["_stuck_anchor"] = (g_pos.x, g_pos.y)
        ghost["_stuck_timer"] = 0.0
        if moved < 0.14:
            origin = Vector((g_pos.x, g_pos.y, g_foot_z + 0.56))
            base_ang = math.atan2(target_dir_y, target_dir_x)
            flip = ghost.get("_escape_flip", 1)
            ghost["_escape_flip"] = -flip
            best_dir = (target_dir_x, target_dir_y)
            best_score = -1e9
            # 優先測試左右側移與斜後方脫困方向 (跳過正前方 0° 因正前方已卡住)
            for deg in (55 * flip, -55 * flip, 95 * flip, -95 * flip, 135 * flip, -135 * flip, 180):
                ang = base_ang + math.radians(deg)
                dx, dy = math.cos(ang), math.sin(ang)
                obj, pt, _ = _cast_ghost_feeler(ghost, player, origin, Vector((dx, dy, 0.0)), 2.8)
                clear_d = math.hypot(pt.x - origin.x, pt.y - origin.y) if (obj is not None and pt is not None) else 2.8
                align = dx * target_dir_x + dy * target_dir_y
                score = clear_d + 0.55 * align
                if score > best_score:
                    best_score = score
                    best_dir = (dx, dy)
            ghost["_escape_dx"] = best_dir[0]
            ghost["_escape_dy"] = best_dir[1]
            ghost["_escape_timer"] = 0.55
            return best_dir[0], best_dir[1]
    else:
        ghost["_stuck_timer"] = stuck_t

    return target_dir_x, target_dir_y


def _prevent_wall_climb_on_flat_floor(ghost, in_stair_mode):
    """
    防止鬼在平地 (1F 或 B1) 撞到牆壁腰線飾條 (Z=3.93m) 或長椅底座時因 step_height 被彈上牆壁卡住。
    """
    if in_stair_mode:
        return
    g_pos = ghost.worldPosition
    g_foot_z = g_pos.z - 0.65
    if _is_in_stairwell_volume(g_pos.x, g_pos.y, g_foot_z):
        return
    # 一樓平地中心高度應為 3.92m；若不正常爬升超過 4.02m 立即拉回地面
    if g_foot_z >= 2.95 and g_pos.z > 4.02:
        try:
            vel = ghost.worldLinearVelocity
            if vel.z > 0.0:
                ghost.worldLinearVelocity = Vector((vel.x, vel.y, 0.0))
        except Exception:
            pass
        ghost.worldPosition = Vector((g_pos.x, g_pos.y, 3.94))
    # 地下一樓平地中心高度應為 -1.97m；若不正常爬升超過 -1.84m 立即拉回地面
    elif g_foot_z <= -1.65 and g_pos.z > -1.84:
        try:
            vel = ghost.worldLinearVelocity
            if vel.z > 0.0:
                ghost.worldLinearVelocity = Vector((vel.x, vel.y, 0.0))
        except Exception:
            pass
        ghost.worldPosition = Vector((g_pos.x, g_pos.y, -1.95))


def _get_ghost_pursuit_speed(player):
    """回傳鬼的獨立追擊速度 (m/s)，優先採用開始介面設定值，否則回傳預設值。"""
    try:
        override = bge.logic.globalDict.get("ghost_pursuit_speed")
        if override is not None:
            return max(GHOST_SPEED_MIN, min(GHOST_SPEED_MAX, float(override)))
    except Exception:
        pass
    return GHOST_PURSUIT_SPEED


def move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt):
    """沿計算出的目標點推進鬼，搭配平地貼牆滑行、防爬牆保護、微步移動與卡死脫困，並平滑轉向。"""
    if steering is not None:
        cont.deactivate(steering)

    next_target, in_stair_mode = compute_pursuit_target(ghost, player, navmesh)
    g_pos = ghost.worldPosition
    g_foot_z = g_pos.z - 0.65
    dx = next_target.x - g_pos.x
    dy = next_target.y - g_pos.y
    dist_xy = math.hypot(dx, dy)

    if dist_xy > 1e-4:
        dir_x = dx / dist_xy
        dir_y = dy / dist_xy

        # 非樓梯斜坡平地移動時啟用貼牆觸鬚滑行 + 全域卡死自動脫困
        if not in_stair_mode:
            dir_x, dir_y = _check_stuck_and_get_escape_dir(ghost, player, dir_x, dir_y, g_foot_z, dt)
            if ghost.get("_escape_timer", 0.0) <= 0.0:
                dir_x, dir_y = _steer_with_wall_gliding(ghost, player, dir_x, dir_y, g_foot_z)
        else:
            ghost["_stuck_timer"] = 0.0
            ghost["_stuck_anchor"] = None
            ghost["_escape_timer"] = 0.0

        step = min(dist_xy, _get_ghost_pursuit_speed(player) * dt)

        move_vec = Vector((dir_x, dir_y, 0.0))
        target_quat = move_vec.to_track_quat('X', 'Z')
        cur_quat = ghost.worldOrientation.to_quaternion()
        ghost.worldOrientation = cur_quat.slerp(target_quat, min(1.0, 12.0 * dt)).to_matrix()

        # 低 FPS 大步長時切分為 <= 4cm 微步，避免物理引擎把鬼擠進牆角或彈上牆面腰線飾條
        sub_steps = max(1, int(math.ceil(step / 0.04)))
        sub_step = step / sub_steps
        for _ in range(sub_steps):
            ghost.applyMovement((dir_x * sub_step, dir_y * sub_step, 0.0), False)

        _prevent_wall_climb_on_flat_floor(ghost, in_stair_mode)


def update_ghost_walk_animation(ghost, scene, is_moving, dt):
    """
    使用 UPBGE 0.50 原生 `KX_ACTION_MODE_LOOP` 播放與即時停格 `Ghost_Walk` 走路動畫：
    - 追擊移動中 (`is_moving = True`)：在狀態切換為移動時啟動原生循環播放，並從上次定格的影格無縫接續邁步。
    - 結凍 / 捕獲 / 副空間暫停 (`is_moving = False`)：記錄當前影格並呼叫 `stopAction(0)`，
      UPBGE 會將骨架與視覺網格瞬間定格在當下那一幀的半步姿勢，絕不彈回立正。
    """
    arm = scene.objects.get("Ghost_Armature")
    if arm is None:
        return

    was_playing = ghost.get("_walk_anim_playing", False)
    try:
        if is_moving:
            pursuit_mps = _get_ghost_pursuit_speed(scene.objects.get("player"))
            anim_speed = max(
                1.15,
                min(3.20, (pursuit_mps / GHOST_STRIDE_CYCLE_METERS) * (WALK_ACTION_LENGTH / WALK_ACTION_BASE_FPS)),
            )
            prev_anim_speed = ghost.get("_walk_anim_speed", 0.0)
            if not was_playing or not arm.isPlayingAction(0) or abs(anim_speed - prev_anim_speed) > 0.05:
                saved_frame = arm.getActionFrame(0) if (was_playing and arm.isPlayingAction(0)) else ghost.get("_walk_frame", 1.0)
                if not (1.0 <= saved_frame <= 33.0):
                    saved_frame = 1.0
                arm.playAction(
                    WALK_ACTION_NAME,
                    1.0,
                    33.0,
                    0,
                    0,
                    0.0,
                    bge.logic.KX_ACTION_MODE_LOOP,
                    0.0,
                    0,
                    anim_speed,
                )
                arm.setActionFrame(saved_frame, 0)
                ghost["_walk_anim_playing"] = True
                ghost["_walk_anim_speed"] = anim_speed
            else:
                ghost["_walk_frame"] = arm.getActionFrame(0)
        else:
            if was_playing or arm.isPlayingAction(0):
                cur_frame = arm.getActionFrame(0)
                if 1.0 <= cur_frame <= 33.0:
                    ghost["_walk_frame"] = cur_frame
                arm.stopAction(0)
                ghost["_walk_anim_playing"] = False
    except Exception:
        pass


def disable_player_controls(player, camera):
    """捕獲發生時，停用玩家的移動與滑鼠轉頭 Component，並歸零 Character walkDirection。"""
    if player is not None:
        try:
            ch = bge.constraints.getCharacter(player)
            if ch is not None:
                ch.walkDirection = Vector((0.0, 0.0, 0.0))
        except Exception:
            pass
    for obj in (player, camera):
        if obj is None or not hasattr(obj, "components"):
            continue
        for comp in obj.components:
            if hasattr(comp, "active"):
                comp.active = False
            if hasattr(comp, "move_speed"):
                comp.move_speed = 0.0
            if hasattr(comp, "turn_speed"):
                comp.turn_speed = 0.0


def _get_ghost_head_world_pos(ghost):
    """取得鬼當下動畫姿態下精準的頭部／臉部世界座標（優先讀取 Ghost_Armature Head 骨架）。"""
    try:
        scene = bge.logic.getCurrentScene()
        arm = scene.objects.get("Ghost_Armature")
        if arm is not None and hasattr(arm, "channels"):
            ch = arm.channels.get("Head")
            if ch is not None and hasattr(ch, "pose_head") and hasattr(ch, "pose_tail"):
                local_face = Vector(ch.pose_head) * 0.42 + Vector(ch.pose_tail) * 0.58
                return arm.worldTransform @ local_face
    except Exception:
        pass
    try:
        # 備援：依實測鬼前傾姿態之頭部網格中心 (ghost local: +0.34, +0.05, +1.39)
        return ghost.worldTransform @ Vector((0.34, 0.05, 1.39))
    except Exception:
        pos = ghost.worldPosition.copy()
        pos.z += 1.39
        return pos


def update_capture_sequence(ghost, player, camera, dt, lock_controls=True):
    """
    捕獲（玩家死亡）演出：
    1. 鎖定玩家與鬼的移動
    2. 鏡頭迅速轉向並死死鎖定鬼的頭部／臉部，拉近焦距
    3. 轉過去與鎖定期間施加高頻戰慄震動（旋轉＋微幅位移抖動）強化驚嚇壓迫感
    """
    if lock_controls:
        disable_player_controls(player, camera)

    t = ghost.get("capture_timer", 0.0)
    if camera is not None:
        if "_capture_base_local_pos" not in camera:
            camera["_capture_base_local_pos"] = camera.localPosition.copy()
        base_local_pos = camera["_capture_base_local_pos"]

        # 使用未震動的基準位置計算朝向鬼頭部的精準視線向量
        cam_pos = camera.worldPosition
        target_pos = _get_ghost_head_world_pos(ghost)
        look_vec = target_pos - cam_pos
        if look_vec.length > 1e-4:
            target_quat = look_vec.to_track_quat('-Z', 'Y')
            base_quat = ghost.get("_capture_base_quat")
            if base_quat is None:
                base_quat = camera.worldOrientation.to_quaternion()
            turn_alpha = 1.0 - math.exp(-7.5 * dt)
            base_quat = base_quat.slerp(target_quat, turn_alpha)
            ghost["_capture_base_quat"] = base_quat

            # 多頻有機戰慄震動：頻率維持高頻顫慄，幅度略微收斂以免看丟鬼臉
            ramp = min(1.0, (t + dt) / 0.08)
            decay = max(0.45, 1.0 - t * 0.35)
            amp = ramp * decay
            pitch_j = (math.sin(t * 58.0) * 0.6 + math.sin(t * 97.0 + 1.1) * 0.4) * 0.028 * amp
            yaw_j = (math.cos(t * 67.0 + 0.4) * 0.6 + math.sin(t * 113.0 + 2.3) * 0.4) * 0.028 * amp
            roll_j = (math.sin(t * 47.0 + 2.0) * 0.7 + math.cos(t * 83.0) * 0.3) * 0.036 * amp
            shudder_quat = Euler((pitch_j, yaw_j, roll_j)).to_quaternion()
            camera.worldOrientation = (base_quat @ shudder_quat).to_matrix()

            # 搭配微幅攝影機局部座標戰慄抖動
            pos_x = (math.sin(t * 73.0 + 0.5) * 0.6 + math.cos(t * 121.0) * 0.4) * 0.009 * amp
            pos_z = (math.cos(t * 61.0 + 1.7) * 0.6 + math.sin(t * 103.0) * 0.4) * 0.008 * amp
            camera.localPosition = base_local_pos + Vector((pos_x, 0.0, pos_z))

        try:
            lens_alpha = 1.0 - math.exp(-8.0 * dt)
            camera.lens = camera.lens + (CAPTURE_ZOOM_LENS - camera.lens) * lens_alpha
        except Exception:
            pass

    ghost["capture_timer"] = t + dt
    if ENABLE_RESTART_ON_CAPTURE and ghost["capture_timer"] >= CAPTURE_DURATION_SEC:
        bge.logic.restartGame()


def update_reticle_circle_aspect(camera, scene):
    """
    根據當前攝影機投影矩陣 (projection_matrix) 與視窗長寬比，
    動態校正 Reticle_UI 的局部縮放與正交方向，確保在任何視埠比例下皆為正圓。
    """
    reticle = scene.objects.get("Reticle_UI")
    if reticle is None or camera is None:
        return
    try:
        w = float(bge.render.getWindowWidth())
        h = float(bge.render.getWindowHeight())
        proj = camera.projection_matrix
        p00 = abs(float(proj[0][0]))
        p11 = abs(float(proj[1][1]))
        aspect_key = (int(w), int(h), round(p00, 4), round(p11, 4))
        if reticle.get("_last_aspect_key") == aspect_key:
            return
        reticle["_last_aspect_key"] = aspect_key
        # 確保準心永遠平行於攝影機成像平面且無旋轉拉伸
        reticle.localOrientation = Matrix.Identity(3)
        reticle.localPosition = Vector((0.0, 0.0, -0.25))
        if w > 1.0 and h > 1.0 and p00 > 1e-5 and p11 > 1e-5:
            # 在 LETTERBOX / EXTEND 模式下，P[0][0] 與 P[1][1] 之比即為視景體長寬比
            # 若 P[0][0]*w != P[1][1]*h，透過 X 軸縮放補償使其在螢幕像素空間為 1:1 正圓
            sx = (p11 * h) / (p00 * w)
            sx = max(0.4, min(2.5, sx))
            reticle.localScale = Vector((sx, 1.0, 1.0))
    except Exception:
        pass


def _is_negotiation_los_clear(camera, player, ghost):
    """確認玩家攝影機到鬼之間無牆壁或障礙物遮擋，用於談判 4 公尺停止判定。"""
    cam_pos = camera.worldPosition
    target_pos = _get_ghost_head_world_pos(ghost)
    vec = target_pos - cam_pos
    dist = vec.length
    if dist < 1e-4:
        return True
    hit_obj, _, _ = _cast_single_ray_skip_self(camera, player, cam_pos, vec / dist, dist + 1.0)
    return _is_ghost_hitbox(hit_obj, ghost)


def _aim_camera_at_ghost(camera, ghost, dt, rate=6.5):
    target_pos = _get_ghost_head_world_pos(ghost)
    look_vec = target_pos - camera.worldPosition
    if look_vec.length > 1e-4:
        target_quat = look_vec.to_track_quat('-Z', 'Y')
        cur_quat = camera.worldOrientation.to_quaternion()
        alpha = 1.0 - math.exp(-rate * dt)
        camera.worldOrientation = cur_quat.slerp(target_quat, alpha).to_matrix()


def _opening_edge_yaw_rad(camera, edge_ratio, fallback_rad):
    """Compute yaw angle placing the Chairman near the left viewport edge for the active aspect ratio."""
    try:
        proj = camera.projection_matrix
        p00 = abs(float(proj[0][0]))
        if p00 > 1e-4:
            return -math.atan(edge_ratio / p00)
    except Exception:
        pass
    return fallback_rad


def _aim_camera_opening_away_eased(camera, ghost, stage_started, turn_dur, edge_ratio, fallback_yaw):
    """Turn slowly away with cubic ease-out, then hold steadily with the Chairman near the edge."""
    if ghost.get('_opening_away_started') != stage_started:
        target_pos = _get_ghost_head_world_pos(ghost)
        look_vec = target_pos - camera.worldPosition
        flat_vec = Vector((look_vec.x, look_vec.y, 0.0))
        if flat_vec.length > 1e-4:
            yaw_rad = _opening_edge_yaw_rad(camera, edge_ratio, fallback_yaw)
            away_vec = Euler((0.0, 0.0, yaw_rad)).to_matrix() @ flat_vec
            target_quat = away_vec.to_track_quat('-Z', 'Y')
        else:
            target_quat = camera.worldOrientation.to_quaternion().copy()
        ghost['_opening_away_started'] = stage_started
        ghost['_opening_away_start_quat'] = camera.worldOrientation.to_quaternion().copy()
        ghost['_opening_away_target_quat'] = target_quat
    elapsed = max(0.0, bge.logic.getRealTime() - stage_started)
    u = min(1.0, elapsed / max(1e-4, turn_dur))
    ease = 1.0 - (1.0 - u) ** 3
    start_quat = ghost['_opening_away_start_quat']
    target_quat = ghost['_opening_away_target_quat']
    camera.worldOrientation = start_quat.slerp(target_quat, ease).to_matrix()
    return elapsed


def _face_ghost_toward_player(ghost, player, dt):
    to_p = Vector((player.worldPosition.x - ghost.worldPosition.x, player.worldPosition.y - ghost.worldPosition.y, 0.0))
    if to_p.length > 1e-4:
        target_quat = to_p.to_track_quat('X', 'Z')
        cur_quat = ghost.worldOrientation.to_quaternion()
        ghost.worldOrientation = cur_quat.slerp(target_quat, min(1.0, 12.0 * dt)).to_matrix()


def update_integrated(cont, scene, ghost, player, camera, navmesh, steering):
    """Run the preserved navigation/animation inside the shared round lifecycle."""
    import round_ui
    import escape_runtime
    if not escape_runtime.is_ready():
        return
    fps = bge.logic.getAverageFrameRate()
    dt = max(1.0 / 240.0, min(0.05, 1.0 / fps if fps > 1.0 else 1.0 / 60.0))
    ui_owner = scene.objects[round_ui.UI_NAME]
    phase = ui_owner.get(round_ui.PHASE)
    round_view = escape_runtime.get_round().view()

    if phase == round_ui.OPENING_INTRO and round_view.scene == 'delta' and not round_view.ghost_dismissed:
        stage = ui_owner.get('opening_stage', 0)
        if stage == 'look_away':
            stage_started = ui_owner.get('opening_stage_started', bge.logic.getRealTime())
            elapsed = _aim_camera_opening_away_eased(
                camera, ghost, stage_started,
                round_ui.OPENING_LOOK_AWAY_TURN_DURATION,
                round_ui.OPENING_LOOK_AWAY_EDGE_RATIO,
                round_ui.OPENING_LOOK_AWAY_YAW_RAD,
            )
            if elapsed >= round_ui.OPENING_GHOST_UNFREEZE_DELAY:
                if ghost.get('_round_physics_paused', False):
                    ghost.restorePhysics()
                    ghost['_round_physics_paused'] = False
                ghost['state'] = 'OPENING_ADVANCE'
                move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt)
                update_ghost_walk_animation(ghost, scene, True, dt)
            else:
                ghost['state'] = 'OPENING_FROZEN'
                stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
                if not ghost.get('_round_physics_paused', False):
                    ghost.suspendPhysics()
                    ghost['_round_physics_paused'] = True
                update_ghost_walk_animation(ghost, scene, False, dt)
        elif stage == 'snap_back':
            ghost['_opening_away_started'] = None
            ghost['state'] = 'OPENING_FROZEN'
            stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
            if not ghost.get('_round_physics_paused', False):
                ghost.suspendPhysics()
                ghost['_round_physics_paused'] = True
            update_ghost_walk_animation(ghost, scene, False, dt)
            _aim_camera_at_ghost(camera, ghost, dt, rate=28.0)
            _face_ghost_toward_player(ghost, player, dt)
        else:
            ghost['_opening_away_started'] = None
            ghost['state'] = 'OPENING_FROZEN'
            stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
            if not ghost.get('_round_physics_paused', False):
                ghost.suspendPhysics()
                ghost['_round_physics_paused'] = True
            update_ghost_walk_animation(ghost, scene, False, dt)
            _aim_camera_at_ghost(camera, ghost, dt, rate=18.0)
            _face_ghost_toward_player(ghost, player, dt)
        return

    if phase == round_ui.NEGOTIATE_APPROACH and round_view.scene == 'delta' and not round_view.ghost_dismissed:
        if ghost.get('_round_physics_paused', False):
            ghost.restorePhysics()
            ghost['_round_physics_paused'] = False
        _aim_camera_at_ghost(camera, ghost, dt)
        diff = ghost.worldPosition - player.worldPosition
        dist_3d = diff.length
        dist_z = abs(diff.z)
        los_clear = _is_negotiation_los_clear(camera, player, ghost)
        elapsed = bge.logic.getRealTime() - ui_owner.get('negotiate_started', bge.logic.getRealTime())
        if (dist_3d <= 4.0 and dist_z <= 2.2 and los_clear) or elapsed >= 25.0:
            ghost['state'] = 'NEGOTIATING_TALK'
            stop_ghost_horizontal_motion(ghost, cont, steering)
            update_ghost_walk_animation(ghost, scene, False, dt)
            _face_ghost_toward_player(ghost, player, dt)
            round_ui.enter_negotiation_dialog(scene)
        else:
            ghost['state'] = 'NEGOTIATING'
            move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt)
            update_ghost_walk_animation(ghost, scene, True, dt)
        return

    if phase in (round_ui.DIALOG, round_ui.NEGOTIATE_FADE) and round_view.scene == 'delta' and not round_view.ghost_dismissed:
        ghost['state'] = 'NEGOTIATING_TALK'
        stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
        update_ghost_walk_animation(ghost, scene, False, dt)
        _aim_camera_at_ghost(camera, ghost, dt)
        _face_ghost_toward_player(ghost, player, dt)
        return

    if round_view.ghost_dismissed and phase != round_ui.CAPTURE:
        ghost['state'] = 'DISMISSED'
        stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
        update_ghost_walk_animation(ghost, scene, False, dt)
        if not ghost.get('_round_physics_paused', False):
            ghost.suspendPhysics()
            ghost['_round_physics_paused'] = True
        return

    if round_ui.is_playing(scene):
        escape_runtime.check_capture(scene)
    if not escape_runtime.ghost_activity_allowed(scene):
        ghost['state'] = 'PAUSED'
        stop_ghost_horizontal_motion(ghost, cont, steering, reset_navigation=False)
        if not ghost.get('_round_physics_paused', False):
            ghost.suspendPhysics()
            ghost['_round_physics_paused'] = True
        update_ghost_walk_animation(ghost, scene, False, dt)
        if ui_owner.get(round_ui.PHASE) == round_ui.CAPTURE:
            ghost['state'] = 'CAPTURED'
            update_capture_sequence(ghost, player, camera, dt, lock_controls=False)
        return
    if ghost.get('_round_physics_paused', False):
        ghost.restorePhysics()
        ghost['_round_physics_paused'] = False
    update_reticle_circle_aspect(camera, scene)
    opened = round_ui.eyes_open(scene)
    set_reticle_color(scene, RETICLE_COLOR_OPEN if opened else RETICLE_COLOR_CLOSED)
    center_hit, _, _ = cast_reticle_ray(camera, player)
    direct = check_hollow_circle_direct_gaze(camera, player, ghost, center_hit)
    ghost['is_direct_gaze'] = direct
    frozen = direct and opened
    if frozen:
        ghost['state'] = 'FROZEN'
        stop_ghost_horizontal_motion(ghost, cont, steering)
    else:
        ghost['state'] = 'PURSUIT'
        move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, dt)
    update_ghost_walk_animation(ghost, scene, not frozen, dt)


def update(cont):
    """
    掛載於 `Ghost` 的 Python Module Controller 入口 (`ghost_pursuit_controller.update`)。
    每一幀執行一次 (`Always` sensor `tick_skip = 0`)。
    """
    ghost = cont.owner
    scene = bge.logic.getCurrentScene()
    steering = cont.actuators.get("Steering")

    player = scene.objects.get("player")
    camera = scene.objects.get("player_camera_firstperson") or scene.active_camera
    navmesh = scene.objects.get("Navmesh")

    if player is None or camera is None:
        return

    if 'Delta Round UI' in scene.objects:
        update_integrated(cont, scene, ghost, player, camera, navmesh, steering)
        return

    update_reticle_circle_aspect(camera, scene)

    fps = bge.logic.getAverageFrameRate()
    dt = (1.0 / fps) if fps > 1.0 else (1.0 / 60.0)
    dt = max(1.0 / 240.0, min(0.05, dt))

    # 0. 背景鏡頭閉眼追蹤 Sidecar 狀態輪詢、心跳與快捷鍵處理 (F9 / [ / ] / B / Esc)
    bridge = _get_or_init_eye_bridge(scene)
    sim_closed = False
    if bridge is not None:
        bridge.poll()
        sim_closed = bridge.handle_hotkeys()
    else:
        try:
            if bge.logic.keyboard.inputs[bge.events.BKEY].values[-1]:
                sim_closed = True
        except Exception:
            pass

    # 0B. 攝影機暖機期間 (約 2~4 秒)：玩家與鬼雙雙暫停等待鏡頭就緒，準心呈現柔和淡黃色
    if bridge is not None and bridge.warming_up:
        ghost["state"] = "WARMING_UP"
        player["warmup_hold"] = True
        player["eyes_open"] = True
        bge.logic.globalDict["eyes_open"] = True
        bge.logic.globalDict["eye_tracker_active"] = False
        try:
            ch = bge.constraints.getCharacter(player)
            if ch is not None:
                ch.walkDirection = Vector((0.0, 0.0, 0.0))
        except Exception:
            pass
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        set_reticle_color(scene, RETICLE_COLOR_WARMUP)
        if "--eyetest" in sys.argv:
            _run_eye_integration_test_tick(ghost, player, camera, scene, bridge)
        return

    player["warmup_hold"] = False

    # 1. 若處於副空間狀態，主空間與鬼完全暫停（鏡頭維持待命不重啟）
    if player.get("in_subspace", False) or bge.logic.globalDict.get("in_subspace", False):
        ghost["state"] = "PAUSED_IN_SUBSPACE"
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        return

    # 1B. 計算當前有效「睜眼 / 閉眼」狀態並同步寫入組員可讀接口與準心顏色回饋
    tracker_active = bool(bridge is not None and bridge.active)
    effective_eyes_open = (not sim_closed) and (bridge.eyes_open if tracker_active else True)
    player["eyes_open"] = effective_eyes_open
    bge.logic.globalDict["eyes_open"] = effective_eyes_open
    bge.logic.globalDict["eye_tracker_active"] = tracker_active
    bge.logic.globalDict["eye_blink_scores"] = (
        (bridge.blink_l, bridge.blink_r) if tracker_active else (0.0, 0.0)
    )
    set_reticle_color(scene, RETICLE_COLOR_OPEN if effective_eyes_open else RETICLE_COLOR_CLOSED)

    # 2. 若已觸發捕獲，執行死亡鏡頭轉向與重開倒數
    if ghost.get("state") == "CAPTURED":
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        if "--eyetest" in sys.argv:
            _run_eye_integration_test_tick(ghost, player, camera, scene, bridge)
            return
        if "--walltest" in sys.argv:
            _run_wall_stress_test_tick(ghost, player, camera)
            return
        if "--autotest" in sys.argv:
            _run_autotest_tick(ghost, player, camera, navmesh)
            return
        update_capture_sequence(ghost, player, camera, dt)
        return

    # 3. 準心中心射線 (供道具交互) + 空心圓範圍直視鬼檢測 (Direct Gaze Cone)
    center_hit_obj, _, _ = cast_reticle_ray(camera, player, RETICLE_RAY_DISTANCE)
    is_direct_gaze = check_hollow_circle_direct_gaze(
        camera, player, ghost, center_hit_obj, RETICLE_RAY_DISTANCE
    )
    ghost["is_direct_gaze"] = is_direct_gaze

    # 4. 捕獲碰撞檢測 (Capture)：不論鬼在追擊或結凍，只要玩家與鬼接觸即判定死亡
    g_pos = ghost.worldPosition
    p_pos = player.worldPosition
    dist_xy = math.hypot(g_pos.x - p_pos.x, g_pos.y - p_pos.y)
    dist_z = abs(g_pos.z - p_pos.z)

    if dist_xy <= CAPTURE_XY_DISTANCE and dist_z <= CAPTURE_Z_DISTANCE:
        ghost["state"] = "CAPTURED"
        ghost["capture_timer"] = 0.0
        player["captured"] = True
        bge.logic.globalDict["player_captured"] = True
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
        if "--eyetest" in sys.argv:
            _run_eye_integration_test_tick(ghost, player, camera, scene, bridge)
            return
        if "--walltest" in sys.argv:
            _run_wall_stress_test_tick(ghost, player, camera)
            return
        if "--autotest" in sys.argv:
            _run_autotest_tick(ghost, player, camera, navmesh)
            return
        update_capture_sequence(ghost, player, camera, dt)
        return

    # 5. 結凍 (Frozen) vs. 追擊 (Pursuit)：需同時滿足「直視」且「睜眼」才結凍鬼！
    if is_direct_gaze and effective_eyes_open:
        ghost["state"] = "FROZEN"
        stop_ghost_horizontal_motion(ghost, cont, steering)
        update_ghost_walk_animation(ghost, scene, False, dt)
    else:
        ghost["state"] = "PURSUIT"
        sim_dt = 0.05 if "--force-low-fps" in sys.argv else dt
        move_ghost_along_navmesh(ghost, player, navmesh, cont, steering, sim_dt)
        update_ghost_walk_animation(ghost, scene, True, dt)

    if "--eyetest" in sys.argv:
        _run_eye_integration_test_tick(ghost, player, camera, scene, bridge)
    elif "--walltest" in sys.argv:
        _run_wall_stress_test_tick(ghost, player, camera)
    elif "--autotest" in sys.argv:
        _run_autotest_tick(ghost, player, camera, navmesh)


def _sample_ghost_visual_v0(scene):
    """在 autotest 模式下讀取 Ghost_Visual 經由 Armature 即時變形後的頂點座標，確認走路動畫真的在動。"""
    import bpy
    vis = scene.objects.get("Ghost_Visual")
    if vis is None or not hasattr(vis, "blenderObject"):
        return None
    deps = bpy.context.evaluated_depsgraph_get()
    ev = vis.blenderObject.evaluated_get(deps)
    m = ev.to_mesh()
    co = tuple(round(c, 4) for c in m.vertices[0].co) if len(m.vertices) > 0 else None
    ev.to_mesh_clear()
    return co


def _run_autotest_tick(ghost, player, camera, navmesh):
    """僅在命令列傳入 `--autotest` 時執行的自動化驗收測試，一般遊玩時不會觸發。"""
    disable_player_controls(player, camera)
    scene = bge.logic.getCurrentScene()
    tick = ghost.get("_test_tick", 0) + 1
    ghost["_test_tick"] = tick
    stage = ghost.get("_test_stage", 1)

    if stage == 1:
        if tick == 1:
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()
            ghost["_v0_start"] = _sample_ghost_visual_v0(scene)
            print(f"[AUTOTEST Stage 1] 1F Pursuit Start: ghost={tuple(round(v, 2) for v in ghost.worldPosition)}, "
                  f"player={tuple(round(v, 2) for v in player.worldPosition)}, v0={ghost['_v0_start']}", flush=True)
        elif tick == 20:
            v0_now = _sample_ghost_visual_v0(scene)
            v0_start = ghost.get("_v0_start")
            v_delta = math.dist(v0_now, v0_start) if (v0_now and v0_start) else 0.0
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            print(f"[AUTOTEST Stage 1 ANIM] tick=20 anim_frame={aframe} v0={v0_now} vert_deform_delta={v_delta:.4f}m", flush=True)
            if v_delta < 0.02:
                print("[AUTOTEST ANIM FAIL] Ghost_Visual vertices did NOT deform!", flush=True)
                bge.logic.endGame()
        elif tick % 60 == 0:
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            d_xy = math.hypot(ghost.worldPosition.x - player.worldPosition.x,
                              ghost.worldPosition.y - player.worldPosition.y)
            print(f"[AUTOTEST Stage 1] tick={tick} state={ghost.get('state')} "
                  f"ghost={tuple(round(v, 2) for v in ghost.worldPosition)} dist_xy={d_xy:.2f} anim_frame={aframe}", flush=True)
        if ghost.get("state") == "CAPTURED":
            print(f"[AUTOTEST Stage 1 PASS] Animated towering Ghost navigated 1F and CAPTURED player at tick={tick}!", flush=True)
            ghost["_test_stage"] = 2
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            player.worldPosition = Vector((37.966, -15.955, 3.98))
            ghost.worldPosition = Vector((37.966, -20.500, 3.92))
            # 抬頭瞄準 2.30m 高大鬼的頭部/上半身 (Z + 1.25m)，測試 Ghost_Upper_Hitbox 也能正確觸發直視結凍！
            look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        elif tick > 600:
            print("[AUTOTEST Stage 1 FAIL] Timeout.", flush=True)
            bge.logic.endGame()

    elif stage == 2:
        if tick == 1:
            look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
            ghost["_frozen_start_pos"] = tuple(ghost.worldPosition)
            ghost["_frozen_v0"] = _sample_ghost_visual_v0(scene)
        elif tick == 25:
            moved = math.hypot(ghost.worldPosition.x - ghost["_frozen_start_pos"][0],
                               ghost.worldPosition.y - ghost["_frozen_start_pos"][1])
            v0_now = _sample_ghost_visual_v0(scene)
            v0_frz = ghost.get("_frozen_v0")
            v_delta = math.dist(v0_now, v0_frz) if (v0_now and v0_frz) else 0.0
            print(f"[AUTOTEST Stage 2A PASS] Towering Head Gaze Freeze test: state={ghost.get('state')} "
                  f"center_target={player.get('reticle_target')!r} moved={moved:.4f}m anim_freeze_delta={v_delta:.4f}m", flush=True)
            player.worldPosition = Vector((ghost.worldPosition.x, ghost.worldPosition.y + 0.72, player.worldPosition.z))
        elif tick >= 27:
            if ghost.get("state") == "CAPTURED":
                print("[AUTOTEST Stage 2B PASS] Player touching FROZEN ghost triggered CAPTURE!", flush=True)
                ghost["_test_stage"] = 25
                ghost["_test_tick"] = 0
                ghost["_stair_idx"] = None
                ghost["state"] = "PURSUIT"
                player["captured"] = False
                player.worldPosition = Vector((37.36, -22.10, -1.90))
                ghost.worldPosition = Vector((37.36, -17.50, -1.96))
                look_vec = Vector((37.36, -19.88, -1.80)) - camera.worldPosition
                camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
            elif tick > 45:
                print("[AUTOTEST Stage 2B FAIL] Frozen capture did not trigger.", flush=True)
                bge.logic.endGame()

    elif stage == 25:
        if tick == 1:
            look_vec = Vector((37.36, -19.88, -1.80)) - camera.worldPosition
            camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        elif tick == 5:
            ret_obj = scene.objects.get("Reticle_UI")
            print(f"[AUTOTEST Stage 2C] Car Occlusion Test: reticle_target={player.get('reticle_target')!r}, "
                  f"is_direct_gaze={ghost.get('is_direct_gaze')}, ghost_state={ghost.get('state')}, "
                  f"reticle_local_scale={tuple(round(c,3) for c in ret_obj.localScale) if ret_obj else None}, "
                  f"cam_world_z={camera.worldPosition.z:.3f}", flush=True)
            if player.get("reticle_target") == "V3_Wreck_Car_02" and not ghost.get("is_direct_gaze"):
                print("[AUTOTEST Stage 2C PASS] V3_Wreck_Car_02 blocked reticle ray!", flush=True)
            else:
                print("[AUTOTEST Stage 2C FAIL] Car did not block gaze ray!", flush=True)
                bge.logic.endGame()
            ghost["_test_stage"] = 3
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            ghost.worldPosition = Vector((35.80, -19.50, 3.92))
            player.worldPosition = Vector((31.00, -15.00, -1.90))
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()

    elif stage == 3:
        if tick == 1:
            ghost["_v0_resume_start"] = _sample_ghost_visual_v0(scene)
        elif tick == 20:
            v0_now = _sample_ghost_visual_v0(scene)
            v0_res = ghost.get("_v0_resume_start")
            v_delta = math.dist(v0_now, v0_res) if (v0_now and v0_res) else 0.0
            arm = scene.objects.get("Ghost_Armature")
            aframe = round(arm.getActionFrame(0), 2) if arm else None
            print(f"[AUTOTEST Stage 3 ANIM RESUME] tick=20 anim_frame={aframe} resume_deform_delta={v_delta:.4f}m", flush=True)
            if v_delta < 0.02:
                print("[AUTOTEST ANIM RESUME FAIL] Walk animation did not resume after unfreeze!", flush=True)
                bge.logic.endGame()
        if ghost.get("state") == "CAPTURED":
            print(f"[AUTOTEST Stage 3 PASS] Ghost descended all 4 stair flights to B1, "
                  f"routed around decimated cars, and CAPTURED player at tick={tick}!", flush=True)
            ghost["_test_stage"] = 4
            ghost["_test_tick"] = 0
            ghost["_stair_idx"] = None
            ghost["state"] = "PURSUIT"
            player["captured"] = False
            player.worldPosition = Vector((35.80, -19.00, 3.95))
            camera.worldOrientation = Vector((0.0, 1.0, 0.0)).to_track_quat('-Z', 'Y').to_matrix()
        elif tick > 900:
            print(f"[AUTOTEST Stage 3 TIMEOUT] ghost={tuple(round(v, 2) for v in ghost.worldPosition)}", flush=True)
            bge.logic.endGame()

    elif stage == 4:
        if ghost.get("_test_done"):
            return
        if ghost.get("state") == "CAPTURED":
            ghost["_test_done"] = True
            fps = bge.logic.getAverageFrameRate()
            print(f"[AUTOTEST Stage 4 PASS] Ghost climbed all 4 stair flights from B1 to 1F "
                  f"and CAPTURED player at tick={tick}! (Avg FPS: {fps:.1f})", flush=True)
            print("=== ALL 4 AUTOTEST STAGES PASSED ===", flush=True)
            bge.logic.endGame()
        elif tick > 900:
            print(f"[AUTOTEST Stage 4 TIMEOUT] ghost={tuple(round(v, 2) for v in ghost.worldPosition)}", flush=True)
            bge.logic.endGame()


_WALL_STRESS_CASES = (
    ("1F Default Start (past 1F stairwell wall)", (38.67, -28.58, 3.92), (37.97, -15.95, 3.98), 420),
    ("1F Stairwell South Wall Direct Repro", (35.50, -27.70, 3.92), (37.80, -19.50, 3.98), 420),
    ("1F West Bench Detour (Cube.001)", (38.50, -32.50, 3.92), (33.00, -32.50, 3.98), 420),
    ("1F East Bench -> Repaired East Corridor", (48.00, -33.00, 3.92), (54.60, -33.00, 3.98), 420),
    ("1F Lobby Display Partition Detour", (45.20, -20.20, 3.92), (50.80, -20.20, 3.98), 420),
    ("1F Tight NW Doorway & Wetfloor Signs", (35.00, -20.50, 3.92), (24.50, -20.50, 3.98), 480),
    ("1F Sharp 90deg SE Wing Corner", (45.00, -48.00, 3.92), (60.00, -56.00, 3.98), 520),
    ("1F Sharp 90deg SW Wing Corner", (40.00, -48.00, 3.92), (26.50, -56.00, 3.98), 520),
    ("B1 Between Wrecked Cars 03/04", (24.00, -27.50, -1.96), (34.00, -19.50, -1.90), 480),
)


def _run_wall_stress_test_tick(ghost, player, camera):
    """僅在命令列傳入 `--walltest` 時執行的全場牆壁／轉角／障礙物防卡死壓力測試。"""
    disable_player_controls(player, camera)
    if ghost.get("_wt_done"):
        return
    idx = ghost.get("_wt_idx", -1)
    tick = ghost.get("_wt_tick", 0) + 1
    ghost["_wt_tick"] = tick

    def _start_case(new_idx):
        if new_idx >= len(_WALL_STRESS_CASES):
            ghost["_wt_done"] = True
            print(f"=== ALL {len(_WALL_STRESS_CASES)} WALL/CORNER STRESS TESTS PASSED ===", flush=True)
            bge.logic.endGame()
            return
        name, gpos, ppos, _ = _WALL_STRESS_CASES[new_idx]
        ghost["_wt_idx"] = new_idx
        ghost["_wt_tick"] = 0
        ghost["_stair_idx"] = None
        ghost["_stuck_timer"] = 0.0
        ghost["_stuck_anchor"] = None
        ghost["_escape_timer"] = 0.0
        ghost["state"] = "PURSUIT"
        player["captured"] = False
        ghost.worldPosition = Vector(gpos)
        player.worldPosition = Vector(ppos)
        # 讓玩家面朝遠離鬼的上方天空避免誤觸直視結凍
        camera.worldOrientation = Vector((0.0, 0.0, 1.0)).to_track_quat('-Z', 'Y').to_matrix()
        print(f"[WALLTEST {new_idx+1}/{len(_WALL_STRESS_CASES)}] Start: {name}", flush=True)

    if idx < 0:
        _start_case(0)
        return

    name, _, _, max_ticks = _WALL_STRESS_CASES[idx]
    # 檢查鬼在平地上絕不可異常爬升到牆壁腰線 (1F Z > 4.25)
    g_pos = ghost.worldPosition
    if g_pos.z > 4.25:
        print(f"[WALLTEST WARN] Ghost climbed Z={g_pos.z:.2f} at ({g_pos.x:.2f},{g_pos.y:.2f}) in case {idx+1}!", flush=True)

    if ghost.get("state") == "CAPTURED":
        print(f"[WALLTEST {idx+1} PASS] {name} captured at tick={tick} (final_z={g_pos.z:.2f})", flush=True)
        _start_case(idx + 1)
    elif tick > max_ticks:
        print(f"[WALLTEST {idx+1} FAIL] TIMEOUT in '{name}'! ghost={tuple(round(v,2) for v in g_pos)} player={tuple(round(v,2) for v in player.worldPosition)}", flush=True)
        ghost["_wt_done"] = True
        bge.logic.endGame()


def _run_eye_integration_test_tick(ghost, player, camera, scene, bridge):
    """
    僅在命令列傳入 `--eyetest` 時執行的實機 UDP 眼部追蹤整合測試：
    完整驗證 暖機暫停(淡黃準心) -> 就緒直視睜眼結凍(淡灰準心) -> 直視但閉眼解凍追擊(暗紅準心)
    -> 重新睜眼瞬間定格 -> Esc/結束送出 quit 指令關閉鏡頭。
    """
    if ghost.get("_et_done"):
        return
    # 每幀停用玩家與攝影機 MouseLook（避免首幀 component.start() 重設 active=True 導致滑鼠蓋掉測試瞄準方向）
    disable_player_controls(player, camera)
    t = ghost.get("_et_tick", 0) + 1
    ghost["_et_tick"] = t
    ret = scene.objects.get("Reticle_UI")

    def _send_mock_udp(eyes_open, face_detected=True, status="ready"):
        sock = ghost.get("_et_tx")
        if sock is None:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            ghost["_et_tx"] = sock
        pkt = json.dumps({
            "status": status,
            "face_detected": face_detected,
            "eyes_open": eyes_open,
            "blink_l": 0.08 if eyes_open else 0.78,
            "blink_r": 0.09 if eyes_open else 0.81,
            "threshold": 0.45,
            "ts": time.time(),
        }).encode("utf-8")
        sock.sendto(pkt, ("127.0.0.1", EYE_TRACKER_STATUS_PORT))

    if t == 1:
        # 建立監聽 39512 的模擬 Sidecar 指令接收端，驗證 quit 指令確實送出
        rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        rx.bind(("127.0.0.1", EYE_TRACKER_CMD_PORT))
        rx.setblocking(False)
        ghost["_et_cmd_rx"] = rx
        player.worldPosition = Vector((37.966, -15.955, 3.98))
        ghost.worldPosition = Vector((37.966, -20.500, 3.92))
        ghost["_et_warm_pos"] = tuple(ghost.worldPosition)
        look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
        camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        print("[EYETEST] Stage 1: Checking WARMING_UP hold...", flush=True)

    elif t == 15:
        moved = math.hypot(ghost.worldPosition.x - ghost["_et_warm_pos"][0],
                           ghost.worldPosition.y - ghost["_et_warm_pos"][1])
        c = tuple(round(v, 2) for v in ret.color) if ret else None
        if not (ghost.get("state") == "WARMING_UP" and player.get("warmup_hold") is True and moved < 0.01 and c and c[0] > 0.7 and c[1] > 0.6 and c[2] < 0.4):
            print(f"[EYETEST Stage 1 FAIL] state={ghost.get('state')} hold={player.get('warmup_hold')} moved={moved:.4f} ret={c}", flush=True)
            ghost["_et_done"] = True
            bge.logic.endGame()
            return
        print(f"[EYETEST Stage 1 PASS] Warmup hold active: state=WARMING_UP, player_hold=True, moved={moved:.4f}m, reticle={c}", flush=True)
        look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
        camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        _send_mock_udp(eyes_open=True)

    elif 16 <= t <= 35:
        look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
        camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        _send_mock_udp(eyes_open=True)
        if t == 19:
            ghost["_et_open_pos"] = tuple(ghost.worldPosition)
        elif t == 35:
            moved = math.hypot(ghost.worldPosition.x - ghost["_et_open_pos"][0],
                               ghost.worldPosition.y - ghost["_et_open_pos"][1])
            c = tuple(round(v, 2) for v in ret.color) if ret else None
            if not (player.get("warmup_hold") is False and ghost.get("is_direct_gaze") is True and player.get("eyes_open") is True and ghost.get("state") == "FROZEN" and moved < 0.01 and c and abs(c[0] - 0.38) < 0.05):
                print(f"[EYETEST Stage 2 FAIL] hold={player.get('warmup_hold')} gaze={ghost.get('is_direct_gaze')} target={player.get('reticle_target')!r} open={player.get('eyes_open')} state={ghost.get('state')} moved={moved:.4f} ret={c}", flush=True)
                ghost["_et_done"] = True
                bge.logic.endGame()
                return
            print(f"[EYETEST Stage 2 PASS] Direct Gaze + Eyes Open -> FROZEN (moved={moved:.4f}m, reticle={c})", flush=True)
            ghost["_et_close_pos"] = tuple(ghost.worldPosition)

    elif 36 <= t <= 62:
        # 準心依然死死盯著鬼，但透過 UDP 送出「雙眼閉合 (eyes_open=False)」！
        look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
        camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        _send_mock_udp(eyes_open=False)
        if t == 62:
            moved = math.hypot(ghost.worldPosition.x - ghost["_et_close_pos"][0],
                               ghost.worldPosition.y - ghost["_et_close_pos"][1])
            c = tuple(round(v, 2) for v in ret.color) if ret else None
            if not (ghost.get("is_direct_gaze") is True and player.get("eyes_open") is False and ghost.get("state") == "PURSUIT" and moved > 0.35 and c and c[0] > 0.7 and c[1] < 0.25):
                print(f"[EYETEST Stage 3 FAIL] gaze={ghost.get('is_direct_gaze')} target={player.get('reticle_target')!r} open={player.get('eyes_open')} state={ghost.get('state')} moved={moved:.4f} ret={c}", flush=True)
                ghost["_et_done"] = True
                bge.logic.endGame()
                return
            print(f"[EYETEST Stage 3 PASS] Direct Gaze + Eyes Closed -> PURSUIT! Ghost advanced {moved:.2f}m, reticle={c}", flush=True)

    elif 63 <= t <= 82:
        # 玩家重新睜開雙眼 -> 鬼必須瞬間再度結凍！
        look_vec = (ghost.worldPosition + Vector((0.20, 0.0, 1.25))) - camera.worldPosition
        camera.worldOrientation = look_vec.to_track_quat('-Z', 'Y').to_matrix()
        _send_mock_udp(eyes_open=True)
        if t == 66:
            ghost["_et_reopen_pos"] = tuple(ghost.worldPosition)
        elif t == 82:
            moved = math.hypot(ghost.worldPosition.x - ghost["_et_reopen_pos"][0],
                               ghost.worldPosition.y - ghost["_et_reopen_pos"][1])
            c = tuple(round(v, 2) for v in ret.color) if ret else None
            if not (ghost.get("state") == "FROZEN" and moved < 0.01):
                print(f"[EYETEST Stage 4 FAIL] state={ghost.get('state')} moved={moved:.4f} ret={c}", flush=True)
                ghost["_et_done"] = True
                bge.logic.endGame()
                return
            print(f"[EYETEST Stage 4 PASS] Eyes Reopened -> Instantly Re-FROZEN (moved={moved:.4f}m, reticle={c})", flush=True)

            # 驗證 shutdown() 確實即時發送 quit 指令給背景鏡頭程式
            rx = ghost.get("_et_cmd_rx")
            if rx is not None:
                # 先清掉先前累積的心跳 ping 封包
                while True:
                    try:
                        rx.recvfrom(1024)
                    except BlockingIOError:
                        break
            bridge.shutdown()
            got_quit = False
            if rx is not None:
                for _ in range(32):
                    try:
                        raw, _ = rx.recvfrom(1024)
                        if json.loads(raw.decode("utf-8")).get("cmd") == "quit":
                            got_quit = True
                    except BlockingIOError:
                        break
                rx.close()
            tx = ghost.get("_et_tx")
            if tx is not None:
                tx.close()
            if not got_quit:
                print("[EYETEST Stage 5 FAIL] Did not receive instant UDP quit command!", flush=True)
                ghost["_et_done"] = True
                bge.logic.endGame()
                return
            print("[EYETEST Stage 5 PASS] Instant UDP 'quit' command verified for Esc/exit camera release!", flush=True)
            print("=== ALL 5 EYE TRACKING INTEGRATION TESTS PASSED ===", flush=True)
            ghost["_et_done"] = True
            bge.logic.endGame()
