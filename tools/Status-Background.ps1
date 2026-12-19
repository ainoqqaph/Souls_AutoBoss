. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"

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

function Get-VictoryInfoFromRunDir {
    param([string]$RunDir)

    $empty = [PSCustomObject]@{
        Screenshot = ""
        RawScreenshot = ""
        TopRightLvScreenshot = ""
        Meta = ""
        Lv = ""
        Round = ""
        CapturedAt = ""
    }

    if (-not $RunDir -or -not (Test-Path -LiteralPath $RunDir)) {
        return $empty
    }

    $candidateMeta = Join-Path $RunDir "victory.json"
    $displayScreenshot = Join-Path $RunDir "victory_with_lv.png"
    $topRightLvScreenshot = Join-Path $RunDir "victory_top_right_lv_clear.png"
    $candidateScreenshot = Join-Path $RunDir "victory.png"
    $screenshot = ""
    $rawScreenshot = ""
    $clearLvScreenshot = ""
    $meta = ""
    $lv = ""
    $round = ""
    $capturedAt = ""

    if (Test-Path -LiteralPath $candidateMeta) {
        try {
            $victory = Get-Content -LiteralPath $candidateMeta -Raw | ConvertFrom-Json
            $meta = $candidateMeta
            if ($victory.PSObject.Properties.Name -contains "display_screenshot") {
                $screenshot = [string]$victory.display_screenshot
            }
            if ($victory.PSObject.Properties.Name -contains "top_right_lv_screenshot") {
                $clearLvScreenshot = [string]$victory.top_right_lv_screenshot
            }
            if ($victory.PSObject.Properties.Name -contains "screenshot") {
                $rawScreenshot = [string]$victory.screenshot
                if (-not $screenshot) {
                    $screenshot = [string]$victory.screenshot
                }
            }
            if ($victory.PSObject.Properties.Name -contains "lv") {
                $lv = [string]$victory.lv
            }
            if ($victory.PSObject.Properties.Name -contains "last_round") {
                $round = [string]$victory.last_round
            }
            if ($victory.PSObject.Properties.Name -contains "captured_at") {
                $capturedAt = [string]$victory.captured_at
            }
        }
        catch {
            $meta = ""
        }
    }

    if ($screenshot -and -not (Test-Path -LiteralPath $screenshot)) {
        $screenshot = ""
    }
    if ($rawScreenshot -and -not (Test-Path -LiteralPath $rawScreenshot)) {
        $rawScreenshot = ""
    }
    if ($clearLvScreenshot -and -not (Test-Path -LiteralPath $clearLvScreenshot)) {
        $clearLvScreenshot = ""
    }
    if (-not $clearLvScreenshot -and (Test-Path -LiteralPath $topRightLvScreenshot)) {
        $clearLvScreenshot = $topRightLvScreenshot
    }
    if (-not $screenshot -and (Test-Path -LiteralPath $displayScreenshot)) {
        $screenshot = $displayScreenshot
    }
    if (-not $screenshot -and $rawScreenshot) {
        $screenshot = $rawScreenshot
    }
    if (-not $screenshot -and (Test-Path -LiteralPath $candidateScreenshot)) {
        $screenshot = $candidateScreenshot
    }
    if (-not $rawScreenshot -and (Test-Path -LiteralPath $candidateScreenshot)) {
        $rawScreenshot = $candidateScreenshot
    }
    $primaryScreenshot = $screenshot
    if ($clearLvScreenshot) {
        $primaryScreenshot = $clearLvScreenshot
    }

    [PSCustomObject]@{
        Screenshot = $primaryScreenshot
        RawScreenshot = $rawScreenshot
        TopRightLvScreenshot = $clearLvScreenshot
        Meta = $meta
        Lv = $lv
        Round = $round
        CapturedAt = $capturedAt
    }
}

$root = Get-PackageRoot
$statePath = Join-Path $root "work\mumu_background\background_state.json"
if (-not (Test-Path -LiteralPath $statePath)) {
    [PSCustomObject]@{
        status = "not_started"
        state = $statePath
    }
    exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
$runBoss = if ($state.PSObject.Properties["boss"]) { $state.boss } else { $script:rootBoss }
$runnerPid = if ($state.PSObject.Properties.Name -contains "pid") { [int]$state.pid } else { 0 }
$launcherPid = if ($state.PSObject.Properties.Name -contains "launcherPid") { [int]$state.launcherPid } else { 0 }
$consoleLog = if ($state.PSObject.Properties.Name -contains "consoleLog") { [string]$state.consoleLog } else { "" }
$exitCodePath = if ($state.PSObject.Properties.Name -contains "runDir") { Join-Path ([string]$state.runDir) "exit.code" } else { "" }
$exitCode = Read-OptionalIntFile $exitCodePath

$runnerAlive = Test-ProcessName $runnerPid "python"
$launcherAlive = Test-ProcessName $launcherPid "powershell"
if ($runnerAlive) {
    $status = "running"
} elseif ($launcherAlive) {
    $status = "launcher_only"
} elseif ($exitCodePath -and (Test-Path -LiteralPath $exitCodePath)) {
    $status = "exited"
} else {
    $status = "stopped"
}

$lastLogLine = ""
if ($consoleLog -and (Test-Path -LiteralPath $consoleLog)) {
    $lastLogLine = (Get-Content -LiteralPath $consoleLog -Tail 1 -ErrorAction SilentlyContinue)
}

$victoryScreenshot = ""
$victoryRawScreenshot = ""
$victoryTopRightLvScreenshot = ""
$victoryMeta = ""
$victoryLv = ""
$victoryRound = ""
$victoryCapturedAt = ""
if ($state.PSObject.Properties.Name -contains "runDir") {
    $victoryInfo = Get-VictoryInfoFromRunDir -RunDir ([string]$state.runDir)
    $victoryScreenshot = $victoryInfo.Screenshot
    $victoryRawScreenshot = $victoryInfo.RawScreenshot
    $victoryTopRightLvScreenshot = $victoryInfo.TopRightLvScreenshot
    $victoryMeta = $victoryInfo.Meta
    $victoryLv = $victoryInfo.Lv
    $victoryRound = $victoryInfo.Round
    $victoryCapturedAt = $victoryInfo.CapturedAt
}

@(
    "status : $status",
    "boss : $runBoss",
    "pid : $runnerPid",
    "launcherPid : $launcherPid",
    "runnerAlive : $runnerAlive",
    "launcherAlive : $launcherAlive",
    "exitCode : $exitCode",
    "runDir : $([string]$state.runDir)",
    "consoleLog : $consoleLog",
    "lastLogLine : $lastLogLine",
    "victoryScreenshot : $victoryScreenshot",
    "victoryRawScreenshot : $victoryRawScreenshot",
    "victoryTopRightLvScreenshot : $victoryTopRightLvScreenshot",
    "victoryMeta : $victoryMeta",
    "victoryLv : $victoryLv",
    "victoryRound : $victoryRound",
    "victoryCapturedAt : $victoryCapturedAt",
    "state : $statePath"
)
