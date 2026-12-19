param(
    [string]$Action = ""
)

$ErrorActionPreference = "Stop"

function Invoke-Tool {
    param([string]$Name)
    & (Join-Path $PSScriptRoot $Name)
}

function Invoke-MenuTool {
    param(
        [string]$Name,
        [bool]$PauseAfter = $true
    )

    try {
        Invoke-Tool $Name
        $exitCode = $LASTEXITCODE
        if ($null -ne $exitCode -and $exitCode -ne 0) {
            throw "$Name exited with code $exitCode"
        }
    }
    catch {
        Write-Host ""
        Write-Host "ERROR: $($_.Exception.Message)"
    }

    if ($PauseAfter) {
        Write-Host ""
        Read-Host "Press Enter to continue"
    }
}

switch ($Action.ToLowerInvariant()) {
    "start" { Invoke-Tool "Start-Monitor.ps1"; exit $LASTEXITCODE }
    "start-bg" { Invoke-Tool "Start-Background.ps1"; exit $LASTEXITCODE }
    "status-bg" { Invoke-Tool "Status-Background.ps1"; exit $LASTEXITCODE }
    "stop-bg" { Invoke-Tool "Stop-Background.ps1"; exit $LASTEXITCODE }
    "test" { Invoke-Tool "Self-Test.ps1"; exit $LASTEXITCODE }
    "summary" { Invoke-Tool "Show-LatestSummary.ps1"; exit $LASTEXITCODE }
    "stop" { Invoke-Tool "Stop-Monitor.ps1"; exit $LASTEXITCODE }
    "open" { Invoke-Tool "Open-LatestRun.ps1"; exit $LASTEXITCODE }
    "rules" { Invoke-Tool "Configure-Rules.ps1"; exit $LASTEXITCODE }
    "formation" { Invoke-Tool "Configure-Formation.ps1"; exit $LASTEXITCODE }
    "settings" { Invoke-Tool "MuMuAutoRunner-Settings.ps1"; exit $LASTEXITCODE }
}

$producerNoticeText = "$([char]0x88FD)$([char]0x4F5C)$([char]0x8005):Elias"
$redistributionNoticeText = "$([char]0x672A)$([char]0x7D93)$([char]0x540C)$([char]0x610F)$([char]0xFF0C)$([char]0x8ACB)$([char]0x52FF)$([char]0x8F49)$([char]0x8F09)"

while ($true) {
    Write-Host ""
    Write-Host "SoulsAutoRunner"
    Write-Host $producerNoticeText
    Write-Host $redistributionNoticeText
    Write-Host "1. Start background monitor"
    Write-Host "2. Background status"
    Write-Host "3. Stop background monitor"
    Write-Host "4. Latest summary"
    Write-Host "5. Open latest run folder"
    Write-Host "6. Self test"
    Write-Host "7. Open settings window"
    Write-Host "8. Configure LV gates"
    Write-Host "9. Configure formation"
    Write-Host "10. Start foreground monitor"
    Write-Host "11. Stop foreground monitor"
    Write-Host "0. Exit"
    $choice = Read-Host "Select"

    switch ($choice) {
        "1" { Invoke-MenuTool "Start-Background.ps1" }
        "2" { Invoke-MenuTool "Status-Background.ps1" }
        "3" { Invoke-MenuTool "Stop-Background.ps1" }
        "4" { Invoke-MenuTool "Show-LatestSummary.ps1" }
        "5" { Invoke-MenuTool "Open-LatestRun.ps1" }
        "6" { Invoke-MenuTool "Self-Test.ps1" }
        "7" { Invoke-MenuTool "MuMuAutoRunner-Settings.ps1" -PauseAfter $false }
        "8" { Invoke-MenuTool "Configure-Rules.ps1" }
        "9" { Invoke-MenuTool "Configure-Formation.ps1" }
        "10" { Invoke-MenuTool "Start-Monitor.ps1" }
        "11" { Invoke-MenuTool "Stop-Monitor.ps1" }
        "0" { break }
        default { Write-Host "Unknown option: $choice" }
    }
}
