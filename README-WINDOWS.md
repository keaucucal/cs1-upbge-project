# 台達館逃脫整合版：Windows 試玩

此為 PLAY 交付包。請完整解壓縮並保留 `artifacts/`、`assets/`、`scripts/` 的相對位置；不要只移動 `.blend`。

## 啟動

1. 使用 UPBGE 0.50（Blender 5.0.1）開啟 `artifacts/ghost-escape.blend`，游標移至 3D 視窗按 `P`。
2. 選單明確選擇「攝影機模式」或「純準心模式」。正式驗收必須使用真攝影機；純準心與模擬資料不替代驗收。
3. 攝影機模式先執行 `scripts/install_eye_tracker.cmd`。安裝器使用 64 位 Python 3.11／3.12 建立本機 `.eye_venv`，需要網路下載 OpenCV、MediaPipe；此包不含已安裝的 Python 環境。安裝會記錄解析出的套件版本，這些版本尚未在正式 Windows 機器驗收。
4. 安裝成功只代表依賴可匯入、素材雜湊符合；不代表真攝影機測試通過。保留 `artifacts/camera-environment.json`、`camera-packages.txt` 與安裝 log。

`WASD` 移動、滑鼠轉向、空白鍵跳躍、看向附近目標按 `E`；開場連續按住空白鍵約 0.8 秒跳過。`M` 回選單，`Esc` 結束試玩。攝影機故障時 `R` 重連、`M` 回選單，不自動改模式。

任務：系辦拿鑰匙、撬棍 → 配電室供電 → 實驗室拿 USB 並插電腦 → 返回指定出口。三個房間是安全區，離房有兩秒保護。攝影機模式直視加睜眼才結凍；靠近結凍鬼仍可被捕獲。重試完整重置且略過開場，回選單再開始會重播。

審查後版本已修正攝影機失聯判定的更新順序與返回／重試的新影格等待期限。原始審查發現與修正證據見 `docs/validation/ghost-code-review.md`；本包的版本與雜湊以 `manifest.json` 為準。

## 交付一致性

使用 Python 執行 `python scripts/package_ghost_delivery.py --verify .` 可核對交付清單中的全部檔案。`manifest.json` 記錄來源提交、引擎版本、檔案大小與 SHA-256；`artifacts/ghost-escape.json` 記錄主場景與嵌入程式雜湊。

原生唯讀核對（請將 UPBGE 路徑換成當地執行檔）：

```text
blender.exe -b artifacts/ghost-escape.blend --python-exit-code 1 --python scripts/audit_ghost_delivery.py -- --package . --report artifacts/packaged-scene-audit.json
```

匯入與預檢不開攝影機，也不代表實際玩法驗收。自動流程、原生診斷及真人驗收分開記錄，見 `docs/validation/`。目前正式 Windows 真人、音畫、連續操作及真攝影機均為 **待驗收**，逐項填寫 `docs/validation/windows-manual-checklist.md`；#16 與父規格 #8 尚不能視為全部完成。

## 取得完整建置來源

此 PLAY 包包含與副本一致的執行原始碼，不包含所有原始場景與房間素材。完整來源為交付者的 `codex/ghost-escape-integration` Git 歷史，checkout `manifest.json` 的 `source_commit`。若 GitHub 儲存庫 `https://github.com/keaucucal/cs1-upbge-project` 尚未包含該提交，需由交付者提供該分支或 Git bundle，再以相同提交重建。組員主場景來源為提交 `7760599` 的 `鬼_動補_1119.blend`，逃脫流程來源為 `5d9e566`；原始資產在各自歷史中保留，未由交付副本覆寫。依該 checkout 的 builder 及素材說明重新建置，不在此 PLAY 包直接執行不完整的建置流程。
