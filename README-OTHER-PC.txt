SoulsAutoRunner 其他電腦使用說明

Copyright (c) 2026 Elias. All rights reserved.
Author: Elias

Unauthorized distribution is prohibited.
Do not distribute, repost, resell, repackage, upload, or provide this software
to any third party without explicit permission from Elias.

未經 Elias 明確同意，不得散佈、轉載、轉售、重新打包、上傳，或提供第三方使用。

新版請解壓縮至新的可寫資料夾，開啟 SoulsAutoRunner.exe，勿同時執行兩套監控。
Windows 10/11 x64 免安裝版已附 Python 3.13、OpenCV、NumPy、FFmpeg 和 ADB。
請完整解壓縮並保留 mumu-auto-runner-app 資料夾。無需另外安裝這些工具或修改 PATH。
可切換繁中、英文與三個首領。請先自行進入對應首領的隊伍準備頁。

Android 手機：
1. 用 USB 資料線接到 Windows，開啟開發人員選項的「USB 偵錯」，解鎖並授權信任的電腦。
2. 手機保持 SOULS 直式全螢幕。選「裝置 → USB 手機 → 重新整理」，依序號選擇手機。
3. 按「測試並儲存」，此步不會點擊。確認準備頁和隊伍後，回「總覽」按開始。
4. 找不到裝置時，請確認資料線、USB 偵錯和手機授權；必要時安裝廠商 USB 驅動。
   https://developer.android.com/tools/releases/platform-tools
5. 需支援 H.264 screenrecord、ADB 觸控，遊戲視窗至少 540×960，直式高寬比 1.52 至 2.55。
   系統限制或特殊版面可能不適用。測試不會驗證觸控權限，請先在旁觀察首場。

模擬器：
1. 選「裝置 → 模擬器」，保留 ADB 自動偵測，或指定 adb.exe、HD-Adb.exe、nox_adb.exe。
2. 按「重新整理」選擇本機模擬器，或輸入本機 ADB 連接埠。多開時請指定一台。
3. 雅克使用直式 9:16 全螢幕，最低 540×960，樹王與紅色王 Adun使用 720×1280。測試並儲存後再開始。

手機與模擬器不會自動互相接替。切換前請先在遊戲暫停，再停止監控。
停止監控不等於遊戲暫停。裝置設定、首領規則與學習紀錄詳見 AI-USER-GUIDE.md。

等級門檻：勾選回合並輸入等級。最後一個等級大於 0 的勾選回合是暫停目標，其他有效回合可自適應追趕。
預設：佐爾坦第 10 回合 Lv50，Adun 第 7 回合 Lv60 且五人存活，雅克第 14 回合 Lv67。
達標後會暫停並核對存活。若顯示待確認或手動接管，請先查看遊戲；不會自動領獎或放棄。

舊模式勝利截圖：
偵測到真正的勝利畫面後，程式會停止繼續點擊，Dashboard 的 Victory Capture 會自動顯示最新截圖。
原始圖片會保存在最新 run folder 的 victory.png。
帶有 Final LV 標籤的圖片會保存在 victory_with_lv.png，Dashboard 會優先顯示這張。
資訊會保存在 victory.json。
