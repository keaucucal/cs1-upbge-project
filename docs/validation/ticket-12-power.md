# #12：追逐中的配電室與供電

本票將已存在的一局任務邏輯與 #11 安全區、#14 攝影機生命週期合併後的場景作原生驗證。來源為整合提交 `fe415e3`，主場景沿用 `origin/main` `7760599` 的 `鬼_動補_1119.blend`；配電室沿用已核對的中文「二」版本 `3d建模/遊戲場景二配電室.blend`。原始素材沒有覆寫，另產生 `artifacts/ghost-escape-ticket12.blend`。

既有公開一局測試已涵蓋無鑰匙提示、鑰匙不消耗、供電、重複操作、往返保留及新局重置；本票無須新增重複的流程邏輯或單元測試，補上實際組裝場景的診斷與證據。未新增謎題或互動入口。

## 自動流程驗證

以下皆通過：

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

一局流程 14 項與回合／攝影機邊界 16 項通過。測試沿用已確認的公開一局／回合介面，時間、輸入、引擎與攝影機資料使用邊界替身。

## 原生建置與診斷

UPBGE 0.50（Blender 5.0.1）前景建置及診斷皆 exit 0：

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket12.blend --quit

"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket12.blend --python scripts/validate_ghost_power.py -- \
  --report artifacts/native/ghost-power.json
```

輸出 `.blend` 必須不存在；建置拒絕覆寫既有副本。同名 JSON 記錄原始場景與嵌入程式的 SHA-256，確認原始場景未改動。

`artifacts/native/ghost-power.json` 記錄下列實際引擎結果：

- 門外未操作時不傳送；無鑰匙互動留在主場景並提示缺少鑰匙。
- 以實際第一個射線命中目標檢查系辦取物、配電室門與既有配電箱；取得鑰匙後可進入，鑰匙保留。
- 配電室內鬼位置與走路動畫停止，玩家可操作配電箱；供電後指示器可見，任務指向實驗室，重複操作保持供電。
- 返回主場景仍保留開鎖、鑰匙與供電；玩家落地中心高度 `3.9717636`，對應腳底貼齊來源地板。保護期間鬼保持位置、停止走路動畫。
- 再次進出保留供電，重新取得兩秒出門保護；此輪在返回後約 `2.039` 秒允許捕獲，保護前沒有捕獲。
- 捕獲後重試略過開場，清除鑰匙、供電、開鎖及指示器；配電室再次提示需要鑰匙。部分供電進度回選單亦完整重置，再開始重播開場。

## 尚待實機驗收

使用者本輪指定先完成可自動驗證部分。此診斷以固定站位與程式設置視線，確認實際 Bullet 落地、互動射線與一局行為；沒有真人連續 WASD／滑鼠／E 走完系辦至配電室路線，也沒有以此宣稱 Windows、音畫或實體攝影機驗收通過。這些項目保留在 #16 的正式機器驗收。
