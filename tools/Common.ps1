Set-StrictMode -Version Latest

function Get-PackageRoot {
    return (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

function Test-AutoConfigValue {
    param($Value)

    if ($null -eq $Value) {
        return $true
    }
    $text = ([string]$Value).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) {
        return $true
    }
    return (@("auto", "detect", "default") -contains $text.ToLowerInvariant())
}

function Import-MuMuConfig {
    $root = Get-PackageRoot
    $configPath = Join-Path $root "config.ps1"
    if (-not (Test-Path -LiteralPath $configPath)) {
        throw "Missing config: $configPath"
    }
    $loaded = & {
        . $configPath
        function Get-ConfigValue {
            param(
                [string]$Name,
                $DefaultValue
            )

            $variable = Get-Variable -Name $Name -Scope 1 -ErrorAction SilentlyContinue
            if ($null -ne $variable) {
                return $variable.Value
            }
            return $DefaultValue
        }

        [pscustomobject]@{
            PythonExe = (Get-ConfigValue "PythonExe" "auto")
            ExternalDependencyPath = (Get-ConfigValue "ExternalDependencyPath" "auto")
            AdbPath = (Get-ConfigValue "AdbPath" "auto")
            Serial = (Get-ConfigValue "Serial" "auto")
            MaxSamples = (Get-ConfigValue "MaxSamples" 0)
            MaxRestarts = (Get-ConfigValue "MaxRestarts" 0)
            CaptureSeconds = (Get-ConfigValue "CaptureSeconds" 1)
            CaptureRetries = (Get-ConfigValue "CaptureRetries" 3)
            MaxConsecutiveCaptureFailures = (Get-ConfigValue "MaxConsecutiveCaptureFailures" 5)
            AnalysisFps = (Get-ConfigValue "AnalysisFps" 3)
            FrameMode = (Get-ConfigValue "FrameMode" "latest")
            CriticalFrameScan = (Get-ConfigValue "CriticalFrameScan" $false)
            CleanupTempAfterSample = (Get-ConfigValue "CleanupTempAfterSample" $true)
            KeepDecisionArtifacts = (Get-ConfigValue "KeepDecisionArtifacts" $true)
            SampleDelay = (Get-ConfigValue "SampleDelay" 0.0)
            PauseRestartDelay = (Get-ConfigValue "PauseRestartDelay" 0.3)
            RestartStartDelay = (Get-ConfigValue "RestartStartDelay" 0.3)
            AfterStartDelay = (Get-ConfigValue "AfterStartDelay" 0.3)
            PostRestartSettleDelay = (Get-ConfigValue "PostRestartSettleDelay" 1.2)
            CaptureMode = (Get-ConfigValue "CaptureMode" "stream")
            StartFromPrep = (Get-ConfigValue "StartFromPrep" $true)
            StartRetries = (Get-ConfigValue "StartRetries" 0)
            ResumeMenu = (Get-ConfigValue "ResumeMenu" $true)
            StopAfterPost55Resolution = (Get-ConfigValue "StopAfterPost55Resolution" $false)
            PrepareOnStop = (Get-ConfigValue "PrepareOnStop" $true)
        }
    }
    foreach ($property in $loaded.PSObject.Properties) {
        Set-Variable -Name $property.Name -Value $property.Value -Scope 1
    }
    # Older installations keep their existing Zak / legacy emulator defaults.
    $emulator = [pscustomobject]@{ serial = $loaded.Serial; adb = $loaded.AdbPath }
    $oldPath = Join-Path $root "work\emulator.json"
    if ($script:settingsBoss -eq "zak" -and (Test-Path -LiteralPath $oldPath)) {
        $emulator = Get-Content -LiteralPath $oldPath -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    $prefs = Read-DeviceSettings
    $kind = $prefs.kind
    if ($prefs.emulators.PSObject.Properties[$script:settingsBoss]) {
        $emulator = $prefs.emulators.($script:settingsBoss)
    }
    $phone = $prefs.usb
    $device = if ($kind -eq "usb") { $phone } else { $emulator }
    $target = ConvertTo-DeviceTarget $device.serial $kind
    Set-Variable -Name DeviceKind -Value $kind -Scope 1
    Set-Variable -Name Serial -Value $target -Scope 1
    Set-Variable -Name AdbPath -Value ([string]$device.adb) -Scope 1
    Set-Variable -Name DeviceChoices -Value @{ usb=$phone; emulator=$emulator } -Scope 1
    if ($kind -eq "usb") {
        Set-Variable -Name CaptureMode -Value "stream" -Scope 1
        Set-Variable -Name PrepareOnStop -Value $false -Scope 1
    }
}

function Read-DeviceSettings {
    $path = Join-Path (Get-PackageRoot) "work\android-devices.json"
    if (-not (Test-Path -LiteralPath $path)) {
        return [pscustomobject]@{ kind="emulator"; usb=[pscustomobject]@{ serial=""; adb="auto" }; emulators=[pscustomobject]@{} }
    }
    $prefs = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
    if ($prefs.kind -cnotin @("usb","emulator")) { throw "Invalid Android device mode." }
    return $prefs
}

function ConvertTo-DeviceTarget {
    param([string]$Target, [ValidateSet("emulator","usb")][string]$Kind)
    if ($Kind -eq "emulator") { return ConvertTo-EmulatorTarget $Target }
    # An all-digit phone serial is not a TCP port. Never lowercase a USB ID.
    if ($Target -notmatch '\A[a-zA-Z0-9][a-zA-Z0-9_.-]{0,126}\z' -or $Target -eq "auto" -or
        $Target -match '^emulator-|_adb-tls-') { throw "Select a USB phone explicitly." }
    return $Target
}

function ConvertTo-EmulatorTarget {
    param([string]$Target)
    $value = $Target.Trim().ToLowerInvariant()
    if ($value -eq "auto") { return $value }
    if ($value -match '^[1-9][0-9]{0,4}$') { $value = "127.0.0.1:$value" }
    if ($value -notmatch '^(127\.0\.0\.1:|localhost:|emulator-)([1-9][0-9]{0,4})$' -or [int]$Matches[2] -gt 65535) {
        throw "Enter a local ADB port, 127.0.0.1:PORT, emulator-NNNN or auto."
    }
    return $value
}

function Save-DeviceSettings {
    param([string]$Target, [string]$Adb, [ValidateSet("emulator","usb")][string]$Kind)
    $device = [pscustomobject]@{ serial = (ConvertTo-DeviceTarget $Target $Kind); adb = $Adb }
    if (-not (Test-AutoConfigValue $Adb)) { $device.adb = Resolve-AdbPath $Adb -Kind $Kind }
    $prefs = Read-DeviceSettings
    $prefs.kind = $Kind
    if ($Kind -eq "usb") { $prefs.usb = $device }
    else { $prefs.emulators | Add-Member -NotePropertyName $script:settingsBoss -NotePropertyValue $device -Force }
    $work = Join-Path (Get-PackageRoot) "work"
    New-Item -ItemType Directory -Path $work -Force | Out-Null
    $path = Join-Path $work "android-devices.json"
    $temp = Join-Path $work "android-devices-$PID.tmp"
    $prefs | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temp -Encoding UTF8
    if (Test-Path -LiteralPath $path) { [IO.File]::Replace($temp, $path, "$path.bak") }
    else { [IO.File]::Move($temp, $path) }
}

function Invoke-EmulatorProbe {
    param([string]$Adb, [string]$Target = "auto", [switch]$List, [ValidateSet("emulator","usb")][string]$Kind="emulator")
    Import-MuMuConfig
    $root = Get-PackageRoot
    $adbExe = Resolve-AdbPath $Adb -Kind $Kind
    $serialValue = if ($List) { "auto" } else { ConvertTo-DeviceTarget $Target $Kind }
    $python = Resolve-PythonExe $PythonExe
    $runner = Join-Path $root "outputs\mumu-rule-runner.py"
    $mode = if ($List) { "--list-emulators" } else { "--check-emulator" }
    $oldPath = $env:PYTHONPATH
    try {
        Set-MuMuPythonPath (Resolve-DependencyPath $ExternalDependencyPath)
        $raw = & $python -B $runner --root $root --adb $adbExe --serial $serialValue --device-kind $Kind --probe-boss $script:settingsBoss $mode
        $reply = $raw | ConvertFrom-Json
        if (-not $reply) { throw "The emulator check returned no data." }
        if ($reply.PSObject.Properties["error"]) { throw $reply.error }
        return $reply
    } finally {
        $env:PYTHONPATH = $oldPath
    }
}

function Resolve-PythonExe {
    param([string]$ConfiguredPython)

    $root = Get-PackageRoot
    $candidates = New-Object System.Collections.Generic.List[string]
    if (-not (Test-AutoConfigValue $ConfiguredPython)) {
        $candidates.Add($ConfiguredPython)
    }

    $envPython = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_PYTHON", "User")
    if ($envPython) { $candidates.Add($envPython) }
    $envPython = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_PYTHON", "Machine")
    if ($envPython) { $candidates.Add($envPython) }

    $candidates.Add((Join-Path $root "python\python.exe"))
    $candidates.Add((Join-Path $root "portable-python\python.exe"))
    $candidates.Add((Join-Path $root ".venv\Scripts\python.exe"))
    $candidates.Add((Join-Path $root "venv\Scripts\python.exe"))

    if ($env:USERPROFILE) {
        $candidates.Add((Join-Path $env:USERPROFILE "anaconda3\python.exe"))
        $candidates.Add((Join-Path $env:USERPROFILE "miniconda3\python.exe"))
        $candidates.Add((Join-Path $env:USERPROFILE "AppData\Local\Programs\Python\Python313\python.exe"))
        $candidates.Add((Join-Path $env:USERPROFILE "AppData\Local\Programs\Python\Python312\python.exe"))
        $candidates.Add((Join-Path $env:USERPROFILE "AppData\Local\Programs\Python\Python311\python.exe"))
    }

    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $candidates.Add($cmd.Source)
    }
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $candidates.Add($pyLauncher.Source)
    }

    $seen = @{}
    foreach ($candidate in $candidates) {
        if (-not $candidate -or $seen.ContainsKey($candidate)) {
            continue
        }
        $seen[$candidate] = $true
        if (-not (Test-Path -LiteralPath $candidate)) {
            continue
        }

        $resolved = (Resolve-Path $candidate).Path
        $oldPreference = $ErrorActionPreference
        $oldPythonPath = $env:PYTHONPATH
        $ErrorActionPreference = "Continue"
        try {
            $embeddedDeps = Join-Path $root "work\python_deps"
            $probeCode = "import sys; print(sys.executable)"
            if (Test-Path -LiteralPath $embeddedDeps) {
                $env:PYTHONPATH = "$embeddedDeps;$env:PYTHONPATH"
                $probeCode = "import sys, cv2, numpy; print(sys.executable)"
            }
            $global:LASTEXITCODE = 0
            & $resolved -c $probeCode *> $null
            $lastExit = Get-Variable -Name LASTEXITCODE -ErrorAction SilentlyContinue
            $exitCode = if ($null -ne $lastExit -and $null -ne $lastExit.Value) { [int]$lastExit.Value } else { 0 }
            if ($exitCode -eq 0) {
                return $resolved
            }
        }
        catch {
        }
        finally {
            $ErrorActionPreference = $oldPreference
            $env:PYTHONPATH = $oldPythonPath
        }
    }

    throw "No usable Python was found. Install Python 3.13 or set `$PythonExe in config.ps1."
}

function Resolve-DependencyPath {
    param([string]$ExternalDependencyPath)
    $root = Get-PackageRoot
    $embedded = Join-Path $root "work\python_deps"
    if (Test-Path -LiteralPath $embedded) {
        return (Resolve-Path $embedded).Path
    }

    $envDeps = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_PYTHON_DEPS", "User")
    if ($envDeps -and (Test-Path -LiteralPath $envDeps)) {
        return (Resolve-Path $envDeps).Path
    }
    $envDeps = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_PYTHON_DEPS", "Machine")
    if ($envDeps -and (Test-Path -LiteralPath $envDeps)) {
        return (Resolve-Path $envDeps).Path
    }

    if (-not (Test-AutoConfigValue $ExternalDependencyPath) -and (Test-Path -LiteralPath $ExternalDependencyPath)) {
        return (Resolve-Path $ExternalDependencyPath).Path
    }
    return ""
}

function Resolve-AdbPath {
    param([string]$ConfiguredAdb, [string]$Kind="emulator")

    $root = Get-PackageRoot
    $candidates = New-Object System.Collections.Generic.List[string]
    if (-not (Test-AutoConfigValue $ConfiguredAdb)) {
        if ($ConfiguredAdb -notmatch '(?:^|[\\/])(?:adb|HD-Adb|nox_adb)\.exe$' -or
            -not (Test-Path -LiteralPath $ConfiguredAdb -PathType Leaf)) {
            throw "ADB executable not found: $ConfiguredAdb"
        }
        return (Resolve-Path -LiteralPath $ConfiguredAdb).Path
    }

    $envAdb = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_ADB", "User")
    if ($envAdb) { $candidates.Add($envAdb) }
    $envAdb = [Environment]::GetEnvironmentVariable("MUMU_AUTO_RUNNER_ADB", "Machine")
    if ($envAdb) { $candidates.Add($envAdb) }

    $candidates.Add((Join-Path $root "adb\adb.exe"))
    $candidates.Add((Join-Path $root "platform-tools\adb.exe"))
    $candidates.Add((Join-Path $root "tools\adb.exe"))
    if ($env:ANDROID_SDK_ROOT) { $candidates.Add((Join-Path $env:ANDROID_SDK_ROOT "platform-tools\adb.exe")) }
    if ($env:ANDROID_HOME) { $candidates.Add((Join-Path $env:ANDROID_HOME "platform-tools\adb.exe")) }
    if ($env:LOCALAPPDATA) { $candidates.Add((Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe")) }
    if ($Kind -eq "usb") {
        $platformAdb = Get-Command adb.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($platformAdb) { $candidates.Add($platformAdb.Source) }
    }
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
        if (-not $base) { continue }
        $candidates.Add((Join-Path $base "Netease\MuMuPlayer\nx_device\12.0\shell\adb.exe"))
        $candidates.Add((Join-Path $base "Netease\MuMuPlayer\nx_device\11.0\shell\adb.exe"))
        $candidates.Add((Join-Path $base "MuMuPlayer\nx_device\12.0\shell\adb.exe"))
        $candidates.Add((Join-Path $base "MuMuPlayer-12.0\shell\adb.exe"))
        $candidates.Add((Join-Path $base "BlueStacks_nxt\HD-Adb.exe"))
        $candidates.Add((Join-Path $base "Nox\bin\nox_adb.exe"))
        $candidates.Add((Join-Path $base "Microvirt\MEmu\adb.exe"))
        $candidates.Add((Join-Path $base "LDPlayer\LDPlayer9\adb.exe"))
    }
    if ($env:SystemDrive) { $candidates.Add((Join-Path $env:SystemDrive "LDPlayer\LDPlayer9\adb.exe")) }

    $cmd = Get-Command adb.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) {
        $candidates.Add($cmd.Source)
    }

    $seen = @{}
    foreach ($candidate in $candidates) {
        if (-not $candidate -or $seen.ContainsKey($candidate)) {
            continue
        }
        $seen[$candidate] = $true
        if (Test-Path -LiteralPath $candidate) {
            return (Resolve-Path $candidate).Path
        }
    }

    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
        if (-not $base -or -not (Test-Path -LiteralPath $base)) {
            continue
        }
        $found = Get-ChildItem -LiteralPath $base -Recurse -Filter adb.exe -File -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match "MuMu|Netease|nx_device" } |
            Select-Object -First 1
        if ($found) {
            return $found.FullName
        }
    }

    throw "ADB not found. Use the Emulator tab or place Android platform-tools under the package folder."
}

function Set-MuMuPythonPath {
    param([string]$DependencyPath)
    if ($DependencyPath) {
        $env:PYTHONPATH = "$DependencyPath;$env:PYTHONPATH"
    }
}

function Get-RunRoot {
    $root = Get-PackageRoot
    $runRoot = Join-Path $root "work\mumu_runs"
    New-Item -ItemType Directory -Path $runRoot -Force | Out-Null
    return $runRoot
}

# Keep the original installation's files in place, including for pre-profile runs.
function Get-ConfigBoss {
    param($Config)
    if ($Config.PSObject.Properties["mode"]) {
        if ($Config.mode -eq "zak") { return "zak" }
        if ($Config.mode -in @("red_boss", "all_allies_survive")) { return "red_boss" }
    }
    if ($Config.PSObject.Properties["boss"] -and $Config.boss -eq "red_boss") { return "red_boss" }
    return "classic"
}

$script:bossDefaults = Get-Content "$PSScriptRoot\BossProfiles.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$script:dashboardPath = Join-Path (Get-PackageRoot) "work\dashboard.json"
$script:rootRules = Join-Path (Get-PackageRoot) "rules.json"
$script:rootBoss = if (Test-Path -LiteralPath $script:rootRules) {
    Get-ConfigBoss (Get-Content -LiteralPath $script:rootRules -Raw -Encoding UTF8 | ConvertFrom-Json)
} else { "zak" }
$script:settingsBoss = $script:rootBoss
$script:uiLanguage = "zh-TW"
if (Test-Path -LiteralPath $script:dashboardPath) {
    try {
        $pref = Get-Content -LiteralPath $script:dashboardPath -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
        if ($pref.PSObject.Properties["boss"] -and $pref.boss -in @("classic","red_boss","zak")) {
            $script:settingsBoss = $pref.boss
        }
        if ($pref.PSObject.Properties["language"] -and $pref.language -eq "en") { $script:uiLanguage = "en" }
    } catch { Write-Warning "Invalid dashboard.json. Using the original profile." }
}

function Save-DashboardSettings {
    $folder = Split-Path -Parent $script:dashboardPath
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    [ordered]@{ boss = $script:settingsBoss; language = $script:uiLanguage } |
        ConvertTo-Json | Set-Content -LiteralPath $script:dashboardPath -Encoding UTF8
}

function Get-ProfileDirectory {
    $root = Get-PackageRoot
    if ($script:settingsBoss -eq $script:rootBoss) { return $root }
    return Join-Path $root "work\boss-profiles\$script:settingsBoss"
}

function Get-RulesConfigPath {
    return Join-Path (Get-ProfileDirectory) "rules.json"
}

function Get-FormationConfigPath {
    return Join-Path (Get-ProfileDirectory) "formation.json"
}

function Get-DefaultLevelGates {
    return $script:bossDefaults.($script:settingsBoss).rules.level_gates
}

function Get-PauseGoal {
    param([object[]]$Gates)
    $last = $Gates | Where-Object { [int]$_.min_lv -gt 0 } | Sort-Object { [int]$_.round } | Select-Object -Last 1
    if ($last) { return [pscustomobject]@{ round = [int]$last.round; lv = [int]$last.min_lv } }
}

function Get-RuleView {
    param($Config)
    # Legacy Zak stored the final level separately and mirrored the R8 check in R9.
    $gates = @($Config.level_gates)
    $legacy = -not ($Config.PSObject.Properties["pause_on_last_gate"] -and $Config.pause_on_last_gate)
    if ($legacy -and (Get-ConfigBoss $Config) -eq "zak") {
        $target = $Config.final_goal
        $gates = @($gates | Where-Object {
            $_.round -ne $target.round -and -not ($_.round -eq 9 -and $_.min_lv -eq 60)
        })
        $gates += [pscustomobject]@{ round = $target.round; min_lv = $target.lv }
        if (-not $Config.PSObject.Properties["required_goal"]) {
            $Config | Add-Member NoteProperty required_goal $script:bossDefaults.zak.rules.required_goal
        }
    }
    $Config.level_gates = @($gates | Sort-Object round)
    $Config | Add-Member NoteProperty final_goal (Get-PauseGoal $gates) -Force
    return $Config
}

function Get-DefaultTreantReviveLv {
    return 55
}

function Get-DefaultIdinaDeathLv {
    return 60
}

function Normalize-TreantReviveLv {
    param($Value)

    $number = 0
    if (-not [int]::TryParse(([string]$Value), [ref]$number)) {
        throw "Treant revive LV must be a number."
    }
    if ($number -lt 1 -or $number -gt 999) {
        throw "Treant revive LV must be 1 to 999."
    }
    return $number
}

function Normalize-IdinaDeathLv {
    param($Value)

    $number = 0
    if (-not [int]::TryParse(([string]$Value), [ref]$number)) {
        throw "Idina death LV must be a number."
    }
    if ($number -lt 1 -or $number -gt 999) {
        throw "Idina death LV must be 1 to 999."
    }
    return $number
}

function Save-RulesSettings {
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyCollection()][object[]]$Gates,
        [Parameter(Mandatory = $true)]
        [int]$TreantReviveLv,
        [Parameter(Mandatory = $true)]
        [int]$IdinaDeathLv,
        [int]$DeathConfirmSamples = 0,
        [Nullable[bool]]$AdaptivePace = $null,
        [Nullable[bool]]$RequireRound8 = $null
    )

    $rulesPath = Ensure-RulesConfig
    $existing = Get-Content -LiteralPath $rulesPath -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
    $normalized = @(
        $Gates |
            ForEach-Object {
                [pscustomobject]@{
                    round = [int]$_.round
                    min_lv = [int]$_.min_lv
                }
            } |
            Sort-Object round
    )
    $normalizedTreantLv = Normalize-TreantReviveLv $TreantReviveLv
    $normalizedIdinaLv = Normalize-IdinaDeathLv $IdinaDeathLv
    $outObj = [ordered]@{}
    if ($existing) {
        foreach ($prop in $existing.PSObject.Properties) {
            $outObj[$prop.Name] = $prop.Value
        }
    }
    $goal = Get-PauseGoal $normalized
    if (-not $goal) { throw "Select a round and enter a positive LV." }
    if ($goal.round -gt 15 -or $goal.round -lt 1 -or $goal.lv -gt 99) { throw "Invalid pause target." }
    $outObj["level_gates"] = $normalized
    $outObj["pause_on_last_gate"] = $true
    $outObj["final_goal"] = $goal
    if ($script:settingsBoss -eq "classic") {
        $outObj["treant_revive_lv"] = $normalizedTreantLv
        $outObj["idina_death_lv"] = $normalizedIdinaLv
    } elseif ($script:settingsBoss -eq "red_boss") {
        $outObj["require_all_allies_alive_through_round"] = $goal.round
        $outObj["require_all_allies_alive_before_lv"] = $goal.lv
        $outObj["handover_on_gate_pass"] = $false
        if ($DeathConfirmSamples -gt 0) { $outObj["death_confirm_samples"] = $DeathConfirmSamples }
    } elseif ($script:settingsBoss -eq "zak") {
        if ($null -ne $RequireRound8 -or -not $outObj.Contains("required_goal")) {
            $outObj["required_goal"] = if ($RequireRound8 -ne $false) { $script:bossDefaults.zak.rules.required_goal } else { $null }
        }
    }
    if ($null -ne $AdaptivePace) {
        $outObj["adaptive_pace"] = $AdaptivePace
    }
    # The active monitor reloads this file. Never expose a partially written JSON document.
    $temp = "$rulesPath.$PID.tmp"
    $outObj | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temp -Encoding UTF8
    [IO.File]::Replace($temp, $rulesPath, "$rulesPath.bak")
    return $rulesPath
}

function Read-RulesConfigObject {
    $rulesPath = Ensure-RulesConfig
    return Get-RuleView (Get-Content -LiteralPath $rulesPath -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Save-LevelGates {
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyCollection()][object[]]$Gates
    )

    Save-RulesSettings -Gates $Gates -TreantReviveLv (Read-TreantReviveLv) -IdinaDeathLv (Read-IdinaDeathLv) | Out-Null
    return (Get-RulesConfigPath)
}

function Save-TreantReviveLv {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Level
    )

    Save-RulesSettings -Gates (Read-LevelGates) -TreantReviveLv $Level -IdinaDeathLv (Read-IdinaDeathLv) | Out-Null
    return (Get-RulesConfigPath)
}

function Save-IdinaDeathLv {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Level
    )

    Save-RulesSettings -Gates (Read-LevelGates) -TreantReviveLv (Read-TreantReviveLv) -IdinaDeathLv $Level | Out-Null
    return (Get-RulesConfigPath)
}

function Ensure-RulesConfig {
    $rulesPath = Get-RulesConfigPath
    if (-not (Test-Path -LiteralPath $rulesPath)) {
        New-Item -ItemType Directory -Path (Get-ProfileDirectory) -Force | Out-Null
        $script:bossDefaults.($script:settingsBoss).rules | ConvertTo-Json -Depth 5 |
            Out-File -LiteralPath $rulesPath -Encoding UTF8 -NoClobber
    } elseif ((Get-ConfigBoss (Get-Content -LiteralPath $rulesPath -Raw -Encoding UTF8 | ConvertFrom-Json)) -ne $script:settingsBoss) {
        throw "Profile mismatch: $rulesPath"
    }
    return $rulesPath
}

function Read-LevelGates {
    $config = Read-RulesConfigObject
    if ($null -eq $config.PSObject.Properties["level_gates"] -or $null -eq $config.level_gates) {
        return @()
    }
    return @($config.level_gates)
}

function Read-TreantReviveLv {
    $rulesPath = Ensure-RulesConfig
    $config = Get-Content -LiteralPath $rulesPath -Raw | ConvertFrom-Json
    if ($null -eq $config.PSObject.Properties["treant_revive_lv"]) {
        return Get-DefaultTreantReviveLv
    }
    return Normalize-TreantReviveLv $config.treant_revive_lv
}

function Read-IdinaDeathLv {
    $rulesPath = Ensure-RulesConfig
    $config = Get-Content -LiteralPath $rulesPath -Raw | ConvertFrom-Json
    if ($null -eq $config.PSObject.Properties["idina_death_lv"]) {
        return Get-DefaultIdinaDeathLv
    }
    return Normalize-IdinaDeathLv $config.idina_death_lv
}

function Get-DefaultFormationRoles {
    $roles = $script:bossDefaults.($script:settingsBoss).roles
    return [ordered]@{ A=$roles.A; B=$roles.B; C=$roles.C; D=$roles.D; E=$roles.E }
}

function Save-FormationRoles {
    param(
        [Parameter(Mandatory = $true)]
        $Roles
    )

    $formationPath = Get-FormationConfigPath
    New-Item -ItemType Directory -Path (Get-ProfileDirectory) -Force | Out-Null
    [ordered]@{
        roles = [ordered]@{
            A = [string]$Roles["A"]
            B = [string]$Roles["B"]
            C = [string]$Roles["C"]
            D = [string]$Roles["D"]
            E = [string]$Roles["E"]
        }
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $formationPath -Encoding UTF8
    return $formationPath
}

function Ensure-FormationConfig {
    $formationPath = Get-FormationConfigPath
    if (-not (Test-Path -LiteralPath $formationPath)) {
        Save-FormationRoles -Roles (Get-DefaultFormationRoles) | Out-Null
    }
    return $formationPath
}

function Read-FormationRoles {
    $formationPath = Ensure-FormationConfig
    $config = Get-Content -LiteralPath $formationPath -Raw | ConvertFrom-Json
    $roles = Get-DefaultFormationRoles
    if ($null -ne $config.PSObject.Properties["roles"]) {
        foreach ($role in @("A", "B", "C", "D", "E")) {
            if ($null -ne $config.roles.PSObject.Properties[$role]) {
                $roles[$role] = [string]$config.roles.$role
            }
        }
    }
    return $roles
}

function Get-LatestRunDir {
    $runRoot = Get-RunRoot
    return Get-ChildItem -LiteralPath $runRoot -Directory |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
}
