# Souls_AutoBoss · 進階手冊 / Reference

[回到首頁](README.md) · [English home](README.en.md) · [繁中操作手冊](AI-USER-GUIDE.md) · [Portable Windows ZIP](https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip)

## English quick start

On Windows 10/11 x64, extract the [portable ZIP](https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip) and open `SoulsAutoRunner.exe`. Python, OpenCV, NumPy, FFmpeg and ADB are bundled. Choose **EN** at the top right. Open the boss preparation screen in SOULS, then select the same boss in the dashboard.

Choose **Device → USB phone** or **Emulator**, refresh the list, select the correct device and click **Test & Save**. This checks the video feed without tapping the game. Review the thresholds and formation before choosing **Dashboard → Start**. Pause in the game before stopping the monitor.

![Adun: Lv51 at R4, Lv60 and five allies alive at R7](docs/images/adun-en.png)

## 下載與啟動

1. 從 [GitHub Releases](https://github.com/ainoqqaph/Souls_AutoBoss/releases/latest) 下載 `Souls_AutoBoss-Windows.zip`，解壓縮到新的可寫入資料夾。建議 Windows x64、Python 3.13 x64，電腦需能執行 `ffmpeg`，並備妥 Android ADB。
2. 執行 `SoulsAutoRunner.exe`。先在遊戲進入隊伍準備頁，於控制面板選擇相同首領，再到「裝置」測試並儲存。測試不會送出點擊。
3. 核對裝置與陣型後，才在「總覽」啟動監控。停止監控不等於暫停遊戲。首次使用請在旁確認辨識與操作正確。

從原始碼執行時，請在專案根目錄使用以下指令。GitHub 自動產生的 Source code 壓縮檔不含 EXE 和預裝套件。

```powershell
py -3.13 -m pip install --target work/python_deps -r requirements.txt
.\MuMuAutoRunner-Settings.cmd
```

離線自測：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\Self-Test.ps1`。公開版使用數字辨識範本與合成場景，不附上個人遊戲畫面、手機設定或戰鬥紀錄。請勿上傳自己的 `work` 資料夾。

公開可見不代表授予再散佈許可。使用前請閱讀 [著作權聲明](COPYRIGHT.txt)。

## 三首領 / Boss Profiles

上方按鈕切換「樹王 · 佐爾坦」「紅色王 · Adun」「虛空獸 · 雅克」。右側可切換繁中或 EN。
各首領的「等級門檻 → 自適應追趕」獨立儲存。輸入數字後按 Enter 或離開欄位。
目前執行中的首領不會跟著切換。詳細判斷與存檔位置見 [AI 使用者引導手冊](AI-USER-GUIDE.md)。

The last checked round with a positive LV is the pause target. All earlier
positive gates are eligible for local learning. Defaults:

- Tree / Zoltan: learns at R4 LV40 and R7 LV45. Pause at R10 LV50.
- Adun / Red Boss: learns at R4 LV51. Pause at R7 LV60 with all five allies alive.
- Zak: learns at R11 LV61 and R13 LV64. Pause at R14 LV67 with a surviving ally.
  The separate R8 end check is enabled by default when the target is later than R8.
- Each profile saves its own gates, formation and local learning. The original profile keeps the root files;
  the others use `work/boss-profiles/<key>/`. Selecting a profile does not switch the game.
- The tree and red emulator profiles use the original 720x1280 layout. USB phones use calibrated video.
  They reload gates on the next battle decision. Formation changes require a monitor restart.
  Eligible checkpoints can wait for a one-level deficit in the same round, or two with sufficient evidence.
  The final gate allows attacks in the target round, never a lower target or an extra round.
  Check pause-result.json for Zoltan or Adun. Only status=goal with paused=true is a verified success.
  A changed scene, uncertain HUD or missing HP evidence stops automation for manual review.

## Android USB 手機（三個首領共用）

1. 使用可傳資料的 USB 線接到 Windows。手機開啟開發人員選項中的 [USB 偵錯](https://developer.android.com/tools/adb?hl=zh-tw)，解鎖並只允許你信任的電腦。無需 Root 或無線偵錯。若看不到手機，檢查線材、[廠商 USB 驅動程式](https://developer.android.com/studio/run/oem-usb)和 [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) 的 adb.exe。
2. 讓 SOULS 在手機主螢幕直式全螢幕顯示。自行進入正確首領的隊伍準備頁，先不要開始戰鬥。控制面板選同一首領，再按「裝置 → USB 手機 → 重新整理」。先用自動偵測 ADB；必要時用「瀏覽」指定新版 adb.exe。
3. 對照型號和序號，從清單明確選一支手機，按「測試並儲存」。這一步只檢查連線、前景、畫面與串流，不點擊。無授權、離線、重複序號或缺少連線識別碼的裝置不能選取。辨識成功後核對準備頁、隊伍和首領，確認要開打才按「總覽 → 開始監控」。樹王和紅色王共用準備頁辨識，不會代選首領。
4. 手機選擇套用至三個首領，模擬器位址則按首領保留。切回「裝置 → 模擬器」後測試並儲存。每次只監控一台；換機請先於遊戲內暫停、再停止監控。停止監控不會替手機按暫停或重新開始。
5. 執行期間保持手機亮屏、解鎖、SOULS 在前景。以 ADB 連線識別碼固定目標，定期及點擊前核對裝置與視窗；失去連線或偵測到切出遊戲時停止，不會自動換機。重接後請重新檢查、測試再開始。影像直接來自 Android H.264 串流，非 Windows 桌面；原有辨識過程、戰鬥記錄與結果圖片仍可能存於本機 work 目錄。不要公開包含序號的紀錄。

條件：可用 USB ADB、H.264 screenrecord、允許 ADB 觸控、電腦可執行 FFmpeg 及 Python（OpenCV、NumPy）。遊戲視窗至少 540×960，直式高寬比 1.52 至 2.55。程式依可見視窗與上下邊界換算座標，也會測試置中的 9:16 畫面，不更改手機解析度。版面不明確、黑畫面或串流不穩時，先關閉分割視窗、浮窗或畫面縮放，再回準備頁測試。測試通過只表示能辨識當前畫面，不保證所有機型、觸控權限或特殊版面都相容。

裝置模式與選擇存於 `work/android-devices.json`。尚未設定時，雅克沿用 `work/emulator.json`（如有），否則使用 `config.ps1` 的本機模擬器設定。USB 學習紀錄帶 `-usb-序號` 後綴，與模擬器分開。

All three bosses support Device → USB phone → Refresh → select the authorized phone → Test & Save.
Open the correct boss preparation screen in portrait before testing. Start is a separate action.
USB requires a data cable, USB debugging, current Platform-Tools, H.264 video, ADB input and FFmpeg.
Use Device → Emulator to return to the saved local emulator. No automatic fallback between modes.

## Zak / 虛空獸雅克

雅克模式支援 Windows 本機的 Android 模擬器，不限 MuMu。需有 ADB、
Android `screenrecord --output-format=h264` 串流及電腦端 FFmpeg。
以直式 9:16 全螢幕執行 SOULS，最小 540x960，建議 720x1280 或 1080x1920。
其他比例、黑邊或遊戲 UI 被移動時，請先調整模擬器顯示設定再測試。

1. 進入虛空獸雅克的隊伍準備畫面，開啟控制面板的 Device → Emulator 分頁。
2. ADB executable 可保留 auto，也可以 Browse 選取 adb.exe、HD-Adb.exe
   或 nox_adb.exe。Refresh 只列出已連線的本機模擬器，不掃描連接埠。
3. 選擇裝置或輸入模擬器設定顯示的本機 ADB 埠號，例如 16384。
   也可輸入 127.0.0.1:埠號 或 emulator-5554。auto 僅在清單只有一台時有效。
4. 按 Test & Save，確認裝置、解析度及 zak_prep。此步不會點擊遊戲。
   測試失敗時不覆寫原設定。Revert 可還原選擇。
5. 回 Dashboard 按 Start。每次只控制一台，執行中更改設定不會切換目標。
   請先在遊戲暫停再停止舊監控，不要同時開兩套程式控制同一台。

模擬器設定與手機設定分開。相同埠號更換模擬器或相同手機換帳號時，不會自動區分學習紀錄。

Start with the dashboard. The active lineup occupies 1, 2, 3, 5, 7.
The runner uses the local video stream, not the Windows desktop. It does
not change heroes, buy entries, tap Quit, or confirm the result.

- Optional check (on by default for targets after R8): LV60 by the end of R8. Confirm the switch to R9 before
  checking the last stable R8 reading. R9 damage cannot rescue a miss.
  Neither learning nor pending revivals can waive this check.
  Default pace checks: R11 >= 61, R13 >= 64. If just one level short there,
  allow that round to finish. Bleed and wipe checks still take priority.
  New settings are read on the next attempt.
- Local learning: `adaptive_pace` in rules.json enables one extra level
  of catch-up at any earlier configured gate. It needs at least eight completed
  observations at that gate and two gains of at least two levels. Fast
  gains must account for 20% of the last 24 observations, or a trailing
  attempt must have reached within two levels of the goal in the target round. Three failed two-level trials
  in a row restore the original one-level allowance. This is a heuristic,
  not a prediction that a run will reach LV67.
  Only verified retries and goals update work/zak-pace-r8.json (other
  emulator addresses have a separate suffixed history). A gate needs
  readings on both adjacent rounds (only the next for R1); early stops at the gate do not count
  as missed gains. No training during dry runs, handovers or manual checks.
  Setting `adaptive_pace` to false restores fixed rules next attempt.
  The file is local to the running package. Changed formation settings
  or gates start with a clean history. No cloud service or API is used.
- Slot 2 can revive next turn. Require its healthy bar once during R11;
  it may fall again, and from R12 absence alone is not a restart.
  Slots 3 and 7 are vulnerable to bleed. At R14 the runner waits through
  a hidden slot 3 bar while slot 7 and another ally remain stable.
  During Death Dance, a tinted slot 7 HP strip needs both the skill icon
  and a bar of the expected size and position. The icon alone is not HP.
  At R8/R9 after reaching LV60, a sudden loss of slot 7 after three strong
  team readings can defer the slot 2 no-revive decision by up to eight
  frames. Slots 1, 3 and 5 must stay strong. No delay for bleed, wipe
  or the R8 level check. The log marks this short wait as `wait_slot7`.
  This does not delay a goal pause or the configured deadline. HP widths are visual estimates,
  not exact HP or evidence of a specific debuff. A wipe can still happen.
- Pause at the selected target (default R14 LV67+) and verify the menu HUD. Mark success only if at least
  one ally also had a substantial HP bar in both frames before pausing;
  otherwise keep the pause for review. Read only the current level
  at the top right, never the record. A later round is too late. At the retry limit
  or uncertain values, leave the battle paused for review when possible.
- Results: `work/mumu_runs/<run>/zak-result.json` and rule_run.jsonl.
  A handover is not a verified pause. A changed menu, changed HUD before
  a restart, or a confirmed round reset stops input. In Zak mode
  `--max-restarts -1` runs until the target, manual intervention or a
  safety stop. This is the dashboard default. Zero disables retries and
  positive numbers set exact limits. Continuous runs save images only
  for a verified pause at the end, not for every retry.
  Each verified preparation screen receives one Start tap (`start_sent`).
  The runner waits up to 20 seconds for battle without resending the tap.
  An intervening menu or a timeout stops input; check the last scene in
  zak-result.json before resuming.
  `tools\Start-Background.ps1 -JoinBattle` attaches to an active Zak
  battle without pressing Start or resuming a menu.
  Use --dry-run for observation without any input.
  Stop ends monitoring without resetting the game. Pause the game first
  if it is still in combat. Do not run multiple monitors on one device.
- One-line local report: `python outputs/mumu-run-summary.py LOG --zak-brief`.
  Append `--resume-log NEXT_LOG` in order only for sessions that resume
  the previous attempt. Pace and risk count triggers, not confirmed losses.

The legacy rules and screenshot behavior below describe the other profiles.

Copyright (c) 2026 Elias. All rights reserved.
Author: Elias

Unauthorized distribution is prohibited.
Do not distribute, repost, resell, repackage, upload, or provide this software
to any third party without explicit permission from Elias.

未經 Elias 明確同意，不得散佈、轉載、轉售、重新打包、上傳，或提供第三方使用。

以下說明為舊模式的 MuMu 設定。雅克模式請使用上方的 Device → Emulator 分頁說明。

建議模擬器顯示設定：720 x 1280 直式。手機型號名稱通常不影響；真正會影響的是解析度、畫面比例、DPI/縮放、是否有黑邊或遊戲畫面位置偏移。本工具的按鈕點擊座標與角色/血條偵測框目前是依 720 x 1280 直式畫面校準。如果改成 1080 x 1920、橫式、不同縮放比例，可能會點不到開始/重新開始，或判斷不到角色位置，需要重新校準座標與偵測框。

Double-click `SoulsAutoRunner.exe` to open the control window directly.
Double-click `MuMuAutoRunner.cmd` for the run/stop console menu.
Double-click `MuMuAutoRunner-Settings.cmd` to open the same dashboard from the source folder.
If another AI assistant needs to guide a user through setup, give it `AI-USER-GUIDE.md`.

## Portable EXE control window

- Dashboard tab: start background monitor, check status, stop monitor, show latest summary, open latest run folder, run self test, toggle prep-screen auto start, and preview the latest victory/result screenshot. Status is shown as a clean summary instead of raw PowerShell fields.
- LV Gates tab: check the rounds you want to enable, fill the minimum LV number, and set Abala/Idina death-before LV thresholds.
- Formation tab: fill Zenon/Dex/Idina/LuLu/Abala with grid numbers 1-8, then save. The right side shows a hex-style position map: 4 and 5 sit between 1/2 and 2/3, and the pet-only P slot is offset to the left.
- Pressing Start saves the current LV/formation settings first, starts the monitor in the background, and keeps the window open so Stop remains available.

## Console menu

1. Start background monitor: starts the long-run monitor and returns to the menu so you can stop it later.
2. Background status: checks the recorded runner pid and launcher pid.
3. Stop background monitor: stops the background runner and launcher. USB mode sends no post-stop input.
4. Latest summary: summarizes the latest run log. Battle max LV/round excludes prep/menu OCR, and death-like restarts are counted separately from LV gate restarts.
5. Open latest run folder: opens the newest run folder.
6. Self test: checks Python, OpenCV/numpy, syntax, and rule tests.
7. Open settings window: edit LV gates with checkboxes/number inputs and edit formation with character grid number inputs.
8. Configure LV gates: add, update, delete, or reset the round/LV restart thresholds and Abala/Idina death-before LV thresholds in `rules.json` using text prompts.
9. Configure formation: map A/B/C/D/E to battle slots in `formation.json` using text prompts.
10. Start foreground monitor: runs the monitor in the current console. Use Ctrl+C or another console to stop it.
11. Stop foreground monitor: stops the foreground runner recorded in the PID file.

## Tree profile rules

- Before the Abala death-before LV threshold, restart immediately if the green treant dies. Default threshold is LV55.
- From round 8 onward before the Abala death-before LV threshold, clearly weak green treant core/HP evidence is treated as death. Borderline HP color during large green skill animation is kept alive to avoid false restarts.
- Before the Idina death-before LV threshold, restart immediately if Idina dies. Default threshold is LV60. Before round 8, strong HP color keeps her alive even if body/pale pixels are weak. From round 8 onward, if she has no HP-bar evidence and very low HP color, treat her as dead even if pale/body pixels remain.
- If the white icegirl is actively casting with a strong blue skill overlay, keep her alive even when the red/yellow HP bar is temporarily obscured.
- Before round 10, if ally A, B, or D dies, restart immediately.
- On round 1, do not let a low center-body score alone restart the run when ally HP and slot evidence still show A/B/D alive.
- If the center ally has strong HP/slot evidence, one weak or borderline body frame alone does not restart the run.
- LV gates plus Abala/Idina death-before LV thresholds are configurable in `rules.json`, `MuMuAutoRunner-Settings.cmd`, or menu option 8. Defaults are:
  - R4 LV40 and R7 LV45 (same-round adaptive allowance when enabled).
  - R10 LV50 (pause once reached during R10).
  - Abala death before LV55 restarts immediately; at or after LV55 the revive-wait rule starts.
  - Idina death before LV60 restarts immediately.
- Formation is configurable in `formation.json`, `MuMuAutoRunner-Settings.cmd`, or menu option 9. Default is `Zenon=5, Dex=2, Idina=3, LuLu=1, Abala=7`, using current grid positions `1,2,3,5,7`:
  - Grid order excludes the pet-only slot:
    `1 2 3` / `P 4 5` / `6 7 8`
  - Top row: LuLu = left, Dex = center, Idina = right.
  - Middle/bottom slots: Zenon = grid5, Abala = grid7/bottom.
  - Idina keeps the icegirl death rule, Abala keeps the green treant revive rule, and Zenon/Dex/LuLu keep the pre-threshold ally-death rule even after their slots change.
- Round OCR has templates for rounds 1 through 15. If OCR still drops from round 5+ back to 1/3 for several samples, infer round 7 for the LV50 gate instead of skipping it.
- At or after the Abala revive LV threshold, the first green treant death waits until the next round and requires one revive. Once that revive has happened, later green treant deaths do not restart the run if no further revive occurs.
- At or after the Abala revive LV threshold, other ally deaths do not restart the run.
- A round reset after post-threshold treant death is not counted as revive.
- When the real victory screen is detected, the runner saves raw `victory.png`, labeled `victory_with_lv.png`, no-yellow top-right game-LV crop `victory_top_right_lv_clear.png`, and `victory.json` in the active run folder, then stops without tapping the confirm button. The top-right crop uses the last saved battle frame when available so the victory light does not cover the LV; otherwise it falls back to a grayscale no-yellow crop from the result frame. If the short victory screen is missed but the later reward/result/no-resource screen is reached after battle progress was recorded, that final frame is saved with the last recorded LV shown at the top. The Dashboard refreshes automatically and shows the clear top-right game-LV crop when available, plus final LV/last round.
- Continuous stream mode is enabled by default: the runner reads the live ADB video stream through ffmpeg and analyzes the latest frame from each batch.
- Temp cleanup is enabled by default: normal samples remove their `.h264`, `.png`, extracted frames, and probe folders after the decision is logged. Restart/menu/wait decisions keep their frame and probe artifacts for inspection.
- If the scene stays `unknown`, the runner records an `unknown_scene_streak` count and keeps diagnostic artifacts at streak 10, then every 30 samples after that.
- Capture retry is enabled by default: a bad `.h264` or empty ffmpeg output is retried up to 3 times, then skipped instead of stopping the run.

## Notes

- Use a local Android emulator or a USB phone with compatible ADB, FFmpeg and Python.
- Recommended MuMu display setting is 720 x 1280 portrait. Keep the game full-screen inside the emulator with no black bars or shifted UI. Different phone models are usually fine if the resolution and layout stay the same.
- Package paths with spaces or Chinese characters are supported by the EXE, settings window, LV/round template readers, and vision probe image I/O.
- `config.ps1` defaults to `auto` for Python, dependency path and ADB path.
- The portable release includes CPython 3.13 x64, OpenCV, NumPy, FFmpeg and ADB. For source checkouts, provide Python, FFmpeg and ADB and install `requirements.txt` as above.
- Dependency auto-detect uses the included `work\python_deps` folder first. If you want to use a different dependency folder, set `$ExternalDependencyPath` in `config.ps1`.
- ADB auto-detect checks package-local `adb\adb.exe`, PATH, and common MuMu/Netease install folders. If MuMu is installed in a custom folder, set `$AdbPath` in `config.ps1`.
- The default serial is `127.0.0.1:5555`. Automatic selection requires one online local emulator and does not fall back to USB.
- Vision templates are included under `work\mumu_vision_probe`.
- Logs are saved under `work\mumu_runs`.
- Tree and red profiles use the selected profile’s `rules.json` on the next battle decision. Zak reloads on the next attempt.
- Formation settings are saved in `formation.json`. In the settings window, fill Zenon/Dex/Idina/LuLu/Abala with grid numbers 1-8; in the console menu, layout text such as `DBC/A/E` or `ABC/DE` is still supported internally. Restart the monitor after changing formation.
- To switch back to recorded-batch capture, set `$CaptureMode = "exec-out"` in `config.ps1`.
- To keep every per-sample debug file, set `$CleanupTempAfterSample = $false` in `config.ps1`. To clean every sample including restart/menu/wait decisions, set `$KeepDecisionArtifacts = $false`.
- To change capture fault tolerance, edit `$CaptureRetries` and `$MaxConsecutiveCaptureFailures` in `config.ps1`.
- To change restart click speed, edit `$PauseRestartDelay`, `$RestartStartDelay`, and `$AfterStartDelay` in `config.ps1`. Prep-screen start taps still wait at least 3 seconds before the next detection pass so the battle transition can finish.
- `$StartFromPrep = $true` allows target runs to auto-start from the prep screen. Dashboard also exposes this as a checkbox.
- On emulators only, `$PrepareOnStop = $true` makes Stop and closing the settings window stop the runner, then press pause/restart, victory confirm, reward continue, or close ranking only when needed to leave the game on the prep screen. It never taps Start Battle during this stop cleanup.
- Keep the console window open while monitoring. Use Ctrl+C or menu option 4 to stop.
- For long unattended runs, use menu option 1. The run folder will contain `launcher.pid`, `runner.pid`, `console.out.log`, `launch-info.json`, and `exit.code`.
- If option 1 returns `failed_to_start` or `exited_early`, open `console.out.log` and `startup_trace.log` in that run folder first.
