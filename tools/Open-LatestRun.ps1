. "$PSScriptRoot\Common.ps1"

$latest = Get-LatestRunDir
if (-not $latest) {
    Write-Host "No run folders found."
    exit 1
}

Start-Process explorer.exe -ArgumentList @($latest.FullName)
