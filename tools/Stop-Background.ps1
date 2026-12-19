. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"
Import-MuMuConfig

function Invoke-PrepareStopScreen {
    if (-not $PrepareOnStop) {
        return [pscustomobject]@{
            status = "skipped"
            prepareAction = "disabled"
            beforeScene = ""
            verifyScene = ""
        }
    }

    try {
        $prepareScript = Join-Path $PSScriptRoot "Prepare-StopScreen.ps1"
        return (& $prepareScript)
    }
    catch {
        return [pscustomobject]@{
            status = "failed"
            prepareAction = "error"
            beforeScene = ""
            verifyScene = ""
            error = $_.Exception.Message
        }
    }
}

function Stop-IfAlive {
    param([int]$ProcessId)

    if ($ProcessId -le 0) {
        return $false
    }
    $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $process) {
        return $false
    }
    Stop-Process -Id $ProcessId -Force
    return $true
}

function Get-ProcessCommandLine {
    param([int]$ProcessId)

    if ($ProcessId -le 0) {
        return ""
    }

    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if (-not $processInfo) {
        return ""
    }
    return [string]$processInfo.CommandLine
}

function Test-ManagedRootProcess {
    param(
        [int]$ProcessId,
        [object]$State,
        [string]$Role
    )

    $commandLine = Get-ProcessCommandLine $ProcessId
    if ([string]::IsNullOrWhiteSpace($commandLine)) {
        return $false
    }

    $runDir = if ($State.PSObject.Properties.Name -contains "runDir") { [string]$State.runDir } else { "" }
    $launcher = if ($State.PSObject.Properties.Name -contains "launcher") { [string]$State.launcher } else { "" }

    if ($Role -eq "runner") {
        return $commandLine.Contains("mumu-rule-runner.py") -and ($runDir -eq "" -or $commandLine.Contains($runDir))
    }
    if ($Role -eq "launcher") {
        return (
            $commandLine.Contains("background-launcher.ps1") -or
            ($launcher -ne "" -and $commandLine.Contains($launcher))
        ) -and ($runDir -eq "" -or $commandLine.Contains($runDir))
    }
    return $false
}

function Get-ChildProcessIds {
    param([int]$ParentProcessId)

    if ($ParentProcessId -le 0) {
        return @()
    }

    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$ParentProcessId" -ErrorAction SilentlyContinue
    $ids = @()
    foreach ($child in $children) {
        $childId = [int]$child.ProcessId
        $ids += $childId
        $ids += Get-ChildProcessIds $childId
    }
    return $ids
}

function Stop-ProcessTree {
    param([int]$ProcessId)

    if ($ProcessId -le 0) {
        return $false
    }

    $stopped = $false
    $childIds = @(Get-ChildProcessIds $ProcessId) | Select-Object -Unique
    foreach ($childId in ($childIds | Sort-Object -Descending)) {
        if (Stop-IfAlive $childId) {
            $stopped = $true
        }
    }
    if (Stop-IfAlive $ProcessId) {
        $stopped = $true
    }
    return $stopped
}

$root = Get-PackageRoot
$statePath = Join-Path $root "work\mumu_background\background_state.json"
if (-not (Test-Path -LiteralPath $statePath)) {
    $prepare = Invoke-PrepareStopScreen
    [PSCustomObject]@{
        status = "not_started"
        prepareStatus = [string]$prepare.status
        prepareAction = [string]$prepare.prepareAction
        prepareBeforeScene = [string]$prepare.beforeScene
        prepareVerifyScene = [string]$prepare.verifyScene
        state = $statePath
    }
    exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
# A USB run must never trigger post-stop actions, even after switching profiles.
if ($state.PSObject.Properties["deviceKind"] -and $state.deviceKind -eq "usb") { $PrepareOnStop = $false }
$runnerPid = if ($state.PSObject.Properties.Name -contains "pid") { [int]$state.pid } else { 0 }
$launcherPid = if ($state.PSObject.Properties.Name -contains "launcherPid") { [int]$state.launcherPid } else { 0 }
$stateStatus = if ($state.PSObject.Properties.Name -contains "status") { [string]$state.status } else { "" }

$shouldStopProcesses = $stateStatus -notin @("stopped", "not_running", "exited")
$runnerPidValid = $shouldStopProcesses -and (Test-ManagedRootProcess -ProcessId $runnerPid -State $state -Role "runner")
$launcherPidValid = $shouldStopProcesses -and (Test-ManagedRootProcess -ProcessId $launcherPid -State $state -Role "launcher")

$stoppedRunner = if ($runnerPidValid) { Stop-ProcessTree $runnerPid } else { $false }
$stoppedLauncher = if ($launcherPidValid) { Stop-ProcessTree $launcherPid } else { $false }
$status = if ($stoppedRunner -or $stoppedLauncher) { "stopped" } else { "not_running" }
$prepare = Invoke-PrepareStopScreen

if ($state.PSObject.Properties.Name -contains "status") {
    $state.status = $status
} else {
    $state | Add-Member -NotePropertyName "status" -NotePropertyValue $status
}
if ($state.PSObject.Properties.Name -contains "stoppedAt") {
    $state.stoppedAt = (Get-Date).ToString("o")
} else {
    $state | Add-Member -NotePropertyName "stoppedAt" -NotePropertyValue (Get-Date).ToString("o")
}
$state | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $statePath -Encoding UTF8

[PSCustomObject]@{
    status = $status
    pid = $runnerPid
    launcherPid = $launcherPid
    stoppedRunner = $stoppedRunner
    stoppedLauncher = $stoppedLauncher
    runnerPidValid = $runnerPidValid
    launcherPidValid = $launcherPidValid
    prepareStatus = [string]$prepare.status
    prepareAction = [string]$prepare.prepareAction
    prepareBeforeScene = [string]$prepare.beforeScene
    prepareVerifyScene = [string]$prepare.verifyScene
    runDir = [string]$state.runDir
    state = $statePath
}
