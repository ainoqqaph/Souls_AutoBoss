. "$PSScriptRoot\Common.ps1"
Import-MuMuConfig

$runRoot = Get-RunRoot
$pidFiles = Get-ChildItem -LiteralPath $runRoot -Recurse -Filter "runner.pid" -File -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending

$stopped = $false
foreach ($pidFile in $pidFiles) {
    $pidText = (Get-Content -LiteralPath $pidFile.FullName -ErrorAction SilentlyContinue | Select-Object -First 1)
    $pidValue = 0
    if (-not [int]::TryParse($pidText, [ref]$pidValue)) {
        continue
    }
    $proc = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    if ($proc -and $proc.ProcessName -match "python") {
        Stop-Process -Id $pidValue -Force
        Write-Host "Stopped runner pid $pidValue"
        $stopped = $true
        break
    }
}

if (-not $stopped) {
    Write-Host "No active runner process found."
}

if ($PrepareOnStop) {
    try {
        & (Join-Path $PSScriptRoot "Prepare-StopScreen.ps1")
    }
    catch {
        Write-Host "Prepare stop screen failed: $($_.Exception.Message)"
    }
}
