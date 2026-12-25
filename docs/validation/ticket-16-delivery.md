# #16：自動交付檢查與待完成的 Windows 驗收

使用者指定本輪先完成可自動驗證部分；正式 Windows 真人及真攝影機尚不可用。本文件記錄自動交付結果，**不關閉 #16 或父規格 #8 的正式驗收要求**。

## 來源與副本

整合玩法來源為 `b81b0e1`（#9–#15 已合併），組員主場景來源 `7760599`、逃脫流程來源 `5d9e566`。使用 UPBGE 0.50／Blender 5.0.1（build `b1b35c48872b`）由 `鬼_動補_1119.blend` 另存 `artifacts/ghost-escape-delivery.blend`，原檔 SHA-256 保持 `17e313a11458f2c8365bbee366d680000d3eca4449086db12d3ce2ddd4020c8b`。實際交付包的完整來源提交、場景與檔案雜湊以 `manifest.json`、`artifacts/ghost-escape.json`、外部交付報告為準。

PLAY 包只含可執行副本、匹配的執行原始碼、影片、中文字型與授權、側車程式／模型／安裝器，以及驗證紀錄；保留 `artifacts/` → `../assets/`、`../scripts/` 的目錄關係。排除 `.git`、虛擬環境、秘密檔案、歷史場景與會議文件。完整重建須取得記錄的 Git 提交及原始場景素材，此 PLAY 包不冒充完整建置資產集。

## 自動證據

- TDD：公開交付 CLI 先因缺少驗證器失敗；加入清單驗證後，原始 bytes 通過、同長度損壞與刪檔均回傳失敗。完整測試目前為一局 14 項、其他流程／依賴邊界 20 項，共 34 項通過。
- 新副本原生建置 exit 0；`artifacts/ghost-escape-delivery.json` 記錄嵌入程式及來源場景雜湊。玩法與 #13／#15 已驗證來源一致，本票沒有修改玩法執行程式。
- ZIP 解壓至含中文與空白的新路徑，`package_ghost_delivery.py --verify` 核對所有交付檔案大小與 SHA-256。最終檔案數及 ZIP 雜湊記錄於 `artifacts/ghost-delivery-report.json`。
- 原生唯讀審核重新開啟真正解壓的 `.blend`，比對其中八份執行程式與真正交付的來源檔；所有 Python 元件及控制器均有匹配來源，70 個檔案貼圖已嵌入、無連結函式庫，影片／字型／側車相對路徑正確。`artifacts/native/ghost-delivery-audit.json` 記錄精確場景 SHA-256 與各項結果。
- 解壓副本由正式選單播放實際開場至自然結束，接續實際引擎的胸口及頭部直視結凍、移開視線恢復追逐、連通導航查詢；報告為 `artifacts/native/ghost-delivery-entry-head.json`。這是固定站位的原生診斷，不是人手連續通關或音訊聽感驗收。
- 初次沿用舊抬頭 fixture 時曾得到 `PURSUIT` 失敗；相同執行副本的快速重跑未重現。診斷現在分開驗證胸口與原本頭部瞄準，記錄實際中心射線命中 `Ghost_Upper_Hitbox`，並在設定視線後等待至少三個引擎更新及 0.5 秒才判定。未確認最初失敗的根因，不宣稱已發現或修正玩法缺陷；兩種直視斷言均保留，正式機仍須驗收。
- 既有完整任務、捕獲、安全區、供電與攝影機故障恢復結果各自見 #10–#15 紀錄；#13 實際鬼上下樓追逐、#14／#15 模擬 UDP 與行程生命週期結果保留其原始測試邊界，不改稱真攝影機通過。

## Windows 依賴預檢

安裝器驗證 64 位 Python 3.11／3.12、匯入 OpenCV／MediaPipe、核對模型／影片／字型的既知雜湊，記錄實際 Python、平台、套件版本及 `pip freeze`；任何失敗停止，不顯示成功。移除未檢查下載結果便宣稱模型完成的舊行為，使用交付包隨附的已核對模型。套件由目標機安裝時解析並記錄，未捏造已驗證的 Windows 套件鎖定版本。

本機沒有目標依賴，預檢如預期回傳失敗並列出缺少模組／非目標 Python，見 `artifacts/native/ghost-delivery-local-camera-preflight.json`。這不是 Windows 安裝成功證據。`install_eye_tracker.cmd` 尚未在正式 Windows 執行，`camera_preflight.py` 不開攝影機；成功只表示依賴可用、素材正確。

## 重現

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/package_ghost_delivery.py --scene artifacts/ghost-escape-delivery.blend --output artifacts/ghost-escape-play-new
python3 artifacts/ghost-escape-play-new/scripts/package_ghost_delivery.py --verify artifacts/ghost-escape-play-new
```

場景建置與原生審核啟動方式見 `README-WINDOWS.md`、`game_ui/build_ghost_scene.py`。輸出已存在時工具拒絕覆寫，請選新路徑。

## 待驗收

`docs/validation/windows-manual-checklist.md` 全項保持 Pending，包含正式機／攝影機／依賴版本、真人完整路線、真閉眼及無臉、音畫、碰撞與防繞路、真裝置故障及重連、退出釋放、解壓後啟動。11/23 功能凍結與正式機驗收、11/24 展示；未驗收不可宣稱全部完成。原始工作目錄的未提交文件及雙方原始場景均保留。
