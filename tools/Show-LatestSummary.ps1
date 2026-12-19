. "$PSScriptRoot\Common.ps1"
Import-MuMuConfig

$root = Get-PackageRoot
$latest = Get-LatestRunDir
if (-not $latest) {
    Write-Host "No run folders found."
    exit 1
}

$log = Join-Path $latest.FullName "rule_run.jsonl"
if (-not (Test-Path -LiteralPath $log)) {
    Write-Host "Latest run has no rule_run.jsonl: $($latest.FullName)"
    exit 1
}

$python = Resolve-PythonExe $PythonExe
$deps = Resolve-DependencyPath $ExternalDependencyPath
Set-MuMuPythonPath $deps

& $python (Join-Path $root "outputs\mumu-run-summary.py") $log
