<p align="center">
  <strong>繁體中文</strong> &nbsp; · &nbsp; <a href="README.en.md">English</a>
</p>

<p align="center">
  <img src="docs/images/three-bosses.png" width="100%" alt="Souls_AutoBoss｜金色樹心的佐爾坦、赤紅戰甲的 Adun、碧綠狼形的雅克">
</p>

<p align="center">
  <strong>SOULS 首領戰助手</strong><br>
  在 Windows 上追蹤回合、首領等級與隊伍血量，依你設定的條件重開、暫停或交回操作。
</p>

<p align="center">
  <a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip"><strong>下載 Windows 免安裝 ZIP</strong></a>
  &nbsp; · &nbsp; <a href="#快速開始">快速開始</a>
  &nbsp; · &nbsp; <a href="#雅克實戰示範">實戰影片</a>
  &nbsp; · &nbsp; <a href="#介面預覽">介面預覽</a>
  &nbsp; · &nbsp; <a href="AI-USER-GUIDE.md">使用手冊</a>
  &nbsp; · &nbsp; <a href="#自訂達標暫停">暫停設定</a>
</p>

## 三位首領，三種打法

| 首領 | 預設自適應回合 | 預設暫停目標 |
| :--- | :--- | :--- |
| **佐爾坦** · 樹王 | R4 Lv40、R7 Lv45 | **R10 Lv50**，保留樹人復活與冰女存活判斷。 |
| **Adun** · 紅色王 | R4 Lv51 | **R7 Lv60 且五人存活**。 |
| **雅克** · 虛空獸 | R11 Lv61、R13 Lv64 | **R14 Lv67 且仍有人存活**。預設另檢查第 8 回合結束時達 Lv60。 |

## 雅克實戰示範

第 8 回合結束時，雅克只有 Lv58，未達設定的 Lv60。助手自動返回準備畫面，重新開戰。最後的「等級門檻」畫面顯示暫停目標：第 14 回合 Lv67。

<p align="center">
  <a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Demo.mp4"><img src="docs/images/zak-demo-zh.gif" width="800" alt="雅克實戰：左側面板顯示第 8 回合 Lv58，右側遊戲開啟選單並重新開戰"></a>
  <br><a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Demo.mp4"><strong>下載完整示範影片（MP4，40 秒）</strong></a>
  <br><sub>00:00 繁體中文 &nbsp; · &nbsp; 00:20 English</sub>
</p>

## 自訂達標暫停

在「等級門檻」勾選回合、輸入大於 0 的最低等級，按 Enter 或離開欄位。**回合數最大的有效項目會標成「暫停」**，更早的回合會列入「自適應追趕」。開始前請核對右側的「生效規則」。

例如 Adun 設為 R4 Lv51、R7 Lv60、R10 Lv64，R4 和 R7 就能在當回合追趕。進入 R10 時即使還差一級，也會等到 Lv64 且五人存活才暫停。取消勾選 R10，暫停目標就回到 R7。

自適應依各首領的本機紀錄，決定差 1 級或 2 級時是否等待，不會降低目標或放寬存活條件。雅克的「第 8 回合結束需達 Lv60」可獨立開關；目標晚於 R8 且開啟此項時，R9 的傷害不能補算到 R8。

暫停後會核對選單和暫停前兩個影格的血條。「待確認」代表尚未證實達標；「手動接管」不代表遊戲已暫停，請先確認畫面。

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

1. **解壓後開啟。** 在 Windows 10/11 x64 下載 [v1.0.0 免安裝版](https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip)，將整個 ZIP 解壓到可寫入的新資料夾，再開啟 `SoulsAutoRunner.exe`。Python 3.13、OpenCV、NumPy、FFmpeg 和 ADB 均已內附，不必安裝或設定 PATH。
2. **選擇首領。** 在遊戲進入隊伍準備頁，先別開打。控制面板選相同首領。舊版的「紅色王 / Red Boss」就是 Adun。
3. **連接裝置。** 在「裝置」選 USB 手機或模擬器，按「重新整理」，選取目標後按「測試並儲存」。測試只讀取畫面，不會點擊。
4. **開始監控。** 核對等級門檻與站位，回「總覽」按「開始監控」。第一次使用請在旁確認辨識結果。要離開時，先在遊戲內暫停，再按「停止監控」。

<details>
<summary><strong>USB 手機與模擬器怎麼選？</strong></summary>

**Android USB 手機**：使用資料線，開啟 USB 偵錯並在手機上授權信任的電腦。保持 SOULS 在主螢幕直式全螢幕顯示。手機需支援 H.264 串流與 ADB 觸控；畫面測試通過不代表觸控權限已開放。 若 Windows 未辨識手機，可能仍需廠商的 USB 驅動程式。

**模擬器**：選擇本機裝置或輸入 ADB 連接埠。多開時請指定一台。佐爾坦與 Adun 請設為直式 720 × 1280；雅克使用直式 9:16，最低 540 × 960。

![裝置設定：切換模擬器與 USB 手機，範例序號 DEMO-USB](docs/images/usb-connection.png)

</details>

<details>
<summary><strong>從原始碼啟動與離線自測</strong></summary>

GitHub 自動產生的 Source code 壓縮檔不含 EXE 或內附工具。從原始碼執行才需要準備 Python 3.13 x64、FFmpeg 和 ADB（可使用模擬器附的 ADB）。在專案根目錄執行：

```powershell
py -3.13 -m pip install --target work/python_deps -r requirements.txt
powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File .\tools\Self-Test.ps1
.\MuMuAutoRunner-Settings.cmd
```

自測使用辨識範本與合成場景，不需要操作遊戲。公開回報問題前請遮蔽裝置序號和帳號，不要上傳整個 `work` 資料夾。

</details>

第三方工具與授權請見 [THIRD-PARTY.md](THIRD-PARTY.md)。

---

[版本紀錄](https://github.com/ainoqqaph/Souls_AutoBoss/releases) · [進階設定與指令](GUIDE.md) · [回報問題](https://github.com/ainoqqaph/Souls_AutoBoss/issues) · [著作權聲明](COPYRIGHT.txt)

非官方工具。Copyright (c) 2026 Elias. All rights reserved.
