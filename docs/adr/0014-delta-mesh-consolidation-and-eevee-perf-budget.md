---
status: accepted
---

# 台達主空間網格分區合併、雙向空間剔除與 Eevee 即時幀率預算

延續 [ADR 0010](./0010-room-mesh-consolidation-and-active-space-culling.md) 對副空間的做法，台達主空間原先仍保留 2,534 個獨立網格與 63 盞啟用即時陰影的燈光，且開啟 Eevee Next 的 `Fast GI`（每幀螢幕空間全域光照步進），在實機試玩基準測試下僅約 25 FPS（`p95 = 115.6 ms`）。我們決定在 `build_escape.py` 將台達主空間非互動物件依樓層／南北半場合併為 7 塊靜態視覺／碰撞分區（`delta::Static_*`），並對所有 `delta` 燈光與靜態裝飾標記 `escape_room_member = "delta"`，由 `escape_runtime.py` 以快取索引進行主／副空間雙向可見性、物理與燈光能量切換；同時關閉 `Fast GI` 與 `VSync`、將即時陰影縮減至 16 盞核心主燈並加上無陰影走廊燈的 `cutoff_distance = 5.8m`（防止 1F 燈光穿透樓板至 B1），並快取 `ghost_pursuit_controller.py` 每幀準心顏色與長寬比屬性寫入，在不破壞既有門禁、NavMesh、視線遮擋與恐怖氛圍下將實機幀率穩定提升至 59.9 FPS。
