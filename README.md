# 程式設計一小組專案

這個儲存庫收錄 Blender／UPBGE 場景、模型、開場影片與第 4 至第 8 週會議紀錄。

## 取得專案

使用有儲存庫存取權的 GitHub 帳號下載專案。

```sh
git clone https://github.com/keaucucal/cs1-upbge-project.git
cd cs1-upbge-project
```

從 [2026 年 11 月 16 日專案資產 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/assets-2026-11-16) 下載五個 ZIP：`upbge-main-scenes` 包含主場景、模型與開場影片，其餘四個 ZIP 對應各版本素材包。將需要的 ZIP 解壓縮到 repo 根目錄，把 ZIP 裡的 `3D場景/` 合併到同名資料夾。

2026 年 11 月 18 日更新的 [開場影片.mp4](https://github.com/keaucucal/cs1-upbge-project/releases/download/untagged-4304d4acdc37d14a4026/default.mp4) 下載檔名為 `opening-video.mp4`，請另存成 `開場影片.mp4`，放到 `3D場景/開場影片.mp4`，覆蓋 ZIP 中的舊版影片。

使用 UPBGE 0.50 開啟 `3D場景/` 裡要測試的 `.blend` 檔。UPBGE 程式可從 [UPBGE 官網](https://upbge.org/) 取得。

- `3D場景/` 收錄台達、系辦、配電室與實驗室場景，以及鬼、鑰匙、原始模型和開場影片。
- `3D場景/場景素材包/` 收錄 Horror、Realistic v2、v3 和 v5 各版模型與附帶的匯入腳本。各包的使用說明與模型放在同一資料夾。
- `scripts/` 收錄台達場景碰撞體和 v5 燈光調整腳本。
- `docs/` 收錄期末專案提案。第 4 至第 8 週會議紀錄放在根目錄。

2026 年 11 月 9 日的測試場景與錄影仍可從 [專案資產 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/assets-2026-11-09) 取得。

工作項目使用 GitHub Issues 追蹤。

## 試玩開場與結果 UI

用 UPBGE 0.50 開啟 `3D場景/upbge測試/1027/台達場景UPBGE介面測試.blend`。把游標移到 3D 視窗後按 `P`，即可進入主選單。選單按鈕可用滑鼠點擊，`Enter` 會執行該畫面的主要操作。

- 進場後可用 `WASD` 移動、滑鼠轉向、空白鍵跳躍。
- 進場後按 `F6` 模擬逃脫成功，按 `F7` 模擬逃脫失敗。失敗畫面可重試或回主選單。
- 任務、出口及鬼的事件可以呼叫 `round_ui.finish_round(scene, outcome)`，其中 `outcome` 為 `round_ui.SUCCESS` 或 `round_ui.FAILURE`。接好後可在 `Delta Round UI` 元件關閉開發快捷鍵。

場景副本依照專案的資產慣例放在本機。若需重新產生，在已下載原始測試場景的 repo 根目錄，以 UPBGE 編輯器執行 `<UPBGE 執行檔> "3D場景/upbge測試/1027/台達場景UPBGE測試.blend" --python game_ui/build_scene.py`。
