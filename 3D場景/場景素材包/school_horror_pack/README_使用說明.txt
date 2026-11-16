學校恐怖場景｜材質與燈光版本 1

先開 school_horror.glb：這是真正修改過的 3D 模型，並非只有效果圖。
原有建築、家具、門窗的幾何與位置保留；新增燈罩、燈光與預覽相機。

本次內容
• 依參考照片的粉紅／米白外牆、灰色框架與中庭配置，完成老化材質版本。
• 9 組 1024×1024 程序式 PBR 材質，包含 BaseColor、Normal 與 ORM。
• 磁磚接縫、潮濕斑駁、鏽蝕、地面局部濕潤與不均勻粗糙度。
• 結構表面重新計算世界尺度 UV，改善拉伸；原有道具圖集與標示保留。
• 34 盞實際光源：冷色／偏黃日光燈、室外路燈、紅色警示光與月光。
• 部分燈具熄滅，並附 4 個相機視角。

檔案
school_horror.glb          可直接匯入的完整模型，貼圖已內嵌。
textures/                  可供遊戲引擎手動重建材質的 27 張 PBR 貼圖。
lighting_manifest.json     每盞燈的位置、顏色、強度與範圍。
setup_blender.py           建立 Blender 夜間場景的輔助腳本。
exterior.png               外觀實際模型預覽。
courtyard.png              中庭實際模型預覽。
corridor.png / walkway.png 走廊實際模型預覽。

Blender 使用
1. 將整個 ZIP 解壓縮，讓 setup_blender.py 與 school_horror.glb 位於同一資料夾。
2. 在 Blender 的 Scripting 工作區開啟 setup_blender.py，按 Run Script。
3. 腳本會建立新場景並儲存 school_horror.blend；目前其他場景會保留。
4. 按數字鍵盤 0 進入相機，F12 渲染。1–300 幀包含一盞燈的不規則閃爍。
5. 此腳本額外設定 Cycles、AgX、體積薄霧、光暈、玻璃透射及柔和陰影。
腳本已檢查 Python 語法；此環境無法執行 Blender，尚未做 Blender 端實機驗證。

遊戲引擎使用
• GLB 材質與燈光已寫入，燈光使用 KHR_lights_punctual。
• 匯入器需要支援該擴充，才會自動建立光源；否則依 lighting_manifest.json 重建。
• 場景世界座標單位為公尺，Y 向上；保留原模型根節點 0.01 縮放，不要再額外乘 0.01。
• Blender 會自動轉為 Z 向上。手動轉換位置可用 (x, -z, y)。
• ORM 通道：R=遮蔽、G=粗糙度、B=金屬度；Normal 為 OpenGL 慣例。
• BaseColor 使用 sRGB；Normal 與 ORM 使用線性／Non-Color。
• 請在引擎啟用陰影並設定環境光、曝光、霧氣與光暈。這些是場景／渲染器設定，GLB 不會完整攜帶。
• GLB 燈光為靜態；閃爍效果在 Blender 輔助腳本內，移至遊戲時需以引擎腳本實作。

預覽與實際品質
附圖使用本次 GLB 幾何、材質與光源直接渲染，包含陰影與簡易距離霧。
不同引擎的曝光、反射與間接光會讓結果不同；Blender 腳本是另外的場景預設，並非附圖的渲染器。
這一版提升材質與光照，原本低多邊形樹木、道具與建築輪廓仍保留。
若要達到照片級近拍效果，還需要細化這些幾何、材質接縫與場景細節。
