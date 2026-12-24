# 版本紀錄 (Version Log)

本文件追蹤自 `ghost-escape.blend` 起各階段之獨立 `.blend` 副本、修改內容與實測數據。每一版皆保留前一版 `.blend` 不覆蓋。

---

## v0 基線：`ghost-escape.blend`
- **日期**：2026-11-23（保留原始交付基線，未更動）
- **物件總數**：2,652
- **模擬平均畫面亮度（基準點）**：
  - 實驗室門口 (`sim_lab_door`)：`mean = 0.230`
  - 配電室內部 (`sim_power_inside`)：`mean = 0.251`
  - 1F 西側走廊 (`sim_office_corridor`)：`mean = 0.012`（幾乎全黑）
  - 1F 系辦門口 (`sim_office_door`)：`mean = 0.015`（幾乎全黑）
  - B1 配電室門口 (`sim_power_door`)：`mean = 0.015`（幾乎全黑）
  - B1 西南側概覽 (`sim_b1_overview`)：`mean = 0.091`

---

## v1：`ghost-escape_暗區補光.blend`
- **日期**：2026-11-28 15:29（已依指示減半亮度並凍結保留）
- **基於版本**：`ghost-escape.blend`（由 `鬼_動補_1119.blend` + `game_ui/build_ghost_scene.py` 建置）
- **物件總數**：2,658（+6：2 座門頭指示燈具、2 盞指示點光、2 盞走廊／轉角微弱補光）
- **變更內容**（`game_ui/build_escape.py`）：
  1. **門口微弱指示燈 (`build_door_indicator_lamp`)**：
     - 系辦門口上方加裝暖白指示壁燈（`Office door indicator lamp`，發光強度 `0.75`、`use_shadow=False`、能量 `2.75W`、裁切距離 `5.5m`）。
     - 配電室鐵門上方加裝暗橘警示壁燈（`Power door indicator lamp`，發光強度 `0.90`、`use_shadow=False`、能量 `3.75W`、裁切距離 `6.0m`）。
  2. **盲區極弱無陰影補光 (`add_subtle_fill_light`)**：
     - 1F 西側走廊中段 `West corridor subtle fill`（`3.25W`、`cutoff=8.5m`、`use_shadow=False`）。
     - B1 西南角廢車後方 `B1 southwest subtle fill`（`2.5W`、`cutoff=7.5m`、`use_shadow=False`）。
  3. **全局底光微調**：`World` 背景光微幅調整為 `(0.052, 0.056, 0.062)`、`strength = 0.20`（原 `0.0509` / `0.15`）。
  4. **未更動項目**：配電室內部燈光與物件完全保留原樣。
- **模擬亮度實測對比（與基線比較）**：
  - 1F 西側走廊：`0.012` → `0.044`
  - 1F 系辦門口：`0.015` → `0.050`
  - B1 配電室門口：`0.015` → `0.037`
  - B1 西南側概覽：`0.091` → `0.097`
  - 實驗室門口：`0.230` → `0.233`
  - 配電室內部：`0.251` → `0.255`
- **實機 5 秒基準測試（優化前基線）**：`25.07 FPS`（`avg = 39.89 ms`、`median = 37.94 ms`、`p95 = 115.63 ms`）

---

## v2：`ghost-escape_幀率優化.blend`
- **日期**：2026-11-28 17:41
- **基於版本**：`ghost-escape_暗區補光.blend`（累積保留暗區補光與門頭指示燈）
- **物件總數**：163（由 `2,658` 降至 `163`，減少 93.9%）
- **即時陰影燈數量**：16 盞核心主燈（由 `63` 盞降至 `16` 盞）
- **變更內容**：
  1. **台達主空間分區網格合併與雙向空間剔除 (`game_ui/build_escape.py`、`game_ui/escape_runtime.py`)**：
     - 將台達主空間非互動物件依樓層與南北半場（`B1`、`1F_North`、`1F_South`、`Upper`）合併為 7 塊靜態視覺／碰撞分區（`delta::Static_*`），完整保留互動門、鬼、玩家、`Navmesh`、樓梯護牆與廢車碰撞。
     - 對 `delta` 燈光與靜態裝飾標記 `escape_room_member = "delta"`，並於 `escape_runtime.py` 快取物件索引，進出副空間時雙向切換主／副空間可見性、物理與燈光能量。
  2. **Eevee Next 即時運算與燈光裁切優化 (`game_ui/build_escape.py`)**：
     - 關閉 `Fast GI`（`use_fast_gi = False`）與 `VSync`（`vsync = 'OFF'`）、`taa_samples = 1`、`use_taa_reprojection = False`、`shadow_resolution_scale = 0.5`、`shadow_step_count = 2`、`shadow_pool_size = '256'`、`volumetric_samples = 8`。
     - 僅保留 16 盞關鍵主燈陰影；無陰影 1F 走廊燈設定 `cutoff_distance = 5.8m` 防止穿樓板照亮 B1。
  3. **消除每幀準心 Depsgraph 更新 (`scripts/ghost_pursuit_controller.py`)**：
     - 快取 `set_reticle_color()` 與 `update_reticle_circle_aspect()`，僅在顏色或視窗／投影比例改變時寫入物件屬性。
- **實機 5 秒基準測試對比**：
  - 平均幀率：**`25.07 FPS` → `59.83 FPS`**（提升 **2.39×**，達 60 FPS 上限）
  - 平均幀耗時：`39.89 ms` → `16.71 ms`
  - 中位幀耗時：`37.94 ms` → `16.69 ms`
  - P95 幀耗時：`115.63 ms` → `17.24 ms`（延遲尖峰降低 **6.7×**）
- **模擬亮度實測**：1F 西側走廊 `0.069`、1F 系辦門口 `0.076`、B1 配電室門口 `0.048`、B1 西南側概覽 `0.113`、實驗室門口 `0.248`、配電室內部 `0.326`（所有材質貼圖與 UV 皆驗證正常）。
- **文件與測試**：新增 [ADR 0014](../docs/adr/0014-delta-mesh-consolidation-and-eevee-perf-budget.md)；`game_ui.test_escape_flow` 14/14 通過。

---

## v3：`ghost-escape_加入跑步機制.blend`
- **日期**：2026-11-28 18:27
- **基於版本**：`ghost-escape_幀率優化.blend`（累積保留暗區補光與所有幀率優化）
- **物件總數**：163
- **變更內容**：
  1. **取消人鬼速度比例綁定，建立獨立三檔速度 (`scripts/ghost_pursuit_controller.py`、`scripts/character_controller_basic.py`)**：
     - 走路：`2.52 m/s`；鬼追擊：`3.60 m/s`（不再綁定玩家速度 1.1 倍，走路動畫播放速率依新鬼速自動校準防滑步）；跑步：`3.95 m/s`（跑步微 > 鬼 > 走路）。
  2. **體力條與 `Ctrl` 跑步／力竭鎖定機制 (`scripts/character_controller_basic.py`、`game_ui/escape_runtime.py`、`game_ui/round_ui.py`)**：
     - 有體力且未力竭時按住左右 `Ctrl` 並實際移動即消耗體力跑步（滿體力可連續跑 `5.0 秒`，停跑 `0.8 秒` 後開始回復、`10.0 秒` 從 `0%` 回滿；站立不動不扣體力）。
     - 體力見底歸零即進入「力竭」鎖定，直到完全回復至 `100%` 前僅能走路；新開局或重試會重置為滿體力。
     - 畫面底部置中（`y=636`，預留道具欄正上方）顯示半透明體力條：滿體力閒置後自動淡出，消耗／回復時顯示，力竭期間轉暗紅色閃爍並標示「體力耗盡」。
     - 跑步時同步加快玩家腳步聲音調（`1.28x`）並微幅平滑拉寬第一人稱鏡頭視野（`-1.5mm` 焦距）。
  3. **心跳音效強化 (`game_ui/round_audio.py`)**：
     - 近距離心跳最大觸發距離由 `10.0m` 擴大 1.5 倍至 `15.0m`，基礎增益由 `0.30` 加倍至 `0.60`（檔名不另註記）。
- **實機 5 秒基準測試**：平均 **`59.83 FPS`**（`avg = 16.71 ms`、`median = 16.67 ms`、`p95 = 16.87 ms`），與優化前相同穩定滿幀。
- **文件與測試**：更新 [GLOSSARY.md](../GLOSSARY.md)，新增 [ADR 0015](../docs/adr/0015-decoupled-speeds-sprint-stamina-and-heartbeat.md)（推翻 ADR-0011 第 1 條）；`game_ui.test_escape_flow`（14 項）、`tests.test_audio`（6 項）、`tests.test_stamina`（5 項）共 **25/25 通過**。

---

## v4：`ghost-escape_手持道具欄.blend`
- **日期**：2026-11-28 20:22
- **基於版本**：`ghost-escape_加入跑步機制.blend`（累積保留暗區補光、幀率優化、獨立三檔速度與體力跑步機制）
- **物件總數**：168（+5：4 件第一人稱手持道具模型 `Handheld_{key,crowbar,fuse,usb}` + 1 盞手持區域微補光 `Handheld_Item_Fill_Light`）
- **變更內容**：
  1. **動態置中道具欄與手持互動閘控 (`game_ui/escape_flow.py`、`game_ui/escape_runtime.py`)**：
     - 建立可擴充的 `ITEM_REGISTRY`，依取得順序動態長出底部置中道具欄（初始隱藏，每撿到道具即新增 1 格並維持水平置中，自動切到新道具）。
     - **僅支援滑鼠滾輪循環切換**（不綁定數字鍵 `1..9`）；使用消耗型道具（保險絲）後立即移除格子並重新置中／隱藏；重複型工具（鑰匙、鐵撬）保留於道具欄，已解鎖門後續進出不再要求手持，且實驗室門解鎖後封門木板會消失。
     - 必須將指定道具「拿在手上」才能互動（配電室門首次需手持鑰匙、實驗室門需通電且首次手持鐵撬、配電箱需手持保險絲、大門逃脫需手持 USB）；未持指定道具時準心指到物件**僅顯示紅光暈，不顯示懸停提示文字**，按下 `E` 才於畫面中央彈出對應提示 2.5 秒。
     - 移除左上角舊「持有：…」道具列表，避免與道具欄重複。
  2. **第一人稱手持 3D 模型與烘焙圖示 (`game_ui/build_escape.py`、`game_ui/build_ghost_scene.py`、`scripts/bake_item_icons.py`)**：
     - 離線烘焙 `128×128` 透明背景 3D 道具圖示（`game_ui/icons/{key,crowbar,fuse,usb}.png`）並封裝進 `.blend` 成為 `Delta Item Icon <id>` 供道具欄渲染。
     - 於玩家攝影機右下角掛載無碰撞的第一人稱手持 3D 道具與局部無陰影微補光（`0.6W`、`cutoff=0.85m`），搭配移動／跑步晃動與 `0.18s` 掏出上升動畫。
  3. **細部體驗微調（檔名不另註記）(`game_ui/round_ui.py`、`game_ui/round_audio.py`、`game_ui/escape_runtime.py`)**：
     - 保留離開大門後的 `1.2s` 暗屏過場（`ESCAPE_FADE`）再播放逃脫動畫（`OUTRO`），並將通關音效 `'escape'` 改至逃脫動畫播畢或按 `SPACE` 跳過進入 `SUCCESS` 畫面時才播放。
     - 調整體力條視覺為半透明灰色框線、有能量時白色填充、力竭時深紅色填充。
  4. **按 `P` 啟動閃退與手持每幀效能修復 (`game_ui/build_escape.py`、`game_ui/escape_runtime.py`)**：
     - 修復 UPBGE 0.50 `BL_ConvertMesh` 按 `P` 偶發 `EXCEPTION_ACCESS_VIOLATION`（`0x3532683`）閃退：在 `_merge_static_batch()` 清除來自原始廢車（`V3_Wreck_Car_02..05`）與植物（`Decoration_Plant_02_03*`）的約 `825,000` 個無面懸空頂點（`delta::Static_B1_Collision` 頂點數由 `815,696` 降至 `142,124`）、移除多餘 `UV貼圖` 圖層、以 `Static_Fallback_Mat` 補齊 `None` 材質槽、修正 `build_hull_outline()` 越界 `material_index`，並新增 `sanitize_scene_meshes()` 掃描清理全場景網格。
     - 於 `sync_handheld()` 快取手持模型可見性、`localPosition` 與補光 `energy`，消除每幀重複觸發 Eevee 更新的效能開銷，實機幀率由 `47.87 FPS` 恢復至 **`59.75 FPS`**。
- **實機 5 秒基準測試**：平均 **`59.75 FPS`**（`299` 幀 / `5.004s`、`avg = 16.74 ms`、`median = 16.68 ms`、`p95 = 17.16 ms`、`player_z = 3.972`、`ghost_state = PURSUIT`）。
- **驗證與文件**：
  - 更新 [GLOSSARY.md](../GLOSSARY.md)，新增 [ADR 0016](../docs/adr/0016-handheld-item-hotbar-and-outro-audio-timing.md)。
  - 單元測試：`game_ui.test_escape_flow`、`tests.test_audio`、`tests.test_stamina` 共 **25/25 通過**（`0.063s`）。
  - 啟動穩定性與網格健檢：全場景 0 懸空頂點、0 異常 `material_index`、0 空材質槽；先後進行 **10/10** 與重整後 **5/5**（合計 **15/15**）連續 `view3d.game_start()`（等同按 `P`）啟動壓力測試，**0 次閃退、100% 順利進入遊戲**。
  - 視覺與打包完整性：4 張第一人稱手持視角渲染圖皆目視確認姿勢與光影清晰；全部 11 支內嵌腳本、4 張 `128×128` 道具圖示、4 件手持模型與補光及 `RoundUI` 元件綁定完整。

---

## v5：`ghost-escape_碰撞修復與鬼速調整.blend`
- **日期**：2026-11-28 21:59
- **基於版本**：`ghost-escape_手持道具欄.blend`（保留先前回報之所有優化與道具欄功能）
- **物件總數**：163（移除隱形牆 `Stairwell_Railing_Guard` 及樓梯間 EXIT 招牌／綠光燈，天花板直接併入現有靜態碰撞分區）
- **變更內容**：
  1. **地下一樓樓梯空氣牆移除 (`game_ui/build_escape.py`)**：
     - 完整移除原場景的不可見空氣牆 `Stairwell_Railing_Guard`，讓玩家可從 B1 樓梯開放側面直接跳上／走上樓梯（可見金屬欄杆 `V5_Return_Walkway_Guards` 仍保持 `STATIC`）。
  2. **全館天花板物理化 (`game_ui/build_escape.py`)**：
     - 在 `consolidate_delta_static_meshes()` 將 1F 全部天花板／2F 樓板（`SM_Bld_Ceiling_*`、`SM_Bld_Floor_Concrete_*`，`Z=4.5~7.0m`）由 `NO_COLLISION` 升為 `STATIC` 並併入靜態碰撞分區。
     - 在 `import_room()` 讓副空間面積 `>= 1.5m×1.5m` 的大型水平結構板與 `>= 0.50m×0.50m`、`Z >= 2.75m` 的輕鋼架天花板磚一併納入 `::Static_Collision`（實測站在 1F 石台階 `Cube.001` 起跳會正確頂住 `Z=6.18m` 天花板不再穿透）。
  3. **移除樓梯間無意義 EXIT 招牌 (`game_ui/build_escape.py`)**：
     - 移除 `V5_EXIT_Basement_Entry`、`V5_EXIT_Middle_Door`、`V5_EXIT_Main` 三面 EXIT 招牌及對應 4 盞綠光燈（含 `V5_EXIT_Garage_Glow`），僅保留大門逃脫出口的真燈箱 `Main exit lightbox`。
  4. **調升速度、縮短為 3 秒跑步體力條與新增開始介面鬼速調整 (`scripts/ghost_pursuit_controller.py`、`scripts/character_controller_basic.py`、`game_ui/round_ui.py`)**：
     - 預設速度調整：走路 **`2.52 m/s`**、鬼預設 **`4.60 m/s`**、跑步 **`5.00 m/s`**；滿體力連續跑步時間由 `5.0 秒` 調降為 **`3.0 秒`**（`0.8s` 延遲後 `10.0s` 回滿，力竭鎖定至回滿不變）。
     - 在開始介面左排新增「`鬼速設定：4.6 m/s`」按鈕與右側調整面板（支援拖曳滑桿、`2.5 ~ 8.0 m/s` 範圍、`-0.5` / `+0.5` / `恢復預設 (4.6)`），透過 `globalDict['ghost_pursuit_speed']` 即時套用，鬼走路動畫速度亦會自動重新校準防滑步。
  5. **鬼走路動畫步頻調慢與鬼腳步聲密集化 (`scripts/ghost_pursuit_controller.py`、`game_ui/round_audio.py`、`game_ui/round_ui.py`)**：
     - 將 `GHOST_STRIDE_CYCLE_METERS` 由 `1.40` 調整為 **`3.00`** 並夾限 `anim_speed` 於 `1.15 ~ 3.20`，實機量測預設 `4.60 m/s` 下 `Ghost_Walk` 播速由過快的 `4.38x` 降至穩重的 **`2.044x`**（每幀僅推進 `0.82` 格）。
     - 將 `鬼 腳步.mp3` 裁切區間由含有 2~3 秒大段靜音的 `5.50~21.40s` 精簡為密集 4 步循環 **`8.30~10.30s`**（2.0 秒、基底 `1.45x` 速 ≈ 每秒 2.9 步），且實時音調隨開始介面設定的 `ghost_speed` 自動縮放（`0.75x ~ 1.45x`）。
- **實機 5 秒基準測試**：平均 **`59.97 FPS`**（`300` 幀 / `5.0024s`、`avg = 16.67 ms`、`median = 16.66 ms`、`p95 = 16.91 ms`、`player_z = 3.972`、`ghost_state = PURSUIT`）。
- **實機碰撞與 UI 驗證**：
  - B1 樓梯北側助跑起跳可無阻礙跳上第 4 段樓梯（`Z=-1.92 -> -0.71 -> -1.00 ground=True`）；站上 `Cube.001` 石台階起跳頭頂停在 `Z=6.19m` 並被 `6.18m` 天花板擋回。
  - 開始介面鬼速設定面板與鬼預設 `4.60 m/s`、自訂 `6.50 m/s` 實機量測均準確吻合（註：B1 側面跳、石台階起跳及速度實測於最後補上副空間薄片天花板條件時確認）。
  - 5/5 連續 `view3d.game_start()` 啟動 **0 次閃退**；網格健檢 0 懸空點、0 異常 `material_index`、0 空材質槽；鬼走路動畫實測 `_walk_anim_speed = 2.044`。
- **文件與測試**：更新 [GLOSSARY.md](../GLOSSARY.md)，新增 [ADR 0017](../docs/adr/0017-collision-ceilings-stair-exit-and-ghost-speed-ui.md)；`game_ui.test_escape_flow`、`tests.test_audio`、`tests.test_stamina` 共 **25/25 通過**（`0.086s`）。

---

## v6：`ghost-escape_考卷結局與鈔票談判.blend`
- **日期**：2026-12-03
- **基於版本**：`ghost-escape_碰撞修復與鬼速調整.blend`（累積保留暗區補光、幀率優化、體力跑步、手持道具欄、天花板／樓梯碰撞修復與可調式鬼速）
- **物件總數**：171（新增 3D 鈔票 `Quest_Cash_Stack`、感應框 `cash interaction hitbox`、微光外框 `Highlight_delta_cash`、死路樓梯微補光 `Dead_End_Stair_Cash_Fill`、第一人稱手持鈔票 `Handheld_cash`、考卷感應框 `exam_paper interaction hitbox`、考卷微光外框 `Highlight_lab_exam_paper`，並保留 `lab::Quest_Question_Sheet` 獨立互動）
- **變更內容**：
  1. **實驗室權限驗證考卷與第二通關結局 (`game_ui/escape_flow.py`、`game_ui/build_escape.py`、`game_ui/round_ui.py`、`game_ui/escape_runtime.py`、`game_ui/round_audio.py`)**：
     - 將實驗室助教桌上的 `Quest_Question_Sheet` 設為可互動物件 `exam_paper`，並生成 `game_ui/exam_paper.png`（將底部作答說明同步更新為直接點選 YES/NO 與無需 USB 離館）。
     - 按 `E` 展開全螢幕考卷視窗（點選 `YES` / `NO` 作答，按 `Q`、滑鼠右鍵或點選「關閉考卷」可收起）：
       - 答對（`NO`）：撤銷會長權限，鬼立即退場消失且永久解除正門門禁（無需拔取或手持 USB），從正門離館即進入「**結局二：權限撤銷**」（若同時持有 USB 亦一律優先進入結局二）。
       - 答錯（`YES`）：若鬼尚未退場，則打破實驗室安全區保護——自動退出考卷並鎖定移動與視角，進入對話視窗自言自語「（答案好像...不是這個）」，同時攝影機花 `3.5s` 緩慢轉向實驗室門口、鬼腳步聲與心跳聲漸強，隨即觸發鬼破門 Jump Scare 捕獲；若先前已透過鈔票談判使鬼退場，則改為安全彩蛋自言自語並可重新作答。
  2. **一樓死路向下樓梯鈔票彩蛋與鬼談判系統 (`game_ui/build_escape.py`、`scripts/generate_exam_and_cash_assets.py`、`scripts/bake_item_icons.py`、`scripts/ghost_pursuit_controller.py`)**：
     - 生成 `cash_bill_tex.png` / `cash_band_tex.png` 與精緻 18 層散張＋「系學會費 NT$ 100,000」束帶 3D 鈔票模型 `Quest_Cash_Stack`，放置於一樓東北側死路向下樓梯底端平台（`55.15, -13.35, 0.314`），並烘焙 `game_ui/icons/cash.png` 與掛載第一人稱手持模型 `Handheld_cash`。
     - 拾取鈔票後左上角狀態欄動態擴增第 3 行常駐提示：`持鈔票對鬼按e可與之談判(無距離限制)，或著用於自動販賣機`（預留未來自動販賣機購買能量飲料擴充口）。
     - 於主空間手持鈔票直視鬼（空心圓準心無遮擋，無距離限制）按 `E` 觸發談判：鎖定玩家移動與視角並持續看向鬼，暫時解除直視結凍與捕獲，同時修正 `_is_in_stairwell_volume`／`_is_on_1f_region` 避免死路樓梯尋路誤判；鬼沿 `Navmesh` 走近至無遮擋 `4.0 m` 處停下，隱藏所有 HUD 僅留對話視窗並由滑鼠左鍵依序推進鬼台詞（「原來你是來拿系學會費的。」、「早這樣說，我也不用費這麼大的勁。」）。
     - 為 `Ghost_Visual` 全部材質串接 `ShaderNodeObjectInfo.Alpha`，台詞結束後鬼與眼部光源於 `1.0s` 內平滑淡出並永久退場，同時消耗移除鈔票、清除狀態欄提示並恢復玩家移動與 HUD（仍需正常拔取 USB 或通過考卷才能從正門逃脫）。
- **驗證與測試**：
  - 領域模型文件更新：[GLOSSARY.md](../GLOSSARY.md) 與 [ADR 0018](../docs/adr/0018-exam-second-ending-and-cash-negotiation.md)。
  - 單元測試：`game_ui.test_escape_flow`（19 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（5 項）共 **31/31 通過**。
  - UPBGE 實機網格與啟動煙霧測試：全場景 0 懸空頂點、0 異常 `material_index`、`Delta Exam Paper` 與 `Delta Item Icon cash` 打包完整；前景啟動 `view3d.game_start()` 實機驗證鈔票談判接近／對話／淡出退場／狀態清除、重試重置與實驗室考卷結局二流程全數通過，0 執行期錯誤（`GhostPursuitPy` 第一幀防護已確認）。
- **下載方式（GitHub Release）**：
  - **Release 頁面**：https://github.com/keaucucal/cs1-upbge-project/releases/tag/v6-exam-cash-2026-12-03
  - **直接下載 `.blend`**：[ghost-escape-v6-exam-cash.blend](https://github.com/keaucucal/cs1-upbge-project/releases/download/v6-exam-cash-2026-12-03/ghost-escape-v6-exam-cash.blend)
  - **檔案大小**：`100,781,984 bytes`（約 `96.1 MB`）
  - **SHA-256**：`2c4e0f13ec8dd6efe0a4fa773b108b127c1161149bec5dbc074ef3253c45ac46`
  - **組員使用說明**：先 `git pull` 確保同倉庫保有 `assets/` 與 `音效/` 資料夾結構，再下載 `ghost-escape-v6-exam-cash.blend` 放入本專案 `artifacts/`，以 **UPBGE 0.50 (Blender 5.0.1)** 開啟並按 `P` 即可免建置直接遊玩。

---

## v7：`ghost-escape_一樓小地圖與左Shift跑步.blend`
- **日期**：2026-12-09
- **基於版本**：`ghost-escape_考卷結局與鈔票談判.blend`（累積保留暗區補光、幀率優化、體力跑步、手持道具欄、天花板／樓梯碰撞修復、可調式鬼速、考卷結局二與鈔票談判）
- **物件總數**：171
- **變更內容**：
  1. **畫面左上角台達館一樓戰術小地圖 (`game_ui/minimap.py`、`scripts/generate_minimap_assets.py`、`game_ui/round_ui.py`、`game_ui/escape_runtime.py`、`game_ui/build_ghost_scene.py`)**：
     - 依據 `鬼_動補_1119.blend` 實測一樓 `Navmesh` 與牆面幾何切片生成 `512×512` 戰術平面圖 `game_ui/minimap_1f.png`（封裝為 `Delta Minimap 1F`）與高頻雜訊雪花貼圖 `game_ui/minimap_static.png`（封裝為 `Delta Minimap Static`），顯示於左上角 `(14, 14, 196, 196)` 並附帶下方圖例列 `(14, 212, 196, 22)`，任務／訊息框右移至 `x = 222` 避免重疊。
     - **玩家方向箭頭與視線扇形**：即時將玩家位置投影至一樓小地圖，繪製簡潔方向箭頭與半透明前向視線扇形，精準反映第一人稱鏡頭朝向。
     - **一樓關鍵地標光點**：以脈動發光圓點標示**系辦**（金黃）、**出口**（翠綠）、**實驗室**（天藍）位置。
     - **樓梯漸強雜訊與跨區斷訊特效**：靠近一樓主樓梯口或東北側死路樓梯口時依距離漸強疊加動態雪花雜訊與水平干擾條；一旦進入樓梯間、地下一樓停車場或任一副空間（系辦／配電室／實驗室），小地圖完全轉為 `NO SIGNAL` 全雜訊雪花遮蔽。
     - 修復 `round_ui.py` 中 `blf.draw()` 繪製文字後會重設 GPU Alpha 混合狀態導致後續 UI 變不透明的問題，確保半透明光點外暈、視線扇形與漸強雜訊正確疊加。
  2. **跑步鍵改為左 `Shift` (`scripts/character_controller_basic.py`、`tests/test_stamina.py`)**：
     - 將 `ThirdPerson.update()` 的跑步輸入鍵由左右 `Ctrl` 改為僅限左 `Shift`（`bge.events.LEFTSHIFTKEY`），並保留原有體力消耗／力竭鎖定／回復手感。
- **驗證與測試**：
  - 單元測試：`game_ui.test_escape_flow`（19 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（6 項，含左 `Shift` 專用與 `Ctrl`／右 `Shift` 不觸發驗證）、`tests.test_minimap`（4 項）共 **36/36 通過**。
  - UPBGE 前景實機驗證：啟動 `view3d.game_start()` 實測一樓清晰地圖（`noise=0.0`）、靠近主樓梯漸強雜訊（`noise=0.4086`）、地下一樓全雜訊（`noise=1.0`）與系辦副空間全雜訊（`noise=1.0`），4 張實機截圖與報告均確認顯示正確且無執行期錯誤。

---

## v8：`ghost-escape_玻璃碰撞修復與小地圖優化.blend`
- **日期**：2026-12-12
- **基於版本**：`ghost-escape_一樓小地圖與左Shift跑步.blend`（累積保留暗區補光、幀率優化、體力跑步、手持道具欄、天花板／樓梯碰撞修復、可調式鬼速、考卷結局二、鈔票談判、1F 戰術小地圖與左 `Shift` 跑步）
- **物件總數**：173（新增 `Perimeter_Glass_Guards` 隱形落地防穿模碰撞護牆與其物理保護屬性）
- **變更內容**：
  1. **一樓外圍玻璃牆與側門落地碰撞修復 (`game_ui/build_escape.py`)**：
     - 查明原場景一樓北側整排玻璃帷幕中上段（34 座 `window__*`、`Z=4.49..7.25m` 與 102 片 `glass_02_4__*`、`Z=4.55..6.87m`）及南側中段外牆（20 座 `BrickLightWall__*`、`Z=4.74..5.55m`）皆為 `NO_COLLISION`，且東北側鈔票樓梯上方東側玻璃／門片（`X=68.09`）為 0 厚度單面片、東西側門（`Y=-47.5`）開放，導致玩家起跳可越過低窗框穿模跳出館外。
     - 於 `build_perimeter_glass_guards()` 生成覆蓋一樓樓高（`Z=3.20..6.35m`、厚 `0.28m`、`TRIANGLE_MESH` 精確三角形碰撞、`use_collision_bounds=False`）的隱形實體護牆 `Perimeter_Glass_Guards`，涵蓋東北側鈔票樓梯北側／東側玻璃牆、大廳正門左右玻璃牆與正門後方背牆（留出 4cm 不遮擋正門 `E` 互動射線）、西北側玻璃立面及東西側出入口。
     - 於 `consolidate_delta_static_meshes()` 將一樓高度範圍（`z_min < 6.15 and z_max > 3.20`）內原為 `NO_COLLISION` 的 `window*`、`glass_02_4*`、`BrickLightWall*` 一併轉為 `STATIC` 並納入空間碰撞分區。
  2. **半透明深淺灰小地圖、內嵌光點小字註明與移除下方圖例列 (`scripts/generate_minimap_assets.py`、`game_ui/minimap.py`、`game_ui/round_ui.py`)**：
     - 重新生成 `game_ui/minimap_1f.png`：底圖改為半透明深灰底（地板 `RGB 50..68, alpha=172`、背景 `alpha=96`），原接近純白之牆線與障礙外框全面改為淺灰色（`RGB 142,148,156`／`136,142,150`）；HUD 底框改為 2px 細邊框搭配半透明背景（`alpha=0.28`）與 `image_tinted(..., alpha=0.82)`。
     - 移除小地圖下方獨立圖例列（`MINIMAP_LEGEND_RECT`／`_draw_legend`），改在每個地標光點旁直接以 `11px` 帶陰影小字標註 `系辦`、`出口`、`實驗室`（並將 `RoundUI.text()` 最小字級下限由 `12` 調整為 `9`）。
  3. **鈔票樓梯免除無訊號 (`game_ui/minimap.py`)**：
     - 新增 `_is_in_cash_stairwell()` 判定（`X=[53.60, 61.50], Y=[-15.00, -11.75], Z>=0.0`）並置於 `pz < 3.83` 檢查之前，同時移除東北側樓梯口的漸強雜訊，確保玩家走上／走下鈔票樓梯至底層平台皆維持 `noise = 0.0` 清晰小地圖，不顯示 `NO SIGNAL`。
  4. **強化 6 階遞進分段雪花干擾特效 (`game_ui/minimap.py`)**：
     - 將主樓梯北側接近距離（`0.35m ~ 9.00m`）劃分為 6 個鮮明分段層級（`NOISE_TIER_BANDS` / `noise_tier()`：`0.14` → `0.30` → `0.48` → `0.68` → `0.86` → `1.00`）。
     - 每階分別強化深色遮罩（`veil_alpha 0.04..0.92`）、雪花顆粒數（`40..740` 顆）、水平干擾條（`1..8` 條）與 CRT `minimap_static.png` 漸強疊加（`0.00..0.94`），並於 Tier 5 加入閃爍 `WEAK SIGNAL` 提示、Tier 6 切換為全雜訊 `NO SIGNAL`。
- **驗證與測試**：
  - 單元測試：`game_ui.test_escape_flow`（19 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（6 項）、`tests.test_minimap`（4 項，含鈔票樓梯全段清晰與 6 階分段遞進斷言）共 **36/36 通過**。
  - BVH 外圍碰撞掃描：對 `ghost-escape_玻璃碰撞修復與小地圖優化.blend` 掃描東北側鈔票樓梯北／東玻璃、大廳北側東西玻璃、西北側玻璃立面與東西側門（`Z=3.6..5.8m`），全部 **0 處漏縫**，且正門 `Designated escape exit` 射線第一命中正常無遮擋。
  - UPBGE 前景實機驗證：啟動 `view3d.game_start()` 實機跳躍衝撞東北側鈔票樓梯北側玻璃（`max_y=-12.412, max_z=5.432`）、東側玻璃門（`max_x=67.836, max_z=5.462`）與大廳北側玻璃（`max_y=-12.597, max_z=5.448`）皆被確實阻擋；並檢查 6 張實機截圖（出生點半透明小地圖＋光點小字、鈔票樓梯底端 `noise=0.0`、主樓梯 Tier 1/3/5 與 Tier 6 `NO SIGNAL`），顯示完全符合預期且 0 執行期錯誤。

---

## v9：`ghost-escape_樓梯碰撞與鈔票小地圖修正.blend`
- **日期**：2026-12-12
- **基於版本**：`ghost-escape_玻璃碰撞修復與小地圖優化.blend`（累積保留暗區補光、幀率優化、體力跑步、手持道具欄、天花板／外圍玻璃牆碰撞修復、可調式鬼速、考卷結局二、鈔票談判、1F 半透明小地圖與左 `Shift` 跑步）
- **物件總數**：173
- **變更內容**：
  1. **移除主樓梯間中央與樓梯段空氣牆 (`game_ui/build_escape.py`)**：
     - 查明原 `鬼_動補_1119.blend` 所載之 `Stairwell_Collision_Guards` 內含擋住中層迴廊平台中央的方塊（Box #4 `Z=0.30..3.08`）、第二段樓梯北側低空（Box #3 `Z=0.30..3.26`）與第三段樓梯東側低空（Box #0 `Z=-1.20..0.31`）。
     - 新增 `rebuild_stairwell_collision_guards()` 重建 `Stairwell_Collision_Guards`，僅保留實際存在的 5 面實體牆體（`30` 個三角形、`TRIANGLE_MESH`、`use_collision_bounds=False`），徹底消除樓梯間中央與轉折平台空氣牆。
  2. **放大鈔票疊模型並加入微發光 (`game_ui/build_escape.py`)**：
     - 於 `build_cash_stack_prop()` 將單張鈔票尺寸放大約 2.15×（`0.40m × 0.19m × 0.0036m`），調整 `pickup_hitbox('cash')` 包圍盒與 `HANDHELD_SPECS['cash']` 縮放至 `0.40` 以維持自然第一人稱手持大小。
     - 為 `_cash_tex_mat()` 與 `_cash_edge_mat()` 串接 `Emission Color`／`Emission Strength`（鈔票面 `0.55`、束帶 `0.48`、紙緣 `0.28`），搭配微補光使鈔票在暗處清晰可見。
  3. **刪除鈔票提示中關於自動販賣機的文字 (`game_ui/escape_flow.py`、`game_ui/escape_runtime.py`、`game_ui/test_escape_flow.py`)**：
     - `CASH_STATUS_HINT` 改為 `持鈔票對鬼按E可與之談判(無距離限制)`，同步調整狀態欄背景寬度為 `740` 並更新測試斷言。
  4. **小地圖新增「進入樓梯並逐漸消失」圖段並將樓梯口經過雪花減半 (`scripts/generate_minimap_assets.py`、`game_ui/minimap.py`、`tests/test_minimap.py`)**：
     - 重製 `game_ui/minimap_1f.png`：主樓梯左側下行梯段（`X=34.80..37.25, Y=-22.25 -> -26.60`）以 `Image.alpha_composite` 繪製開放北口＋由上而下平滑淡入底色的漸消階梯圖樣。
     - `compute_noise_level()` 與 `_TIER_SPECS` 將一樓經過主樓梯口時（`OUTSIDE_NOISE_BANDS`）的雪花特效減半並上限設為 Tier 3（`0.14 → 0.28 → 0.42`）；進入主樓梯漸消區段時切換至 Tier 4（`0.64`）與 Tier 5（`0.84` `WEAK SIGNAL`），走出漸消區段後（`py < -25.80` 或 `pz < 2.55`）才進入 Tier 6（`1.00` `NO SIGNAL`），鈔票樓梯全程維持 `0.0`。
- **驗證與測試**：
  - 單元測試：`game_ui.test_escape_flow`（19 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（6 項）、`tests.test_minimap`（4 項）共 **36/36 通過**。
  - BVH 與材質檢查：`Stairwell_Collision_Guards` 為 5 牆體 30 面、中層平台東西向暢通無阻；`Quest_Cash_Stack` 尺寸 `(0.574, 0.48, 0.076)` 且 3 個材質皆具發光連結。
  - UPBGE 前景實機驗證：實機沿中層平台東西貫通（`min_x=38.001`）與第二段樓梯北向進入平台（`max_y=-22.875`）皆無阻礙；並檢查 6 張實機截圖確認放大微發光鈔票、無販賣機字樣提示、經過樓梯口減半雪花（`0.42`）、漸消樓梯段 Tier 4/5（`0.64`/`0.84`）與跨過漸消段後 `NO SIGNAL`（`1.00`）皆正常且 0 執行期錯誤。

---

## v10：`ghost-escape_場景碰撞修復與小地圖旋轉.blend`
- **日期**：2026-12-12
- **基於版本**：`ghost-escape_樓梯碰撞與鈔票小地圖修正.blend`（累積保留 v9 全功能與修正）
- **物件總數**：173
- **變更內容**：
  1. **修復 1F→2F 封閉樓梯口外凸空氣牆 (`game_ui/build_escape.py`)**：
     - 更新 `rebuild_stairwell_collision_guards()`：將原 1F/B1 共用的南牆空氣牆拆分為 B1/中層段（`Z=-2.65..3.26, X=34.54..41.04`）與 1F 段（`Z=3.26..6.22, X=34.54..39.48` 齊平 `DarkWall__37_`）；修剪 1F→2F 北牆至 `X<=39.37`（齊平 `DarkWall__46_`）；並將樓梯封板空氣牆精準貼齊 `V4_Upstairs_Entrance_Closed`（`X=[39.01,39.19], Y=[-26.82,-24.92]`）。
  2. **修正 1F 石座椅可站上去且跳躍立即頂頭 (`game_ui/build_escape.py`)**：
     - 新增 `adjust_atrium_stone_benches(drop_z=0.10)`：將四座高層石座椅（`Cube.001`、`Cube__2_`、`Cube__4_`、`Cube__5_`）頂面頂點由 `4.735m` 下修至 `4.635m`（底部仍穩固貼地 `3.262m`），相對於 `6.175m` 天花保留 `1.54m` 空間（略高於玩家 `1.42m` 膠囊高度 `0.12m`），可順暢跳上行走但再跳立即頂到天花板。
  3. **補齊樓梯間天花板與樓梯背面碰撞 (`game_ui/build_escape.py`)**：
     - 於 `consolidate_delta_static_meshes()` 將 `SM_Bld_Ceiling_` / `SM_Bld_Floor_Concrete_` 轉為 `STATIC` 的高度範圍放寬至 `-0.5 <= z_min <= 7.0`，並將主樓梯間上層斜梯 `SM_Bld_Stairs_Carpet_02` 與 `SM_Bld_Stairs_Carpet_02__1_` 轉為 `STATIC`。
     - 於 `rebuild_stairwell_collision_guards()` 新增主樓梯間與東北角鈔票樓梯間頂部天花防穿模碰撞板（`Z=[6.17, 6.38]`）。
  4. **封阻東南角打掃工具車後方跳穿牆／玻璃出圖漏洞 (`game_ui/build_escape.py`)**：
     - 於 `build_perimeter_glass_guards()` 在東南角 `SM_Prop_Janitor_Cart_01__1_` 後方南側雙窗（`X=59.02..61.72, Y=-59.68, Z=3.20..6.35`）與對稱西南側雙窗（`X=25.28..27.98, Y=-59.68`）加入 `0.40m` 厚度之落地防穿出碰撞體。
  5. **移除東南角門框旁非逃脫出口之 EXIT 標誌 (`game_ui/build_escape.py`)**：
     - 於 `build_exit()` 移除 `SM_Prop_Sign_Exit_01__2_`、`SM_Prop_Sign_Exit_01__3_` 與對稱西側之 `SM_Prop_Sign_Exit_01__2__1`，僅保留正門唯一逃脫 `EXIT` 燈箱。
  6. **修補 1F 樓梯南牆外地板破洞 (`game_ui/build_escape.py`)**：
     - 新增 `patch_stairwell_floor_hole()` 建立 `V10_Stairwell_Floor_Patch`（`X=[34.78, 37.30], Y=[-27.56, -27.06], Z=3.222..3.262`, `STATIC`），以對齊鄰接材質與 UV 之 `REAL_Damp_Concrete` 與 `REAL_Worn_Timber` 無縫填補 1F 地板缺口。
  7. **180° 旋轉 1F 小地圖使正門出口位於下方 (`game_ui/minimap.py`、`scripts/generate_minimap_assets.py`、`tests/test_minimap.py`)**：
     - 反轉 `world_to_uv()` 與 `compute_facing_dir()` 採「南上北下」視角（`實驗室` 在上方、`出口` 在下方、`系辦` 在右側且其標註自動左移至 `px - 30` 避免超出右邊框）；同步重製 `game_ui/minimap_1f.png` 並更新 `tests/test_minimap.py` 斷言。
- **驗證與測試**：
  - 單元測試：`game_ui.test_escape_flow`（19 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（6 項）、`tests.test_minimap`（4 項）共 **36/36 通過**。
  - BVH 靜態幾何檢查：1F→2F 樓梯口外 `X>39.55` 無任何外凸空氣牆且阻隔面貼齊 `X=39.19`；四座高層石座椅頂面 `4.635m`／天花 `6.175m`；主樓梯間與鈔票樓梯間向上 `+Z` 全段命中實體天花／樓梯背面；東南角打掃車南窗後 0 漏縫；`SM_Prop_Sign_Exit_01*` 殘留為空；`X=34.5..38.0, Y=-28.0..-26.8` 地板 0 破洞。
  - UPBGE 前景實機驗證（`smoke_v10.py`）：`SMOKE_V10_ALL_PASSED` —— 沿 `X=39.9` 通過樓梯口無空氣牆（`max_y=-24.2`）、從矮座椅跳上高石座椅成功（`[35.46, -32.157, 5.345]`）且頂頭無法跳穿天花（`max_z=5.345`）、第二段樓梯跳躍被斜梯天花阻擋（`max_z=2.329`）、打掃車上方朝南與東南連跳無穿出牆外（`min_y=-59.247, max_x=61.453`）；3 張實機截圖確認旋轉後出口在下方之小地圖、無縫修補地板與已移除之 EXIT 牌皆正確無誤。

---

## v11：`ghost-escape_樓梯中層補牆與欄杆清理.blend`
- **日期**：2026-12-12
- **基於版本**：`ghost-escape_場景碰撞修復與小地圖旋轉.blend`（累積保留 v10 全功能與修正）
- **物件總數**：173
- **變更內容**：
  1. **修補主樓梯間中層南牆破洞 (`game_ui/build_escape.py`)**：
     - 查明樓梯中層迴廊南牆 `DarkWall__47_`（`X=[34.609, 40.013], Y=[-27.173, -27.012], Z=[0.314, 3.259]`）於東端距離磚牆 `BrickLightWall__417_`／`419_`（`X=41.022`）尚缺 `1.01m` 寬、整層高的穿孔。
     - 新增 `patch_stairwell_mid_wall_hole()` 建立 `STATIC` 牆面補丁 `V11_Stairwell_Mid_Wall_Patch`（`X=[39.980, 41.060], Y=[-27.173, -27.012], Z=[0.314, 3.270]`），採用鄰接 `REAL_Peeling_Plaster` 材質與對應世界座標 UV 無縫封閉該破洞。
  2. **清理中層靠在磚牆上的無意義欄杆 (`game_ui/build_escape.py`)**：
     - 新增 `cleanup_stairwell_stray_railing()`：刪除重複物件 `V5_Return_Walkway_Guards.001`，並從 `V5_Return_Walkway_Guards` 刪除貼靠在東側實體磚牆上的無意義東段欄杆頂點（`Y < -22.5`、`X=[40.897, 40.956]`），完整保留北側面向地下車庫落差的迴廊護欄（`Y=[-21.093, -21.024]`）。
  3. **修正 1F 高石台階頂面行走卡頓 (`game_ui/build_escape.py`)**：
     - 實測發現 Bullet `btKinematicCharacterController` 的 `step_height = 0.30m` 會在每次水平移動時向上掃描；原 `drop_z = 0.10`（頂高 `4.635m`，淨高 `0.12m < 0.30m`）導致 `stepUp()` 頂到天花板並將水平移動裁半（`0.495 / 0.840m`）。
     - 將 `adjust_atrium_stone_benches(drop_z=0.32)` 調整為下修 `0.32m`（頂高 `4.415m`、天花板 `6.175m`、頭頂淨高 `0.34m > 0.30m`），保留高／低座椅高度差並覆寫重建本版 `.blend`。
- **驗證與測試**：
  - 單元測試：`game_ui.test_escape_flow`、`tests.test_audio`、`tests.test_stamina`、`tests.test_minimap` 共 **36/36 通過**。
  - BVH 靜態幾何檢查：主樓梯中層可視南牆 `X=34.8..41.0, Z=0.4..3.2` 全段 **0 破洞**；東側 `X=[40.70, 41.00], Y=[-27.15, -24.45]` **0 欄杆殘留**；北側迴廊護欄 `Y≈-21.09` 完整保留。
  - UPBGE 前景實機驗證：
    - `smoke_v11.py`：`SMOKE_V11_ALL_PASSED` —— 檢查中層東南角與北向護欄 2 張實機截圖，確認南牆補牆平整封閉、貼牆欄杆已完全清除且北側護欄正常保留。
    - `verify_bench_walk.py`：`BENCH_WALK_VERIFIED_OK` —— 從矮座跳上高石台階 `Cube.001` 成功（`[35.442, -32.0, 5.125]`），`-Y`／`+Y` 及東側 `Cube__4_` 20 幀水平移動距離皆為 `0.840m`（與平地全速完全一致、0 卡頓），原地起跳仍立即頂到天花板（上升 `0.309m`、`max_z=5.434`）。
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_樓梯中層補牆與欄杆清理.blend`
  - **檔案大小**：`101,466,689 bytes`（約 `96.8 MB`）
  - **SHA-256**：`71cb62fb2a281ecfd124c8f0c42dd779831bd0519ed011074f6df8472076223a`

---

## v12：`ghost-escape_小地圖深紅標記與開場對話.blend`
- **日期**：2026-12-19
- **基於版本**：`ghost-escape_樓梯中層補牆與欄杆清理.blend`（累積保留 v11 全功能與修正）
- **物件總數**：173
- **變更內容**：
  1. **左上角小地圖標記降亮改深紅並加入解鎖變色 (`game_ui/minimap.py`、`tests/test_minimap.py`)**：
     - 預設將全部 3 個地標（`系辦`、`出口`、`實驗室`）改為低亮度深紅色 `LOCKED_POI_COLOR = (0.31, 0.03, 0.03, 1.0)`（移除核心 `+0.25` 與文字 `+0.55` 提亮，最大通道值 `<= 1/3`、相對亮度低於原版 `1/7`，外／中光暈透明度亦降至原版 `<= 1/3`）。
     - 新增 `is_poi_unlocked()` 與 `poi_style()`：透過道具解鎖場景後切換為高彩度、高亮度顏色（`實驗室`：`lab_open` → 亮青 `(0.08, 0.84, 1.00)`；`出口`：`exit_unlocked` / `exam_passed` → 亮翠綠 `(0.10, 1.00, 0.42)`；`系辦` 無道具鎖維持深紅）。
  2. **開場動畫後固定視角獨白演出 (`game_ui/round_ui.py`、`game_ui/round_audio.py`、`scripts/ghost_pursuit_controller.py`、`tests/test_opening.py`)**：
     - 新增 `OPENING_INTRO` 階段（全程鎖定玩家移動、跳躍、視角轉動與互動，僅在開場動畫播畢或跳過後觸發；失敗重試仍直接進入遊戲）：
       1. `line_0`（直視鬼）：`！這該不會是......會長？`（左鍵繼續）
       2. `line_1`（直視鬼）：`他似乎看起來沒有想要對我怎樣`（左鍵繼續）
       3. `look_away`（向右側 `-78°` 轉開視線 `0.75s`）：`話說......台達館怎麼變成這`（隱藏提示且鎖定不可按鍵跳過；期間鬼解除牽制朝玩家推進並播放走路動畫與腳步聲）
       4. `snap_back`（`0.14s` 快速強制拉回鬼身上並凍結鬼）
       5. `line_3`：`剛才他是不是向我走過來了`（左鍵繼續）
       6. `line_4`：`我得快點離開這裡。不知為何，我總感覺要是被會長抓到就完了。`（左鍵結束開幕並交還操作）
     - `opening_stage` 統一採用字串型別以避免 UPBGE `KX_GameObject` 整數屬性寫入字串失敗。
     - `round_audio.py` 於 `opening_intro` 期間維持柔和鴨音 BGM 並於 `look_away` 鬼前進時同步播放微弱腳步聲。
- **驗證與測試**：
  - 單元測試：`tests.test_minimap`（5 項）、`tests.test_audio`（7 項）、`tests.test_stamina`（6 項）、`game_ui.test_escape_flow`（19 項）共 **37/37 通過**；`tests.test_opening` 新增／更新開場獨白流程與不可跳過側視角驗證（全檔 19/22 通過，另 3 項為既有 v4 手持道具欄斷言未更動）。
  - UPBGE 前景實機驗證（`smoke_v12`）：`SMOKE_V12_ALL_PASSED` —— 檢視全部 8 張實機截圖，確認 5 句台詞與提示顯示/隱藏完全正確、`-78°` 側視角即使於 `1574×724` 寬螢幕下亦完全將鬼移出畫面、期間鬼由 `[43.5, -42.5, 3.912]` 實際前進 `4.192 m` 至 `[43.605, -38.309, 3.912]` 並於拉回視角後凍結於半步姿勢，且小地圖三處深紅低亮標記於 `lab_open` / `exit_unlocked` 後正確切換為高彩高亮顏色。
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_小地圖深紅標記與開場對話.blend`
  - **檔案大小**：`101,470,369 bytes`（約 `96.8 MB`）
  - **SHA-256**：`9ea1fbd730a71c6d19d5ff74a5783f00446648cbc0624fc7e80289ac6c8f0c4a`

---

## v13：`ghost-escape_全場景與副空間邊界碰撞修復.blend`
- **日期**：2026-12-19
- **基於版本**：`ghost-escape_小地圖深紅標記與開場對話.blend`（累積保留 v12 全功能與修正，並保留 v11／v12 原檔不覆蓋）
- **物件總數**：176（+3：隱形邊界護牆 `office::Boundary_Guards`、`power::Boundary_Guards`、`lab::Boundary_Guards`）
- **變更內容**（`game_ui/build_escape.py`）：
  1. **副空間薄窗／櫃體／桌椅碰撞補齊 (`_SUBSPACE_COLLISION_KEYWORDS` / `_needs_subspace_collision()`)**：
     - 查明 `import_room()` 舊條件 `min(dims) > 0.04 or is_horizontal_slab` 將三間副空間的薄玻璃窗（`office` 東牆、`lab` 西牆各 8 面）、橫樑窗框、鐵櫃門板／層板、配電盤面板／背板、課桌腿／前擋板、椅殼與助教電腦機殼等歸入 `Static_Visual`（`NO_COLLISION`）。
     - 新增 `_SUBSPACE_COLLISION_KEYWORDS` 並納入 `collision_batch`（`STATIC`），且刻意排除門扇覆蓋層（如 `Raised lower door panel`、`Old translucent door glass`、`door lower inset`、`door vision glass`、`door glass`）以避免遮擋副空間返程門 `room_return` 互動射線。
  2. **三間副空間隱形實體邊界護牆 (`build_subspace_boundary_guards()`)**：
     - `office`：補齊天花板實體層（`Z=[2.82, 3.22]`）、東側窗牆厚背牆（`X=[122.38, 122.72]`），及西側 4 座空心檔案櫃實體包圍盒（`X=[117.65, 118.22]`）。
     - `power`：補齊天花板實體層（`Z=[3.32, 3.72]`）與配電盤整排實體封箱（`X=[157.58, 158.37], Y=[1.71, 6.48], Z=[0.00, 2.35]`）。
     - `lab`：補齊均勻天花板實體層（`Z=[2.93, 3.33]`）、西側窗牆厚背牆（`X=[196.02, 196.38]`）與南側大門背牆（`X=[197.70, 198.90], Y=[-0.22, -0.09], Z=[0.00, 2.45]`）。
  3. **修正系辦鐵撬浮空穿模 (`build_office()`)**：
     - 將原本浮在半空且穿過 CRT 螢幕的鐵撬 `(118.45, 4.31, 1.35)` 下放平躺於低檔案櫃前方地面 `(118.45, 4.12, 0.063)`（`escape_hitbox` 調整為 `(0.28, 0.72, 0.26)`）。
  4. **封阻 B1 車道斜坡西側漏口與頂端越牆漏洞 (`build_perimeter_glass_guards()`)**：
     - 擴大北側鐵捲門碰撞體（`X=[21.20, 30.80], Y=[-6.88, -6.32], Z=[-3.20, 4.00]`），新增西側擋土護牆（`X=[21.425, 22.075], Y=[-12.15, -6.55], Z=[-3.20, 4.00]`）與東側邊緣護牆（`X=[30.04, 30.46], Y=[-10.15, -6.45], Z=[-3.20, 4.00]`），同時保持 `X=31.2` 車道走廊暢通。
  5. **補強台達 1F 三面過薄牆板 (`build_perimeter_glass_guards()`)**：
     - 查明大廳展板 `BrickLightWall__86_`（厚 `0.044m`）在東側實測可穿過（`49.8 → 45.107`），且西南外牆 `DarkWall__15__1` 與東北外牆 `DarkWall__38_` 僅厚 `0.036m`（小於單幀步長 `0.085m`）；三處皆新增 `0.28~0.32m` 厚隱形 `STATIC` 背牆／包圍盒。
- **驗證與測試**：
  - 網格清理（`sanitize_scene_meshes`）：`cleaned=1, removed_loose_verts=3, clamped_polys=0`。
  - 單元測試：`tests.test_minimap`、`tests.test_audio`、`tests.test_stamina`、`game_ui.test_escape_flow` 共 **37/37 通過**（`0.214s`）。
  - BVH 靜態掃描（`verify_bvh_v13.py`）：`office`、`power`、`lab` 皆 `floor_holes=0 ceil_holes=0 perim_holes=0 gaps_360=0`；`delta` `1F_perim_gaps=0`；B1 斜坡 `X=21.25..30.80, Z=-2.0..3.6` 0 缺口（`x=30.85` 位於車道旁外側實牆 `Y=-5.13`）。
  - UPBGE 前景實機驗證（`verify_v13_live.py`）：`VERIFY_V13_DONE probes=59 fails=0 ray_fails=0` —— **14/14 互動射線全數命中**（含 `office room_return` → `office::Door solid leaf`、`delta cash` → `cash interaction hitbox`），**59/59 碰撞／跳躍／薄牆／天花／B1 斜坡探測全數通過**（`f1_display_wall_W=47.82`、`E=48.78`、`f1_sw_thin_wall_W=19.78`、`f1_ne_thin_wall_E=66.266`、`b1_ramp_farW..farE` 擋於 `Y=-7.149..-7.215`）。
  - 視覺確認：檢視 `v13_office_crowbar_fixed.png` 確認鐵撬平躺於地面無浮空或穿模。
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_全場景與副空間邊界碰撞修復.blend`
  - **檔案大小**：`101,477,101 bytes`（約 `96.8 MB`）
  - **SHA-256**：`a46267c1278b935916e8d69ddeb02d0b63af0d59873267048c5f53a8e0ea8f34`

---

## v14：`ghost-escape_開場運鏡逐字對話與會長用詞.blend`
- **日期**：2026-12-19
- **基於版本**：`ghost-escape_全場景與副空間邊界碰撞修復.blend`（累積保留 v13 全功能與碰撞修復，並保留 v11–v13 原檔不覆蓋）
- **物件總數**：176
- **變更內容**：
  1. **開場轉頭運鏡重做（`game_ui/round_ui.py`、`scripts/ghost_pursuit_controller.py`）**：
     - 改為緩慢立方減速（cubic ease-out）轉頭（`OPENING_LOOK_AWAY_TURN_DURATION = 1.35s`），越轉越慢，轉到底停留 `OPENING_LOOK_AWAY_HOLD_DURATION = 0.40s`（總長 `1.75s`），轉回時維持既有快速拉回（`OPENING_SNAP_BACK_DURATION = 0.14s`, `rate=28.0`）。
     - 新增 `_opening_edge_yaw_rad()` 依目前視窗投影矩陣計算偏轉角（`OPENING_LOOK_AWAY_EDGE_RATIO = 0.80`、備援 `-41°`），使轉到底時會長仍留在畫面左側邊緣可見；並於偏轉 `0.12s` 後解除凍結開始逼近。
  2. **小地圖深紅標記亮度調升至 1.4×、白字地名與解鎖亮紅光點（`game_ui/minimap.py`）**：
     - `LOCKED_POI_COLOR` 由 `(0.31, 0.03, 0.03, 1.0)` 調升為 `(0.434, 0.042, 0.042, 1.0)`，光暈透明度同步提升 1.4×（外圈 `0.084 + 0.042 * pulse`、內圈 `0.21`）。
     - 地點名稱文字全部改為白字 `POI_LABEL_COLOR = (1.00, 1.00, 1.00, 0.95)`（鎖定與解鎖皆維持白字）。
     - 副場景透過道具解鎖後，標記圓點統一切換為亮紅色 `UNLOCKED_POI_COLOR = (1.00, 0.14, 0.14, 1.0)`（外圈 `0.28 + 0.14 * pulse`、內圈 `0.58`）；依指示直接原地更新 v14 `.blend`（`save_version = 0`，不產生備份）。
  3. **對話框全面改為快速逐字顯示、更新文本與提示字樣（`game_ui/round_ui.py`）**：
     - 新增 `typewriter_text()`（`DIALOG_TYPEWRITER_DURATION = 0.24s`，每句話皆於 `0.30s` 內完全顯示），套用至 `OPENING_INTRO`、`DIALOG` 與 `EXAM_WRONG`，並追蹤 `dialog_line_started`（`look_away → snap_back` 不重置以避免重複打字）。
     - 更新開場台詞：
       - `這該不會是，會長？`
       - `......他似乎沒有想要對我怎麼樣`
       - `話說，台達館怎麼變成這——`
       - `剛才他是不是向我走過來了`
       - `我得快點離開這裡。不知為何，我總感覺要是被會長抓到就完了。`
     - 對話框繼續提示由 `點擊滑鼠左鍵繼續` 改為 `left click`（完整顯示後才出現）。
  4. **玩家可見文字全面將「鬼」替換為「會長」（`game_ui/round_ui.py`、`game_ui/escape_flow.py`、`game_ui/escape_runtime.py`）**：
     - 談判對話框說話者 `鬼（會長）` → `會長`。
     - 標題畫面與面板：`鬼速設定：` → `會長速度：`、`鬼移動速度` → `會長移動速度`。
     - `CASH_STATUS_HINT` → `持鈔票對會長按E可與之談判(無距離限制)`，互動提示 `E 與鬼談判` → `E 與會長談判`，考卷／談判訊息與目標文字亦全部替換為 `會長`（內部檔名與物件識別名保留不變）。
- **驗證與測試**：
  - 單元測試（原地更新後複測）：`tests.test_minimap`、`tests.test_audio`、`tests.test_stamina`、`game_ui.test_escape_flow` 共 **37/37 通過**（`0.080s`）；`tests.test_opening` 開場流程／逐字顯示／會長用詞 **4/4 通過**（`0.374s`）。
  - 小地圖實機截圖複驗（`verify_minimap_white_red`）：確認鎖定時三處光點為低亮深紅、文字皆為白字；解鎖 `實驗室` 與 `出口` 後圓點轉亮紅色、文字維持白字，`系辦` 保持深紅。
  - UPBGE 前景實機煙霧測試（`smoke_v14`）：`SMOKE_V14_DONE {"ok": true, "shots": 9, "ghost_moved_m": 8.234, "snap_shift_m": 0.087, "speaker": "會長"}`：
    - 運鏡角速度實測：`t=0.022→0.302s` 為 `80.4°/s`、`t=0.710→1.118s` 降至 `11.6°/s`、`t=1.341→1.739s` 停留期穩定保持 `-132.18°`（位移 `0.00°`）。
    - 會長於 `look_away` 期間前進 `8.234 m`（`-42.5 → -34.269`），拉回後凍結於 `-34.182`。
    - 目視檢視全部 9 張實機截圖，確認標題會長速度面板、新開場台詞、`left click`、轉到底時會長位於畫面左緣、1.4× 深紅小地圖標記與談判對話框說話者 `會長` 皆正確無誤。（註：首幀因 Shader 編譯導致 `02_opening_line0_typing.png` 截於 `>0.24s` 後，逐字顯示邏輯已由單元測試完整驗證。）
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_開場運鏡逐字對話與會長用詞.blend`
  - **檔案大小**：`101,242,072 bytes`（約 `96.6 MB`）
  - **SHA-256**：`cbba0a4d8b9fa2882e49c36fb634fbe49a76e07aa964c591177f2bff9259ed21`

---

## v15：`ghost-escape_樓梯口尋路防打轉修復.blend`
- **日期**：2026-12-19
- **基於版本**：`ghost-escape_開場運鏡逐字對話與會長用詞.blend`（依指示保留 v14 原檔作為備份，不覆蓋）
- **物件總數**：176
- **變更檔案**：`scripts/ghost_pursuit_controller.py`、`tests/test_stair_navigation.py`
- **根因診斷與修復內容**：
  1. **主樓梯口進出與折返打轉修復 (`scripts/ghost_pursuit_controller.py`)**：
     - 調整 `STAIR_NODES_1F_TO_B1[0]` 至 `(36.25, -21.20, 3.26)`、`[1]` 至 `(36.20, -22.85, 3.15)`，並擴大 `_is_in_stairwell_volume()` 第一段咽喉範圍（`35.00 <= x <= 37.25, -25.50 <= y <= -22.05, foot_z >= 2.50`）。
     - 新增 `_has_passed_stair_node()` 單調前進與中段初始節點跳過判定，搭配 1F（`y >= -21.45`）與 B1（`x <= 34.50`）出口遲滯條件，防止會長在樓梯口倒退回上一節點並原地 180° 打轉。
     - 對齊 `F1_OBSTACLE_AABBS[0]` 北緣（`-22.00`）與 `[5]` 南緣（`-22.50`），`WAYPOINT_REACH_XY = 0.35`、`F1_OBSTACLE_CLEARANCE = 0.48`、`_nav_wp_cache` TTL 縮短為 `2` 幀。
  2. **東北側鈔票樓梯口死循環修復 (`scripts/ghost_pursuit_controller.py`)**：
     - 於 `F1_OBSTACLE_AABBS` 新增東北側鈔票樓梯圍牆盒 `(52.12, 60.72, -14.70, -11.95, False)`，並新增 `_is_in_cash_stairwell_volume()` 與黏著進入旗標 `_cash_stair_entered`（經東側入口 `cash_mouth = (62.00, -13.30, 3.26)` 進入）。
  3. **轉角雙軸吸附與 Dijkstra 提早切角修復 (`scripts/ghost_pursuit_controller.py`)**：
     - `_pad_point_outside_boxes()` 改為最近單軸外推，移除雙軸吸附至轉角的舊邏輯，避免經過障礙側緣時把路徑點往後拉回轉角造成 180° 折返。
     - `_select_next_navmesh_waypoint()` 跳過 Detour 起點 `waypoints[0]`，並新增帶法向距離限制（`perp <= 0.45`）之單調越點跳過判定，避免回頭選取身後轉角點。
     - `_detour_segment_around_obstacles()` 將 `core_m` 由 `0.08` 提升至 `0.28`，並為轉角單調跳過補上 `perp <= 0.28` 護欄，避免尚未繞過牆角便提早切過 `BrickLightWall__1_` 實體邊緣。
  4. **西側狹窄門框防擦撞與置中引導 (`scripts/ghost_pursuit_controller.py`)**：
     - `_steer_with_wall_gliding()` 加入切線方向遲滯（`_wall_slide_dir`）、狹窄門框偵測（左右觸鬚同時命中對向牆面時保留前進分量自動置中，且僅於 `center_hit_d < 0.42` 才觸發 90° 切線翻轉），並於 `_escape_timer > 0` 期間略過觸鬚滑行。
     - 於 `F1_OBSTACLE_AABBS` 補齊西側走廊門框南側門柱 `(31.50, 31.90, -22.00, -20.82, False)`，使繞行路徑自動外推 0.48m 至門洞中央 `Y = -20.34`，避免 `findPath()` 貼南側門柱 `(31.85, -20.91)` 卡住。
- **驗證與測試**：
  - **單元測試**：擴充 `tests/test_stair_navigation.py`（共 10 項樓梯與尋路防打轉測試），搭配 `tests.test_minimap`、`tests.test_audio`、`tests.test_stamina`、`game_ui.test_escape_flow` 與 `tests.test_opening` 4 項開場測試，共 **51/51 通過**（`0.435s`）。
  - **UPBGE 前景實機 13 組樓梯口測試（`diag_stair_before.json` v14 vs `diag_stair_after.json` v15 成品）**：
    - 整體結果：**13/13 `reached=True`、`slow_ticks=0`、`esc_ticks=0`**，所有案例 `worst_18t_spin` 皆降至 `55.1°`～`111.3°`（`net_xy >= 1.251m`）。
    - 重點改善案例：

      | 測試案例 | v14 修復前（`worst_18t_spin` / 狀態） | v15 修復後（`worst_18t_spin` / 狀態） |
      | :--- | :--- | :--- |
      | `1f_ne_cash_stair_mouth` | `reached=False`, `398.3°`, `net=0.377m`, `esc=43`, `slow=13` | `reached=True`, `111.3°`, `net=1.304m`, `esc=0`, `slow=0` |
      | `1f_to_b1_from_east` | `reached=True`, `269.7°`, `net=0.463m`, `total_dyaw=503.3°` | `reached=True`, `72.9°`, `net=1.303m`, `total_dyaw=240.1°` |
      | `b1_to_1f_exit_west` | `reached=True`, `204.3°`, `net=0.087m`, `total_dyaw=401.9°` | `reached=True`, `99.7°`, `net=1.302m`, `total_dyaw=190.2°` |
      | `b1_to_1f_exit_north` | `reached=True`, `201.5°`, `net=0.079m`, `total_dyaw=323.5°` | `reached=True`, `55.1°`, `net=1.310m`, `total_dyaw=103.4°` |
      | `b1_to_1f_exit_south` | `reached=True`, `177.3°`, `net=1.361m`, `total_dyaw=407.2°` | `reached=True`, `90.9°`, `net=1.341m`, `total_dyaw=258.1°` |
      | `1f_to_b1_from_west` | `reached=True`, `67.8°`, `net=1.296m`, `total_dyaw=200.1°` | `reached=True`, `61.5°`, `net=1.303m`, `total_dyaw=176.7°` |
      | `1f_to_b1_from_atrium_S` | `reached=True`, `104.2°`, `net=1.297m` | `reached=True`, `111.1°`, `net=1.298m` |
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_樓梯口尋路防打轉修復.blend`
  - **檔案大小**：`101,481,621 bytes`（約 `96.8 MB`）
  - **SHA-256**：`53fb965d71ee2347adce3c055146f44c4676897a29b7d79910a5790b2bae9f92`
  - **備份保留**：v14 `artifacts/ghost-escape_開場運鏡逐字對話與會長用詞.blend`（`101,242,072 bytes`，SHA-256 `cbba0a4d8b9fa2882e49c36fb634fbe49a76e07aa964c591177f2bff9259ed21`）完整保留未動。

---

## v16：`ghost-escape_開場動畫雙語字幕.blend`
- **日期**：2026-12-23
- **基於版本**：`ghost-escape_樓梯口尋路防打轉修復.blend`（依指示保留 v15 原檔作為備份，不覆蓋）
- **物件總數**：176
- **變更檔案**：`game_ui/intro.py`、`game_ui/round_ui.py`、`tests/test_opening.py`
- **變更內容**：
  1. **開場影片（`INTRO`）補上英文輔字幕並將跳過提示移至右上角 (`game_ui/intro.py`、`game_ui/round_ui.py`)**：
     - 保留 `assets/opening.mp4` 原本燒錄的中文字幕（不動原檔與 SHA-256 校驗），於 `intro.Movie` 新增 `self.timestamp` 即時同步播放時間軸。
     - 依逐幀確認之 9 組時間軸於 `INTRO_SUBTITLES_EN` 新增對應英文輔字幕，透過 `intro_subtitle_at()` 與 `_draw_intro_subtitle()` 在中文字幕正下方（`y=689..716`）疊加半透明底框英文輔字幕。
     - 將 `Hold SPACE to skip` 移至右上角（`INTRO_SKIP_RECT = (972, 18, 286, 36)`），不再遮擋下方字幕區。
  2. **修正 UPBGE 0.50 開場影片正交投影裁切與拉伸問題 (`game_ui/intro.py`)**：
     - 實機截圖發現 UPBGE 0.50 內建 `KX_Camera` 正交投影矩陣重複乘算視窗寬高比（於 `1574×703` 視窗上將 `16:9` 影片壓縮至 `1035px` 並裁掉上下約 23%，連帶裁切原燒錄中文字幕）。
     - 新增 `Movie._sync_camera_projection()`，改以直接設定 `camera.projection_matrix` 精準對齊 `RoundUI.canvas()`（`1280×720`），保留無 `mathutils.Matrix` 環境下的 `ortho_scale` 相容分支。
  3. **全對話框中英雙語排版規範（中文主、英文輔）(`game_ui/round_ui.py`)**：
     - **3D 開場運鏡對話（`OPENING_INTRO`）**：保留 `OPENING_LINES` 原 5 句中文台詞不變，新增對應英文 `OPENING_LINES_EN`（統一用詞 `Chairman`）。
     - **鈔票談判對話（`DIALOG` / `enter_negotiation_dialog()`）**：新增 `NEGOTIATION_LINES` 與 `NEGOTIATION_LINES_EN`（2 句），內部維持 `dialog_speaker = '會長'` 以相容既有測試。
     - **答錯考卷安全自白（`DIALOG` / `enter_safe_wrong_dialog()`）**：新增 `SAFE_WRONG_LINES` 與 `SAFE_WRONG_LINES_EN`。
     - **答錯考卷驚悚提示（`EXAM_WRONG`）**：新增 `EXAM_WRONG_LINE` 與 `EXAM_WRONG_LINE_EN`。
     - **統一雙語說話者與渲染**：新增 `DIALOG_SPEAKER_BILINGUAL` 與 `bilingual_speaker()`，於 `_draw_dialog_box(..., subtitle_en='')` 內統一將說話者顯示為 `你 / You`、`會長 / Chairman`，並採中文主（`27px`）、英文輔（`17px`）上下排版與同步逐字顯示；此補充直接原地更新 `v16`（`save_version = 0`，未另建備份檔）。
- **驗證與測試**：
  - **單元測試**：`tests.test_opening` 5 項開場測試（含 `test_opening_bilingual_subtitles` 覆蓋 `INTRO`、`OPENING_INTRO`、`bilingual_speaker()`、談判對話、安全自白與 `EXAM_WRONG`）搭配 `tests.test_minimap`、`tests.test_audio`、`tests.test_stamina`、`tests.test_stair_navigation`、`game_ui.test_escape_flow` 共 **52/52 通過**（`0.348s`）。
  - **UPBGE 前景實機截圖驗證**：
    - 開場（`v16_01_intro_cue1.png`、`v16_02_intro_cue4.png`、`v16_03_opening_line0.png`、`v16_04_opening_line4.png`）：`INTRO`（`t=1.59s`、`t=11.2s`）完整 16:9 畫面無裁切，手錶與原燒錄中文字幕完整呈現於英文輔字幕底框上方且零重疊，`Hold SPACE to skip` 穩妥置中於右上角底框內；`OPENING_INTRO`（`line_0`、`line_4`）完整顯示無溢界。
    - 其餘對話框（`v16_05_negotiate_line0.png`、`v16_06_negotiate_line1.png`、`v16_07_safe_wrong.png`、`v16_08_exam_wrong.png`）：`會長 / Chairman`、`你 / You`、中文主、英文輔與 `left click` 皆清晰落於對話框內且零溢界、零重疊。
- **建置成品資訊（免版控 `.blend`，可由 `game_ui/build_ghost_scene.py` 重建）**：
  - **檔案名稱**：`artifacts/ghost-escape_開場動畫雙語字幕.blend`（全對話框雙語補充為原地更新，`save_version = 0`，未產生 `.blend1` 備份）
  - **檔案大小**：`101,247,805 bytes`（約 `96.6 MB`）
  - **SHA-256**：`d8a3729ec85a89a509d2c19c65aaebd6b4727928e9782ec77f897cfee3c081b7`
  - **備份保留**：v15 `artifacts/ghost-escape_樓梯口尋路防打轉修復.blend`（`101,481,621 bytes`，SHA-256 `53fb965d71ee2347adce3c055146f44c4676897a29b7d79910a5790b2bae9f92`）完整保留未動。
