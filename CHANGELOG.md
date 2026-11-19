# 更新日誌 (CHANGELOG)

本文件記錄本分支／版本在台達館主空間（`鬼_基本追擊結凍 _1118.blend` 與 `scripts/`）中完成的所有功能、修復與優化，方便組員與整合用 AI Agent 快速掌握最新進度。

---

## [2026-11-19] 鬼走路骨架動畫、人形圓柱玩家、3D 鬼模型與效能大優化

### ✨ 新增功能 (Features)
- **鬼 11 骨輕量骨架與走路循環動畫（方案 2）**：
  - 從 `3d建模/鬼.blend` 整合小組設計的 3D 鬼模型（炭黑有機皮膚、黑曜石利爪、發光紅眼、背刺），建立 `Ghost_Armature`（11 根輕量骨架）與 `Ghost_Visual`（約 1.9 萬面，不參與物理碰撞）。
  - 烘焙 32 幀無縫循環恐怖走路動畫 `Ghost_Walk`（雙腿交替跨步、膝蓋後彎、雙爪前伸擺動、歪頭前傾）。
  - **結凍瞬間定格（Freeze Mid-Stride）**：鬼在追擊（`PURSUIT`）時播放走路動畫；一旦被玩家準心直視（`FROZEN`），動畫立即停格在當下那一幀（半步抬腳、伸爪定格）。
- **人形圓柱體玩家與頭部視角攝影機**：
  - 將 `player` 從球體替換為人形比例圓柱體（直徑 `0.60m`、高 `1.65m`，開啟材質背面剔除避免第一人稱被內壁擋住視線）。
  - 將 `player_camera_firstperson` 精準對齊至玩家頭部眼睛高度（離腳底 `1.505m`、頭頂下方 `14.5cm`）。
- **柔和淡灰色「正圓空心圓準心」與擴大直視判定**：
  - 將 `Reticle_UI` 改為 64 段柔和淡灰色空心圓環，並加入執行期投影矩陣比例補償（`update_reticle_circle_aspect()`），確保任何視埠長寬比下皆為 100% 正圓。
  - 採用「中心射線（供組員道具交互讀取）＋ 空心圓 16 條圓錐射線束」判定：只要空心圓內任一條無遮擋射線掃到鬼的任何露出部位即立即結凍。
- **組員整合接口（道具交互 & 副空間休眠）**：
  - 每一幀寫入 `player["reticle_target"]`、`bge.logic.globalDict["reticle_hit_object"]`、`reticle_hit_point` 供道具交互讀取。
  - 提供 `ghost_pursuit_controller.enter_subspace()` 與 `exit_subspace()`，透過 `Scene.suspend()` / `resume()` 在進入系辦、配電室等副空間時暫停主空間與鬼以省記憶體。
  - 關閉被鬼抓到後的自動重開（`ENABLE_RESTART_ON_CAPTURE = False`），捕獲後將鏡頭平滑轉向鬼並寫入 `player["captured"] = True` / `bge.logic.globalDict["player_captured"] = True` 供組員 UI 接手。

### 🐛 錯誤修復 (Bug Fixes)
- **單一連通跨樓層 `Navmesh`（492 個三角形，1 connected component）**：
  - 移除臨時測試用隱形牆 `立方體`，修復舊版 NavMesh 12 對重複頂點與 31 個 T 型接縫，並匯出可攜式 `scripts/navmesh_1f_stairs_b1.json`。
  - 補上四段折返樓梯中心線節點與地下一樓東／北側繞車路徑，並將 `player` 與 `Ghost` 的 `step_height` 調為 `0.30m`、封閉二樓樓梯設為 `NO_COLLISION`，讓鬼與玩家都能順暢往返一樓大廳與地下一樓停車場。
- **修正地下室 4 台廢車無碰撞與視線穿車 Bug**：
  - 修正先前因物件原點偏移 40 公尺導致 `use_collision_bounds = True` 失效的問題，改用減面後的精確 `STATIC` 網格碰撞，確保廢車實體會阻擋玩家與穿車射線。
- **一樓 10 盆裝飾盆栽與花盆改為純視覺（`NO_COLLISION`）**：
  - 保留外觀與貼圖，玩家、鬼與準心視線皆可直接穿過盆栽。
- **人與鬼移動速度平衡調降**：
  - 玩家速度由 `3.0 m/s` 調降至 `2.28 m/s`（`Move Speed = 0.038`），鬼追擊速度由 `3.6 m/s` 調降至 `2.42 m/s`（僅略快於玩家約 6%）。

### ⚡ 效能優化 (Performance)
- **物件總數**：從 `6,347` 降至 `2,557`（刪除室外腳踏車、外部樹木街景、室外路燈與二樓以上 `Z >= 6.45m` 高樓層結構，保留一樓天花板與 20% 教室課桌椅＋黑板）。
- **總網格面數減少 86%**：從 `1,192,793` 面大幅降至約 `16.3` 萬面（地下室 4 台廢車減面至 10%、裝飾植物減面至 12%，皆保留外觀與材質）。
- **物理碰撞面數減少 94%**：天花板、燈管與高處裝飾設為 `NO_COLLISION`。
- **燈光與 VRAM 優化**：完整保留走廊與地下室主燈即時陰影，合併 81 張重複貼圖與 27 個重複材質、刪除室外預設 1000W 點光源、關閉 5W EXIT 微光點光源陰影，並為聚光燈設定 `18m` 距離裁切與流暢 Eevee 視埠取樣。

### 📚 文件新增 (Docs)
- 新增 [GLOSSARY.md](./GLOSSARY.md) 領域詞彙表。
- 新增架構決策紀錄：[0001-subspace-scene-suspension.md](./docs/adr/0001-subspace-scene-suspension.md) 與 [0002-unified-connected-navmesh-across-1f-and-b1.md](./docs/adr/0002-unified-connected-navmesh-across-1f-and-b1.md)。
- 新增跨電腦可攜式一鍵安裝腳本 [scripts/setup_ghost_pursuit_scene.py](./scripts/setup_ghost_pursuit_scene.py)。
