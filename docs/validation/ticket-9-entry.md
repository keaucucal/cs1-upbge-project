# #9：組員主場景的選單、開場與純準心入口

來源為 `origin/main` 的 `7760599`、`鬼_動補_1119.blend`，接入逃脫分支 `5d9e566` 的一局流程。唯讀原生檢查核對 `player`、`player_camera_firstperson`、`GhostPursuitPy → ghost_pursuit_controller.update`、Ghost_Armature、Reticle_UI 與單一 Navmesh；鬼與玩家嵌入腳本與來源分支檔案一致。

新入口明確選擇「純準心模式開始」（Enter 亦選擇該按鈕），遊玩 HUD 持續標示模式。沒有選擇模式的 `start` 動作不會開局。鬼、玩家與鏡頭只在遊玩階段更新；保留原來的導航、走路動畫和空心圓射線判定。本票整合路徑不啟動攝影機；捕獲與攝影機由後續 #10、#14 接入。房間既有任務模型可組裝，但安全區與各房間實際驗證屬後續票。

## 可重現建置

在 repo 根目錄，先備妥 `assets/opening.mp4`、`assets/fonts/NotoSansTC.ttf` 與原始房間素材。以 UPBGE 0.50（Blender 5.0.1）前景執行；輸出必須不存在：

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape.blend --quit
```

程式保留原檔，輸出另存副本與同名 JSON，記錄來源 SHA-256、嵌入程式 SHA-256、物件數和引擎版本。此次副本為 `artifacts/ghost-escape-ticket9.blend`（未納入 Git 的可重建產物），清單為 `artifacts/ghost-escape-ticket9.json`，`source_preserved: true`。

## 自動證據

- TDD：先將公開回合入口的引擎物件改為實際主場景名稱並要求明確模式，既有程式因舊玩家名稱失敗；實作後一局流程 13 項、回合／開場 8 項皆通過。
- `tests/test_opening.py` 的時間、輸入、引擎與影音邊界替身涵蓋影片自然結束、連續按住空白鍵 0.8 秒／中斷重計、只啟動一次、缺檔錯誤、回選單與重試。這不代表真人操作或音畫聽感驗收。
- 原生建置 exit 0。`scripts/validate_ghost_entry.py` 在新副本執行亦 exit 0，證據 `artifacts/native-entry-natural.json`：選單鬼不移動；未選模式不能開始；實際開場自然播放約 42.66 秒後進入遊玩；直視時鬼位置不變；轉向天空後恢復追逐；保留的 Navmesh 跨樓層查詢回傳 16 點路徑。

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape.blend --python scripts/validate_ghost_entry.py -- \
  --report artifacts/native-entry-natural.json
```

診斷的 `--skip-intro` 是明示快跑略過，不能作為真實空白鍵輸入證據。原生診斷採固定站位與程式設置視線；路徑查詢成功不能替代鬼實際走完整段樓梯的驗證。

## 尚待驗收

使用者本輪指定先完成可自動驗證部分。Windows 真人 WASD／滑鼠／空白鍵試玩、自然連續跨樓層追逐、聲音與畫面、入口可達性及後續完整流程留待正式實機驗收。未以此 macOS 原生診斷宣稱正式 Windows 或攝影機驗收通過。原始工作目錄的未提交文件與雙方場景均保留。
