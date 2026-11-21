# #11：系辦拾取、安全區與出門保護

以 #10 整合提交 `95a69e4` 為基底，延續同 Scene 的房間與 `EscapeRound` 一局入口。進房立即保留鬼位置並暫停物理狀態，鬼控制器停止追逐與走路動畫，保留導航計時；房間內玩家仍沿用遊玩控制與 E 互動。每次由安全區返回台達都取得 2 秒保護，期間鬼不移動、不捕獲；結束後恢復正常結凍／追逐與捕獲。捕獲仍先於進房或出口互動，結果鎖定規則沿用 #10。

`escape_runtime.ghost_activity_allowed(scene)` 共用房間、回合與保護閘門，避免鬼控制器及捕獲各自判斷。`grace_remaining(scene)` 與 `set_gameplay_paused(scene, paused)` 提供後續攝影機故障暫停的剩餘時間介面；本票不加入攝影機故障 UI。

原主場景返回標記 z3.7 會讓新版 1.42 公尺玩家穿入地板，整合 builder 改為 z3.99、房間內標記 z.74；原始場景及舊版 builder 不覆寫。原生 Bullet 在主場景落地後中心 z3.97176，腳底與 z3.26176 地板齊平；房間內中心 z.710。

## 自動流程測試

TDD 先加入公開回合／互動流程案例，舊程式於出門後立即捕獲而失敗；實作後 `game_ui` 14 項、`tests` 12 項通過。新增案例涵蓋安全區內拾取撬棍再鑰匙、同局保留、保護到期前後邊界、反覆進出重新計時、重試清空物品及保護。既有測試涵蓋另一拾取順序、重複操作、捕獲優先、結果鎖定及回選單重新開始。

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

## 原生引擎診斷

使用 UPBGE 0.50 / Blender 5.0.1 前景建置，輸出副本 `artifacts/ghost-escape-ticket11-final.blend`（ignored、未納入 Git），同名 JSON 記錄來源與嵌入程式 SHA-256。原始 `鬼_動補_1119.blend` 保留。

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket11-final.blend --quit

"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket11-final.blend --python scripts/validate_ghost_safety.py -- \
  --report artifacts/native/ghost-safety.json
```

診斷使用固定站位、實際 Bullet 射線及同 E 的公開互動入口，區分靠近門但沒有互動不傳送、系辦內鬼與動畫停止、道具拾取／不重生、門外落地、每次返回兩秒保護、到期捕獲、重試後道具恢復，以及保護到期後遠處鬼重新追逐和播放動畫。原有捕獲診斷也調整為出門保護結束後才測捕獲，不繞過新增規則。

## 待正式驗收

依使用者本輪範圍，Windows 真人 WASD／滑鼠／E 連續路線、自然視線提示、聲音與畫面、正式攝影機及完整逃脫驗收保留待辦。原生固定站位與自動流程不能代替真人連續試玩；配電室／實驗室實際流程由 #12、#13 接續。
