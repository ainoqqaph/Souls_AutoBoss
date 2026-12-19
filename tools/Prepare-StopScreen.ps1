. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"
Import-MuMuConfig
if ($DeviceKind -eq "usb") {
    return [pscustomobject]@{status="skipped"; prepareAction="usb_no_input"; beforeScene=""; verifyScene=""}
}

function Resolve-OnlineSerial {
    param(
        [string]$Adb,
        [string]$ConfiguredSerial
    )

    if (-not (Test-AutoConfigValue $ConfiguredSerial)) {
        $ConfiguredSerial = ConvertTo-EmulatorTarget $ConfiguredSerial
        if ($ConfiguredSerial -match ":") {
            & $Adb connect $ConfiguredSerial *> $null
        }
        return $ConfiguredSerial
    }

    & $Adb connect "127.0.0.1:5555" *> $null
    $lines = & $Adb devices
    $online = @()
    foreach ($line in $lines) {
        if ($line -match "^\s*((?:(?:127\.0\.0\.1|localhost):|emulator-)\d+)\s+device\s*$") {
            $online += $matches[1]
        }
    }
    $preferred = @($online | Where-Object { $_ -eq "127.0.0.1:5555" } | Select-Object -First 1)
    if ($preferred) {
        return [string]$preferred[0]
    }
    if ($online.Count -ne 1) { throw "Select an online emulator first." }
    return [string]$online[0]
}

function Read-CurrentScene {
    param(
        [string]$Root,
        [string]$Python,
        [string]$Adb,
        [string]$Serial,
        [string]$DependencyPath
    )

    Set-MuMuPythonPath $DependencyPath
    $runDir = Join-Path (Get-RunRoot) ("prepare_stop_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
    New-Item -ItemType Directory -Path $runDir -Force | Out-Null
    $runner = Join-Path $Root "outputs\mumu-rule-runner.py"
    $rulesConfig = Ensure-RulesConfig
    $formationConfig = Ensure-FormationConfig

    & $Python -u $runner `
        --root $Root `
        --run-dir $runDir `
        --adb $Adb `
        --serial $Serial `
        --max-samples 1 `
        --max-restarts 0 `
        --capture-seconds 1 `
        --capture-retries 3 `
        --max-consecutive-capture-failures 3 `
        --analysis-fps 3 `
        --frame-mode latest `
        --capture-mode stream `
        --sample-delay 0 `
        --rules-config $rulesConfig `
        --formation-config $formationConfig `
        --dry-run `
        --resume-menu `
        --keep-decision-artifacts *> $null

    $exitCode = if ($null -eq $LASTEXITCODE) { 0 } else { [int]$LASTEXITCODE }
    if ($exitCode -ne 0) {
        throw "scene probe failed with code $exitCode"
    }

    $logPath = Join-Path $runDir "rule_run.jsonl"
    if (-not (Test-Path -LiteralPath $logPath)) {
        throw "scene probe log was not written: $logPath"
    }
    $lastLine = Get-Content -LiteralPath $logPath -Tail 1
    $record = $lastLine | ConvertFrom-Json
    return [pscustomobject]@{
        scene = [string]$record.scene
        action = if ($record.PSObject.Properties.Name -contains "action") { [string]$record.action } else { "" }
        runDir = $runDir
    }
}

function Invoke-AdbTap {
    param(
        [string]$Adb,
        [string]$Serial,
        [int]$X,
        [int]$Y
    )

    & $Adb -s $Serial shell input tap $X $Y *> $null
    $exitCode = if ($null -eq $LASTEXITCODE) { 0 } else { [int]$LASTEXITCODE }
    if ($exitCode -ne 0) {
        throw "ADB tap failed at ($X,$Y) using $Serial"
    }
}

$root = Get-PackageRoot
$python = Resolve-PythonExe $PythonExe
$deps = Resolve-DependencyPath $ExternalDependencyPath
$adb = Resolve-AdbPath $AdbPath
$serialValue = Resolve-OnlineSerial -Adb $adb -ConfiguredSerial $Serial

$before = $null
$prepareActions = New-Object System.Collections.Generic.List[string]
$verifyScene = ""
$verifyRunDir = ""
$lastScene = ""
$lastRunDir = ""

:prepareLoop for ($step = 0; $step -lt 5; $step++) {
    $current = Read-CurrentScene -Root $root -Python $python -Adb $adb -Serial $serialValue -DependencyPath $deps
    if ($null -eq $before) {
        $before = $current
    }
    $lastScene = $current.scene
    $lastRunDir = $current.runDir

    if ($current.scene -eq "prep") {
        if ($prepareActions.Count -eq 0) {
            $prepareActions.Add("already_prep")
        }
        $verifyScene = "prep"
        $verifyRunDir = $current.runDir
        break prepareLoop
    }
    elseif ($current.scene -eq "battle") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 640 -Y 1215
        Start-Sleep -Milliseconds 400
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 360 -Y 592
        Start-Sleep -Seconds 2
        $prepareActions.Add("pause_restart_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "pause_or_menu") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 360 -Y 592
        Start-Sleep -Seconds 2
        $prepareActions.Add("restart_from_menu_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "exploring") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 360 -Y 1175
        Start-Sleep -Seconds 2
        $prepareActions.Add("stop_exploring_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "ranking") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 655 -Y 120
        Start-Sleep -Seconds 2
        $prepareActions.Add("ranking_close_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "victory") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 360 -Y 1095
        Start-Sleep -Seconds 2
        $prepareActions.Add("victory_confirm_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "reward") {
        Invoke-AdbTap -Adb $adb -Serial $serialValue -X 360 -Y 940
        Start-Sleep -Seconds 2
        $prepareActions.Add("reward_continue_to_prep")
        continue prepareLoop
    }
    elseif ($current.scene -eq "no_resource") {
        $prepareActions.Add("no_resource_left_untouched")
        $verifyScene = $current.scene
        $verifyRunDir = $current.runDir
        break prepareLoop
    }
    else {
        $prepareActions.Add("unknown_left_untouched")
        $verifyScene = $current.scene
        $verifyRunDir = $current.runDir
        break prepareLoop
    }
}

if ($prepareActions.Count -eq 0) {
    $prepareActions.Add("max_steps_reached")
    $verifyScene = $lastScene
    $verifyRunDir = $lastRunDir
}
elseif ([string]::IsNullOrWhiteSpace($verifyScene)) {
    $prepareActions.Add("max_steps_reached")
    $verifyScene = $lastScene
    $verifyRunDir = $lastRunDir
}

$prepareAction = ($prepareActions.ToArray() -join "+")

[pscustomobject]@{
    status = "prepared"
    serial = $serialValue
    beforeScene = $before.scene
    prepareAction = $prepareAction
    verifyScene = $verifyScene
    probeRunDir = $before.runDir
    verifyRunDir = $verifyRunDir
}
