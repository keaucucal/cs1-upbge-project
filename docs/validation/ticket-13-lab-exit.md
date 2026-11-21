# #13：實驗室、USB 與指定出口

整合來源為 `codex/ghost-escape-integration` 的 `752e2e0`（已含 #9–#12、#14、#15），以組員 `7760599` 的主場景另產副本，保留原始場景、導航網格與樓梯幾何。

## 流程測試

既有公開 `EscapeRound` 及回合 UI 測試已涵蓋實驗室三種缺少條件（供電、撬棍、兩者）、首次開啟後往返、撬棍保留、無 USB 操作電腦、USB 僅拾取一次／插入後從持有移除、跨房間保留、指定出口條件、結果鎖定與整局重置。本票沿用這些測試，沒有重寫既有任務邏輯或新增只驗證內部欄位的重複測試。

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

此次分別通過 14 與 19 項，共 33 項。新增的原生診斷透過同一公開回合互動入口、實際 Bullet 射線與可觀察世界狀態檢查整合後的模型接線。

## 原生建置與診斷

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket13.blend --quit

"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket13.blend --python scripts/validate_ghost_quest.py -- \
  --report artifacts/native/ghost-quest.json
```

副本 `artifacts/ghost-escape-ticket13.blend` 不納入 Git；同名 JSON 記錄原場景雜湊及嵌入程式雜湊。原生報告為 `artifacts/native/ghost-quest.json`。

診斷從選單明確選擇純準心模式，為節省回歸時間使用明示的程式略過開場，並將玩家放到各已校準互動站位。它驗證實際射線首命中，並透過公開入口互動；此方式不等於真人按 E 或連續行走。

## 原生結果

建置與診斷均以 UPBGE 0.50 / Blender 5.0.1 在 macOS 執行。實際遊戲引擎中的結果包含：

- 未解除門禁不能成功；缺供電、缺撬棍及兩者皆缺都顯示正確條件並保留封板。
- 進實驗室後鬼位置與走路動畫停止，玩家正常落地；撬棍保留、封板移除。無 USB 的電腦不解除門禁；USB 拾取後在世界消失並列為持有，插入後持有移除、插槽模型顯示、出口任務更新。重複互動與往返不複製或撤銷狀態。
- 實驗室返回主場景後有出門保護；再次進入仍保持開門及 USB 插入狀態。指定出口可成功且不能被失敗事件覆寫；成功回選單再開始會重播開場並重置。另測捕獲優先於已解鎖出口、失敗重試清空進度並略過開場。
- 兩個對外封路（地下車庫通道及地下室對外坡道）的實際碰撞射線首命中各自封閉物。實驗室返回落地後玩家中心 z = 3.9717636，腳底貼齊主場景地面。
- 保留新封路的副本中，鬼實際沿四段折返樓梯下降至地下一樓、繞行後捕獲固定玩家，再由地下一樓上樓到一樓捕獲。此次下樓約 8.41 秒、上樓約 7.53 秒。這是控制器持續移動與物理碰撞回歸，超過單純 `Navmesh.findPath` 查詢，但仍不是真人連續行走試玩。

## 驗收邊界

Windows 真人從選單連續通關、實體鍵鼠、音畫與中文字型觀感、實驗室繞椅子及主場景繞電梯隔牆、所有出口防繞行與真實攝影機仍待正式機器驗收。本輪使用者指定先完成可自動驗證部分；不將固定站位診斷當成真人完整通關，也不宣稱 #16 已完成。
