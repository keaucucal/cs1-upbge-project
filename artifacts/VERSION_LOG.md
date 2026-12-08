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
