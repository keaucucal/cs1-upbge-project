# 場景整合素材核對

2026-11-18，以 GitHub `main` 既有 `3d建模/` 檔案為來源。版本雜湊、場景名稱、物件數及碰撞類型統計見 `artifacts/asset-manifest.json`。

五份檔案皆可由本機 UPBGE 0.50（Blender 5.0.1）背景讀取。兩個配電室版本均有 1069 個物件，已核對的物件名稱、尺寸、位置一致；差異在四個 `Fluorescent glass tube` 物件的材質。數字 `2` 版本使用 `23 | aged fluorescent diffuser`；中文 `二` 版本使用 `Power room flicker tube 1/2`。整合選用中文 `二` 版本。

來源檔並不具備本規格的遊玩邏輯。素材成功讀取不表示材質顯示、玩家碰撞或出入口落點已通過遊玩驗收。實驗室來源由較新 Blender 版本寫入，讀取時有版本相容性警告，需在整合場景核對顯示。

本機 UPBGE 在受限沙箱啟動時會崩潰；相同執行檔在沙箱外可成功背景執行。原生畫面觀察目前遇到 ScreenCaptureKit `-3811` 音訊／影片擷取失敗，不能據此宣稱已完成視覺與聲音試玩。後續驗收需分別記錄程式流程測試、引擎執行檢查與人工遊玩結果。

整合建置進一步驗證：前景執行 `game_ui/build_scene.py -- --output /private/tmp/delta-lab-integration.blend --quit`，由原始台達測試場景產生約 190 MB 的開場／系辦／配電室／實驗室整合副本，77 秒後成功存檔並結束（exit 0）。此階段尚未加入 USB／出口票，不是最終交付檔。`-b` 下的 Python 元件註冊會在 UPBGE 原生 undo 路徑崩潰；builder 已加入明確前景需求及拒絕覆寫既存輸出檔的檢查。
