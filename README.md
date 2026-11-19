# 台達館恐怖逃脫遊戲 — 鬼追擊、直視結凍與捕獲系統 (UPBGE 0.50)

本專案倉庫包含「鬼追人與準心直視結凍系統」的領域模型、架構決策紀錄（ADR）、導航網格資料與 UPBGE Python 腳本，方便負責道具交互與副空間整合的組員（及 AI Agent）直接對接。

## 文件與目錄結構

- **[CHANGELOG.md](./CHANGELOG.md)**：完整版本更新日誌（組員必看：詳列鬼走路動畫、3D 鬼模型、空心圓準心、人形圓柱玩家與效能優化項目）。
- [GLOSSARY.md](./GLOSSARY.md)：核心領域詞彙表（定義 **玩家**、**鬼**、**準心**、**直視**、**追擊**、**結凍**、**捕獲**、**主空間**、**副空間**）。
- [docs/adr/0001-subspace-scene-suspension.md](./docs/adr/0001-subspace-scene-suspension.md)：主空間與副空間採用獨立 Scene 搭配 `suspend()/resume()` 切換的架構決策。
- [docs/adr/0002-unified-connected-navmesh-across-1f-and-b1.md](./docs/adr/0002-unified-connected-navmesh-across-1f-and-b1.md)：從一樓大廳、四段折返樓梯與地下一樓停車場（含 4 台廢車障礙物）重建單一連通三角形 `Navmesh` 的架構決策。
- [scripts/ghost_pursuit_controller.py](./scripts/ghost_pursuit_controller.py)：執行期控制器（負責全圖跨樓層追擊、準心射線檢測、直視結凍、碰撞捕獲與副空間暫停）。
- [scripts/navmesh_1f_stairs_b1.json](./scripts/navmesh_1f_stairs_b1.json)：已修復為 100% 單一連通區塊（492 個三角形）的一樓＋樓梯＋地下一樓導航網格幾何資料。
- [scripts/setup_ghost_pursuit_scene.py](./scripts/setup_ghost_pursuit_scene.py)：跨電腦可攜式一鍵安裝腳本（不依賴任何個人電腦絕對路徑）。

---

## 組員 / AI Agent 如何一鍵套用到自己的 `.blend` 場景

因為 `.blend` 檔案超過 300 MB（超過 GitHub 單檔 100 MB 限制），組員把這個 GitHub 倉庫 clone 下來後，只要用 **UPBGE 0.50 的 `blender.exe`** 對主場景 `.blend` 執行以下一行指令，就會自動把**單一連通 `Navmesh`**、**畫面中央準心 `Reticle_UI`**、**樓梯物理修正**以及**鬼的追擊／直視結凍／捕獲腳本**全部裝進 `.blend` 並存檔：

```powershell
& "<你的UPBGE資料夾>\blender.exe" --background "<你的主場景.blend>" --python "cs1-upbge-project/scripts/setup_ghost_pursuit_scene.py"
```

> **注意**：請務必使用 **UPBGE 0.50 (Blender 5.0.1)** 開啟與儲存 `.blend`，切勿使用一般版 Blender 5.2 存檔，否則 Blender 會清除 UPBGE 專屬的物理與遊戲控制器資料。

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
