. "$PSScriptRoot\Common.ps1"
Import-MuMuConfig

$root = Get-PackageRoot
$python = Resolve-PythonExe $PythonExe
$deps = Resolve-DependencyPath $ExternalDependencyPath
$adb = Resolve-AdbPath $AdbPath -Kind $DeviceKind
$rulesConfig = Ensure-RulesConfig
$formationConfig = Ensure-FormationConfig
Set-MuMuPythonPath $deps
$requiredDelayVars = @("PauseRestartDelay", "RestartStartDelay", "AfterStartDelay", "PostRestartSettleDelay")
foreach ($name in $requiredDelayVars) {
    $value = (Get-Variable -Name $name -ErrorAction Stop).Value
    if ($null -eq $value) {
        throw "Config variable was not loaded: `$$name"
    }
}

Write-Host "Python: $python"
if ($deps) { Write-Host "Dependency path: $deps" }
Write-Host "ADB: $adb"
Write-Host "Rules config: $rulesConfig"
Write-Host "Formation config: $formationConfig"
Write-Host "Restart click delays: pause->restart=$PauseRestartDelay restart->start=$RestartStartDelay after-start=$AfterStartDelay post-restart-settle=$PostRestartSettleDelay"

& $python -c "import cv2, numpy; print('cv2 ok', cv2.__version__)"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python -m py_compile `
    (Join-Path $root "outputs\mumu-rule-runner.py") `
    (Join-Path $root "outputs\mumu-vision-probe.py") `
    (Join-Path $root "outputs\mumu-read-lv-template.py") `
    (Join-Path $root "outputs\mumu-read-round-template.py") `
    (Join-Path $root "outputs\mumu-run-summary.py") `
    (Join-Path $root "outputs\mumu-rule-tests.py") `
    (Join-Path $root "outputs\mumu-vision-smoke-tests.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "tools\MuMuAutoRunner-Settings.ps1") -SelfTest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not (Test-Path -LiteralPath (Join-Path $root "MuMuAutoRunner-Settings.cmd"))) {
    throw "Missing settings launcher: MuMuAutoRunner-Settings.cmd"
}

& $python (Join-Path $root "outputs\mumu-zak-tests.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python (Join-Path $root "outputs\mumu-rule-tests.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python (Join-Path $root "outputs\mumu-vision-smoke-tests.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$backgroundDryRun = & (Join-Path $PSScriptRoot "Start-Background.ps1") -DryRun
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($backgroundDryRun.status -ne "dry_run") {
    throw "Background dry run returned unexpected status: $($backgroundDryRun.status)"
}
$requiredBackgroundFiles = @(
    [string]$backgroundDryRun.launcher,
    [string]$backgroundDryRun.launchInfo
)
foreach ($path in $requiredBackgroundFiles) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Background dry run did not create required file: $path"
    }
}
$launcherText = Get-Content -LiteralPath ([string]$backgroundDryRun.launcher) -Raw
if ($launcherText -notmatch "launcherPidFile") {
    throw "Background launcher does not write launcher.pid."
}
$launchInfo = Get-Content -LiteralPath ([string]$backgroundDryRun.launchInfo) -Raw | ConvertFrom-Json
$runnerArgs = @($launchInfo.runnerArgs)
if ($runnerArgs -notcontains "--pid-file" -or $runnerArgs -notcontains ([string]$backgroundDryRun.runnerPidFile)) {
    throw "Background launch info does not pass runner.pid to the Python runner."
}
if ($runnerArgs -notcontains "--rules-config" -or $runnerArgs -notcontains $rulesConfig) {
    throw "Background launch info does not pass rules.json to the Python runner."
}
if ($runnerArgs -notcontains "--formation-config" -or $runnerArgs -notcontains $formationConfig) {
    throw "Background launch info does not pass formation.json to the Python runner."
}
if ($runnerArgs -notcontains "--adb" -or $runnerArgs -notcontains $adb) {
    throw "Background launch info does not pass resolved ADB to the Python runner."
}
if ($runnerArgs -notcontains "--device-kind" -or $runnerArgs[1 + [array]::IndexOf($runnerArgs, "--device-kind")] -ne $DeviceKind) {
    throw "Background launch info does not pass the selected device type."
}
if ($runnerArgs -notcontains "--serial" -or $runnerArgs[1 + [array]::IndexOf($runnerArgs, "--serial")] -ne $Serial) {
    throw "Background launch info does not pass the selected emulator."
}
if ((ConvertTo-EmulatorTarget "16384") -ne "127.0.0.1:16384") {
    throw "Local ADB port selection failed."
}
foreach ($invalid in @("USB123", "10.0.0.5:5555", "65536", "0")) {
    $rejected = $false
    try { [void](ConvertTo-EmulatorTarget $invalid) } catch { $rejected = $true }
    if (-not $rejected) { throw "Invalid emulator address accepted: $invalid" }
}
foreach ($id in @("ABxy89-2", "012345", "16384")) {
    if ((ConvertTo-DeviceTarget $id "usb") -cne $id) { throw "USB serial was changed." }
}
foreach ($id in @("auto", "emulator-5554", "127.0.0.1:5555", "10.0.0.5:5555", "adb-X._adb-tls-connect._tcp", "-d", "")) {
    $rejected = $false
    try { [void](ConvertTo-DeviceTarget $id "usb") } catch { $rejected = $true }
    if (-not $rejected) { throw "Unsafe USB selection accepted." }
}

& (Join-Path $PSScriptRoot "Configure-Rules.ps1") -List | Out-Host
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& (Join-Path $PSScriptRoot "Configure-Formation.ps1") -List | Out-Host
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$lvReader = Join-Path $root "outputs\mumu-read-lv-template.py"
$roundReader = Join-Path $root "outputs\mumu-read-round-template.py"

& $python $lvReader --root $root --image "work/mumu_vision_probe/lv54_roi.png" | Out-Host
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python $roundReader --root $root --image "work/mumu_vision_probe/round10_roi.png" | Out-Host
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Self test passed."
