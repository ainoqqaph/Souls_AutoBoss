param(
    [int]$CheckSeconds = 8,
    [switch]$DryRun,
    [switch]$JoinBattle,
    [string]$ExpectedKind,
    [string]$ExpectedSerial,
    [string]$ExpectedAdb,
    [ValidateSet("classic","red_boss","zak")][string]$BossProfile
)

. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"
if ($BossProfile) { $script:settingsBoss = $BossProfile }
Import-MuMuConfig
if ($ExpectedKind -and ($ExpectedKind -ne $DeviceKind -or $ExpectedSerial -cne $Serial -or $ExpectedAdb -ne $AdbPath)) {
    throw "Device selection changed. Reopen settings before starting."
}

function Test-ProcessName {
    param(
        [int]$ProcessId,
        [string]$Pattern
    )

    if ($ProcessId -le 0) {
        return $false
    }

    $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    return ($process -and $process.ProcessName -match $Pattern)
}

function Read-IntFile {
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return 0
    }

    $text = Get-Content -LiteralPath $Path -Raw -ErrorAction SilentlyContinue
    $value = 0
    if ([int]::TryParse(($text -as [string]).Trim(), [ref]$value)) {
        return $value
    }
    return 0
}

function Read-OptionalIntFile {
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return $null
    }

    $text = Get-Content -LiteralPath $Path -Raw -ErrorAction SilentlyContinue
    $value = 0
    if ([int]::TryParse(($text -as [string]).Trim(), [ref]$value)) {
        return $value
    }
    return $null
}

$root = Get-PackageRoot
$python = Resolve-PythonExe $PythonExe
$deps = Resolve-DependencyPath $ExternalDependencyPath
$adb = Resolve-AdbPath $AdbPath -Kind $DeviceKind
$rulesConfig = Ensure-RulesConfig
$formationConfig = Ensure-FormationConfig
if ($JoinBattle) {
    $profileConfig = Get-Content -LiteralPath $rulesConfig -Raw | ConvertFrom-Json
    if ($profileConfig.mode -ne "zak" -or $profileConfig.boss -ne "zak") {
        throw "JoinBattle requires the Zak profile"
    }
    $StartFromPrep = $false
    $ResumeMenu = $false
}

$stateRoot = Join-Path $root "work\mumu_background"
$statePath = Join-Path $stateRoot "background_state.json"
New-Item -ItemType Directory -Path $stateRoot -Force | Out-Null

if (-not $DryRun -and (Test-Path -LiteralPath $statePath)) {
    $existing = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    $existingPid = if ($existing.PSObject.Properties.Name -contains "pid") { [int]$existing.pid } else { 0 }
    $existingLauncherPid = if ($existing.PSObject.Properties.Name -contains "launcherPid") { [int]$existing.launcherPid } else { 0 }
    if ((Test-ProcessName $existingPid "python") -or (Test-ProcessName $existingLauncherPid "powershell")) {
        [PSCustomObject]@{
            status = "already_running"
            boss = if ($existing.PSObject.Properties["boss"]) { $existing.boss } else { $script:rootBoss }
            pid = $existingPid
            launcherPid = $existingLauncherPid
            runDir = [string]$existing.runDir
            state = $statePath
        }
        exit 0
    }
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ($DryRun) {
    $runDir = Join-Path $stateRoot "dryrun_$stamp"
} else {
    $runDir = Join-Path (Get-RunRoot) "background_$stamp"
}
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

$runner = Join-Path $root "outputs\mumu-rule-runner.py"
$consoleLog = Join-Path $runDir "console.out.log"
$exitCodePath = Join-Path $runDir "exit.code"
$launcherPidFile = Join-Path $runDir "launcher.pid"
$runnerPidFile = Join-Path $runDir "runner.pid"
$launcherScript = Join-Path $runDir "background-launcher.ps1"
$launchInfoPath = Join-Path $runDir "launch-info.json"

$runnerArgs = @(
    $runner,
    "--root", $root,
    "--run-dir", $runDir,
    "--adb", $adb,
    "--serial", $Serial,
    "--device-kind", $DeviceKind,
    "--max-samples", [string]$MaxSamples,
    "--max-restarts", [string]$MaxRestarts,
    "--capture-seconds", [string]$CaptureSeconds,
    "--capture-retries", [string]$CaptureRetries,
    "--max-consecutive-capture-failures", [string]$MaxConsecutiveCaptureFailures,
    "--analysis-fps", [string]$AnalysisFps,
    "--frame-mode", $FrameMode,
    "--capture-mode", $CaptureMode,
    "--sample-delay", [string]$SampleDelay,
    "--pause-restart-delay", [string]$PauseRestartDelay,
    "--restart-start-delay", [string]$RestartStartDelay,
    "--after-start-delay", [string]$AfterStartDelay,
    "--post-restart-settle-delay", [string]$PostRestartSettleDelay,
    "--rules-config", $rulesConfig,
    "--formation-config", $formationConfig,
    "--pid-file", $runnerPidFile
)

if ($CriticalFrameScan) { $runnerArgs += "--critical-frame-scan" }
if ($StartFromPrep) { $runnerArgs += "--start-from-prep" }
if ($ResumeMenu) { $runnerArgs += "--resume-menu" }
if ($StopAfterPost55Resolution) { $runnerArgs += "--stop-after-post55-resolution" }
if ($CleanupTempAfterSample) { $runnerArgs += "--cleanup-temp-after-sample" }
if ($KeepDecisionArtifacts) { $runnerArgs += "--keep-decision-artifacts" }
$runnerArgs += @("--start-retries", [string]$StartRetries)

[PSCustomObject]@{
    boss = $script:settingsBoss
    python = $python
    deviceKind = $DeviceKind
    dependencyPath = $deps
    runnerArgs = $runnerArgs
    consoleLog = $consoleLog
    exitCodePath = $exitCodePath
    launcherPidFile = $launcherPidFile
    runnerPidFile = $runnerPidFile
    runDir = $runDir
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $launchInfoPath -Encoding UTF8

@'
param(
    [Parameter(Mandatory = $true)]
    [string]$LaunchInfoPath
)

$ErrorActionPreference = "Stop"
$config = Get-Content -LiteralPath $LaunchInfoPath -Raw | ConvertFrom-Json
Set-Content -LiteralPath ([string]$config.launcherPidFile) -Value $PID -Encoding ASCII

if ([string]$config.dependencyPath) {
    $env:PYTHONPATH = "$($config.dependencyPath);$env:PYTHONPATH"
}
$env:PYTHONUNBUFFERED = "1"

$code = 1
try {
    $argsList = @($config.runnerArgs)
    & ([string]$config.python) -u @argsList *>&1 | Tee-Object -FilePath ([string]$config.consoleLog)
    $code = if ($null -eq $LASTEXITCODE) { 0 } else { $LASTEXITCODE }
}
catch {
    $_ | Out-String | Add-Content -LiteralPath ([string]$config.consoleLog)
    $code = 1
}
finally {
    Set-Content -LiteralPath ([string]$config.exitCodePath) -Value $code -Encoding ASCII
}

exit $code
'@ | Set-Content -LiteralPath $launcherScript -Encoding ASCII

if ($DryRun) {
    [PSCustomObject]@{
        status = "dry_run"
        runDir = $runDir
        launcher = $launcherScript
        launchInfo = $launchInfoPath
        launcherPidFile = $launcherPidFile
        runnerPidFile = $runnerPidFile
    }
    exit 0
}

$process = Start-Process -FilePath "powershell.exe" `
    -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ('"{0}"' -f $launcherScript), "-LaunchInfoPath", ('"{0}"' -f $launchInfoPath)) `
    -WorkingDirectory $root `
    -WindowStyle Hidden `
    -PassThru

$launcherPid = $process.Id
$runnerPid = 0
$deadline = (Get-Date).AddSeconds([Math]::Max(1, $CheckSeconds))
while ((Get-Date) -lt $deadline) {
    $fileLauncherPid = Read-IntFile $launcherPidFile
    if ($fileLauncherPid -gt 0) {
        $launcherPid = $fileLauncherPid
    }

    $runnerPid = Read-IntFile $runnerPidFile
    if ($runnerPid -gt 0) {
        Start-Sleep -Milliseconds 500
        break
    }

    if (-not (Get-Process -Id $launcherPid -ErrorAction SilentlyContinue)) {
        break
    }
    Start-Sleep -Milliseconds 250
}

$runnerAlive = Test-ProcessName $runnerPid "python"
$launcherAlive = Test-ProcessName $launcherPid "powershell"
$exitCode = Read-OptionalIntFile $exitCodePath

if ($runnerAlive) {
    $status = "started"
} elseif ($launcherAlive) {
    $status = "starting"
} elseif ($runnerPid -gt 0) {
    $status = "exited_early"
} else {
    $status = "failed_to_start"
}

$state = [PSCustomObject]@{
    status = $status
    boss = $script:settingsBoss
    deviceKind = $DeviceKind
    pid = $runnerPid
    launcherPid = $launcherPid
    runDir = $runDir
    consoleLog = $consoleLog
    exitCode = $exitCode
    launcher = $launcherScript
    launchInfo = $launchInfoPath
    launcherPidFile = $launcherPidFile
    runnerPidFile = $runnerPidFile
    state = $statePath
    startedAt = (Get-Date).ToString("o")
}
$state | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $statePath -Encoding UTF8

$state

if ($status -eq "failed_to_start" -or $status -eq "exited_early") {
    exit 1
}
