---
status: accepted
---

# 建置期副空間網格烘焙合併與執行期非活躍空間剔除

在維持 ADR 0006 同 Scene 座標傳送的前提下，三個匯入副空間（系辦、配電室、實驗室）原本帶入 6,689 個獨立物件、3,090 個未套用的 `BEVEL`/`WEIGHTED_NORMAL` 修改器與 587 個 `TRIANGLE_MESH` 碰撞體，導致 UPBGE 0.50 的 Depsgraph 與 Bullet Broadphase 每幀耗時暴增並觸發 `logic_step_max=5` 的邏輯追趕死亡螺旋。我們決定在建置期（`build_escape.py`）先清除副空間修改器，保留互動道具獨立，並以 `bmesh` 將每房非互動物件合併為單一碰撞網格（`Static_Collision`，尺寸 ≥ 0.45m）與單一純視覺網格（`Static_Visual`，`NO_COLLISION`）；執行期（`escape_runtime.py`）依玩家當前所在空間動態切換各副空間的 `setVisible` 與 `suspendPhysics`/`restorePhysics`，同時將場景 `logic_step_max`/`physics_step_max` 限制為 2 並對空心圓輔助射線與 NavMesh 尋路節流，以在不更動台達主空間結構與同 Scene 傳送契約下消除卡頓。
