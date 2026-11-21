# #15：攝影機故障暫停、重連與房間返回

實作以 #11 安全區與 #14 攝影機生命週期整合提交 `fe415e3` 為基底；依 ADR 0009，攝影機故障不自動轉純準心模式。使用者本輪指定先完成可自動驗證的部分，正式 Windows／真人攝影機驗收仍待完成。

## 行為

攝影機啟動失敗、暖機超過 10 秒、連續超過 2 秒沒有有效影格或背景行程結束，會顯示原因並暫停玩家、任務互動、捕獲及鬼。故障畫面按 `R` 重新連線、`M` 回選單。重連只替換攝影機連線，不重置任務、物品、玩家或鬼的位置；必須取得新連線的影格後才恢復原階段。正常閉眼或無臉仍屬健康影格，不觸發故障暫停。

從房間返回主場景時，保留原攝影機行程，要求新的影格確認；新的閉眼或無臉狀態也可繼續。出門保護在等待與故障時停止計時，恢復只接續剩餘時間，不額外給兩秒。故障期間直接暫停鬼的物理，避免元件更新順序使位置多移動一幀。捕獲結果已鎖定時仍保持失敗；反覆重連失敗也不消耗剩餘的捕獲演出時間。

背景行程沿用 session、遞增序號與新影格 barrier；舊連線封包不會放行新連線。回選單釋放行程及 socket，重置一局。Windows 父行程存活檢查補上 HANDLE 與 WinAPI 參數型別，避免 64 位元指標被 ctypes 預設整數型別截短；此項尚未在 Windows 執行。

## 自動測試

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

本票完成時分別通過 14 與 19 項。既有公開回合測試由引擎、時間、輸入及攝影機 I/O 邊界替身驅動，沒有用相機套件或真攝影機。新增測試包含：

- 房間返回等待新影格、閉眼／無臉仍能繼續；舊 session 封包不能解鎖新連線。
- 故障保留物品、位置與剩餘出門保護；故障期間互動與捕獲不成立。
- 暖機恰好 10 秒尚未故障，超過才故障；影格恰好失聯 2 秒尚未故障，超過才故障。
- 捕獲演出中反覆重連失敗後仍接續原剩餘時間。此測試先失敗（錯誤直接跳到結果），修正重連覆寫暫停起點後通過。

## 原生引擎證據

以 UPBGE 0.50（Blender 5.0.1）前景建置新副本，不覆寫來源：

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "鬼_動補_1119.blend" --python game_ui/build_ghost_scene.py -- \
  --output artifacts/ghost-escape-ticket15.blend --quit
```

建置 exit 0；`artifacts/ghost-escape-ticket15.json` 記錄來源與嵌入程式雜湊，`source_preserved: true`。`.blend` 為 ignored 可重建產物。

原生診斷使用 `tests/eye_tracker_simulator.py` 外部程序，透過實際非阻塞 UDP 與遊戲連線；它不開攝影機。此機器 `.eye_venv/bin/python` 僅是 `/usr/bin/python3` 的診斷用連結，不代表已安裝 OpenCV／MediaPipe，也不應交付該環境。

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  artifacts/ghost-escape-ticket15.blend --python scripts/validate_ghost_camera.py -- \
  --recovery --report artifacts/native/ghost-camera-recovery.json
```

診斷 exit 0。報告逐項標記 `simulation: true`，驗證：房間內保留同一行程；返回等待新閉眼／無臉影格；行程終止後暫停 2.5 秒期間，玩家與鬼位置、鑰匙及約 1.44066 秒出門保護保持；重連恢復剩餘保護；行程仍存活但封包中斷超過 2 秒時出現故障；回選單確實回收程序並重置任務。

## 待實機驗收

正式 Windows 電腦、UPBGE 0.50 與真攝影機的暖機、閉眼／無臉、拔除裝置、故障重連、進出房間、退出清理及實際依賴版本仍待驗證。上述時間替身與模擬 UDP 原生測試不替代攝影機驗收，不代表 #16 已通過。
