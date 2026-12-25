# 更新日誌 (CHANGELOG)

本文件記錄本分支／版本在台達館主空間（最新主場景檔名：`鬼_動補_1119.blend` 與 `scripts/`）中完成的所有功能、修復與優化，方便組員與整合用 AI Agent 快速掌握最新進度。

---

## [2026-12-19] 小地圖深紅標記、開場獨白演出與全場景／副空間邊界碰撞修復（v12 ~ v13）

> 本階段各版完整實測數據與變更對照詳見 [`artifacts/VERSION_LOG.md`](./artifacts/VERSION_LOG.md)。`.blend` 成品遵循 `.gitignore` 不入版控，組員可從 `鬼_動補_1119.blend` 執行 `game_ui/build_ghost_scene.py` 完整重現最新可遊玩檔案（`ghost-escape_全場景與副空間邊界碰撞修復.blend`，`101,477,101 bytes` / 約 `96.8 MB`，SHA-256 `a46267c1278b935916e8d69ddeb02d0b63af0d59873267048c5f53a8e0ea8f34`）。

### ✨ 新增功能 (Features)
- **小地圖地標降亮改深紅與解鎖變色（[v12](./artifacts/VERSION_LOG.md)）**：
  - 預設將 `系辦`、`出口`、`實驗室` 三處標記降亮至原版 `<= 1/3` 並改為深紅色 `LOCKED_POI_COLOR = (0.31, 0.03, 0.03, 1.0)`；場景透過道具解鎖後切換為高彩度、高亮度顏色（`實驗室`：`lab_open` → 亮青 `(0.08, 0.84, 1.00)`；`出口`：`exit_unlocked` / `exam_passed` → 亮翠綠 `(0.10, 1.00, 0.42)`；`系辦` 無道具鎖維持深紅）。
- **開場動畫後固定視角獨白演出（`OPENING_INTRO`）**：
  - 在 `game_ui/round_ui.py`、`game_ui/round_audio.py` 與 `scripts/ghost_pursuit_controller.py` 新增 5 句腳本式獨白流程，全程鎖定玩家移動、視角轉動與 HUD，以滑鼠左鍵推進對話。
  - 第三句觸發不可跳過之 `-78°` 側視角（`0.75s`），期間鬼解除牽制朝玩家推進並播放走路動畫與微弱腳步聲；隨後以 `0.14s` 快速強制拉回鬼身上並凍結鬼，講完最後兩句後交還玩家操作。

### 🐛 錯誤修復 (Bug Fixes)
- **三間副空間薄窗／櫃體／桌椅碰撞補齊（[v13](./artifacts/VERSION_LOG.md)）**：
  - 於 `game_ui/build_escape.py` 新增 `_SUBSPACE_COLLISION_KEYWORDS`，將 `office`、`power`、`lab` 的薄玻璃窗、橫樑窗框、鐵櫃門板／層板、配電盤面板／背板、課桌腿／前擋板、椅殼與助教電腦機殼納入 `STATIC` 碰撞，並排除門扇覆蓋層以保持返程門 `room_return` 互動射線暢通。
- **副空間隱形實體邊界護牆（`build_subspace_boundary_guards()`）**：
  - 新增 `office::Boundary_Guards`、`power::Boundary_Guards`、`lab::Boundary_Guards`，補齊三間副空間天花板、窗牆厚背牆、系辦西側 4 座檔案櫃實體封箱、配電室配電盤整排封箱與實驗室南側大門背牆。
- **系辦鐵撬浮空穿模修復**：將原本浮在半空且穿過 CRT 螢幕的鐵撬下放平躺於低檔案櫃前方地面 `(118.45, 4.12, 0.063)`。
- **B1 車道斜坡漏洞與 1F 過薄牆板補強（`build_perimeter_glass_guards()`）**：
  - 擴大 B1 北側鐵捲門碰撞體並補齊西側擋土護牆與東側邊緣護牆，封死斜坡西側漏口與頂端越牆路徑，同時保留 `X=31.2` 車道走廊暢通。
  - 為 `delta` 1F 三面過薄牆板（大廳展板 `BrickLightWall__86_`、西南外牆 `DarkWall__15__1`、東北外牆 `DarkWall__38_`）加上 `0.28~0.32m` 厚隱形 `STATIC` 背牆／包圍盒防止穿模。

### 📚 文件與測試 (Docs & Tests)
- 更新 [artifacts/VERSION_LOG.md](./artifacts/VERSION_LOG.md)（v12 ~ v13）、[tests/test_minimap.py](./tests/test_minimap.py) 與 [tests/test_opening.py](./tests/test_opening.py)。
- `tests.test_minimap`、`tests.test_audio`、`tests.test_stamina`、`game_ui.test_escape_flow` 共 **37/37** 單元測試通過；BVH 靜態掃描確認 `office`、`power`、`lab` 與 `delta` 1F／B1 斜坡 0 破洞漏縫；UPBGE 0.50 實機驗證 **59/59** 邊界碰撞探測與 **14/14** 互動射線全數通過（0 失敗）。

---

## [2026-12-09 ~ 2026-12-12] 一樓戰術小地圖、左 Shift 跑步、全場碰撞與場景破洞修復（v7 ~ v11）

> 本階段各版完整實測數據與變更對照詳見 [`artifacts/VERSION_LOG.md`](./artifacts/VERSION_LOG.md)。`.blend` 成品遵循 `.gitignore` 不入版控，組員可從 `鬼_動補_1119.blend` 執行 `game_ui/build_ghost_scene.py` 完整重現最新可遊玩檔案（`ghost-escape_樓梯中層補牆與欄杆清理.blend`，`101,466,689 bytes` / 約 `96.8 MB`）。

### ✨ 新增功能 (Features)
- **一樓半透明戰術小地圖（[v7 ~ v10](./artifacts/VERSION_LOG.md)）**：
  - 依據 `鬼_動補_1119.blend` 實測一樓 `Navmesh` 與牆面幾何切片產生 `512×512` 平面圖 `game_ui/minimap_1f.png` 與雜訊貼圖 `game_ui/minimap_static.png`，採用半透明深灰地板／淺灰牆線配色並進行 180° 旋轉（「南上北下」使大廳正門出口位於下方），於光點旁直接以 `11px` 小字標註 `系辦`、`出口`（下方）與 `實驗室`（上方），移除獨立下方圖例列。
  - 即時顯示玩家位置箭頭與視線扇形；靠近主樓梯口觸發減半微弱雪花（最高 Tier 3 `0.42`），進入主樓梯漸消階梯圖段切換為 Tier 4/5（`0.64` / `0.84` `WEAK SIGNAL`），走出漸消段後（或進入地下室／任一副空間）完全顯示 `NO SIGNAL`；東北側鈔票樓梯全程保持清晰無訊號干擾。
- **左 `Shift` 跑步切換**：將跑步鍵由左右 `Ctrl` 改為左 `Shift`（`bge.events.LEFTSHIFTKEY`），保留原有體力消耗、力竭鎖定與回復手感。
- **鈔票模型放大發光與提示簡化**：將 `Quest_Cash_Stack` 放大約 2.15× 並為鈔票／束帶／紙緣材質加上自微發光，同步刪除拾取後提示中關於自動販賣機的文字。

### 🐛 錯誤修復 (Bug Fixes)
- **一樓外圍玻璃與打掃車跳穿出圖修復 (`Perimeter_Glass_Guards`)**：為東北側鈔票樓梯玻璃／門片、大廳北側玻璃與正門背牆、西北玻璃立面、東西側門，以及東南角打掃工具車後方／西南對稱南側雙窗建立落地 `STATIC` 防穿模碰撞護牆，並將 1F 高度範圍內原無碰撞之窗戶／外牆轉為 `STATIC`。
- **主樓梯間空氣牆、天花碰撞與中層破洞／欄杆修復**：
  - 重建 `Stairwell_Collision_Guards`，消除中層迴廊、樓梯段與 1F→2F 封閉樓梯口外凸空氣牆。
  - 將上層斜梯 `SM_Bld_Stairs_Carpet_02`／`__1_` 與低樓層天花板轉為 `STATIC`，並新增主樓梯間與鈔票樓梯間頂部天花碰撞板防止跳躍穿模。
  - 修補 1F 主樓梯南牆外地板破洞（`V10_Stairwell_Floor_Patch`）與主樓梯中層南牆 `1.01m` 穿孔（`V11_Stairwell_Mid_Wall_Patch`），刪除重複物件與貼靠東側磚牆的無意義欄杆，僅保留北側地下車庫護欄。
- **1F 高石台階可爬上、順暢行走且跳躍頂頭**：下修 4 座高石台階頂面 `0.32m`（至 `4.415m`，頭頂淨高 `0.34m > step_height 0.30m`），可從矮座椅順利跳上並全速移動，原地起跳仍立即頂到天花板。
- **移除側門非出口 EXIT 牌**：刪除東南角與西南角門旁之 `SM_Prop_Sign_Exit_01*` 牌子，僅保留正門唯一逃脫 `EXIT` 燈箱。

### 📚 文件與測試 (Docs & Tests)
- 新增 [tests/test_minimap.py](./tests/test_minimap.py)，更新 [artifacts/VERSION_LOG.md](./artifacts/VERSION_LOG.md)（v7 ~ v11）；`game_ui.test_escape_flow`、`tests.test_audio`、`tests.test_stamina`、`tests.test_minimap` 共 **36/36** 單元測試通過，並完成 BVH 幾何掃描與 UPBGE 0.50 前景實機測試。

---

## [2026-12-03] 實驗室權限驗證考卷（第二結局）與一樓死路樓梯鈔票談判彩蛋

> 本次版本完整變更與實機驗證紀錄另詳見 [`artifacts/VERSION_LOG.md`](./artifacts/VERSION_LOG.md)。`.blend` 成品遵循 `.gitignore` 不入版控，組員可直接從 [GitHub Release (`v6-exam-cash-2026-12-03`)](https://github.com/keaucucal/cs1-upbge-project/releases/tag/v6-exam-cash-2026-12-03) 下載 [`ghost-escape-v6-exam-cash.blend`](https://github.com/keaucucal/cs1-upbge-project/releases/download/v6-exam-cash-2026-12-03/ghost-escape-v6-exam-cash.blend) 放到 `artifacts/` 直接遊玩，或從 `鬼_動補_1119.blend` 執行 `game_ui/build_ghost_scene.py` 自行重建。

### ✨ 新增功能 (Features)
- **實驗室權限驗證考卷與第二通關結局（[ADR 0018](./docs/adr/0018-exam-second-ending-and-cash-negotiation.md)）**：
  - 保留實驗室助教桌上 `Quest_Question_Sheet` 作為可互動物件 `exam_paper`（搭配更新版作答說明貼圖 `game_ui/exam_paper.png`），按 `E` 展開全螢幕考卷介面點選 `YES` / `NO` 作答（按 `Q`、滑鼠右鍵或點選「關閉考卷」可關閉）。
  - **答對（`NO`）**：撤銷會長權限使鬼退場消失並永久解除正門門禁，無需拔取或手持 USB 即可從正門離館進入「**結局二：權限撤銷**」（若同時持有 USB 亦一律優先進入結局二）。
  - **答錯（`YES`）**：鬼尚未退場時打破實驗室安全區保護——退出考卷並鎖定移動與視角，顯示自言自語「（答案好像...不是這個）」，同時攝影機於 `3.5s` 內緩慢轉向實驗室門口、鬼腳步聲與心跳聲漸強，隨後鬼現身觸發 Jump Scare 捕獲；若先前已透過鈔票談判使鬼退場，則改為安全彩蛋自言自語並可重新作答。
- **一樓死路向下樓梯 3D 鈔票彩蛋與鬼談判演出（[ADR 0018](./docs/adr/0018-exam-second-ending-and-cash-negotiation.md)）**：
  - 於一樓東北側死路向下樓梯底端放置 18 層散張＋「系學會費 NT$ 100,000」束帶精緻 3D 鈔票模型 `Quest_Cash_Stack`（含 `game_ui/cash_bill_tex.png`、`game_ui/cash_band_tex.png`、烘焙圖示 `game_ui/icons/cash.png` 與第一人稱手持模型 `Handheld_cash`）。
  - 拾取後左上角狀態欄動態擴增第 3 行常駐提示：`持鈔票對鬼按e可與之談判(無距離限制)，或著用於自動販賣機`（預留未來自動販賣機功能）。
  - 在主空間手持鈔票直視鬼按 `E`（無距離限制）觸發談判：鎖定玩家移動、視角持續看向鬼且解除結凍與捕獲（並修正死路樓梯尋路區判定 `_is_in_stairwell_volume`／`_is_on_1f_region`）；鬼沿 `Navmesh` 走近至無遮擋 `4.0 m` 處停下並隱藏所有 HUD，僅留對話視窗以滑鼠左鍵依序推進台詞（「原來你是來拿系學會費的。」、「早這樣說，我也不用費這麼大的勁。」），隨後透過 `ShaderNodeObjectInfo.Alpha` 於 `1.0s` 內平滑淡出鬼與眼部光源並永久退場，同時消耗移除鈔票、清除狀態欄提示並恢復玩家移動。

### 📚 文件與測試 (Docs & Tests)
- 更新 [GLOSSARY.md](./GLOSSARY.md) 與 [artifacts/VERSION_LOG.md](./artifacts/VERSION_LOG.md)，新增 [ADR 0018](./docs/adr/0018-exam-second-ending-and-cash-negotiation.md)。
- 擴充 [game_ui/test_escape_flow.py](./game_ui/test_escape_flow.py) 與 [tests/test_audio.py](./tests/test_audio.py)，`escape_flow`（19 項）與 `audio`／`stamina`（12 項）共 **31/31** 單元測試通過，並完成 UPBGE 0.50 前景實機啟動與流程煙霧測試（0 錯誤）。

---

## [2026-11-28 ~ 2026-11-29] 60 FPS 效能大優化、暗區補光、體力跑步、Minecraft 手持道具欄、碰撞修復與開始介面鬼速設定

> 本階段完整各版副本實測數據與變更對照另詳見 [`artifacts/VERSION_LOG.md`](./artifacts/VERSION_LOG.md)。`.blend` 成品遵循 `.gitignore` 不入版控，組員可從 `鬼_動補_1119.blend` 執行 `game_ui/build_ghost_scene.py` 完整重現最新可遊玩檔案。

### ✨ 新增功能 (Features)
- **動態置中手持道具欄與第一人稱 3D 手持視角（[ADR 0016](./docs/adr/0016-handheld-item-hotbar-and-outro-audio-timing.md)）**：
  - 畫面最下方正中央新增動態道具欄（初始完全隱藏，隨拾取道具逐格展開並維持水平置中，消耗型道具使用後縮格或隱藏），**僅限滑鼠滾輪循環切換**（不綁定數字鍵 `1..9`），並移除左上角舊持有清單。
  - 於攝影機右下角掛載無碰撞第一人稱 3D 手持道具（含移動／跑步晃動、`0.18s` 掏出上升動畫與局部無陰影微補光）及 `128×128` 離線烘焙道具圖示（`game_ui/icons/{key,crowbar,fuse,usb}.png`，由 `scripts/bake_item_icons.py` 產製），同時提供 `ITEM_REGISTRY` 便於日後擴充新道具。
  - 指定物件改為「須手持該道具才可互動」（鑰匙開配電室門、鐵撬撬實驗室門、保險絲修配電箱、USB 離開正門；重複型工具不消耗，已解鎖門後續進出免重複手持），未手持或缺少前置條件時準心指向僅顯示紅光暈，按下 `E` 才於畫面中央彈出提示 2.5 秒。
- **獨立三檔速度、體力條與 `Ctrl` 跑步／力竭鎖定（[ADR 0015](./docs/adr/0015-decoupled-speeds-sprint-stamina-and-heartbeat.md)、[ADR 0017](./docs/adr/0017-collision-ceilings-stair-exit-and-ghost-speed-ui.md)）**：
  - 取消鬼速與玩家速度之固定比例綁定；預設**走路 `2.52 m/s`**、**鬼預設 `4.60 m/s`**、**跑步 `5.00 m/s`**（跑步微 > 預設鬼 > 走路）。
  - 按住 `Ctrl` 且實際移動時消耗體力加速跑步（滿體力連續跑 `3.0 秒`，停跑 `0.8 秒` 後啟動回復、`10.0 秒` 從 `0%` 回滿；站立不動不扣體力）；體力見底進入力竭鎖定直到完全回復至 `100%` 前僅能走路，跑步時同步拉寬鏡頭視野並提高玩家腳步聲音調。
  - 畫面底部置中（`y=636`，道具欄正上方）顯示半透明體力條：灰色框線、有能量時白色填充、力竭期間深紅閃爍並標示「體力耗盡」，滿體力閒置後自動淡出。
- **開始介面「鬼速設定」面板（[ADR 0017](./docs/adr/0017-collision-ceilings-stair-exit-and-ghost-speed-ui.md)）**：
  - 主選單左排新增「`鬼速設定：4.6 m/s`」按鈕，點開右側滑桿面板可在 **`2.5 ~ 8.0 m/s`** 間自由微調（支援滑桿拖曳、`-0.5` / `+0.5` 與「恢復預設 (4.6)」），即時套用至鬼追擊速度、走路動畫速率與腳步聲節奏。
- **暗區微弱補光與門口指示燈**：
  - 為 1F 西側走廊、系辦門口、B1 配電室門口與西南轉角加入極微弱無陰影補光與門頭指示壁燈，並微幅提升 `World` 底光（保持配電室內部原燈光不變）。
- **演出與音效細部調校**：
  - 近距離心跳最大觸發距離擴大 1.5 倍（`15.0m`）、基礎增益加倍；保留逃脫離開大門後的 `1.2s` 暗屏過場（`ESCAPE_FADE`）再播放 `assets/escape.mov`（`OUTRO`），通關音效延後至動畫結束或按 `SPACE` 跳過進入 `SUCCESS` 畫面時播放。
  - 調校 `Ghost_Walk` 單輪迴步幅（`GHOST_STRIDE_CYCLE_METERS = 3.00`）使預設鬼速下走路動畫由 `4.38x` 降至自然的 **`2.044x`**；將 `鬼 腳步.mp3` 精簡裁切為密集連續 4 步循環（`8.30~10.30s`、`1.45x` 速），且音調隨設定鬼速動態縮放（`0.75x ~ 1.45x`）。

### ⚡ 效能優化 (Performance)
- **台達主空間靜態分區合併與 Eevee Next 預算最佳化（[ADR 0014](./docs/adr/0014-delta-mesh-consolidation-and-eevee-perf-budget.md)）**：
  - 依樓層與南北半場（`B1`、`1F_North`、`1F_South`、`Upper`）合併靜態網格為空間分區，場景物件總數由 `2,658` 降至 **`163`**（減少 93.9%）；關閉 `Fast GI` 與 `VSync`、精簡即時陰影燈（`63 -> 16`）、實作主／副空間雙向物件與燈光能量剔除、快取準心與手持物件／補光屬性更新，實機幀率由 `25.07 FPS` 提升至 **`59.97 FPS`**（`avg 16.67 ms`、`p95 16.91 ms`），連帶消除準心指到互動物件時的掉幀卡頓。

### 🐛 錯誤修復 (Bug Fixes)
- **徹底修復 UPBGE 0.50 按 `P` 啟動偶發閃退（`EXCEPTION_ACCESS_VIOLATION`）**：在靜態網格合併流程與 `sanitize_scene_meshes()` 中清除原始廢車／植物模型遺留的約 `82.5 萬` 個無面懸空孤立頂點、移除多餘 `UV貼圖` 圖層、補齊 `None` 材質槽並歸零外框越界 `material_index`，連續多次啟動測試 0 閃退。
- **移除地下一樓樓梯空氣牆**：移除原場景不可見的 `Stairwell_Railing_Guard`，讓玩家可從地下室樓梯開放側面直接跳上樓梯（可見金屬欄杆 `V5_Return_Walkway_Guards` 維持實體碰撞）。
- **修復凸起物起跳穿透天花板**：將一樓全部 756 塊天花板／二樓樓板（`SM_Bld_Ceiling_*`、`SM_Bld_Floor_Concrete_*`）與副空間大型水平樓板及輕鋼架天花板磚改為 `STATIC` 並併入靜態碰撞分區，站在石台階等高處起跳時會正確頂到天花板。
- **移除樓梯間無意義 EXIT 招牌**：清除 `V5_EXIT_Basement_Entry`、`V5_EXIT_Middle_Door`、`V5_EXIT_Main` 三面 EXIT 招牌與 4 盞對應綠光燈（僅保留正門逃脫出口的 `Main exit lightbox`），並於實驗室門解鎖後隱藏封門木板。

### 📚 文件與測試 (Docs & Tests)
- 更新 [GLOSSARY.md](./GLOSSARY.md)，新增 [ADR 0014](./docs/adr/0014-delta-mesh-consolidation-and-eevee-perf-budget.md)、[ADR 0015](./docs/adr/0015-decoupled-speeds-sprint-stamina-and-heartbeat.md)、[ADR 0016](./docs/adr/0016-handheld-item-hotbar-and-outro-audio-timing.md)、[ADR 0017](./docs/adr/0017-collision-ceilings-stair-exit-and-ghost-speed-ui.md) 與 [artifacts/VERSION_LOG.md](./artifacts/VERSION_LOG.md)。
- 新增 [tests/test_stamina.py](./tests/test_stamina.py)，更新 [game_ui/test_escape_flow.py](./game_ui/test_escape_flow.py) 與 [tests/test_audio.py](./tests/test_audio.py)，全部 **25/25** 單元測試通過。

---

## [2026-11-19] 新增鏡頭動作捕捉閉眼解除結凍機制（獨立背景 Sidecar + UDP）

### ✨ 新增功能 (Features)
- **「直視 ＋ 睜眼」雙重結凍規則**：
  - 保留「**直視 (Direct Gaze)**」為準心框住鬼且無障礙物遮擋；新增「**睜眼 (Eyes Open)**」與「**閉眼 (Eyes Closed)**」狀態。
  - 唯有**直視且睜眼**時鬼才會結凍（`FROZEN`）；玩家只要雙眼同時閉合持續 `>= 0.10s`（或連續 `>= 0.50s` 偵測不到人臉／遮擋鏡頭），結凍立即失效並恢復鬼的追擊（`PURSUIT`），重新睜眼瞬間即刻再次定格。
- **獨立背景鏡頭追蹤行程（Sidecar + 本機 UDP，零干擾 UPBGE 主迴圈）**：
  - 新增 [`scripts/eye_tracker_daemon.py`](./scripts/eye_tracker_daemon.py) 與離線模型 [`scripts/models/face_landmarker.task`](./scripts/models/face_landmarker.task)（約 `3.58 MB`，透過記憶體緩衝讀取免疫中文資料夾路徑問題），使用 MediaPipe Face Landmarker（`eyeBlinkLeft` / `eyeBlinkRight`，預設雙眼門檻 `0.45`）於獨立虛擬環境 `.eye_venv` 執行，經本機 UDP（`39511` 狀態 / `39512` 指令）即時回傳給 UPBGE。
  - 在 UPBGE 按 `P` 啟動遊戲時**自動背景開啟鏡頭**（`CREATE_NO_WINDOW` 不搶遊戲焦點）；未安裝 `.eye_venv` 或無鏡頭時於 `< 0.5s` 內自動優雅降級回純準心結凍模式。
- **暖機開局等待、即時 `Esc` 關閉鏡頭與準心顏色視覺回饋**：
  - **暖機暫停 (`WARMING_UP`)**：鏡頭與模型暖機期間（約 2～5 秒，最長寬限 10 秒）鬼與玩家（`player["warmup_hold"] = True`）皆暫停在原地，不偷襲開局，待鏡頭就緒後同步正式開局。
  - **離開立刻釋放鏡頭**：按 `Esc` 結束遊戲時立即送出 UDP `quit` 指令（並輔以 `scene.onRemove`、`atexit`、父行程存活檢查與 `0.60s` 心跳逾時），約 `0.6s` 內關閉攝影機燈號。
  - **準心顏色回饋 (`Reticle_UI` Object Info Color)**：睜眼／純準心模式維持柔和淡灰 `(0.38, 0.38, 0.38)`；暖機等待中呈柔和淡黃 `(0.85, 0.78, 0.25)`；閉眼或偵測不到臉時轉為暗紅警示 `(0.88, 0.12, 0.10)`（畫面本身不黑屏）。
- **遊戲內快捷鍵 & 組員一鍵安裝與介面**：
  - `F9`：開關攝影機預覽小視窗（預設隱藏，含即時閉眼分數與門檻顯示）。
  - `[` / `]`：即時調高靈敏度（門檻 `-0.05`）／調高寬容度（門檻 `+0.05`，適用戴眼鏡或暗房）。
  - **按住 `B`**：模擬閉眼測試鍵（有無攝影機皆可隨時測試閉眼解凍）。
  - 新增組員 Windows 一鍵安裝腳本 [`scripts/install_eye_tracker.cmd`](./scripts/install_eye_tracker.cmd)（建立 `.eye_venv` 並安裝 `opencv-python` 與 `mediapipe`，已加入 `.gitignore`）。
  - 新增組員可讀接口：`player["eyes_open"]`、`bge.logic.globalDict["eyes_open"]`、`eye_tracker_active`、`eye_blink_scores`；`enter_subspace()` / `exit_subspace()` 自動送出 `pause_heartbeat` / `resume_heartbeat` 維持鏡頭待命免重暖機。
  - 新增 `--eyetest` 5 階段實機 UDP 整合測試與實機攝影機煙霧測試，全數通過。

### 📚 文件更新 (Docs)
- 更新 [GLOSSARY.md](./GLOSSARY.md)（新增「睜眼 / 閉眼」，更新「追擊 / 結凍」定義）。
- 新增 [docs/adr/0003-sidecar-webcam-eye-tracking-via-udp.md](./docs/adr/0003-sidecar-webcam-eye-tracking-via-udp.md)。

---

## [2026-11-19] 修復一樓下樓梯左側穿牆／爬牆 Bug（樓梯護牆＋玩家掃描碰撞控制器）

### 🐛 樓梯碰撞與玩家移動修復
- **根因查明**：
  1. 一樓下樓梯左側的 `DarkWall__42_` 與 `DarkWall__40_` 為缺少 `+X` 背面網格的單面薄牆，且樓梯兩側牆面皆帶有 `Z=3.93m` 凸出腰線飾條；第二段樓梯左側下方（`Z=0.30..3.08m`）與第三段樓梯左側下方亦存在開放空洞。
  2. 原玩家控制器 `character_controller_basic.py` 使用 `applyMovement()` 直接瞬移位移，貼牆下樓時容易穿透單面薄牆或被腰線飾條彈上牆面（甚至爬上二樓天花板）。
- **完整雙層修正**：
  - **新增隱形平直實體護牆**（於 `setup_ghost_pursuit_scene.py` 自動生成）：
    - **`Stairwell_Collision_Guards`**：以厚實平直無飾條的 `STATIC` 實體盒完整包覆第一／三段樓梯左右兩側牆、南側外牆、第二段樓梯左側與一樓樓板下夾層空洞及封閉上二樓入口（同時阻擋人物穿牆、爬牆與穿牆視線，並保留東側迴廊 `1.37m` 寬度暢通）。
    - **`Stairwell_Railing_Guard`**：於中層迴廊北側欄杆與第四段樓梯左側開放欄杆處加上不擋視線的防墜護牆（於 `ghost_pursuit_controller.py` 射線中放行，不影響隔著欄杆看地下室）。
  - **升級玩家移動控制器 `scripts/character_controller_basic.py`**：改用 Bullet 原生連續掃描碰撞 **`character.walkDirection`** 並正規化斜走速度向量（捕獲時同步歸零 `walkDirection`），徹底杜絕貼牆瞬移穿牆與踩腰線爬牆，且保留順暢上下四段樓梯與跳躍手感。

---

## [2026-11-19] 徹底修復鬼卡牆／爬牆 Bug、全圖牆角長椅繞行強化與一樓樓梯 Navmesh 修補

### 🐛 移動與尋路關鍵修復
- **修復鬼開局立刻卡在一樓樓梯外牆（甚至爬上牆壁腰線）的 Bug**：
  - 修正 `_is_in_stairwell_volume()` 判定範圍越過一樓樓梯南側外牆 `DarkWall__37_`（`Y=-27.09`）的問題：舊版在一樓外牆南側 `Y=-27.20` 就會誤判為「已進入樓梯間」，導致鬼強行朝北硬撞樓梯實牆並踩上牆面 `Z=3.93m` 腰線飾條卡死。現嚴格限定真正進入樓梯口且腳底開始下沉（`foot_z < 3.22m`）才切換樓梯節點導引。
  - 新增平地防爬牆保護（`_prevent_wall_climb_on_flat_floor`）與低 FPS 微步切分（每微步 `<= 4 cm`），徹底杜絕 `CHARACTER` 物理在低幀率或貼牆時被牆角飾條彈上牆面。
- **全場牆壁、轉角、長椅、柱子與門框防卡死全面升級**：
  - 於 `ghost_pursuit_controller.py` 新增一樓獨立障礙物安全外推與精確 4 轉角周長最短路徑繞行（涵蓋一樓樓梯外牆、中庭 4 座水泥長椅／花台 `Cube.001..Cube__7_`、北側大廳展示牆與柱子 `shw_pillar_01_01*`）。
  - 加入 5 條水平防撞觸鬚貼牆滑行（`_steer_with_wall_gliding`）與全域 `0.40s` 卡死自動 8 方向脫困機制（`_check_stuck_and_get_escape_dir`），確保鬼在全館任何 90° 轉角、窄門框、長椅或廢車旁都能順暢繞行。
  - 新增 `--walltest` 9 組全圖低 FPS 牆角／長椅／展示牆／窄門／廢車壓力測試，9/9 全數通過且零爬牆警告。
- **修補一樓樓梯附近破損的 `Navmesh`**：
  - 填補一樓樓梯東南角的大型三角形撕裂缺口（補上 `[198, 197, 24]`），將西側與南側侵入樓梯牆內的頂點均勻外推保留 `43~55 cm` 安全淨空，並撫平樓梯北口突起尖峰（`v156` 高度對齊 `3.45m`）。
  - 更新 `scripts/navmesh_1f_stairs_b1.json` 為 `439` 頂點、`497` 三角形、`1` 個單一連通區塊。

---

## [2026-11-19] 中庭高樓層可視復原、地下室懸空板清理、紅眼輝光強化與東側走廊 Navmesh 補齊

### ✨ 場景視覺與氛圍修正
- **復原台達館中庭二樓以上建築（只保留中庭仰視可見部分）**：
  - 以一樓中庭多點向上半球光線追蹤（含穿透玻璃二階段）從備份檔精準篩選出中庭仰視可見的 2F～8F 天井四周立面與窗框（538 個零件，剔除 1,518 個不可見背面／外圍零件），合併為單一 `NO_COLLISION` 靜態裝飾物件 **`Atrium_Upper_Floors`**（`22,852` 面、7 個材質槽、零物理碰撞與重複貼圖），站在一樓中庭抬頭即可看到完整大樓天井感。
  - 更新 `setup_ghost_pursuit_scene.py` 保護 `Atrium_Upper_Floors`，並於處理未刪減原始場景時自動保留中庭天井範圍高樓層（設為 `NO_COLLISION`）。
- **強化鬼的雙眼血紅自發光與氛圍**：
  - 將左右眼球適度放大並沿正面 `+X` 前移 `2.4 cm` 脫離減面臉部遮擋，在 `AgX` 色調映射下調校為高飽和血紅自發光（`Emission Strength = 14.0`）。
  - 為雙眼加上各自獨立、不重疊的柔和半透明紅光暈殼（`Ghost_Eye_Glow_Aura`，半徑 `3.6 cm`，剛性綁定至 `Head` 骨骼）與一顆無陰影短距猩紅點光源（`Ghost_Eye_Light`，`16W`、`cutoff = 5.0m`），使鬼在黑暗走廊中呈現兩顆清晰銳利的血紅雙眼與詭異紅光映照。

### 🐛 錯誤修復與效能細節
- **刪除地下室懸空無用板子**：移除懸浮於地下一樓停車場半空中的 `SM_Bld_Wall_Baseboard_Elevator_01_Door_L_1.001` 與 `R_1.001` 兩塊多餘電梯門板，並加入 `setup_ghost_pursuit_scene.py` 自動清理清單。
- **修補一樓東側走廊消失的一大塊 `Navmesh`**：
  - 補齊東側中庭走廊（`X = 53.65..55.45, Y = -46.1..-23.3`，長約 23 公尺）整塊缺失的導航網格，以無 T 型接縫共享頂點無縫縫合至 `scripts/navmesh_1f_stairs_b1.json`（更新為 `439` 頂點、`496` 三角形、維持 `1` 個單一連通區塊）。
- **消除 Eevee 陰影緩衝區溢位**：將主燈 `shadow_maximum_resolution` 調校至 `0.018`，保持室內陰影清晰並消除 `Shadow buffer full` 警告以提升流暢度。

---

## [2026-11-19] 高大威嚇體型重調、UPBGE 原生循環走路動畫修復與仰視頭部結凍

### 🐛 動畫修復與體型壓迫感強化
- **修復 UPBGE 0.50 執行期鬼沒有走路動畫的問題**：
  - 查明 UPBGE 0.50 對單幀定點呼叫 `playAction(name, frame, frame, speed=0.0)` 不會觸發 `Ghost_Visual` 蒙皮變形。
  - 改用 UPBGE 原生 `KX_ACTION_MODE_LOOP` 循環播放（速率 `1.45`）驅動 11 根骨架即時變形；被直視結凍或捕獲時記錄當前影格並呼叫 `stopAction(0)` 定格在半步姿勢，移開視線後再從該影格無縫接續邁步。
  - 放大步幅與擺臂（大腿 `±0.56 rad`、膝蓋後彎 `-0.68 rad`、上臂 `±0.36 rad`）並校正骨盆重心相位，使雙腳在整個走路循環中緊貼地板不浮空、不穿地。
- **拉開鬼與玩家體型差，大幅強化第一人稱仰視壓迫感**：
  - **鬼（`Ghost_Visual` + `Ghost_Armature`）放大至 `2.30m`**（站姿俯視高度約 `2.25m`，發光紅眼位於離地約 `2.00m` 處），底層物理碰撞圓柱（`Ghost`）維持 `1.30m` 以確保順暢穿越樓梯間 `1.66m` 斜坡淨空。
  - 新增上半身與頭部專屬幽靈射線盒 **`Ghost_Upper_Hitbox`**（`use_ghost=True`，涵蓋離地 `1.05m ~ 2.30m`），不撞樓梯天花板但可被空心圓準心精準偵測，確保玩家抬頭直視高大鬼的胸口、紅眼或背刺時同樣立刻結凍。
  - **玩家（`player`）縮小為緊湊人形圓柱體**（半徑 `0.28m`、身高 `1.42m`），第一人稱攝影機 `player_camera_firstperson` 位於離地 `1.28m` 眼睛高度，面對 `2.30m` 的鬼須明顯抬頭仰視（捕獲時鏡頭亦仰角對準離地約 `2.03m` 的發光紅眼臉部）。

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
