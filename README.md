<p align="center">
  <img src="docs/images/three-bosses.png" width="100%" alt="Souls_AutoBoss｜金色樹心的佐爾坦、赤紅戰甲的 Adun、碧綠狼形的雅克">
</p>

<p align="center">
  <strong>SOULS 首領戰助手</strong><br>
  在 Windows 上追蹤回合、首領等級與隊伍血量，依你設定的條件重開、暫停或交回操作。
</p>

<p align="center">
  <a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/latest/download/Souls_AutoBoss-Windows.zip"><strong>下載 Windows 版 ZIP</strong></a>
  &nbsp; · &nbsp; <a href="#快速開始">快速開始</a>
  &nbsp; · &nbsp; <a href="#介面預覽">介面預覽</a>
  &nbsp; · &nbsp; <a href="AI-USER-GUIDE.md">使用手冊</a>
  &nbsp; · &nbsp; <a href="GUIDE.md">English</a>
</p>

## 三位首領，三種打法

| 首領 | 可自適應的回合 | 預設關鍵條件 |
| :--- | :--- | :--- |
| **佐爾坦** · 樹王 | R4 Lv40、R7 Lv45 | R10 必須達到 Lv50。另看樹人復活與冰女存活狀態。 |
| **Adun** · 紅色王 | R4 Lv51 | R7 達到 Lv60 且五人存活，**交回手動操作**，遊戲不暫停。 |
| **雅克** · 虛空獸 | R11 Lv61、R13 Lv64 | R8 結束前達到 Lv60。R14 達到 Lv67 時**暫停**，再確認隊伍仍有人存活。 |

**自適應追趕**只會改變中途差一點達標時要不要等。以 Adun 為例，第 4 回合剛開始只有 Lv50，程式可以等這回合打完再判斷；第 7 回合的五人存活條件不會放寬。每個首領的學習紀錄分開保存在本機。

## 介面預覽

<p align="center">
  <a href="docs/images/zak-dashboard.png"><img src="docs/images/zak-monitor.png" width="560" alt="雅克戰鬥監控：第 11 回合、Lv62、五個位置的血量估計與進度門檻"></a>
  <br><sub>雅克監控面板 · 點圖查看完整總覽。畫面使用示範數據，血量為影像估計值。</sub>
</p>

| 佐爾坦 · 陣型 | Adun · 等級門檻 |
| :---: | :---: |
| [![樹王：從六角格核對隊伍站位](docs/images/zoltan-formation.png)](docs/images/zoltan-formation.png) | [![Adun：第 4、7 回合的等級門檻與五人存活設定](docs/images/adun-gates.png)](docs/images/adun-gates.png) |
| 對照遊戲站位，確認樹人與冰女在哪一格。 | 調整各回合最低等級，查看右側生效規則。 |

## 快速開始

1. **準備電腦。** 建議 Windows x64、Python 3.13 x64。確認可執行 [FFmpeg](https://ffmpeg.org/download.html) 及 [ADB](https://developer.android.com/tools/releases/platform-tools)。[下載發行版](https://github.com/ainoqqaph/Souls_AutoBoss/releases/latest) 中的 `Souls_AutoBoss-Windows.zip`，解壓至新資料夾，執行 `SoulsAutoRunner.exe`。
2. **選擇首領。** 在遊戲進入隊伍準備頁，先別開打。控制面板選相同首領。舊版的「紅色王 / Red Boss」就是 Adun。
3. **連接裝置。** 在「裝置」選 USB 手機或模擬器，按「重新整理」，選取目標後按「測試並儲存」。測試只讀取畫面，不會點擊。
4. **開始監控。** 核對等級門檻與站位，回「總覽」按「開始監控」。第一次使用請在旁確認辨識結果。要離開時，先在遊戲內暫停，再按「停止監控」。

<details>
<summary><strong>USB 手機與模擬器怎麼選？</strong></summary>

**Android USB 手機**：使用資料線，開啟 USB 偵錯並在手機上授權信任的電腦。保持 SOULS 在主螢幕直式全螢幕顯示。手機需支援 H.264 串流與 ADB 觸控；畫面測試通過不代表觸控權限已開放。

**模擬器**：選擇本機裝置或輸入 ADB 連接埠。多開時請指定一台。佐爾坦與 Adun 請設為直式 720 × 1280；雅克使用直式 9:16，最低 540 × 960。

![裝置設定：切換模擬器與 USB 手機，範例序號 DEMO-USB](docs/images/usb-connection.png)

</details>

<details>
<summary><strong>從原始碼啟動與離線自測</strong></summary>

GitHub 自動產生的 Source code 壓縮檔不含 EXE 或預裝套件。在專案根目錄執行：

```powershell
py -3.13 -m pip install --target work/python_deps -r requirements.txt
powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File .\tools\Self-Test.ps1
.\MuMuAutoRunner-Settings.cmd
```

自測使用辨識範本與合成場景，不需要操作遊戲。公開回報問題前請遮蔽裝置序號和帳號，不要上傳整個 `work` 資料夾。

</details>

---

[版本紀錄](https://github.com/ainoqqaph/Souls_AutoBoss/releases) · [進階設定與指令](GUIDE.md) · [回報問題](https://github.com/ainoqqaph/Souls_AutoBoss/issues) · [著作權聲明](COPYRIGHT.txt)

非官方工具。Copyright (c) 2026 Elias. All rights reserved.
