---
status: accepted
---

# USB 拔除逃脫流程、逃脫暗屏動畫演出與舊化鏽蝕道具材質

因應試玩回饋與正式展示氛圍需求，對實驗室流程、結局演出、場景互動框與材質做出五項調整：

1. **USB 直接從實驗室主機拔下即解鎖正門逃脫**：`Quest_TA_USB` 保留於原場景助教主機正面的 `TA_USB_Socket` 插槽上（`usb` 狀態由 `'plugged'` 轉為 `'held'`）；玩家按 `E` 拔下後即可持有 USB 前往台達正門逃脫，取消原本的「桌拾取＋插回電腦」兩段流程。
2. **所有互動輔助方塊於執行期徹底隱藏，露出原場景細緻建模**：UPBGE 0.50 即時視窗不因 `hide_render = True` 隱藏物件；所有輔助判定方塊統一標記 `escape_hitbox` 並由 `escape_runtime.apply_view()` 跨主副場景強制 `setVisible(False, True)`，完整露出配電室原有的瓷質銅夾保險絲座與實驗室助教主機面板／插槽。
3. **逃脫演出狀態機（緩慢暗屏 → 逃脫動畫 → 成功選單）**：玩家持 USB 於正門按 `E` 立即呼叫 `round_ui.begin_escape()` 鎖定勝利、停止鬼追擊與攝影機斷線中斷；畫面平滑暗屏 `1.2 秒`（`ESCAPE_FADE`）後切換至 `OUTRO` 播放 `assets/escape.mov`（沿用 `intro.Movie` 含音效與長按空白 `0.8 秒` 跳過），結束後進入 `SUCCESS` 選單。
4. **移除 B1 樓梯口多餘鐵捲門與誤導燈牌**：地下室東側 `Garage outside passage sealed` 後方原為實心磚牆而非真實通道，移除該鐵捲門並隱藏 `V5_EXIT_Garage` 裝飾牌；僅保留北側停車場車道斜坡的 `Basement exterior ramps sealed` 防止走出地圖。
5. **全套自製門類與封條統一程序化鏽化做舊**：改以多層 `TEX_NOISE` + `VALTORGB` + `BUMP` 節點建立剝落氧化漆、深橘紅鐵鏽、水漬老木與髒污褪色警示紋，同步套用於系辦門、配電室門、北側車道鐵捲門與實驗室封門木板，與台達館恐怖廢棄氛圍一致。
