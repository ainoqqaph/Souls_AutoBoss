<p align="center">
  <a href="README.md">繁體中文</a> &nbsp; · &nbsp; <strong>English</strong>
</p>

<p align="center">
  <img src="docs/images/three-bosses.png" width="100%" alt="Souls_AutoBoss: Zoltan, Adun and Zak">
</p>

<p align="center">
  <strong>SOULS boss battle assistant for Windows</strong><br>
  Track the current round, boss level and party health. Retry missed runs and pause the game when you reach your target.
</p>

<p align="center">
  <a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip"><strong>Download portable Windows ZIP</strong></a>
  &nbsp; · &nbsp; <a href="#quick-start">Quick start</a>
  &nbsp; · &nbsp; <a href="#zak-battle-demo">Battle demo</a>
  &nbsp; · &nbsp; <a href="#set-a-pause-target">Pause settings</a>
  &nbsp; · &nbsp; <a href="#screenshots">Screenshots</a>
</p>

## Boss profiles

| Boss | Default adaptive rounds | Default pause target |
| :--- | :--- | :--- |
| **Zoltan** · Tree | R4 Lv40, R7 Lv45 | **R10 Lv50**. Abala's revival and Idina's survival rules still apply. |
| **Adun** · Red Boss | R4 Lv51 | **R7 Lv60** with all five allies alive. |
| **Zak** · Void Beast | R11 Lv61, R13 Lv64 | **R14 Lv67** with a surviving ally. By default, Zak must also reach Lv60 by the end of R8. |

## Zak battle demo

This 20-second walkthrough shows how to monitor Zak, recognize a run that needs a retry, and read the pause target. The dashboard and captions are in English. The in-game interface is in Traditional Chinese.

<p align="center">
  <a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Demo-EN.mp4"><img src="docs/images/zak-demo-en.gif" width="800" alt="Zak at Lv59 in round 8: the monitor flags a revival risk in slot 2 and the game returns to the team screen"></a>
  <br><a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Demo-EN.mp4"><strong>Download the English demo (MP4, 20 seconds)</strong></a>
  <br><sub><a href="https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Demo.mp4">Bilingual version</a> · English starts at 00:20</sub>
</p>

| Time | What to look for |
| :--- | :--- |
| **00:00** | With SOULS on the team preparation screen, select **Start** in the dashboard. The monitor launches the fight when auto-start is enabled. |
| **00:04** | The dashboard shows the round, Zak's level, and each ally's estimated HP. |
| **00:08** | The **R8 end** rule requires Zak to reach **Lv60 before round 9**. |
| **00:12** | Slot 2 is down at Lv59. The monitor flags a revival risk and restarts the fight. |
| **00:16** | **LV Gates** shows the configured pause target: **round 14, Lv67, with at least one ally alive**. The demo shows the setting, not a run that reached it. |

## Set a pause target

In **LV Gates**, check the rounds you want and enter a positive minimum level for each. The highest numbered active round is marked **Pause**. Leave the field or press Enter to save. Review **Active rules** before starting.

For example, set Adun to R4 Lv51, R7 Lv60 and R10 Lv64. R4 and R7 now allow same-round catch-up. At R10 the runner waits for Lv64 and all five allies. It does not restart just because R10 began below Lv64. Uncheck R10 to move the target back to R7.

**Adaptive pace** uses local battle history to allow a one-level gap, or two when earlier runs support it. It never lowers the pause target or relaxes survival checks. Each boss has its own settings. Zak's **R8 end: LV60 required** is a separate switch. When enabled for a later target, damage dealt during R9 cannot rescue a missed R8.

After a pause, the runner checks the menu and compares health bars from two battle frames. **Review** means it could not confirm success. **Handover** does not guarantee that the game paused. Check the game before resuming.

## Screenshots

<p align="center">
  <a href="docs/images/zak-dashboard-en.png"><img src="docs/images/zak-monitor-en.png" width="560" alt="Zak monitor at round 11, level 62, with five estimated health bars"></a>
  <br><sub>Click the monitor to see the full dashboard. Sample data only. Health bars are visual estimates.</sub>
</p>

| Zoltan · Formation | Adun · LV Gates |
| :---: | :---: |
| [![Zoltan's formation and character slots](docs/images/zoltan-formation-en.png)](docs/images/zoltan-formation-en.png) | [![Adun's adaptive R4 and pause target R7](docs/images/adun-en.png)](docs/images/adun-en.png) |
| Match each slot to the lineup in your game. | Check the pause target and survival conditions. |

## Quick start

1. **Extract and launch.** On Windows 10/11 x64, extract the entire [v1.0.0 portable ZIP](https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-Windows-Portable.zip) into a new writable folder. Open `SoulsAutoRunner.exe` and choose **EN**. Python 3.13, OpenCV, NumPy, FFmpeg and ADB are bundled. No separate installation or PATH changes are required.
2. **Select the boss.** Open the correct team preparation screen in SOULS. Do not start the battle yet. Select the matching profile in the dashboard.
3. **Connect.** Under **Device**, choose **USB phone** or **Emulator**. Click **Refresh**, select one device, then click **Test & Save**. This checks the video feed without tapping the game.
4. **Start.** Review **LV Gates** and your lineup, then select **Dashboard → Start**. Watch the first run to check recognition. **Stop** ends monitoring, so pause the game yourself before stopping an active battle.

<details>
<summary><strong>USB phone or emulator?</strong></summary>

**Android phone:** Use a USB data cable, enable USB debugging and authorize only a trusted computer. Keep SOULS unlocked and in the foreground in portrait mode. The phone must support H.264 streaming and ADB touch input. A successful video check does not guarantee touch access. If Windows does not detect the phone, you may still need the manufacturer’s USB driver.

**Emulator:** Choose a local instance or enter its ADB port. Zoltan and Adun use 720 × 1280 portrait. Zak accepts 9:16 portrait at 540 × 960 or higher.

![USB device selection using the example serial DEMO-USB](docs/images/usb-connection-en.png)

</details>

<details>
<summary><strong>Run from source and test offline</strong></summary>

For updated source, use the [main branch](https://github.com/ainoqqaph/Souls_AutoBoss/tree/main). The original v1.0.0 tag is unchanged. GitHub's automatic source archives do not include the launcher or bundled tools. To run from source, provide Python 3.13 x64, FFmpeg and ADB (emulator-provided ADB also works), then run these commands from the project root:

```powershell
py -3.13 -m pip install --target work/python_deps -r requirements.txt
powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File .\tools\Self-Test.ps1
.\MuMuAutoRunner-Settings.cmd
```

The self-test uses local templates and synthetic scenes. Redact account and device identifiers before reporting issues. Never upload your entire `work` folder.

</details>

---

[Releases](https://github.com/ainoqqaph/Souls_AutoBoss/releases) · [Bilingual reference](GUIDE.md) · [Report an issue](https://github.com/ainoqqaph/Souls_AutoBoss/issues) · [Third-party licenses](THIRD-PARTY.md) · [Copyright](COPYRIGHT.txt)

Unofficial tool. Copyright (c) 2026 Elias. All rights reserved.
