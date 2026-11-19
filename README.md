# 台達館恐怖逃脫遊戲 — 鬼追擊、直視結凍與捕獲系統 (UPBGE 0.50)

本專案倉庫包含「鬼追人與準心直視結凍系統」的領域模型、架構決策紀錄（ADR）、導航網格資料與 UPBGE Python 腳本，方便負責道具交互與副空間整合的組員（及 AI Agent）直接對接。

## 文件與目錄結構

- **[鬼_動補_1119.blend](./鬼_動補_1119.blend)**：最新台達館主場景檔（87.6 MB，已整合鬼走路動畫、單一連通 Navmesh、樓梯護牆、中庭高樓層與鏡頭閉眼追蹤控制器）。
- **[CHANGELOG.md](./CHANGELOG.md)**：完整版本更新日誌（組員必看：詳列鏡頭閉眼追蹤、樓梯護牆修復、鬼走路動畫、3D 鬼模型與效能優化項目）。
- [GLOSSARY.md](./GLOSSARY.md)：核心領域詞彙表（定義 **玩家**、**鬼**、**準心**、**直視**、**睜眼／閉眼**、**追擊**、**結凍**、**捕獲**、**主空間**、**副空間**）。
- [docs/adr/0001-subspace-scene-suspension.md](./docs/adr/0001-subspace-scene-suspension.md)：主空間與副空間採用獨立 Scene 搭配 `suspend()/resume()` 切換的架構決策。
- [docs/adr/0002-unified-connected-navmesh-across-1f-and-b1.md](./docs/adr/0002-unified-connected-navmesh-across-1f-and-b1.md)：從一樓大廳、四段折返樓梯與地下一樓停車場（含 4 台廢車障礙物）重建單一連通三角形 `Navmesh` 的架構決策。
- [docs/adr/0003-sidecar-webcam-eye-tracking-via-udp.md](./docs/adr/0003-sidecar-webcam-eye-tracking-via-udp.md)：採用獨立背景鏡頭追蹤 Sidecar + 本機 UDP 與暖機等待／優雅降級的架構決策。
- [scripts/ghost_pursuit_controller.py](./scripts/ghost_pursuit_controller.py)：執行期控制器（負責全圖跨樓層追擊、準心射線檢測、直視＋睜眼結凍、碰撞捕獲、鏡頭 Sidecar 橋接與副空間暫停）。
- [scripts/eye_tracker_daemon.py](./scripts/eye_tracker_daemon.py)：獨立背景攝影機閉眼追蹤行程（MediaPipe Face Landmarker + OpenCV + 本機 UDP）。
- [scripts/models/face_landmarker.task](./scripts/models/face_landmarker.task)：MediaPipe 離線人臉閉眼偵測模型（已內附於倉庫，組員免手動下載）。
- [scripts/install_eye_tracker.cmd](./scripts/install_eye_tracker.cmd)：組員 Windows 一鍵安裝腳本（自動建立 `.eye_venv` 並安裝 `opencv-python` 與 `mediapipe`）。
- [scripts/navmesh_1f_stairs_b1.json](./scripts/navmesh_1f_stairs_b1.json)：已修復為 100% 單一連通區塊（497 個三角形）的一樓＋樓梯＋地下一樓導航網格幾何資料。
- [scripts/setup_ghost_pursuit_scene.py](./scripts/setup_ghost_pursuit_scene.py)：跨電腦可攜式一鍵安裝腳本（若需套用到組員自己的其他 `.blend` 檔時使用）。

---

## 組員 3 步驟直接開玩（含鏡頭動作捕捉）

1. **拉取最新倉庫**（`git clone` 或 `git pull`）：主場景 `鬼_動補_1119.blend`、動捕腳本 `scripts/eye_tracker_daemon.py` 與人臉模型 `scripts/models/face_landmarker.task` 都會一次全部拿到。
2. **首次安裝鏡頭套件（只需做一次）**：確認電腦已安裝 Python 3.11 或 3.12 後，雙擊執行 [`scripts/install_eye_tracker.cmd`](./scripts/install_eye_tracker.cmd)，自動建立獨立虛擬環境 `.eye_venv` 並安裝 `opencv-python` 與 `mediapipe`（若未安裝或沒鏡頭，遊戲仍會自動降級回純準心模式且可按住 `B` 鍵模擬閉眼）。
3. **用 UPBGE 0.50 開啟 [`鬼_動補_1119.blend`](./鬼_動補_1119.blend) 並按 `P`**：等待 2～5 秒淡黃準心暖機完成即可開始遊玩！

> **注意**：請務必使用 **UPBGE 0.50 (Blender 5.0.1)** 開啟與儲存 `.blend`，切勿使用一般版 Blender 5.2 存檔，否則 Blender 會清除 UPBGE 專屬的物理與遊戲控制器資料。

### （選用）套用腳本到組員自己的其他 `.blend` 檔
如果組員是基於自己另外編輯的 `.blend` 檔需要同步最新程式與 NavMesh，可執行：

```powershell
& "<你的UPBGE資料夾>\blender.exe" --background "<你的主場景.blend>" --python "cs1-upbge-project/scripts/setup_ghost_pursuit_scene.py"
```

---

## 組員整合接口 (Integration Hooks for Teammates / AI Agents)

### 1. 準心道具交互接口 (`Reticle` RayCast)
`ghost_pursuit_controller.py` 每一幀都會從第一人稱攝影機 `player_camera_firstperson` 正中央（`Reticle_UI` 方向）發射射線，並自動將第一個命中的場景物件寫入：
- `player["reticle_target"]`（字串：命中物件名稱，未命中為 `""`）
- `bge.logic.globalDict["reticle_target"]`（字串：命中物件名稱）
- `bge.logic.globalDict["reticle_hit_object"]`（`KX_GameObject` 實例）
- `bge.logic.globalDict["reticle_hit_point"]`（`(x, y, z)` 命中世界座標）

組員在實作「看著地圖道具按按鍵交互」時，只需直接讀取 `bge.logic.globalDict.get("reticle_hit_object")` 即可，無需重複發射 RayCast。

### 2. 主空間／副空間切換接口 (`Main Space` / `Sub-space`)
當玩家與系辦、配電室的門交互並進入副空間時，可直接呼叫 `ghost_pursuit_controller` 提供的函式：

```python
import ghost_pursuit_controller

# 進入副空間：暫停主空間 (Scene.suspend()) 省記憶體，鬼完全停止運作
ghost_pursuit_controller.enter_subspace(subspace_scene_name="Office_Subspace")

# 離開副空間回到主空間：恢復主空間 (Scene.resume())
ghost_pursuit_controller.exit_subspace(main_scene_name="Scene", subspace_scene=current_subspace_scene)
```

### 3. 鏡頭動作捕捉閉眼追蹤（Webcam Eye Tracking）
- **組員一鍵安裝**：雙擊執行 [`scripts/install_eye_tracker.cmd`](./scripts/install_eye_tracker.cmd)（僅需一次，自動建立獨立虛擬環境 `.eye_venv` 並安裝 `opencv-python` 與 `mediapipe`，不會動到 UPBGE 內建 Python）。未安裝或電腦沒有鏡頭時，遊戲會自動降級回純準心結凍模式，不會報錯或閃退。
- **遊戲啟動與操作快捷鍵**：
  - 在 UPBGE 按 `P` 啟動遊戲時會自動背景開啟鏡頭；暖機期間（約 2～5 秒）準心呈現**淡黃色**，玩家與鬼同步原地等待不偷襲。
  - `F9`：開關鏡頭預覽小視窗（預設隱藏）。
  - `[` / `]`：即時調高靈敏度（門檻 `-0.05`）／提高寬容度（門檻 `+0.05`）。
  - **按住 `B`**：模擬閉眼測試鍵（無鏡頭也能隨時驗證閉眼解凍）。
  - `Esc`：結束遊戲並立即關閉攝影機釋放裝置。
- **組員可讀狀態接口**：
  - `player["eyes_open"]` / `bge.logic.globalDict["eyes_open"]`（`bool`：目前是否判定為睜眼）
  - `bge.logic.globalDict["eye_tracker_active"]`（`bool`：攝影機追蹤是否啟用中）
  - `bge.logic.globalDict["eye_blink_scores"]`（`(blink_l, blink_r)` 雙眼閉合度 `0.0 ~ 1.0`）
  - `enter_subspace()` / `exit_subspace()` 會自動維持鏡頭待命不重啟，回到主空間零暖機延遲。
