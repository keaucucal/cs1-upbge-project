# Delta Nightmare · v15 恐怖序章驗收版

[下載完整試玩包](https://github.com/keaucucal/cs1-upbge-project/releases/download/v15-story-preview.1/Delta-Nightmare-v15-story-PLAY.zip) · [試玩說明](./試玩說明.md)

請完整解壓縮，用 UPBGE 0.50 開啟 `artifacts/v15-story.blend`，在 3D 視窗按 Z 選 Rendered，再按 P。分支保留開發原始碼，場景及開場影片在上方試玩包內。以下為原整合版文件。

---

## 新整合入口（#8／#9）

以 `鬼_動補_1119.blend` 為來源，使用 `game_ui/build_ghost_scene.py` 另存新副本。建置、診斷與目前驗收界線見 [#9 入口驗證](docs/validation/ticket-9-entry.md)。選單明確選擇「純準心模式開始」，保留開場、WASD／滑鼠／跳躍與空心圓直視結凍，`M` 回選單；此切片的捕獲與攝影機仍待後續票。下方舊逃脫分支建置說明只供歷史查閱。

# 台達館恐怖逃脫遊戲整合

本分支依 [整合規格 #8](docs/ghost-escape-integration-spec.md) 接合既有任務流程與組員鬼系統，尚未宣稱整合或正式 Windows 驗收完成。

本次決策採同 Scene 房間傳送、安全區與出門保護，並由玩家明確選擇模式；攝影機故障暫停，不自動降級。依 [ADR 0004–0009](docs/adr/0004-windows-demo-with-required-webcam.md) 實作。以下保留兩個來源版本的啟動與接口說明，舊版的獨立 Scene、自動降級、模擬閉眼及無鬼敘述僅描述原始版本，不是本次整合承諾。

## 既有任務版本（保留來源說明）

# 程式設計一小組專案

這個儲存庫收錄 Blender／UPBGE 場景、模型、開場影片與第 4 至第 8 週會議紀錄。

## 取得專案

使用有儲存庫存取權的 GitHub 帳號下載專案。

```sh
git clone https://github.com/keaucucal/cs1-upbge-project.git
cd cs1-upbge-project
```

從 [2026 年 11 月 9 日專案資產 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/assets-2026-11-09) 下載 [upbge-project-assets.zip](https://github.com/keaucucal/cs1-upbge-project/releases/download/assets-2026-11-09/upbge-project-assets.zip)（383,596,616 bytes），其中包含三個 Blender／UPBGE 場景與測試錄影。解壓縮到 repo 根目錄並保留 ZIP 內的資料夾路徑；重建整合副本使用其中 `3D場景/upbge測試/1027/台達場景UPBGE測試.blend`，以保留既有角色控制元件。

[2026 年 11 月 18 日 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/project-folders-2026-11-18) 另提供一般台達主場景 `delta-scene.blend`（126,309,685 bytes），用途不同，不能取代上面的 UPBGE 建置來源。目前 Release 沒有先前文件所述的 11 月 16 日五個 ZIP 或四個材質素材包下載項目。

先前 2026 年 11 月 18 日提供的更新版影片 Release 連結目前回傳 404，無法取得；不將它當作已驗證素材。本次整合使用 repo 中已核對可播放的既有開場影片，透過下方 `scripts/fetch_opening.py` 下載至 `assets/opening.mp4`，來源與雜湊見開場驗證紀錄。

使用 UPBGE 0.50 開啟 `3D場景/` 裡要測試的 `.blend` 檔。UPBGE 程式可從 [UPBGE 官網](https://upbge.org/) 取得。

- `3D場景/` 收錄台達、系辦、配電室與實驗室場景，以及鬼、鑰匙、原始模型和開場影片。
- `3D場景/場景素材包/` 收錄 Horror、Realistic v2、v3 和 v5 各版模型與附帶的匯入腳本。各包的使用說明與模型放在同一資料夾。
- `scripts/` 收錄台達場景碰撞體和 v5 燈光調整腳本。
- `docs/` 收錄期末專案提案。第 4 至第 8 週會議紀錄放在根目錄。

工作項目使用 GitHub Issues 追蹤。

## 試玩完整逃脫流程

用 **UPBGE 0.50** 開啟 `3D場景/upbge測試/1027/台達場景逃脫整合.blend`，游標移到 3D 視窗後按 `P`。選單可用滑鼠或 `Enter` 操作；開始會播放開場，連續按住空白鍵約 0.8 秒可跳過。

- `WASD` 移動、滑鼠轉向、空白鍵跳躍；看向 2.7 公尺內的目標後按 `E` 互動。
- 系辦取得鑰匙、撬棍 → 鑰匙開配電室、操作配電箱 → 供電後用撬棍進實驗室 → 拿 USB、操作電腦 → 回台達指定出口逃脫。
- 房間入口按 `E` 進出；道具、供電、開門及門禁在同一局保留。鑰匙與撬棍不消耗，USB 插入後留在電腦上。
- `M` 回主選單，重新開始會清空本局進度並重播影片；`Esc` 結束引擎試玩。本版沒有鬼或倒數，正常遊玩只由指定出口通關。
- 失敗事件保留 `round_ui.finish_round(scene, round_ui.FAILURE)` 供未來整合；失敗後按重試會清空進度並略過開場。正式場景關閉 `F6/F7` 開發快捷鍵。

## 重新產生整合場景

原始台達測試場景依資產慣例放在本機／Release，房間原始素材放在 `3d建模/`。建置只產生新的副本，保留原始場景；輸出檔存在時會拒絕覆寫。先在 repo 根目錄下載既有開場影片至 `assets/opening.mp4`：

```sh
python3 scripts/fetch_opening.py
```

需要已登入且可存取本 repo 的 `gh`。影片會核對 SHA-256；詳細來源見 [開場驗證紀錄](docs/opening-validation.md)。影片缺檔或播放失敗時，畫面顯示原因，按 `Enter` 回主選單後修正路徑；不會略過錯誤默認進場。

以 UPBGE 執行檔建置新的輸出（**不要加 `-b`**，0.50 的元件註冊在背景模式會崩潰）：

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "3D場景/upbge測試/1027/台達場景UPBGE測試.blend" \
  --python game_ui/build_scene.py -- \
  --output "3D場景/upbge測試/1027/台達場景逃脫整合-new.blend" --quit
```

其他作業系統改成當地 UPBGE 執行檔路徑。建置需約 1 分鐘；材質與程式嵌入副本，影片和字型以相對路徑取用，請保持 repo 的資料夾結構。中文字型隨 `assets/fonts/` 提供授權檔。

## 驗證

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

[完整整合驗證紀錄](docs/validation/ticket-7-complete.md) 區分自動流程測試、UPBGE 原生引擎檢查與仍需人工試玩的項目。


## 組員鬼系統版本（保留來源說明）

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
