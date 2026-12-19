param(
    [int]$MaxSamples = -1,
    [switch]$DryRun,
    [switch]$NoStartFromPrep
)

. "$PSScriptRoot\Common.ps1"
$ErrorActionPreference = "Stop"
Import-MuMuConfig

if ($PSBoundParameters.ContainsKey("MaxSamples")) {
    $MaxSamples = [int]$PSBoundParameters["MaxSamples"]
}
if ($NoStartFromPrep) {
    $StartFromPrep = $false
}

$root = Get-PackageRoot
$python = Resolve-PythonExe $PythonExe
$deps = Resolve-DependencyPath $ExternalDependencyPath
$adb = Resolve-AdbPath $AdbPath -Kind $DeviceKind
$rulesConfig = Ensure-RulesConfig
$formationConfig = Ensure-FormationConfig
Set-MuMuPythonPath $deps
$env:PYTHONUNBUFFERED = "1"

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$runDir = Join-Path (Get-RunRoot) "run_$stamp"
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

$runner = Join-Path $root "outputs\mumu-rule-runner.py"
$pidFile = Join-Path $runDir "runner.pid"
$combinedLog = Join-Path $runDir "console.log"
$psLog = Join-Path $runDir "powershell.log"

try {
    Start-Transcript -Path $psLog -Append | Out-Null
}
catch {
    Write-Host "Could not start transcript: $($_.Exception.Message)"
}

$argsList = @(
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
    "--pid-file", $pidFile
)

if ($CriticalFrameScan) { $argsList += "--critical-frame-scan" }
if ($DryRun) { $argsList += "--dry-run" }
if ($StartFromPrep) { $argsList += "--start-from-prep" }
if ($ResumeMenu) { $argsList += "--resume-menu" }
if ($StopAfterPost55Resolution) { $argsList += "--stop-after-post55-resolution" }
if ($CleanupTempAfterSample) { $argsList += "--cleanup-temp-after-sample" }
if ($KeepDecisionArtifacts) { $argsList += "--keep-decision-artifacts" }
$argsList += @("--start-retries", [string]$StartRetries)

Write-Host "Package: $root"
Write-Host "Run dir: $runDir"
Write-Host "Python: $python"
if ($deps) { Write-Host "Dependency path: $deps" } else { Write-Host "Dependency path: system Python only" }
Write-Host "ADB: $adb"
Write-Host "Serial: $Serial"
Write-Host "Frame mode: $FrameMode"
Write-Host "Critical frame scan: $CriticalFrameScan"
Write-Host "Rules config: $rulesConfig"
Write-Host "Formation config: $formationConfig"
Write-Host "Capture retries: $CaptureRetries"
Write-Host "Max consecutive capture failures: $MaxConsecutiveCaptureFailures"
Write-Host "Cleanup temp after sample: $CleanupTempAfterSample"
Write-Host "Keep decision artifacts: $KeepDecisionArtifacts"
Write-Host "Restart click delays: pause->restart=$PauseRestartDelay restart->start=$RestartStartDelay after-start=$AfterStartDelay post-restart-settle=$PostRestartSettleDelay"
Write-Host ""
Write-Host "Device mode: $DeviceKind"
Write-Host "Press Ctrl+C to stop."
Write-Host ""

try {
    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $python -u @argsList *>&1 | Tee-Object -FilePath $combinedLog
    }
    finally {
        $ErrorActionPreference = $oldPreference
    }
    $runnerExitCode = $LASTEXITCODE
    if ($null -ne $runnerExitCode -and $runnerExitCode -ne 0) {
        throw "Python runner exited with code $runnerExitCode. See $combinedLog"
    }

    $summary = Join-Path $root "outputs\mumu-run-summary.py"
    $log = Join-Path $runDir "rule_run.jsonl"
    if (Test-Path -LiteralPath $log) {
        Write-Host ""
        Write-Host "Summary:"
        & $python $summary $log
    }
}
finally {
    try {
        Stop-Transcript | Out-Null
    }
    catch {
    }
}
