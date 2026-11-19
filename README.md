# 程式設計一小組專案

這個儲存庫收錄 Blender／UPBGE 場景、模型、開場影片與第 4 至第 8 週會議紀錄。

## 取得專案

使用有儲存庫存取權的 GitHub 帳號下載專案。

```sh
git clone https://github.com/keaucucal/cs1-upbge-project.git
cd cs1-upbge-project
```

從 [2026 年 11 月 9 日專案資產 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/assets-2026-11-09) 下載 [upbge-project-assets.zip](https://github.com/keaucucal/cs1-upbge-project/releases/download/assets-2026-11-09/upbge-project-assets.zip)（383,596,616 bytes），其中包含三個 Blender／UPBGE 場景與測試錄影。解壓縮到 repo 根目錄並保留 ZIP 內的資料夾路徑；重建整合副本使用其中 `3D場景/upbge測試/1027/台達場景UPBGE測試.blend`，以保留既有角色控制元件。

[2026 年 11 月 18 日 Release](https://github.com/keaucucal/cs1-upbge-project/releases/tag/project-folders-2026-11-18) 另提供一般台達主場景 `delta-scene.blend`（126,309,685 bytes），用途不同，不能取代上面的 UPBGE 建置來源。目前 Release 沒有先前文件所述的 11 月 16 日五個 ZIP 或四個材質素材包下載項目。

先前 2026 年 11 月 18 日提供的更新版影片 Release 連結目前回傳 404，無法取得；不將它當作已驗證素材。本次整合使用 repo 中已核對可播放的既有開場影片，透過下方 `scripts/fetch_opening.py` 下載至 `assets/opening.mp4`，來源與雜湊見開場驗證紀錄。

使用 UPBGE 0.50 開啟 `3D場景/` 裡要測試的 `.blend` 檔。UPBGE 程式可從 [UPBGE 官網](https://upbge.org/) 取得。

- `3D場景/` 收錄台達、系辦、配電室與實驗室場景，以及鬼、鑰匙、原始模型和開場影片。
- `3D場景/場景素材包/` 收錄 Horror、Realistic v2、v3 和 v5 各版模型與附帶的匯入腳本。各包的使用說明與模型放在同一資料夾。
- `scripts/` 收錄台達場景碰撞體和 v5 燈光調整腳本。
- `docs/` 收錄期末專案提案。第 4 至第 8 週會議紀錄放在根目錄。

工作項目使用 GitHub Issues 追蹤。

## 試玩完整逃脫流程

用 **UPBGE 0.50** 開啟 `3D場景/upbge測試/1027/台達場景逃脫整合.blend`，游標移到 3D 視窗後按 `P`。選單可用滑鼠或 `Enter` 操作；開始會播放開場，連續按住空白鍵約 0.8 秒可跳過。

- `WASD` 移動、滑鼠轉向、空白鍵跳躍；看向 2.7 公尺內的目標後按 `E` 互動。
- 系辦取得鑰匙、撬棍 → 鑰匙開配電室、操作配電箱 → 供電後用撬棍進實驗室 → 拿 USB、操作電腦 → 回台達指定出口逃脫。
- 房間入口按 `E` 進出；道具、供電、開門及門禁在同一局保留。鑰匙與撬棍不消耗，USB 插入後留在電腦上。
- `M` 回主選單，重新開始會清空本局進度並重播影片；`Esc` 結束引擎試玩。本版沒有鬼或倒數，正常遊玩只由指定出口通關。
- 失敗事件保留 `round_ui.finish_round(scene, round_ui.FAILURE)` 供未來整合；失敗後按重試會清空進度並略過開場。正式場景關閉 `F6/F7` 開發快捷鍵。

## 重新產生整合場景

原始台達測試場景依資產慣例放在本機／Release，房間原始素材放在 `3d建模/`。建置只產生新的副本，保留原始場景；輸出檔存在時會拒絕覆寫。先在 repo 根目錄下載既有開場影片至 `assets/opening.mp4`：

```sh
python3 scripts/fetch_opening.py
```

需要已登入且可存取本 repo 的 `gh`。影片會核對 SHA-256；詳細來源見 [開場驗證紀錄](docs/opening-validation.md)。影片缺檔或播放失敗時，畫面顯示原因，按 `Enter` 回主選單後修正路徑；不會略過錯誤默認進場。

以 UPBGE 執行檔建置新的輸出（**不要加 `-b`**，0.50 的元件註冊在背景模式會崩潰）：

```sh
"/Applications/UPBGE 0.50/Blender.app/Contents/MacOS/Blender" \
  "3D場景/upbge測試/1027/台達場景UPBGE測試.blend" \
  --python game_ui/build_scene.py -- \
  --output "3D場景/upbge測試/1027/台達場景逃脫整合-new.blend" --quit
```

其他作業系統改成當地 UPBGE 執行檔路徑。建置需約 1 分鐘；材質與程式嵌入副本，影片和字型以相對路徑取用，請保持 repo 的資料夾結構。中文字型隨 `assets/fonts/` 提供授權檔。

## 驗證

```sh
python3 -m unittest discover -s game_ui -p 'test_*.py'
python3 -m unittest discover -s tests -p 'test_*.py'
```

[完整整合驗證紀錄](docs/validation/ticket-7-complete.md) 區分自動流程測試、UPBGE 原生引擎檢查與仍需人工試玩的項目。
