# #10 捕獲、失敗演出與完整重試

本票以共用一局入口接上捕獲：水平距離不大於 0.92、垂直差不大於 1.65，且玩家到鬼之間沒有實體障礙時，立即鎖定逃脫失敗。此條件在鬼更新及每次 E 互動前都確認，直視結凍不免除捕獲。進房與指定出口同次成立時先捕獲，後續互動與結果不能覆寫失敗。

捕獲後停用遊玩操作與任務，使用遊玩鏡頭轉向鬼並拉近，1.0 秒後顯示既有失敗介面。整合路徑透過回合階段鎖定控制，不改寫玩家速度或鏡頭元件的啟用設定。重試在原 Scene 內重建一局，重置道具、供電、解鎖、USB、門禁、玩家與鬼位置及方向、鏡頭方向和焦距，略過開場；回選單會完整重置，再開始重播開場。此方式保留後續攝影機票需要的背景行程生命週期。

## 自動流程測試

`python3 -m unittest discover -s game_ui -p 'test_*.py'`：14 通過。

`python3 -m unittest discover -s tests -p 'test_*.py'`：11 通過。

在已確認的一局／回合 UI 公開介面，以引擎、輸入與時鐘替身驗證捕獲優先、立即鎖定結果、0.99／1.0 秒邊界、牆面及垂直隔離、原 Scene 重試、任務與鏡頭重置。不是攝影機或真人操作證據。

## UPBGE 原生診斷

2026-11-21，在 macOS 的 UPBGE 0.50（Blender 5.0.1）前景建置獨立副本並診斷；原始 `鬼_動補_1119.blend` 未改寫。建置輸出 `artifacts/ghost-escape-ticket10.blend`，原始場景與嵌入程式雜湊見同名 JSON。

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket10.blend --quit

"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket10.blend --python scripts/validate_ghost_capture.py -- \
  --report artifacts/native/ghost-capture.json
```

建置與診斷皆 exit 0。固定站位診斷通過：未存檔的實體牆面阻止近距離捕獲、垂直隔離阻止捕獲、捕獲優先於已解鎖出口及進房、演出拉近焦距後進失敗畫面、重試回初始任務與世界狀態、回選單後再播開場。原生量測捕獲到失敗畫面為約 1.159 秒（回合門檻為 1.0 秒，畫面更新有幀延遲）；詳見 `artifacts/native/ghost-capture.json`。

## 尚未驗收

使用者目前無法進行 Windows 真人驗收，本票不宣稱正式 Windows、真實輸入連續試玩、音訊聽感或所有牆面／樓層站位均通過。原生固定站位與人工連續路線仍分開記錄，正式驗收依 #16。三房間安全區及出門保護由 #11 起延伸；本票只先排除已在任務房間時的主場景捕獲，尚未宣稱完整安全區時鐘／動畫規則完成。攝影機模式與生命週期由 #14–#15 接入。
