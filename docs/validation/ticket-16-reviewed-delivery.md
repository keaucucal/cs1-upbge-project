# #16：審查後的自動交付

本文件補充並取代 `ticket-16-delivery.md` 中先前交付包的現行版本識別；原始診斷歷史保留。Windows 真人與真實攝影機驗收仍為 **PENDING**，本文件不關閉 #16 或父規格 #8。

## 審查修正

雙軸原始報告與修正見 `ghost-code-review.md`。修正攝影機失聯後鬼／控制回呼早於 UI 更新仍可能允許捕獲的問題，以及返回／重試要求新影格時誤用十秒暖機期限的問題。現在所有遊玩閘門先更新攝影機健康狀態；故障立即停止玩家與鬼的物理活動。已建立連線在等新影格時，仍由最後有效影格起計兩秒失聯期限；首次啟動維持十秒暖機期限。

另以引擎時鐘邊界測試重現並修正 UI 同步當下轉為故障時，按 Enter 可能錯誤派送結果畫面按鈕的情況。

同一修正分支亦抽出六個原生診斷啟動器共用的引擎／報告處理，保留原本的驅動程式、參數及捕獲牆壁 fixture。

## 自動證據

- TDD：兩項公開回合／UI 回歸測試先失敗再通過。恰好兩秒仍允許健康遊玩／等待，超過兩秒即故障；房間返回的保護時間不因等待而消耗。
- `python3 -m unittest discover -s game_ui -p 'test_*.py'`：14 項通過。
- `python3 -m unittest discover -s tests -p 'test_*.py'`：23 項通過。
- 新副本 `artifacts/ghost-escape-reviewed-final.blend` 由保留的原始場景另建；同名 JSON 記錄嵌入原始碼雜湊與來源場景雜湊。
- `artifacts/native/ghost-reviewed-final-camera-recovery.json`：原生模擬攝影機回復通過，包括在 UI 更新前直接檢查捕獲、返回等新影格的兩秒失聯、位置／任務／剩餘保護保留、重連與行程清理。此為合成 UDP／外部測試行程，非真攝影機驗收。

- 第一個審查副本的 `artifacts/native/ghost-reviewed-quest.json`：全部任務鏈、USB／電腦／門禁與兩個出口封路通過；鬼在保留封路的副本中實際下樓、上樓並捕獲玩家。
- 第一個審查副本的 `artifacts/native/ghost-reviewed-capture.json`：實體牆壁／樓層差排除、捕獲優先、鏡頭演出、重試與選單回歸通過。
- `artifacts/native/ghost-reviewed-entry.json`：選單閘門、明示快跑略過開場、胸口及原本頭部射線命中與結凍、失去視線恢復追逐通過。快跑不作為自然影片或真人空白鍵證據。

第一次審查副本通過完整任務、捕獲與射線回歸後，最終副本僅增加上述 UI 故障階段派送防護；針對最終原始碼再執行 37 項測試、原生攝影機故障／重連檢查與解壓副本的來源一致性／入口快跑檢查。未更動任務、導航或捕獲規則，未把舊副本證據偽稱為最終檔案執行。

## 交付

以已提交的原始碼產生 `artifacts/ghost-escape-play-reviewed-final/` 與同名 ZIP；`manifest.json` 指向重現包內原始碼及文件的提交，並列出每個檔案的 SHA-256。另行產生的 `artifacts/ghost-reviewed-delivery-report.json` 記錄 ZIP／場景的最終大小與雜湊，不將自身雜湊寫入包內形成循環。

解壓時保留 `artifacts/`、`assets/`、`scripts/` 的相對路徑。安裝與啟動步驟仍見包內 `README-WINDOWS.md`。審查修正未更動開場解碼器；原先自然播放、胸口／頭部射線與遺留一次未重現診斷失敗的記錄仍在 `ticket-16-delivery.md`，不抹除或任意宣稱失敗原因。
