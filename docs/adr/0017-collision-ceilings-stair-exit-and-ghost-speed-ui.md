# 0017 — 樓梯空氣牆與天花板碰撞修復、移除樓梯 EXIT 招牌及可調式鬼速

- **日期**：2026-11-28
- **狀態**：Accepted（部分更新 [ADR 0015](0015-decoupled-speeds-sprint-stamina-and-heartbeat.md)）
- **版本對應**：`artifacts/ghost-escape_碰撞修復與鬼速調整.blend`

## 背景與問題
實機遊玩 `ghost-escape_手持道具欄.blend` 時發現四項問題：
1. **地下室樓梯側面空氣牆**：原場景的不可見物件 `Stairwell_Railing_Guard` 在地下一樓樓梯開放北側（`Y=-24.98~-24.58, Z=-2.65~0.30`）橫亙一面隱形高牆，使玩家無法從側面跳上 B1 樓梯。
2. **從一樓凸起物跳起會穿透天花板**：一樓大廳／走廊共 756 塊天花板與二樓樓板網格（`Z=6.18~6.22`）以及系辦、實驗室的薄板天花板在原場景皆為 `NO_COLLISION`，導致從中庭石製花台（`Cube.001..Cube__7_` 等，頂面 `Z=4.74`）或高家具起跳時頭部直接穿出樓板。
3. **樓梯間多餘 EXIT 招牌**：樓梯轉角與出口掛有 `V5_EXIT_Basement_Entry`、`V5_EXIT_Middle_Door`、`V5_EXIT_Main` 三面導引錯誤的 EXIT 招牌與對應 `_Glow` 綠光燈。
4. **鬼預設速度偏慢且缺乏難度彈性**：`3.60 m/s` 鬼速在挑高大廳中壓迫感不足，同時需適度平衡連續跑步續航時間並提供開局前速度微調。

## 決策
1. **移除 `Stairwell_Railing_Guard` (`game_ui/build_escape.py`)**：
   - 於 `build_exit()` 完整移除 `Stairwell_Railing_Guard`（保留可見金屬欄杆 `V5_Return_Walkway_Guards` 本身之 `STATIC` 碰撞），解除地下室樓梯側面與中層走廊不必要的隱形阻擋。
2. **天花板物理化並併入靜態碰撞分區 (`game_ui/build_escape.py`)**：
   - 在 `consolidate_delta_static_meshes()` 將一樓上方 `SM_Bld_Ceiling_*` 與 `SM_Bld_Floor_Concrete_*`（`4.5 <= z_min <= 7.0`、厚度 `<= 0.40m`）由 `NO_COLLISION` 升為 `STATIC`，使其直接併入 `delta::Static_1F_{North,South}_Collision`（零新增物件數）。
   - 在 `import_room()` 讓副空間面積 `>= 1.5m × 1.5m` 的大型水平樓板／天花板薄片亦納入 `::Static_Collision`。
3. **移除樓梯間 EXIT 招牌 (`game_ui/build_escape.py`)**：
   - 移除 `V5_EXIT_Basement_Entry`、`V5_EXIT_Middle_Door`、`V5_EXIT_Main` 與 4 盞綠光燈（含 `V5_EXIT_Garage_Glow`），僅保留大門逃脫出口的 `Main exit lightbox`。
4. **調升鬼／跑步預設速、改為 3 秒體力條並新增開始介面鬼速設定 (`scripts/ghost_pursuit_controller.py`、`scripts/character_controller_basic.py`、`game_ui/round_ui.py`)**：
   - 更新獨立三檔預設速度：走路 **`2.52 m/s`**、鬼預設 **`4.60 m/s`**、跑步 **`5.00 m/s`**；滿體力連續跑步上限調降為 **`3.0 秒`**（`STAMINA_DRAIN_SECONDS = 3.0`，停跑 0.8s 延遲與 10.0s 回滿不變）。
   - 於標題畫面左排新增「`鬼速設定：4.6 m/s`」按鈕及右側滑桿面板（`2.5 ~ 8.0 m/s`、`-0.5` / `+0.5` / `恢復預設 (4.6)`），透過 `bge.logic.globalDict['ghost_pursuit_speed']` 即時傳入鬼控制器，且 `update_ghost_walk_animation()` 會隨新速度動態重新校準走路動畫速率防止滑步。

## 後果
- 地下一樓樓梯可從側面順暢跳上；站在一樓任何凸起物件起跳皆會被上方 `STATIC` 天花板正確擋下；樓梯間不再誤導玩家。
- 維持 `60 FPS` 穩定幀率與零物件數量膨脹，且玩家可於開局前依需求自由調整鬼追擊速度挑戰難度。
