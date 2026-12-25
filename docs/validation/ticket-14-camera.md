# #14：攝影機模式、閉眼玩法與裝置生命週期

實作基於整合分支 `95a69e4`，保留獨立 Python 背景程式與本機非阻塞 UDP。選單有明確的「攝影機模式開始」及「純準心模式開始」；只有攝影機模式啟動外部行程。UPBGE 不匯入 OpenCV／MediaPipe，外部 Python 從 repo 的 `.eye_venv/Scripts/python.exe`（Windows）取得，缺少依賴會顯示安裝提示並停止遊玩，不自動降級。

`round_camera.Camera` 由回合 UI 持有，在影片期間啟動與收發心跳；影片自然結束或跳過後若尚無有效追蹤影格，進入等待階段，玩家、鬼與互動皆停止。攝影機在安全區、捕獲演出、結果及原地重試保持開啟。重試送出新的影格確認碼，必須收到此確認碼對應的已處理影格後才恢復；閉眼或無臉影格同樣可恢復。回選單、Esc、場景移除及 Python 結束均有關閉入口，正常關閉會送 quit、等待子行程結束，必要時終止並回收行程。

每次啟動有獨立 session，每個封包有遞增序號；過期 session、重複／亂序、未處理影格、舊確認碼與無效 JSON 不可解除等待。背景程式僅在實際處理攝影機影格後回傳 `frame: true`。舊場景仍使用空 session 的相容協定，整合場景明確使用新的 session。鬼僅在直視且追蹤為睜眼時結凍；攝影機閉眼不影響近距離捕獲規則。

## 測試入口與證據

測試沿用規格已確認的一局／回合公開入口，替身限於引擎、時鐘、輸入、影音與攝影機行程／UDP 邊界。

- TDD 第一個失敗：原版無攝影機選單動作，`round_mode` 仍為 `None`；加入模式與等待階段後通過。
- 攝影機資料邊界的第一個失敗：無 `EyeState`；將背景程式既有閉眼規則抽到同一實際使用的樣本入口後通過。驗證雙眼 `.45`、連續 `.10` 秒、短眨眼、任一眼睜開與無臉 `.50` 秒。
- 回合測試驗證選單不占裝置、影片期間啟動、等待影格、閉眼狀態、結果／重試保持行程、拒絕舊影格及回選單釋放。流程與回合測試共 29 項通過。
- UPBGE 0.50（Blender 5.0.1）原生建置 exit 0，產生另存副本 `artifacts/ghost-escape-ticket14.blend` 及雜湊清單 `artifacts/ghost-escape-ticket14.json`；來源未覆寫。
- 原生**模擬**診斷 exit 0，證據 `artifacts/native/ghost-camera-simulated.json`：暖機等待、睜眼直視結凍、閉眼仍直視時恢復追逐、捕獲／結果／重試保留同一外部行程、重試接收新閉眼／無臉影格、回選單回收行程。

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket14.blend --quit
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket14.blend --python scripts/validate_ghost_camera.py -- \
  --report artifacts/native/ghost-camera-simulated.json
```

原生診斷明確將行程邊界替換為 `tests/eye_tracker_simulator.py`，使用真實 UDP 與真實外部 Python 子行程，沒有啟動實體攝影機。診斷工作目錄需 `.eye_venv/bin/python` 可用；本次僅為診斷建立指向 `/usr/bin/python3` 的本機 ignored symlink。正式 Windows 必須執行安裝流程取得真正視覺依賴，不可把此 symlink 或模擬器當作正式攝影機環境。

## 尚待實機驗收

本輪依使用者指示先完成可自動驗證部分。Windows 真實攝影機、MediaPipe／OpenCV 安裝、實際睜閉眼、無臉、裝置重新取得與退出釋放仍待 #16；上述模擬診斷不能替代。#15 續接故障重連、跨房間新影格及剩餘出門保護時間。未宣稱正式攝影機交付通過。
