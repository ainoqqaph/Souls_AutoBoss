param(
    [switch]$SelfTest
)

. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"
$script:IsSelfTest = [bool]$SelfTest
$script:SelfTestError = ""
$script:profileConfig = Read-RulesConfigObject
$script:isZak = $script:settingsBoss -eq "zak"
$script:translations = Get-Content "$PSScriptRoot\Interface.zh-TW.json" -Raw -Encoding UTF8 | ConvertFrom-Json

function Localize {
    param([string]$Text)
    if ($script:uiLanguage -eq "zh-TW" -and $Text) {
        $entry = $script:translations.PSObject.Properties[$Text]
        if ($entry) { return $entry.Value }
    }
    return $Text
}

function Get-BossLabel {
    param([string]$Key)
    switch ($Key) {
        "classic"  { return Localize "Zoltan $([char]0x00B7) Tree" }
        "red_boss" { return Localize "Adun $([char]0x00B7) Red Boss" }
        "zak"      { return Localize "Zak $([char]0x00B7) Void Beast" }
        default    { return Localize "Unknown" }
    }
}

Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase

$roleDisplayNames = @{
    A = "Zenon"
    B = "Dex"
    C = "Idina"
    D = "LuLu"
    E = "Abala"
}

$roleHints = @{
    A = "Ally rule"
    B = "Ally rule"
    C = "Icegirl rule"
    D = "Ally rule"
    E = "Treant revive"
}

function Convert-SlotToGridNumber {
    param([string]$Slot)

    switch ($Slot) {
        "left" { return 1 }
        "center" { return 2 }
        "right" { return 3 }
        "lower_left" { return 4 }
        "grid5" { return 5 }
        "grid6" { return 6 }
        "bottom" { return 7 }
        "grid8" { return 8 }
        default { throw "Unknown formation slot: $Slot" }
    }
}

function Convert-GridNumberToSlot {
    param([int]$GridNumber)

    switch ($GridNumber) {
        1 { return "left" }
        2 { return "center" }
        3 { return "right" }
        4 { return "lower_left" }
        5 { return "grid5" }
        6 { return "grid6" }
        7 { return "bottom" }
        8 { return "grid8" }
        default { throw "Grid number must be 1 to 8." }
    }
}

function Format-LevelGates {
    $config = Read-RulesConfigObject
    $items = @(Read-LevelGates | Sort-Object round)
    $lines = @()
    if (-not $items -or $items.Count -eq 0) {
        $lines += Localize "No LV gates configured."
    }
    else {
        $lines += @($items | ForEach-Object { (Localize "R{0}: LV >= {1}") -f $_.round, $_.min_lv })
    }
    $lines += ""
    $mode = if ($config.PSObject.Properties.Name -contains "mode") { [string]$config.mode } else { "classic" }
    $boss = if ($config.PSObject.Properties.Name -contains "boss") { [string]$config.boss } else { "classic" }
    if ($mode -eq "zak") {
        $goalRound = [int]$config.final_goal.round
        $goalLv = [int]$config.final_goal.lv
        $reqRound = if ($config.PSObject.Properties.Name -contains "required_goal") { [int]$config.required_goal.round } else { 8 }
        $reqLv = if ($config.PSObject.Properties.Name -contains "required_goal") { [int]$config.required_goal.lv } else { 60 }
        $adaptive = if ($config.PSObject.Properties.Name -contains "adaptive_pace" -and [bool]$config.adaptive_pace) { "Enabled" } else { "Disabled" }
        $lines += (Localize "Target pause: R{0} LV{1}+") -f $goalRound, $goalLv
        $lines += (Localize "Required checkpoint: R{0} LV{1}+") -f $reqRound, $reqLv
        $lines += Localize "Bleed watch: slots 3 and 7"
        $lines += (Localize "Slot 2: alive once in R{0}") -f $config.prefer_tank_through_round
        $lines += (Localize "Adaptive pace: {0}") -f (Localize $adaptive)
    }
    elseif ($boss -eq "red_boss" -or $mode -eq "all_allies_survive") {
        $targetLv = if ($config.PSObject.Properties.Name -contains "require_all_allies_alive_before_lv") { [int]$config.require_all_allies_alive_before_lv } else { 60 }
        $targetRound = if ($config.PSObject.Properties.Name -contains "require_all_allies_alive_through_round") { [int]$config.require_all_allies_alive_through_round } else { 7 }
        $confirmSamples = if ($config.PSObject.Properties.Name -contains "death_confirm_samples") { [int]$config.death_confirm_samples } else { 3 }
        $lines += Localize "Mode: Adun (5 allies survive)"
        $lines += (Localize "Before R{0} LV{1}: any ally dead ({2}x) restarts") -f $targetRound, $targetLv, $confirmSamples
        $lines += (Localize "At R{0} LV>={1}: silent manual handover") -f $targetRound, $targetLv
        if ($config.PSObject.Properties["final_goal"]) {
            $lines += (Localize "Final manual goal: R{0} LV{1}") -f $config.final_goal.round, $config.final_goal.lv
        }
    }
    else {
        $lines += Localize "Death before the listed LV restarts immediately."
        $lines += (Localize "Abala dies before LV{0}: restart") -f (Read-TreantReviveLv)
        $lines += (Localize "Idina dies before LV{0}: restart") -f (Read-IdinaDeathLv)
    }
    return ($lines -join "`r`n")
}

function Format-Formation {
    $roles = Read-FormationRoles
    $numbers = @(
        foreach ($role in @("A", "B", "C", "D", "E")) {
            "{0}={1}" -f $roleDisplayNames[$role], (Convert-SlotToGridNumber ([string]$roles[$role]))
        }
    )
    return (Localize "Current: ") + ($numbers -join "  ")
}

function Get-RunnerConfigPath {
    return (Join-Path (Get-PackageRoot) "config.ps1")
}

function Read-StartFromPrepSetting {
    $configPath = Get-RunnerConfigPath
    if (-not (Test-Path -LiteralPath $configPath)) {
        return $false
    }
    $loaded = & {
        . $configPath
        $variable = Get-Variable -Name StartFromPrep -Scope Local -ErrorAction SilentlyContinue
        if ($null -ne $variable) {
            return [bool]$variable.Value
        }
        return $false
    }
    return [bool]$loaded
}

function Save-StartFromPrepSetting {
    param([bool]$Enabled)

    $configPath = Get-RunnerConfigPath
    if (-not (Test-Path -LiteralPath $configPath)) {
        throw "Missing config: $configPath"
    }
    $text = Get-Content -LiteralPath $configPath -Raw
    $valueText = if ($Enabled) { '$true' } else { '$false' }
    $line = "`$StartFromPrep = $valueText"
    if ($text -match '(?m)^\$StartFromPrep\s*=\s*\$(true|false)\s*$') {
        $text = [regex]::Replace($text, '(?m)^\$StartFromPrep\s*=\s*\$(true|false)\s*$', $line)
    }
    else {
        $text = $text.TrimEnd() + "`r`n$line`r`n"
    }
    Set-Content -LiteralPath $configPath -Value $text -Encoding ASCII
}

function Test-SettingsCore {
    Ensure-RulesConfig | Out-Null
    Ensure-FormationConfig | Out-Null
    if ((Convert-SlotToGridNumber "grid5") -ne 5) {
        throw "Slot to grid conversion failed."
    }
    if ((Convert-GridNumberToSlot 7) -ne "bottom") {
        throw "Grid to slot conversion failed."
    }
    if ((Read-TreantReviveLv) -lt 1) {
        throw "Treant revive LV was not loaded."
    }
    if ((Read-IdinaDeathLv) -lt 1) {
        throw "Idina death LV was not loaded."
    }
    $statusText = Format-StatusOutput "status : exited`nrunnerAlive : False`nlauncherAlive : False`nlastLogLine : capture=469 frame=1 sample=469 scene=battle"
    if ($statusText -match "capture=|Last event") {
        throw "Dashboard activity should not display raw runner log lines."
    }
    [void](Format-LevelGates)
    [void](Format-Formation)
    [void](Read-StartFromPrepSetting)
}

function Invoke-ToolOutput {
    param(
        [string]$Name,
        [string[]]$Arguments = @()
    )

    $script = Join-Path $PSScriptRoot $Name
    if (-not (Test-Path -LiteralPath $script)) {
        throw "Missing tool: $script"
    }

    $global:LASTEXITCODE = 0
    $options = @{}
    if ($Name -eq "Start-Background.ps1") {
        $options.BossProfile = $script:settingsBoss
        $options.ExpectedKind = $script:savedKind
        $options.ExpectedSerial = $script:savedTarget
        $options.ExpectedAdb = $script:savedAdb
    }
    $result = & $script @options @Arguments *>&1
    if ($Name -in @("Start-Background.ps1","Stop-Background.ps1","Status-Background.ps1") -and
        $null -ne $result -and $result -is [pscustomobject]) {
        $output = $result | Format-List * | Out-String -Width 4096
    } else {
        $output = $result | Out-String -Width 4096
    }
    $lastExit = Get-Variable -Name LASTEXITCODE -ErrorAction SilentlyContinue
    $exitCode = 0
    if ($null -ne $lastExit -and $null -ne $lastExit.Value) {
        $exitCode = [int]$lastExit.Value
    }
    if ($exitCode -ne 0) {
        throw "$Name exited with code $exitCode`r`n$output"
    }
    return $output.Trim()
}

function Get-ToolField {
    param(
        [string]$Text,
        [string]$Name
    )

    if ([string]::IsNullOrWhiteSpace($Text)) {
        return ""
    }

    $pattern = "(?m)^[ \t]*" + [regex]::Escape($Name) + "[ \t]*:[ \t]*([^\r\n]*)"
    $match = [regex]::Match($Text, $pattern)
    if (-not $match.Success) {
        return ""
    }
    return $match.Groups[1].Value.Trim()
}

function Convert-StatusText {
    param([string]$Status)

    switch ($Status) {
        "started" { return "Running" }
        "running" { return "Running" }
        "already_running" { return "Already running" }
        "starting" { return "Starting" }
        "launcher_only" { return "Starting" }
        "stopped" { return "Stopped" }
        "not_running" { return "Stopped" }
        "not_started" { return "Not started" }
        "exited" { return "Exited" }
        "failed_to_start" { return "Failed to start" }
        "exited_early" { return "Exited early" }
        default {
            if ([string]::IsNullOrWhiteSpace($Status)) {
                return "Unknown"
            }
            return $Status
        }
    }
}

function Convert-LastEventText {
    param([string]$Line)

    if ([string]::IsNullOrWhiteSpace($Line)) {
        return ""
    }

    $action = ""
    $reason = ""
    if ($Line -match "(?:^|\s)action=([^\s]+)") {
        $action = $matches[1]
    }
    if ($Line -match "(?:^|\s)reason=(.*)$") {
        $reason = $matches[1].Trim()
    }

    if ($action -and $reason) {
        return "$action - $reason"
    }
    if ($action) {
        return $action
    }
    return $Line
}

function Format-StatusOutput {
    param(
        [string]$Raw,
        [string]$Prefix = ""
    )

    $status = Get-ToolField $Raw "status"
    $displayStatus = Convert-StatusText $status
    $runnerAlive = Get-ToolField $Raw "runnerAlive"
    $launcherAlive = Get-ToolField $Raw "launcherAlive"
    $exitCode = Get-ToolField $Raw "exitCode"
    $runDir = Get-ToolField $Raw "runDir"

    $lines = @()
    if ($Prefix) {
        $lines += Localize $Prefix
    }
    $lines += "$(Localize 'Monitor'): $(Localize $displayStatus)"
    if ($runnerAlive -or $launcherAlive) {
        $runnerText = if ($runnerAlive -eq "True") { "active" } else { "inactive" }
        $launcherText = if ($launcherAlive -eq "True") { "active" } else { "inactive" }
        $lines += "$(Localize 'Runner'): $(Localize $runnerText), $(Localize 'Launcher'): $(Localize $launcherText)"
    }
    if ($exitCode -and $exitCode -ne "") {
        $lines += "$(Localize 'Last exit code'): $exitCode"
    }
    if ($runDir) {
        $lines += "$(Localize 'Run folder'): $(Split-Path -Leaf $runDir)"
    }
    return ($lines -join "`r`n")
}

function Format-ToolOutputForDisplay {
    param(
        [string]$Label,
        [string]$Raw
    )

    switch ($Label) {
        "Start" { return Format-StatusOutput $Raw "Start command sent." }
        "Status" { return Format-StatusOutput $Raw }
        "Stop" { return Format-StatusOutput $Raw "Stop command sent." }
        "Self Test" {
            if ($Raw -match "Self test passed") {
                return "Self test passed."
            }
            return $Raw
        }
        default {
            if ([string]::IsNullOrWhiteSpace($Raw)) {
                return "$Label completed."
            }
            return $Raw
        }
    }
}

function Read-PaceSnapshot {
    $root = Get-PackageRoot
    if ($script:savedTarget -eq "auto") { return $null }
    $suffix = if ($script:savedKind -eq "usb") { "-usb-" + $script:savedTarget }
        elseif ($script:savedTarget -eq "127.0.0.1:5555") { "" } else { "-" + $script:savedTarget.Replace(":", "-") }
    $base = if ($script:isZak) { "zak-pace-r8" } else { "${script:settingsBoss}-pace" }
    $pacePath = Join-Path $root "work\$base$suffix.json"
    if (-not (Test-Path -LiteralPath $pacePath)) {
        return $null
    }
    try {
        $pace = Get-Content -LiteralPath $pacePath -Raw -Encoding UTF8 | ConvertFrom-Json
        $cfg = Read-RulesConfigObject
        $gates = @($cfg.level_gates | Sort-Object round | ForEach-Object { "$($_.round):$($_.min_lv)" })
        $saved = @($pace.profile.gates | ForEach-Object { "$($_[0]):$($_[1])" })
        if (($gates -join ",") -ne ($saved -join ",") -or $pace.profile.boss -ne $script:settingsBoss) { return $null }
        if ($script:isZak) {
            if ($pace.profile.goal.round -ne $cfg.final_goal.round -or $pace.profile.goal.lv -ne $cfg.final_goal.lv -or
                $pace.profile.tank -ne $cfg.prefer_tank_through_round) { return $null }
        } elseif ($script:settingsBoss -eq "classic") {
            if ($pace.profile.treant -ne $cfg.treant_revive_lv -or $pace.profile.idina -ne $cfg.idina_death_lv) { return $null }
        } elseif ($pace.profile.confirmations -ne $cfg.death_confirm_samples -or
                  $pace.profile.goal.round -ne $cfg.require_all_allies_alive_through_round -or
                  $pace.profile.goal.lv -ne $cfg.require_all_allies_alive_before_lv) { return $null }
        $roles = Read-FormationRoles
        foreach ($slot in $roles.Keys) {
            if ($pace.profile.formation.roles.$slot -ne $roles[$slot]) { return $null }
        }
        return $pace
    }
    catch {
        return $null
    }
}

function Parse-HpMapFromLog {
    param([string]$Line)
    $result = @{}
    if ([string]::IsNullOrWhiteSpace($Line)) {
        return $result
    }
    $match = [regex]::Match($Line, 'hp=\{([^}]*)\}')
    if (-not $match.Success) {
        return $result
    }
    $pairs = [regex]::Matches($match.Groups[1].Value, '(\d+)\s*:\s*(\d+)')
    foreach ($p in $pairs) {
        $result[[int]$p.Groups[1].Value] = [int]$p.Groups[2].Value
    }
    return $result
}

function Convert-Brush {
    param([string]$Hex)
    $brush = (New-Object System.Windows.Media.BrushConverter).ConvertFromString($Hex)
    $brush.Freeze()
    return $brush
}

Test-SettingsCore

$script:dot = [char]0x00B7
$script:gte = [char]0x2265
$producerNoticeText = "$([char]0x88FD)$([char]0x4F5C)$([char]0x8005):Elias"
$redistributionNoticeText = "$([char]0x672A)$([char]0x7D93)$([char]0x540C)$([char]0x610F)$([char]0xFF0C)$([char]0x8ACB)$([char]0x52FF)$([char]0x8F49)$([char]0x8F09)"
$script:copyrightFullText = "$producerNoticeText  $redistributionNoticeText"

$brushWindowBg      = Convert-Brush "#12100E"
$brushHeaderBg      = Convert-Brush "#161310"
$brushSurface       = Convert-Brush "#1A1714"
$brushRecessed      = Convert-Brush "#141210"
$brushHover         = Convert-Brush "#231F1B"
$brushBorder        = Convert-Brush "#2D2721"
$brushBorderStrong  = Convert-Brush "#4A3E31"
$brushTextPrimary   = Convert-Brush "#F2EDE2"
$brushTextMuted     = Convert-Brush "#AEA292"
$brushTextSubtle    = Convert-Brush "#8E8374"
$brushAccent        = Convert-Brush "#C99A4E"
$brushAccentLight   = Convert-Brush "#E3B86B"
$brushAccentSoft    = Convert-Brush "#282015"
$brushSuccess       = Convert-Brush "#46B58B"
$brushWarning       = Convert-Brush "#E0A33E"
$brushWarningSoft   = Convert-Brush "#2A2012"
$brushDanger        = Convert-Brush "#DF6354"
$brushDangerSolid   = Convert-Brush "#C24F42"
$brushDangerSoft    = Convert-Brush "#261715"
$brushDangerBorder  = Convert-Brush "#693730"
$brushDarkInk       = Convert-Brush "#12100E"
$brushHexEmpty      = Convert-Brush "#171411"
$brushHexBorder     = Convert-Brush "#383028"
$brushHexPet        = Convert-Brush "#14120F"
$brushTransparent   = [System.Windows.Media.Brushes]::Transparent

$fontDisplay = New-Object System.Windows.Media.FontFamily("Bahnschrift, Segoe UI")
$fontBody = New-Object System.Windows.Media.FontFamily("Segoe UI, Microsoft JhengHei UI")

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        xmlns:shell="clr-namespace:System.Windows.Shell;assembly=PresentationFramework"
        Title="SoulsAutoRunner"
        Width="1080" Height="760"
        MinWidth="960" MinHeight="720"
        WindowStartupLocation="CenterScreen"
        Background="#12100E"
        Foreground="#F2EDE2"
        FontFamily="Segoe UI, Microsoft JhengHei UI"
        FontSize="13.5"
        TextOptions.TextFormattingMode="Display"
        TextOptions.TextRenderingMode="ClearType"
        UseLayoutRounding="True"
        SnapsToDevicePixels="True"
        WindowStyle="None"
        AllowsTransparency="False"
        ResizeMode="CanResize">

  <shell:WindowChrome.WindowChrome>
    <shell:WindowChrome CaptionHeight="56"
                        CornerRadius="0"
                        GlassFrameThickness="0"
                        ResizeBorderThickness="6"
                        UseAeroCaptionButtons="False"/>
  </shell:WindowChrome.WindowChrome>

  <Window.Resources>
    <SolidColorBrush x:Key="WindowBg" Color="#12100E"/>
    <SolidColorBrush x:Key="HeaderBg" Color="#161310"/>
    <SolidColorBrush x:Key="Surface" Color="#1A1714"/>
    <SolidColorBrush x:Key="Recessed" Color="#141210"/>
    <SolidColorBrush x:Key="BorderBrushDark" Color="#2D2721"/>
    <SolidColorBrush x:Key="BorderStrong" Color="#4A3E31"/>
    <SolidColorBrush x:Key="TextPrimary" Color="#F2EDE2"/>
    <SolidColorBrush x:Key="TextMuted" Color="#AEA292"/>
    <SolidColorBrush x:Key="TextSubtle" Color="#8E8374"/>
    <SolidColorBrush x:Key="Accent" Color="#C99A4E"/>
    <SolidColorBrush x:Key="AccentHover" Color="#DCA95A"/>
    <SolidColorBrush x:Key="AccentPress" Color="#B6873D"/>
    <SolidColorBrush x:Key="Success" Color="#46B58B"/>
    <SolidColorBrush x:Key="Warning" Color="#E0A33E"/>
    <SolidColorBrush x:Key="Danger" Color="#DF6354"/>

    <Style TargetType="ScrollBar">
      <Setter Property="Width" Value="6"/>
      <Setter Property="MinWidth" Value="6"/>
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="ScrollBar">
            <Track x:Name="PART_Track" IsDirectionReversed="True">
              <Track.Thumb>
                <Thumb>
                  <Thumb.Template>
                    <ControlTemplate TargetType="Thumb">
                      <Border Background="#3B332B" CornerRadius="3" Margin="1,2"/>
                    </ControlTemplate>
                  </Thumb.Template>
                </Thumb>
              </Track.Thumb>
            </Track>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="PrimaryButton" TargetType="Button">
      <Setter Property="Background" Value="#C99A4E"/>
      <Setter Property="Foreground" Value="#12100E"/>
      <Setter Property="BorderBrush" Value="#C99A4E"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Padding" Value="18,8"/>
      <Setter Property="Height" Value="38"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd"
                    Background="{TemplateBinding Background}"
                    BorderBrush="{TemplateBinding BorderBrush}"
                    BorderThickness="{TemplateBinding BorderThickness}"
                    CornerRadius="6"
                    Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center" RecognizesAccessKey="True"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#DCA95A"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#DCA95A"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#B6873D"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#B6873D"/>
              </Trigger>
              <Trigger Property="IsEnabled" Value="False">
                <Setter TargetName="Bd" Property="Background" Value="#312B25"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#3A332C"/>
                <Setter Property="Foreground" Value="#807568"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#F2EDE2"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="SecondaryButton" TargetType="Button">
      <Setter Property="Background" Value="#211D19"/>
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="BorderBrush" Value="#3B332B"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Padding" Value="16,8"/>
      <Setter Property="Height" Value="38"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd"
                    Background="{TemplateBinding Background}"
                    BorderBrush="{TemplateBinding BorderBrush}"
                    BorderThickness="{TemplateBinding BorderThickness}"
                    CornerRadius="6"
                    Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center" RecognizesAccessKey="True"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#2B251F"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#54473A"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#1B1814"/>
              </Trigger>
              <Trigger Property="IsEnabled" Value="False">
                <Setter Property="Foreground" Value="#7A7064"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#2A241E"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#C99A4E"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="DangerButton" TargetType="Button">
      <Setter Property="Background" Value="#241614"/>
      <Setter Property="Foreground" Value="#EDACA3"/>
      <Setter Property="BorderBrush" Value="#63352F"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Padding" Value="18,8"/>
      <Setter Property="Height" Value="38"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd"
                    Background="{TemplateBinding Background}"
                    BorderBrush="{TemplateBinding BorderBrush}"
                    BorderThickness="{TemplateBinding BorderThickness}"
                    CornerRadius="6"
                    Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center" RecognizesAccessKey="True"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#B94B3F"/>
                <Setter TargetName="Bd" Property="BorderBrush" Value="#D46053"/>
                <Setter Property="Foreground" Value="#FFF8F5"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#9E3D33"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#F2EDE2"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="GhostLinkButton" TargetType="Button">
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="Foreground" Value="#AEA292"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="FontWeight" Value="Medium"/>
      <Setter Property="FontSize" Value="13"/>
      <Setter Property="Padding" Value="10,6"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd"
                    Background="{TemplateBinding Background}"
                    CornerRadius="5"
                    Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center" RecognizesAccessKey="True"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#241F1A"/>
                <Setter Property="Foreground" Value="#F2EDE2"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#2E2822"/>
                <Setter Property="Foreground" Value="#E3B86B"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#241F1A"/>
                <Setter Property="Foreground" Value="#E3B86B"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="NavTab" TargetType="RadioButton">
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="Foreground" Value="#9E9282"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="FontWeight" Value="Medium"/>
      <Setter Property="Padding" Value="14,0"/>
      <Setter Property="Height" Value="56"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="shell:WindowChrome.IsHitTestVisibleInChrome" Value="True"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="RadioButton">
            <Grid Background="Transparent">
              <ContentPresenter HorizontalAlignment="Center"
                                VerticalAlignment="Center"
                                Margin="{TemplateBinding Padding}"/>
              <Rectangle x:Name="Indicator"
                         Height="2"
                         VerticalAlignment="Bottom"
                         HorizontalAlignment="Stretch"
                         Margin="10,0"
                         Fill="#C99A4E"
                         Opacity="0"/>
            </Grid>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter Property="Foreground" Value="#F2EDE2"/>
              </Trigger>
              <Trigger Property="IsChecked" Value="True">
                <Setter Property="Foreground" Value="#F2EDE2"/>
                <Setter Property="FontWeight" Value="SemiBold"/>
                <Setter TargetName="Indicator" Property="Opacity" Value="1"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="ProfileTab" TargetType="RadioButton">
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Foreground" Value="#C8BEAE"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Height" Value="30"/>
      <Setter Property="Padding" Value="16,0"/>
      <Setter Property="Margin" Value="2,0"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="RadioButton">
            <Border x:Name="Tab" Background="Transparent" BorderThickness="1"
                    CornerRadius="5" Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Tab" Property="Background" Value="#29241F"/>
                <Setter Property="Foreground" Value="#F2EDE2"/>
              </Trigger>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="Tab" Property="Background" Value="#362C1D"/>
                <Setter TargetName="Tab" Property="BorderBrush" Value="#876636"/>
                <Setter Property="Foreground" Value="#F0C782"/>
                <Setter Property="FontWeight" Value="SemiBold"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="CaptionButton" TargetType="Button">
      <Setter Property="Width" Value="42"/>
      <Setter Property="Height" Value="56"/>
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="Foreground" Value="#9E9282"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="shell:WindowChrome.IsHitTestVisibleInChrome" Value="True"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd" Background="{TemplateBinding Background}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#25201B"/>
                <Setter Property="Foreground" Value="#F2EDE2"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#302A23"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="CloseCaptionButton" TargetType="Button" BasedOn="{StaticResource CaptionButton}">
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd" Background="{TemplateBinding Background}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#B94B3F"/>
                <Setter Property="Foreground" Value="#FFFFFF"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#993A30"/>
                <Setter Property="Foreground" Value="#FFFFFF"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="ToggleSwitch" TargetType="CheckBox">
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="VerticalContentAlignment" Value="Center"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="CheckBox">
            <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
              <Border x:Name="Track"
                      Width="40" Height="22"
                      CornerRadius="11"
                      Background="#2E2822"
                      BorderBrush="#423930"
                      BorderThickness="1"
                      VerticalAlignment="Center">
                <Ellipse x:Name="Thumb"
                         Width="16" Height="16"
                         Fill="#C9BFAF"
                         HorizontalAlignment="Left"
                         VerticalAlignment="Center"
                         Margin="2,0,0,0"/>
              </Border>
              <ContentPresenter Margin="10,0,0,0"
                                VerticalAlignment="Center"
                                RecognizesAccessKey="True"/>
            </StackPanel>
            <ControlTemplate.Triggers>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="Track" Property="Background" Value="#C99A4E"/>
                <Setter TargetName="Track" Property="BorderBrush" Value="#C99A4E"/>
                <Setter TargetName="Thumb" Property="Fill" Value="#12100E"/>
                <Setter TargetName="Thumb" Property="HorizontalAlignment" Value="Right"/>
                <Setter TargetName="Thumb" Property="Margin" Value="0,0,2,0"/>
              </Trigger>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Track" Property="BorderBrush" Value="#C99A4E"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="GateCheck" TargetType="CheckBox">
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="VerticalContentAlignment" Value="Center"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="CheckBox">
            <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
              <Border x:Name="Box"
                      Width="18" Height="18"
                      CornerRadius="4"
                      Background="#141210"
                      BorderBrush="#4A3F34"
                      BorderThickness="1"
                      VerticalAlignment="Center">
                <Path x:Name="Tick"
                      Data="M3.5,9.2 L7.2,12.8 L14.2,5.2"
                      Stroke="#12100E"
                      StrokeThickness="2"
                      StrokeStartLineCap="Round"
                      StrokeEndLineCap="Round"
                      StrokeLineJoin="Round"
                      Opacity="0"/>
              </Border>
              <ContentPresenter Margin="9,0,0,0"
                                VerticalAlignment="Center"/>
            </StackPanel>
            <ControlTemplate.Triggers>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="Box" Property="Background" Value="#C99A4E"/>
                <Setter TargetName="Box" Property="BorderBrush" Value="#C99A4E"/>
                <Setter TargetName="Tick" Property="Opacity" Value="1"/>
              </Trigger>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Box" Property="BorderBrush" Value="#C99A4E"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="DarkTextBox" TargetType="TextBox">
      <Setter Property="Background" Value="#141210"/>
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="BorderBrush" Value="#352E27"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="CaretBrush" Value="#C99A4E"/>
      <Setter Property="SelectionBrush" Value="#634B26"/>
      <Setter Property="Padding" Value="11,7"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Height" Value="38"/>
      <Setter Property="VerticalContentAlignment" Value="Center"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="TextBox">
            <Border x:Name="Bd"
                    Background="{TemplateBinding Background}"
                    BorderBrush="{TemplateBinding BorderBrush}"
                    BorderThickness="{TemplateBinding BorderThickness}"
                    CornerRadius="6">
              <ScrollViewer x:Name="PART_ContentHost" Margin="0" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#54473A"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#C99A4E"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="DarkComboItem" TargetType="ComboBoxItem">
      <Setter Property="Background" Value="#1A1714"/>
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="Padding" Value="12,8"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="ComboBoxItem">
            <Border x:Name="Bd" Background="{TemplateBinding Background}" Padding="{TemplateBinding Padding}">
              <ContentPresenter/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsHighlighted" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#2A231B"/>
                <Setter Property="Foreground" Value="#E3B86B"/>
              </Trigger>
              <Trigger Property="IsSelected" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#31271A"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="DarkComboBox" TargetType="ComboBox">
      <Setter Property="Background" Value="#141210"/>
      <Setter Property="Foreground" Value="#F2EDE2"/>
      <Setter Property="BorderBrush" Value="#352E27"/>
      <Setter Property="BorderThickness" Value="1"/>
      <Setter Property="FontSize" Value="13.5"/>
      <Setter Property="Height" Value="38"/>
      <Setter Property="ItemContainerStyle" Value="{StaticResource DarkComboItem}"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="ComboBox">
            <Grid>
              <Border x:Name="Bd"
                      Background="{TemplateBinding Background}"
                      BorderBrush="{TemplateBinding BorderBrush}"
                      BorderThickness="{TemplateBinding BorderThickness}"
                      CornerRadius="6"/>
              <Grid>
                <Grid.ColumnDefinitions>
                  <ColumnDefinition Width="*"/>
                  <ColumnDefinition Width="34"/>
                </Grid.ColumnDefinitions>
                <TextBox x:Name="PART_EditableTextBox"
                         Grid.Column="0"
                         Background="Transparent"
                         Foreground="#F2EDE2"
                         CaretBrush="#C99A4E"
                         SelectionBrush="#634B26"
                         BorderThickness="0"
                         Padding="11,0,4,0"
                         VerticalContentAlignment="Center"
                         FontSize="13.5"
                         IsReadOnly="{TemplateBinding IsReadOnly}"/>
                <ToggleButton Grid.Column="1"
                              Focusable="False"
                              Background="Transparent"
                              BorderThickness="0"
                              Cursor="Hand"
                              IsChecked="{Binding IsDropDownOpen, Mode=TwoWay, RelativeSource={RelativeSource TemplatedParent}}">
                  <ToggleButton.Template>
                    <ControlTemplate TargetType="ToggleButton">
                      <Border Background="Transparent">
                        <Path Data="M0,0 L4.5,4.5 L9,0"
                              Stroke="#AEA292"
                              StrokeThickness="1.6"
                              StrokeStartLineCap="Round"
                              StrokeEndLineCap="Round"
                              StrokeLineJoin="Round"
                              HorizontalAlignment="Center"
                              VerticalAlignment="Center"/>
                      </Border>
                    </ControlTemplate>
                  </ToggleButton.Template>
                </ToggleButton>
              </Grid>
              <Popup x:Name="PART_Popup"
                     Placement="Bottom"
                     IsOpen="{TemplateBinding IsDropDownOpen}"
                     AllowsTransparency="True"
                     Focusable="False"
                     PopupAnimation="Fade">
                <Border Background="#1A1714"
                        BorderBrush="#4A3E31"
                        BorderThickness="1"
                        CornerRadius="6"
                        Margin="0,4,0,0"
                        MinWidth="{TemplateBinding ActualWidth}"
                        MaxHeight="240">
                  <ScrollViewer VerticalScrollBarVisibility="Auto">
                    <StackPanel IsItemsHost="True"/>
                  </ScrollViewer>
                </Border>
              </Popup>
            </Grid>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#54473A"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocusWithin" Value="True">
                <Setter TargetName="Bd" Property="BorderBrush" Value="#C99A4E"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key="StepButton" TargetType="Button">
      <Setter Property="Width" Value="24"/>
      <Setter Property="Height" Value="28"/>
      <Setter Property="Background" Value="Transparent"/>
      <Setter Property="Foreground" Value="#AEA292"/>
      <Setter Property="BorderThickness" Value="0"/>
      <Setter Property="FontSize" Value="14"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Focusable" Value="False"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="Bd" Background="{TemplateBinding Background}" CornerRadius="4">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#2D2721"/>
                <Setter Property="Foreground" Value="#F2EDE2"/>
              </Trigger>
              <Trigger Property="IsPressed" Value="True">
                <Setter TargetName="Bd" Property="Background" Value="#3A322A"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>

  <Border BorderBrush="#2D2721" BorderThickness="1" Background="#12100E">
    <Grid>
      <Grid.RowDefinitions>
        <RowDefinition Height="56"/>
        <RowDefinition Height="46"/>
        <RowDefinition Height="*"/>
        <RowDefinition Height="34"/>
      </Grid.RowDefinitions>

      <!-- Top single-line navigation header -->
      <Border Grid.Row="0" Background="#161310" BorderBrush="#2A241E" BorderThickness="0,0,0,1">
        <Grid>
          <Grid.ColumnDefinitions>
            <ColumnDefinition Width="Auto"/>
            <ColumnDefinition Width="Auto"/>
            <ColumnDefinition Width="*"/>
            <ColumnDefinition Width="Auto"/>
            <ColumnDefinition Width="Auto"/>
          </Grid.ColumnDefinitions>

          <StackPanel Grid.Column="0" Orientation="Horizontal" VerticalAlignment="Center" Margin="22,0,28,0">
            <Path Data="M9,1 L17,9 L9,17 L1,9 Z"
                  Stroke="#C99A4E"
                  StrokeThickness="1.8"
                  Fill="#282015"
                  Width="18" Height="18"
                  VerticalAlignment="Center"
                  Margin="0,0,10,0"/>
            <TextBlock Text="SoulsAutoRunner"
                       FontFamily="Bahnschrift, Segoe UI"
                       FontSize="18"
                       FontWeight="SemiBold"
                       Foreground="#F2EDE2"
                       VerticalAlignment="Center"/>
          </StackPanel>

          <StackPanel Grid.Column="1" Orientation="Horizontal" VerticalAlignment="Stretch">
            <RadioButton x:Name="NavDashboard" Style="{StaticResource NavTab}" Content="Dashboard" GroupName="MainNav" IsChecked="True"/>
            <RadioButton x:Name="NavGates" Style="{StaticResource NavTab}" Content="LV Gates" GroupName="MainNav"/>
            <RadioButton x:Name="NavFormation" Style="{StaticResource NavTab}" Content="Formation" GroupName="MainNav"/>
            <RadioButton x:Name="NavEmulator" Style="{StaticResource NavTab}" Content="Device" GroupName="MainNav"/>
          </StackPanel>

          <TextBlock x:Name="HeaderMetaText"
                     Grid.Column="3"
                     Text="Classic mode" TextTrimming="CharacterEllipsis" MaxWidth="148"
                     Foreground="#AEA292"
                     FontSize="13"
                     Typography.NumeralAlignment="Tabular"
                     VerticalAlignment="Center"
                     Margin="12,0,16,0"/>

          <StackPanel Grid.Column="4" Orientation="Horizontal" VerticalAlignment="Stretch">
            <Button x:Name="BtnMin" Style="{StaticResource CaptionButton}" ToolTip="Minimize">
              <Rectangle Width="10" Height="1.3" Fill="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}"/>
            </Button>
            <Button x:Name="BtnMax" Style="{StaticResource CaptionButton}" ToolTip="Maximize">
              <Rectangle Width="9.5" Height="9.5" Stroke="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}" StrokeThickness="1.3"/>
            </Button>
            <Button x:Name="BtnClose" Style="{StaticResource CloseCaptionButton}" ToolTip="Close">
              <Path Data="M0,0 L9,9 M9,0 L0,9" Stroke="{Binding Foreground, RelativeSource={RelativeSource AncestorType=Button}}" StrokeThickness="1.4" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/>
            </Button>
          </StackPanel>
        </Grid>
      </Border>

      <Border Grid.Row="1" BorderBrush="#2D2721" BorderThickness="0,0,0,1" Padding="24,0" Background="#191613">
        <DockPanel LastChildFill="True">
          <StackPanel DockPanel.Dock="Right" Orientation="Horizontal" VerticalAlignment="Center">
            <RadioButton x:Name="LangZh" Style="{StaticResource ProfileTab}" GroupName="Language" Tag="zh-TW" Padding="10,0" Content="&#32321;&#20013;"/>
            <RadioButton x:Name="LangEn" Style="{StaticResource ProfileTab}" GroupName="Language" Tag="en" Padding="10,0" Content="EN"/>
          </StackPanel>
          <StackPanel DockPanel.Dock="Left" Orientation="Horizontal" VerticalAlignment="Center">
            <TextBlock Text="Boss" Foreground="#B7AB99" Margin="0,0,10,0" VerticalAlignment="Center"/>
            <RadioButton x:Name="BossTree" Style="{StaticResource ProfileTab}" GroupName="Boss" Tag="classic" Content="Zoltan &#183; Tree"/>
            <RadioButton x:Name="BossRed" Style="{StaticResource ProfileTab}" GroupName="Boss" Tag="red_boss" Content="Adun &#183; Red Boss"/>
            <RadioButton x:Name="BossZak" Style="{StaticResource ProfileTab}" GroupName="Boss" Tag="zak" Content="Zak &#183; Void Beast"/>
            <Border Width="1" Height="16" Background="#403830" Margin="16,0"/>
            <TextBlock x:Name="PaceModeLabel" VerticalAlignment="Center" Foreground="#BEAF9B" FontSize="13"/>
          </StackPanel>
          <TextBlock x:Name="LiveBossLabel" Foreground="#81C9A4" VerticalAlignment="Center" Margin="12,0" TextAlignment="Right" TextTrimming="CharacterEllipsis"/>
        </DockPanel>
      </Border>

      <!-- Main content pages -->
      <Grid Grid.Row="2">

        <!-- Page 1: Dashboard -->
        <Grid x:Name="PageDashboard" Margin="24,18,24,18">
          <Grid.ColumnDefinitions>
            <ColumnDefinition Width="1.38*"/>
            <ColumnDefinition Width="20"/>
            <ColumnDefinition Width="1*"/>
          </Grid.ColumnDefinitions>

          <!-- Left column: Live monitor + Current setup -->
          <Grid Grid.Column="0">
            <Grid.RowDefinitions>
              <RowDefinition Height="Auto"/>
              <RowDefinition Height="14"/>
              <RowDefinition Height="*"/>
            </Grid.RowDefinitions>

            <!-- Monitor panel -->
            <Border Grid.Row="0"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="22,16,22,12">
              <StackPanel>
                <Grid>
                  <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="*"/>
                    <ColumnDefinition Width="Auto"/>
                  </Grid.ColumnDefinitions>
                  <TextBlock Text="Monitor"
                             FontSize="17"
                             FontWeight="SemiBold"
                             Foreground="#F2EDE2"/>
                  <TextBlock x:Name="MonitorStateMeta"
                             Grid.Column="1"
                             Text="Checking"
                             FontSize="13"
                             Foreground="#AEA292"
                             VerticalAlignment="Center"
                             Typography.NumeralAlignment="Tabular"/>
                </Grid>

                <TextBlock x:Name="StatusHeroText"
                           Text="Checking..."
                           FontFamily="Bahnschrift, Segoe UI"
                           FontSize="36"
                           FontWeight="SemiBold"
                           Foreground="#E0A33E"
                           Typography.NumeralAlignment="Tabular"
                           Margin="0,6,0,2"/>

                <TextBlock x:Name="StatusDetailText"
                           Text="Start keeps this window open so Stop stays available."
                           FontSize="13.5"
                           Foreground="#AEA292"
                           TextWrapping="Wrap"
                           Typography.NumeralAlignment="Tabular"/>

                <!-- Zak progress rail -->
                <StackPanel x:Name="ZakProgressPanel" Visibility="Collapsed" Margin="0,12,0,0">
                  <Grid x:Name="ZakRailContainer" Height="16" Margin="0,0,0,4">
                    <Border Height="6"
                            CornerRadius="3"
                            Background="#141210"
                            VerticalAlignment="Center"/>
                    <Border x:Name="ZakRailFill"
                            Height="6"
                            CornerRadius="3"
                            HorizontalAlignment="Left"
                            Width="0"
                            VerticalAlignment="Center">
                      <Border.Background>
                        <LinearGradientBrush StartPoint="0,0" EndPoint="1,0">
                          <GradientStop Color="#46B58B" Offset="0"/>
                          <GradientStop Color="#C99A4E" Offset="1"/>
                        </LinearGradientBrush>
                      </Border.Background>
                    </Border>
                    <Canvas x:Name="ZakRailTicks" Height="16" VerticalAlignment="Center"/>
                  </Grid>
                  <WrapPanel x:Name="ZakMilestonesPanel" Margin="0,2,0,0"/>

                  <Rectangle Height="1" Fill="#28221D" Margin="0,10,0,8"/>
                  <TextBlock Text="Squad health estimate"
                             FontSize="13"
                             Foreground="#8E8374"
                             Margin="0,0,0,6"/>
                  <Grid x:Name="SquadBarsGrid">
                    <Grid.ColumnDefinitions>
                      <ColumnDefinition Width="*"/>
                      <ColumnDefinition Width="12"/>
                      <ColumnDefinition Width="*"/>
                      <ColumnDefinition Width="12"/>
                      <ColumnDefinition Width="*"/>
                      <ColumnDefinition Width="12"/>
                      <ColumnDefinition Width="*"/>
                      <ColumnDefinition Width="12"/>
                      <ColumnDefinition Width="*"/>
                    </Grid.ColumnDefinitions>
                  </Grid>
                </StackPanel>

                <Rectangle Height="1" Fill="#28221D" Margin="0,10,0,10"/>

                <!-- Primary controls -->
                <Grid>
                  <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="Auto"/>
                    <ColumnDefinition Width="12"/>
                    <ColumnDefinition Width="Auto"/>
                    <ColumnDefinition Width="*"/>
                  </Grid.ColumnDefinitions>
                  <Button x:Name="BtnStart" Grid.Column="0" Style="{StaticResource PrimaryButton}" Content="Start" MinWidth="116" Height="36"/>
                  <Button x:Name="BtnStop" Grid.Column="2" Style="{StaticResource DangerButton}" Content="Stop" MinWidth="104" Height="36"/>
                  <TextBlock x:Name="StartGuardText"
                             Grid.Column="3"
                             Text=""
                             FontSize="13"
                             Foreground="#E0A33E"
                             VerticalAlignment="Center"
                             Margin="14,0,0,0"
                             TextWrapping="Wrap"/>
                </Grid>

                <!-- Quiet utility toolbar -->
                <StackPanel Orientation="Horizontal" Margin="-10,8,0,0">
                  <Button x:Name="BtnStatus" Style="{StaticResource GhostLinkButton}" Content="Status"/>
                  <Button x:Name="BtnSummary" Style="{StaticResource GhostLinkButton}" Content="Summary" Margin="4,0,0,0"/>
                  <Button x:Name="BtnOpenFolder" Style="{StaticResource GhostLinkButton}" Content="Open Folder" Margin="4,0,0,0"/>
                  <Button x:Name="BtnSelfTest" Style="{StaticResource GhostLinkButton}" Content="Self Test" Margin="4,0,0,0"/>
                </StackPanel>
              </StackPanel>
            </Border>

            <!-- Current setup summary panel -->
            <Border Grid.Row="2"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="22,16,22,14">
              <Grid>
                <Grid.RowDefinitions>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="*"/>
                  <RowDefinition Height="Auto"/>
                </Grid.RowDefinitions>
                <TextBlock Grid.Row="0"
                           Text="Current setup"
                           FontSize="17"
                           FontWeight="SemiBold"
                           Foreground="#F2EDE2"
                           Margin="0,0,0,6"/>
                <ScrollViewer Grid.Row="1" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled">
                  <ScrollViewer.Resources>
                    <Style TargetType="ScrollBar">
                      <Setter Property="Width" Value="6"/>
                      <Setter Property="MinWidth" Value="6"/>
                      <Setter Property="Background" Value="Transparent"/>
                      <Setter Property="Template">
                        <Setter.Value>
                          <ControlTemplate TargetType="ScrollBar">
                            <Track x:Name="PART_Track" IsDirectionReversed="True">
                              <Track.DecreaseRepeatButton>
                                <RepeatButton Command="ScrollBar.LineUpCommand" Opacity="0" Focusable="False"/>
                              </Track.DecreaseRepeatButton>
                              <Track.IncreaseRepeatButton>
                                <RepeatButton Command="ScrollBar.LineDownCommand" Opacity="0" Focusable="False"/>
                              </Track.IncreaseRepeatButton>
                              <Track.Thumb>
                                <Thumb>
                                  <Thumb.Template>
                                    <ControlTemplate TargetType="Thumb">
                                      <Border Background="#3B332B" CornerRadius="3" Margin="1,2"/>
                                    </ControlTemplate>
                                  </Thumb.Template>
                                </Thumb>
                              </Track.Thumb>
                            </Track>
                          </ControlTemplate>
                        </Setter.Value>
                      </Setter>
                    </Style>
                  </ScrollViewer.Resources>
                  <StackPanel x:Name="SetupRowsPanel" VerticalAlignment="Top"/>
                </ScrollViewer>
                <Border Grid.Row="2" BorderBrush="#28221D" BorderThickness="0,1,0,0" Padding="0,12,0,0" Margin="0,8,0,0">
                  <CheckBox x:Name="ChkStartFromPrep"
                            Style="{StaticResource ToggleSwitch}"
                            Content="Auto start from prep during target runs"/>
                </Border>
              </Grid>
            </Border>
          </Grid>

          <!-- Right column: Portrait capture preview -->
          <Border Grid.Column="2"
                  Background="#1A1714"
                  BorderBrush="#2D2721"
                  BorderThickness="1"
                  CornerRadius="8"
                  Padding="24,22,24,20">
            <Grid>
              <Grid.RowDefinitions>
                <RowDefinition Height="Auto"/>
                <RowDefinition Height="*"/>
                <RowDefinition Height="Auto"/>
              </Grid.RowDefinitions>

              <TextBlock x:Name="VictoryTitleText"
                         Grid.Row="0"
                         Text="Victory capture"
                         FontSize="17"
                         FontWeight="SemiBold"
                         Foreground="#F2EDE2"
                         Margin="0,0,0,14"/>

              <Border x:Name="CaptureFrame"
                      Grid.Row="1"
                      Background="#0E0C0A"
                      BorderBrush="#28221D"
                      BorderThickness="1"
                      CornerRadius="6"
                      Cursor="Hand"
                      ToolTip="Click to open image"
                      ClipToBounds="True">
                <Grid>
                  <StackPanel x:Name="CaptureEmptyPanel"
                              HorizontalAlignment="Center"
                              VerticalAlignment="Center"
                              Margin="24">
                    <Path Data="M16,4 L28,16 L16,28 L4,16 Z M16,10 L22,16 L16,22 L10,16 Z"
                          Stroke="#3B332A"
                          StrokeThickness="1.5"
                          Width="32" Height="32"
                          HorizontalAlignment="Center"
                          Margin="0,0,0,12"/>
                    <TextBlock x:Name="CaptureEmptyText"
                               Text="No screenshot captured yet."
                               FontSize="13.5"
                               Foreground="#8E8374"
                               TextAlignment="Center"
                               TextWrapping="Wrap"/>
                  </StackPanel>
                  <Image x:Name="VictoryImage"
                         Stretch="Uniform"
                         RenderOptions.BitmapScalingMode="HighQuality"
                         Margin="0"/>
                </Grid>
              </Border>

              <StackPanel Grid.Row="2" Margin="0,16,0,0">
                <TextBlock x:Name="VictoryInfoText"
                           Text="No victory screenshot yet."
                           FontSize="13.5"
                           Foreground="#AEA292"
                           TextWrapping="Wrap"
                           LineHeight="20"
                           Typography.NumeralAlignment="Tabular"/>
                <TextBlock x:Name="VictoryHelpText"
                           Text="Shows the original top-right game LV crop when available."
                           FontSize="13"
                           Foreground="#8E8374"
                           TextWrapping="Wrap"
                           Margin="0,6,0,0"/>
              </StackPanel>
            </Grid>
          </Border>
        </Grid>

        <!-- Page 2: LV Gates -->
        <Grid x:Name="PageGates" Margin="24,14,24,14" Visibility="Collapsed">
          <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
          </Grid.RowDefinitions>

          <StackPanel Grid.Row="0" Margin="0,0,0,10">
            <TextBlock Text="Level gates"
                       FontSize="17"
                       FontWeight="SemiBold"
                       Foreground="#F2EDE2"/>
            <TextBlock x:Name="RulesHintText"
                       Text="Enable LV gates and death thresholds. Changes save automatically and running monitors reload them on the next decision."
                       FontSize="13.5"
                       Foreground="#AEA292"
                       Margin="0,4,0,0"
                       TextWrapping="Wrap"/>
          </StackPanel>

          <Grid Grid.Row="1">
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="1.42*"/>
              <ColumnDefinition Width="22"/>
              <ColumnDefinition Width="1*"/>
            </Grid.ColumnDefinitions>

            <!-- Left editor -->
            <Border Grid.Column="0"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="22,15,22,12">
              <Grid>
                <Grid.RowDefinitions>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="*"/>
                </Grid.RowDefinitions>

                <StackPanel Grid.Row="0">
                  <TextBlock x:Name="RulesListTitleText"
                             Text="Death restart thresholds"
                             FontSize="13.5"
                             FontWeight="SemiBold"
                             Foreground="#F2EDE2"/>
                  <TextBlock x:Name="DeathHintText"
                             Text="Death before the listed LV restarts immediately."
                             FontSize="13"
                             Foreground="#AEA292"
                             Margin="0,3,0,9"
                             TextWrapping="Wrap"/>
                  <CheckBox x:Name="ChkAdaptive" Style="{StaticResource GateCheck}" Margin="0,0,0,10"
                            Content="Adaptive pace" />
                  <StackPanel x:Name="RedDeathPanel" Orientation="Horizontal" Margin="0,0,0,10" Visibility="Collapsed">
                    <TextBlock Text="Death confirmation (samples)" Foreground="#AEA292" VerticalAlignment="Center" Margin="0,0,12,0"/>
                    <ContentControl x:Name="ConfirmHost"/>
                  </StackPanel>
                  <StackPanel x:Name="ClassicDeathInputsPanel" Orientation="Horizontal" Margin="0,0,0,10">
                    <TextBlock Text="Abala before LV" FontSize="13.5" Foreground="#AEA292" VerticalAlignment="Center" Margin="0,0,10,0"/>
                    <ContentControl x:Name="TreantLvHost"/>
                    <TextBlock Text="Idina before LV" FontSize="13.5" Foreground="#AEA292" VerticalAlignment="Center" Margin="14,0,10,0"/>
                    <ContentControl x:Name="IdinaLvHost"/>
                  </StackPanel>
                </StackPanel>

                <Border Grid.Row="1" BorderBrush="#28221D" BorderThickness="0,1,0,0" Padding="0,9,0,6">
                  <TextBlock Text="Round LV gates"
                             FontSize="13.5"
                             FontWeight="SemiBold"
                             Foreground="#F2EDE2"/>
                </Border>

                <ScrollViewer Grid.Row="2" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled">
                <Grid x:Name="RulesGrid" VerticalAlignment="Top">
                  <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="*"/>
                    <ColumnDefinition Width="14"/>
                    <ColumnDefinition Width="*"/>
                  </Grid.ColumnDefinitions>
                  <StackPanel x:Name="RulesColLeft" Grid.Column="0"/>
                  <StackPanel x:Name="RulesColRight" Grid.Column="2"/>
                </Grid>
                </ScrollViewer>
              </Grid>
            </Border>

            <!-- Right active rules + pace curve -->
            <Border Grid.Column="2"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="24,20,24,20">
              <Grid>
                <Grid.RowDefinitions>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="175"/>
                  <RowDefinition Height="*"/>
                  <RowDefinition Height="Auto"/>
                </Grid.RowDefinitions>

                <TextBlock Grid.Row="0"
                           Text="Active rules"
                           FontSize="13.5"
                           FontWeight="SemiBold"
                           Foreground="#F2EDE2"
                           Margin="0,0,0,12"/>

                <Border Grid.Row="1"
                        Background="#141210"
                        BorderBrush="#28221D"
                        BorderThickness="1"
                        CornerRadius="6"
                        Padding="12,10">
                  <Canvas x:Name="PaceChartCanvas" ClipToBounds="True"/>
                </Border>

                <TextBox x:Name="RulesInfoText"
                         Grid.Row="2"
                         IsReadOnly="True"
                         Background="Transparent"
                         BorderThickness="0"
                         Foreground="#AEA292"
                         FontSize="13.5"
                         TextWrapping="Wrap"
                         VerticalScrollBarVisibility="Auto"
                         Typography.NumeralAlignment="Tabular"
                         Margin="0,16,0,16"/>

                <StackPanel Grid.Row="3" Orientation="Horizontal">
                  <Button x:Name="BtnSaveRules" Style="{StaticResource PrimaryButton}" Content="Save LV Gates"/>
                  <Button x:Name="BtnResetRules" Style="{StaticResource SecondaryButton}" Content="Reset Defaults" Margin="10,0,0,0"/>
                </StackPanel>
              </Grid>
            </Border>
          </Grid>
        </Grid>

        <!-- Page 3: Formation (Classic mode) -->
        <Grid x:Name="PageFormation" Margin="24,22,24,20" Visibility="Collapsed">
          <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
          </Grid.RowDefinitions>

          <StackPanel Grid.Row="0" Margin="0,0,0,18">
            <TextBlock Text="Formation"
                       FontSize="17"
                       FontWeight="SemiBold"
                       Foreground="#F2EDE2"/>
            <TextBlock Text="Assign each character to grid 1 to 8. Select a character and click any hex slot, or enter the slot number directly. Grid P is pet-only."
                       FontSize="13.5"
                       Foreground="#AEA292"
                       Margin="0,4,0,0"
                       TextWrapping="Wrap"/>
          </StackPanel>

          <Grid Grid.Row="1">
            <Grid.ColumnDefinitions>
              <ColumnDefinition Width="360"/>
              <ColumnDefinition Width="22"/>
              <ColumnDefinition Width="*"/>
            </Grid.ColumnDefinitions>

            <Border Grid.Column="0"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="24,20,24,20">
              <Grid>
                <Grid.RowDefinitions>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="*"/>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="Auto"/>
                </Grid.RowDefinitions>
                <TextBlock Grid.Row="0"
                           Text="Characters"
                           FontSize="13.5"
                           FontWeight="SemiBold"
                           Foreground="#F2EDE2"
                           Margin="0,0,0,12"/>
                <ScrollViewer Grid.Row="1" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled">
                  <StackPanel x:Name="FormationListPanel"/>
                </ScrollViewer>
                <TextBlock x:Name="FormationConflictText"
                           Grid.Row="2"
                           Text=""
                           FontSize="13"
                           Foreground="#E0A33E"
                           TextWrapping="Wrap"
                           Margin="0,8,0,12"/>
                <StackPanel Grid.Row="3" Orientation="Horizontal">
                  <Button x:Name="BtnSaveFormation" Style="{StaticResource PrimaryButton}" Content="Save Formation"/>
                  <Button x:Name="BtnResetFormation" Style="{StaticResource SecondaryButton}" Content="Reset Default" Margin="10,0,0,0"/>
                </StackPanel>
              </Grid>
            </Border>

            <Border Grid.Column="2"
                    Background="#1A1714"
                    BorderBrush="#2D2721"
                    BorderThickness="1"
                    CornerRadius="8"
                    Padding="24,20,24,20">
              <Grid>
                <Grid.RowDefinitions>
                  <RowDefinition Height="Auto"/>
                  <RowDefinition Height="*"/>
                  <RowDefinition Height="Auto"/>
                </Grid.RowDefinitions>
                <Grid Grid.Row="0">
                  <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="*"/>
                    <ColumnDefinition Width="Auto"/>
                  </Grid.ColumnDefinitions>
                  <TextBlock Text="Battle grid preview"
                             FontSize="13.5"
                             FontWeight="SemiBold"
                             Foreground="#F2EDE2"/>
                  <TextBlock x:Name="FormationActiveHint"
                             Grid.Column="1"
                             Text="Click a character to reassign"
                             FontSize="13"
                             Foreground="#8E8374"/>
                </Grid>

                <Viewbox Grid.Row="1" Stretch="Uniform" MaxHeight="370" Margin="8,12">
                  <Canvas x:Name="FormationHexCanvas" Width="470" Height="310"/>
                </Viewbox>

                <TextBlock x:Name="FormationInfoText"
                           Grid.Row="2"
                           Text=""
                           FontSize="13.5"
                           Foreground="#AEA292"
                           Typography.NumeralAlignment="Tabular"
                           TextWrapping="Wrap"/>
              </Grid>
            </Border>
          </Grid>
        </Grid>

        <!-- Page 4: Android device -->
        <Grid x:Name="PageEmulator" Margin="24,22,24,20" Visibility="Collapsed">
          <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
          </Grid.RowDefinitions>

          <DockPanel Grid.Row="0" Margin="0,0,0,14" MaxWidth="860">
            <StackPanel DockPanel.Dock="Right" Orientation="Horizontal" VerticalAlignment="Center">
              <RadioButton x:Name="EmulatorMode" GroupName="DeviceMode" Style="{StaticResource ProfileTab}"
                           IsChecked="True" Tag="emulator" Content="Emulator"/>
              <RadioButton x:Name="UsbMode" GroupName="DeviceMode" Style="{StaticResource ProfileTab}"
                           Tag="usb" Content="USB phone"/>
            </StackPanel>
            <StackPanel>
              <TextBlock Text="Android device" FontSize="17" FontWeight="SemiBold" Foreground="#F2EDE2"/>
              <TextBlock x:Name="DeviceHint" FontSize="13.5" Foreground="#AEA292" TextWrapping="Wrap" Margin="0,4,10,0"/>
            </StackPanel>
          </DockPanel>

          <Border Grid.Row="1"
                  Background="#1A1714"
                  BorderBrush="#2D2721"
                  BorderThickness="1"
                  CornerRadius="8"
                  Padding="24,18,24,18"
                  MaxWidth="860"
                  HorizontalAlignment="Stretch">
            <StackPanel>
              <TextBlock Text="ADB executable"
                         FontSize="13.5"
                         FontWeight="SemiBold"
                         Foreground="#F2EDE2"
                         Margin="0,0,0,8"/>
              <Grid>
                <Grid.ColumnDefinitions>
                  <ColumnDefinition Width="*"/>
                  <ColumnDefinition Width="12"/>
                  <ColumnDefinition Width="130"/>
                </Grid.ColumnDefinitions>
                <TextBox x:Name="AdbInput" Grid.Column="0" Style="{StaticResource DarkTextBox}"/>
                <Button x:Name="BtnBrowseAdb" Grid.Column="2" Style="{StaticResource SecondaryButton}" Content="Browse..."/>
              </Grid>

              <TextBlock x:Name="TargetLabel"
                         FontSize="13.5"
                         FontWeight="SemiBold"
                         Foreground="#F2EDE2"
                         Margin="0,20,0,8"/>
              <Grid>
                <Grid.ColumnDefinitions>
                  <ColumnDefinition Width="*"/>
                  <ColumnDefinition Width="12"/>
                  <ColumnDefinition Width="130"/>
                </Grid.ColumnDefinitions>
                <ComboBox x:Name="DeviceCombo" Grid.Column="0" Style="{StaticResource DarkComboBox}" IsEditable="True"/>
                <Button x:Name="BtnRefreshDevices" Grid.Column="2" Style="{StaticResource SecondaryButton}" Content="Refresh"/>
              </Grid>

              <Rectangle Height="1" Fill="#28221D" Margin="0,16,0,14"/>

              <StackPanel Orientation="Horizontal">
                <Button x:Name="BtnTestSaveDevice" Style="{StaticResource PrimaryButton}" Content="Test &amp; Save" MinWidth="136"/>
                <Button x:Name="BtnRevertDevice" Style="{StaticResource SecondaryButton}" Content="Revert" MinWidth="104" Margin="10,0,0,0"/>
              </StackPanel>

              <Border x:Name="DeviceStatusBorder"
                      Background="#141210"
                      BorderBrush="#C99A4E"
                      BorderThickness="3,0,0,0"
                      CornerRadius="0,6,6,0"
                      Padding="16,14"
                      Margin="0,14,0,0">
                <ScrollViewer MaxHeight="74" VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Disabled">
                  <TextBlock x:Name="DeviceMessageText" FontSize="13.5" Foreground="#AEA292" TextWrapping="Wrap"
                             Typography.NumeralAlignment="Tabular"/>
                </ScrollViewer>
              </Border>
            </StackPanel>
          </Border>

          <StackPanel Grid.Row="2" Margin="4,18,0,0" MaxWidth="860" HorizontalAlignment="Stretch">
            <TextBlock x:Name="ConnectionHint" FontSize="13" Foreground="#AEA292" TextWrapping="Wrap" Margin="0,0,0,4"/>
            <TextBlock Text="Open the selected boss preparation screen. Test &amp; Save reads video only." FontSize="13" Foreground="#AEA292" TextWrapping="Wrap" Margin="0,0,0,4"/>
            <TextBlock Text="Saved changes take effect on the next Start. Active monitors keep their current target." FontSize="13" Foreground="#8E8374"/>
          </StackPanel>
        </Grid>

      </Grid>

      <!-- Bottom status / copyright footer -->
      <Border Grid.Row="3" Background="#141210" BorderBrush="#26211C" BorderThickness="0,1,0,0" Padding="22,0">
        <Grid>
          <Grid.ColumnDefinitions>
            <ColumnDefinition Width="*"/>
            <ColumnDefinition Width="Auto"/>
          </Grid.ColumnDefinitions>
          <TextBlock x:Name="FooterActivityText"
                     Grid.Column="0"
                     Text="Ready"
                     FontSize="13"
                     Foreground="#AEA292"
                     VerticalAlignment="Center"
                     TextTrimming="CharacterEllipsis"
                     Typography.NumeralAlignment="Tabular"/>
          <TextBlock x:Name="CopyrightText"
                     Grid.Column="1"
                     Text=""
                     FontSize="13"
                     Foreground="#8E8374"
                     VerticalAlignment="Center"
                     Margin="20,0,0,0"/>
        </Grid>
      </Border>
    </Grid>
  </Border>
</Window>
'@

# Remember the source labels so switching languages never recreates the window.
$script:uiStrings = @()
$xNamespace = "http://schemas.microsoft.com/winfx/2006/xaml"
foreach ($attr in $xaml.SelectNodes("//@Text | //@Content | //@ToolTip")) {
    if (-not $attr.Value -or -not $script:translations.PSObject.Properties[$attr.Value]) { continue }
    $node = $attr.OwnerElement
    $controlName = $node.GetAttribute("Name", $xNamespace)
    if (-not $controlName) {
        $controlName = "Caption" + $script:uiStrings.Count
        [void]$node.SetAttribute("Name", $xNamespace, $controlName)
    }
    $script:uiStrings += @{ Name = $controlName; Property = $attr.LocalName; Key = $attr.Value }
}
$reader = New-Object System.Xml.XmlNodeReader $xaml
$window = [System.Windows.Markup.XamlReader]::Load($reader)
$bossButtons = @($window.FindName("BossTree"), $window.FindName("BossRed"), $window.FindName("BossZak"))
$languageButtons = @($window.FindName("LangZh"), $window.FindName("LangEn"))
$paceModeLabel = $window.FindName("PaceModeLabel")
$liveBossLabel = $window.FindName("LiveBossLabel")
$chkAdaptive = $window.FindName("ChkAdaptive")
$redDeathPanel = $window.FindName("RedDeathPanel")

# Bind named controls
$navDashboard       = $window.FindName("NavDashboard")
$navGates           = $window.FindName("NavGates")
$navFormation       = $window.FindName("NavFormation")
$navEmulator        = $window.FindName("NavEmulator")
$headerMetaText     = $window.FindName("HeaderMetaText")
$btnMin             = $window.FindName("BtnMin")
$btnMax             = $window.FindName("BtnMax")
$btnClose           = $window.FindName("BtnClose")

$pageDashboard      = $window.FindName("PageDashboard")
$pageGates          = $window.FindName("PageGates")
$pageFormation      = $window.FindName("PageFormation")
$pageEmulator       = $window.FindName("PageEmulator")

$monitorStateMeta   = $window.FindName("MonitorStateMeta")
$statusHeroText     = $window.FindName("StatusHeroText")
$statusDetailText   = $window.FindName("StatusDetailText")
$zakProgressPanel   = $window.FindName("ZakProgressPanel")
$zakRailContainer   = $window.FindName("ZakRailContainer")
$zakRailFill        = $window.FindName("ZakRailFill")
$zakRailTicks       = $window.FindName("ZakRailTicks")
$zakMilestonesPanel = $window.FindName("ZakMilestonesPanel")
$squadBarsGrid      = $window.FindName("SquadBarsGrid")
$btnStart           = $window.FindName("BtnStart")
$btnStop            = $window.FindName("BtnStop")
$startGuardText     = $window.FindName("StartGuardText")
$btnStatus          = $window.FindName("BtnStatus")
$btnSummary         = $window.FindName("BtnSummary")
$btnOpenFolder      = $window.FindName("BtnOpenFolder")
$btnSelfTest        = $window.FindName("BtnSelfTest")
$setupRowsPanel     = $window.FindName("SetupRowsPanel")
$chkStartFromPrep   = $window.FindName("ChkStartFromPrep")

$victoryTitleText   = $window.FindName("VictoryTitleText")
$captureFrame       = $window.FindName("CaptureFrame")
$captureEmptyPanel  = $window.FindName("CaptureEmptyPanel")
$captureEmptyText   = $window.FindName("CaptureEmptyText")
$victoryImage       = $window.FindName("VictoryImage")
$victoryInfoText    = $window.FindName("VictoryInfoText")
$victoryHelpText    = $window.FindName("VictoryHelpText")

$rulesHintText      = $window.FindName("RulesHintText")
$rulesListTitleText = $window.FindName("RulesListTitleText")
$deathHintText      = $window.FindName("DeathHintText")
$classicDeathPanel  = $window.FindName("ClassicDeathInputsPanel")
$treantLvHost       = $window.FindName("TreantLvHost")
$idinaLvHost        = $window.FindName("IdinaLvHost")
$rulesColLeft       = $window.FindName("RulesColLeft")
$rulesColRight      = $window.FindName("RulesColRight")
$paceChartCanvas    = $window.FindName("PaceChartCanvas")
$rulesInfoText      = $window.FindName("RulesInfoText")
$btnSaveRules       = $window.FindName("BtnSaveRules")
$btnResetRules      = $window.FindName("BtnResetRules")

$formationListPanel = $window.FindName("FormationListPanel")
$formationConflict  = $window.FindName("FormationConflictText")
$formationActiveHint= $window.FindName("FormationActiveHint")
$formationHexCanvas = $window.FindName("FormationHexCanvas")
$formationInfoText  = $window.FindName("FormationInfoText")
$btnSaveFormation   = $window.FindName("BtnSaveFormation")
$btnResetFormation  = $window.FindName("BtnResetFormation")

$adbInput           = $window.FindName("AdbInput")
$btnBrowseAdb       = $window.FindName("BtnBrowseAdb")
$deviceCombo        = $window.FindName("DeviceCombo")
$usbMode            = $window.FindName("UsbMode")
$emulatorMode       = $window.FindName("EmulatorMode")
$deviceHint         = $window.FindName("DeviceHint")
$connectionHint     = $window.FindName("ConnectionHint")
$targetLabel        = $window.FindName("TargetLabel")
$btnRefreshDevices  = $window.FindName("BtnRefreshDevices")
$btnTestSaveDevice  = $window.FindName("BtnTestSaveDevice")
$btnRevertDevice    = $window.FindName("BtnRevertDevice")
$deviceStatusBorder = $window.FindName("DeviceStatusBorder")
$deviceMessageText  = $window.FindName("DeviceMessageText")

$footerActivityText = $window.FindName("FooterActivityText")
$copyrightText      = $window.FindName("CopyrightText")
$copyrightText.Text = $script:copyrightFullText

# Window caption buttons
$btnMin.Add_Click({ $window.WindowState = [System.Windows.WindowState]::Minimized })
$btnMax.Add_Click({
    if ($window.WindowState -eq [System.Windows.WindowState]::Maximized) {
        $window.WindowState = [System.Windows.WindowState]::Normal
    } else {
        $window.WindowState = [System.Windows.WindowState]::Maximized
    }
})
$btnClose.Add_Click({ $window.Close() })

# Runtime state
$script:lastRunOutput = ""
$script:statusRefreshInProgress = $false
$script:loadingLvControls = $false
$script:loadingFormationControls = $false
$script:currentCapturePath = ""
$script:lastRoundForRail = 0
$script:lastHpMap = @{}
$script:selectedFormationRole = "A"
$script:isRunnerActive = $false
$script:lvControls = @{}
$script:formationInputs = @{}
$script:formationRoleBorders = @{}
$script:roleHintLabels = @{}
$script:deviceDirty = $false
$script:formationDirty = $false
$script:loadingProfile = $false
$script:hexShapes = @{}
$script:squadBarWidgets = @{}
$script:runButtons = @{}
$script:runButtonHandlers = @{}
$script:savedTarget = "127.0.0.1:5555"
$script:savedKind = "emulator"
$script:loadingDevice = $false
$script:savedAdb = "auto"

# Page switching
function Switch-Page {
    param([string]$Name)
    $pageDashboard.Visibility = if ($Name -eq "Dashboard") { "Visible" } else { "Collapsed" }
    $pageGates.Visibility     = if ($Name -eq "Gates")     { "Visible" } else { "Collapsed" }
    $pageFormation.Visibility = if ($Name -eq "Formation") { "Visible" } else { "Collapsed" }
    $pageEmulator.Visibility  = if ($Name -eq "Emulator")  { "Visible" } else { "Collapsed" }
    if ($Name -eq "Gates") { Update-PaceChart }
    if ($Name -eq "Formation") { Update-FormationDiagramFromInputs }
}

$navDashboard.Add_Checked({ Switch-Page "Dashboard" })
$navGates.Add_Checked({ Switch-Page "Gates" })
$navFormation.Add_Checked({ Switch-Page "Formation" })
$navEmulator.Add_Checked({ Switch-Page "Emulator" })

# Numeric stepper builder
function New-NumericStepper {
    param(
        [int]$Min = 0,
        [int]$Max = 999,
        [int]$Initial = 0,
        [double]$BoxWidth = 44,
        [scriptblock]$OnChanged = $null
    )

    $border = New-Object System.Windows.Controls.Border
    $border.Background = $brushRecessed
    $border.BorderBrush = $brushBorder
    $border.BorderThickness = New-Object System.Windows.Thickness(1)
    $border.CornerRadius = New-Object System.Windows.CornerRadius(5)
    $border.Height = 30
    $border.VerticalAlignment = "Center"

    $grid = New-Object System.Windows.Controls.Grid
    $c0 = New-Object System.Windows.Controls.ColumnDefinition; $c0.Width = New-Object System.Windows.GridLength(24)
    $c1 = New-Object System.Windows.Controls.ColumnDefinition; $c1.Width = New-Object System.Windows.GridLength($BoxWidth)
    $c2 = New-Object System.Windows.Controls.ColumnDefinition; $c2.Width = New-Object System.Windows.GridLength(24)
    $grid.ColumnDefinitions.Add($c0)
    $grid.ColumnDefinitions.Add($c1)
    $grid.ColumnDefinitions.Add($c2)
    $border.Child = $grid

    $stepStyle = $window.FindResource("StepButton")

    $minus = New-Object System.Windows.Controls.Button
    $minus.Style = $stepStyle
    $minus.Content = [char]0x2212
    [System.Windows.Controls.Grid]::SetColumn($minus, 0)
    $grid.Children.Add($minus) | Out-Null

    $box = New-Object System.Windows.Controls.TextBox
    $box.Background = $brushTransparent
    $box.Foreground = $brushTextPrimary
    $box.BorderThickness = New-Object System.Windows.Thickness(0)
    $box.TextAlignment = "Center"
    $box.VerticalContentAlignment = "Center"
    $box.FontSize = 13.5
    $box.CaretBrush = $brushAccent
    $box.SelectionBrush = Convert-Brush "#634B26"
    $box.Text = [string]$Initial
    [System.Windows.Documents.Typography]::SetNumeralAlignment($box, [System.Windows.FontNumeralAlignment]::Tabular)
    [System.Windows.Controls.Grid]::SetColumn($box, 1)
    $grid.Children.Add($box) | Out-Null

    $plus = New-Object System.Windows.Controls.Button
    $plus.Style = $stepStyle
    $plus.Content = "+"
    [System.Windows.Controls.Grid]::SetColumn($plus, 2)
    $grid.Children.Add($plus) | Out-Null

    $stepper = [pscustomobject]@{
        Root = $border
        Box = $box
        Min = $Min
        Max = $Max
        InternalValue = $Initial
        OnChanged = $OnChanged
    }

    $stepper | Add-Member -MemberType ScriptProperty -Name Value -Value {
        return [int]$this.InternalValue
    } -SecondValue {
        param($newVal)
        $clamped = [Math]::Max($this.Min, [Math]::Min($this.Max, [int]$newVal))
        $changed = ($clamped -ne $this.InternalValue)
        $this.InternalValue = $clamped
        $this.Box.Text = [string]$clamped
        if ($changed -and $this.OnChanged) {
            & $this.OnChanged $clamped
        }
    }

    $minus.Tag = $stepper
    $minus.Add_Click({
        $s = $this.Tag
        $s.Value = $s.Value - 1
    })
    $plus.Tag = $stepper
    $plus.Add_Click({
        $s = $this.Tag
        $s.Value = $s.Value + 1
    })
    $box.Tag = $stepper
    # Commit the complete number, never a partially typed live threshold.
    $box.Add_LostFocus({
        $s = $this.Tag
        $parsed = 0
        if ([int]::TryParse($this.Text.Trim(), [ref]$parsed)) { $s.Value = $parsed }
        else { $this.Text = [string]$s.InternalValue }
    })
    $box.Add_PreviewKeyDown({
        $s = $this.Tag
        if ($_.Key -eq [System.Windows.Input.Key]::Enter) {
            $this.MoveFocus([System.Windows.Input.TraversalRequest]::new([System.Windows.Input.FocusNavigationDirection]::Next)) | Out-Null
            $_.Handled = $true
        }
        elseif ($_.Key -eq [System.Windows.Input.Key]::Up) {
            $s.Value = $s.Value + 1
            $_.Handled = $true
        }
        elseif ($_.Key -eq [System.Windows.Input.Key]::Down) {
            $s.Value = $s.Value - 1
            $_.Handled = $true
        }
    })

    return $stepper
}

# Build Zak Squad HP bars (slots 1, 2, 3, 5, 7)
function Initialize-SquadBars {
    $squadBarsGrid.Children.Clear()
    $script:squadBarWidgets = @{}
    $specs = @(
        @{ Slot = 1; Label = "Slot 1"; Note = "Ally"; Col = 0 },
        @{ Slot = 2; Label = "Slot 2"; Note = "Tank"; Col = 2 },
        @{ Slot = 3; Label = "Slot 3"; Note = "Bleed"; Col = 4 },
        @{ Slot = 5; Label = "Slot 5"; Note = "Ally"; Col = 6 },
        @{ Slot = 7; Label = "Slot 7"; Note = "Bleed"; Col = 8 }
    )
    foreach ($sp in $specs) {
        $stack = New-Object System.Windows.Controls.StackPanel
        [System.Windows.Controls.Grid]::SetColumn($stack, $sp.Col)

        $topRow = New-Object System.Windows.Controls.Grid
        $topL = New-Object System.Windows.Controls.TextBlock
        $topL.Text = (Localize "Slot {0}") -f $sp.Slot
        $topL.FontSize = 13
        $topL.Foreground = $brushTextPrimary
        $topL.FontWeight = "Medium"
        $topRow.Children.Add($topL) | Out-Null

        $valText = New-Object System.Windows.Controls.TextBlock
        $valText.Text = "-"
        $valText.FontSize = 13
        $valText.Foreground = $brushTextMuted
        $valText.HorizontalAlignment = "Right"
        [System.Windows.Documents.Typography]::SetNumeralAlignment($valText, [System.Windows.FontNumeralAlignment]::Tabular)
        $topRow.Children.Add($valText) | Out-Null
        $stack.Children.Add($topRow) | Out-Null

        $track = New-Object System.Windows.Controls.Border
        $track.Height = 7
        $track.CornerRadius = New-Object System.Windows.CornerRadius(3.5)
        $track.Background = $brushRecessed
        $track.Margin = New-Object System.Windows.Thickness(0, 6, 0, 4)

        $fill = New-Object System.Windows.Controls.Border
        $fill.Height = 7
        $fill.CornerRadius = New-Object System.Windows.CornerRadius(3.5)
        $fill.Background = $brushSuccess
        $fill.HorizontalAlignment = "Left"
        $fill.Width = 0
        $track.Child = $fill
        $stack.Children.Add($track) | Out-Null

        $note = New-Object System.Windows.Controls.TextBlock
        $note.Text = Localize $sp.Note
        $note.FontSize = 13
        $note.Foreground = $brushTextSubtle
        $stack.Children.Add($note) | Out-Null

        $squadBarsGrid.Children.Add($stack) | Out-Null
        $script:squadBarWidgets[$sp.Slot] = @{
            Track = $track
            Fill = $fill
            Value = $valText
        }
    }
}

function Update-SquadBars {
    param([hashtable]$HpMap)
    $script:lastHpMap = if ($HpMap) { $HpMap } else { @{} }
    foreach ($slot in @(1, 2, 3, 5, 7)) {
        if (-not $script:squadBarWidgets.ContainsKey($slot)) { continue }
        $w = $script:squadBarWidgets[$slot]
        $trackW = $w.Track.ActualWidth
        if ($trackW -le 0) { $trackW = 90 }
        if ($HpMap -and $HpMap.ContainsKey($slot)) {
            $val = [int]$HpMap[$slot]
            $pct = [Math]::Max(0, [Math]::Min(100, $val))
            $w.Value.Text = [string]$val
            $w.Fill.Width = ($trackW * $pct / 100.0)
            if ($val -ge 45) {
                $w.Fill.Background = $brushSuccess
                $w.Value.Foreground = $brushTextPrimary
            }
            elseif ($val -ge 15) {
                $w.Fill.Background = $brushWarning
                $w.Value.Foreground = $brushWarning
            }
            else {
                $w.Fill.Background = $brushDanger
                $w.Value.Foreground = $brushDanger
            }
        }
        else {
            $w.Value.Text = "-"
            $w.Value.Foreground = $brushTextSubtle
            $w.Fill.Width = 0
        }
    }
}

function Update-ZakProgressRail {
    param([int]$CurrentRound = 0)
    $script:lastRoundForRail = $CurrentRound
    $totalW = $zakRailContainer.ActualWidth
    if ($totalW -le 0) { $totalW = 480 }
    $goalRound = if ($profileConfig.PSObject.Properties.Name -contains "final_goal") { [int]$profileConfig.final_goal.round } else { 14 }
    $goalLv = if ($profileConfig.PSObject.Properties.Name -contains "final_goal") { [int]$profileConfig.final_goal.lv } else { 67 }
    if ($goalRound -lt 1) { $goalRound = 14 }
    $ratio = [Math]::Max(0.0, [Math]::Min(1.0, ($CurrentRound / [double]$goalRound)))
    $zakRailFill.Width = $totalW * $ratio

    $zakRailTicks.Children.Clear()
    $gates = @(Read-LevelGates | Sort-Object round)
    $milestones = @{}
    $reqRound = if ($profileConfig.PSObject.Properties.Name -contains "required_goal") { [int]$profileConfig.required_goal.round } else { 8 }
    $reqLv = if ($profileConfig.PSObject.Properties.Name -contains "required_goal") { [int]$profileConfig.required_goal.lv } else { 60 }
    $milestones[$reqRound] = [pscustomobject]@{ R = $reqRound; LV = $reqLv; IsGoal = $false }
    foreach ($g in $gates) {
        $gr = [int]$g.round
        if ($gr -lt $goalRound) {
            $milestones[$gr] = [pscustomobject]@{ R = $gr; LV = [int]$g.min_lv; IsGoal = $false }
        }
    }
    $milestones[$goalRound] = [pscustomobject]@{ R = $goalRound; LV = $goalLv; IsGoal = $true }
    $orderedMs = @($milestones.Values | Sort-Object R)

    foreach ($m in $orderedMs) {
        $x = $totalW * [Math]::Min(1.0, ($m.R / [double]$goalRound))
        $tick = New-Object System.Windows.Shapes.Ellipse
        $tick.Width = if ($m.IsGoal) { 10 } else { 7.5 }
        $tick.Height = $tick.Width
        $reached = ($CurrentRound -ge $m.R -and $CurrentRound -gt 0)
        $tick.Fill = if ($m.IsGoal) { $brushAccentLight } elseif ($reached) { $brushSuccess } else { Convert-Brush "#453C33" }
        $tick.Stroke = $brushSurface
        $tick.StrokeThickness = 1.5
        [System.Windows.Controls.Canvas]::SetLeft($tick, [Math]::Max(0, [Math]::Min($totalW - $tick.Width, $x - ($tick.Width / 2.0))))
        [System.Windows.Controls.Canvas]::SetTop($tick, (16 - $tick.Height) / 2.0)
        $zakRailTicks.Children.Add($tick) | Out-Null
    }

    $zakMilestonesPanel.Children.Clear()
    for ($i = 0; $i -lt $orderedMs.Count; $i++) {
        $m = $orderedMs[$i]
        $tb = New-Object System.Windows.Controls.TextBlock
        $tb.Text = "R$($m.R) $($script:gte) $($m.LV)"
        $tb.FontSize = 13
        $reached = ($CurrentRound -ge $m.R -and $CurrentRound -gt 0)
        $tb.Foreground = if ($m.IsGoal) { $brushAccentLight } elseif ($reached) { $brushSuccess } else { $brushTextMuted }
        $tb.FontWeight = if ($m.IsGoal) { "SemiBold" } else { "Normal" }
        [System.Windows.Documents.Typography]::SetNumeralAlignment($tb, [System.Windows.FontNumeralAlignment]::Tabular)
        $zakMilestonesPanel.Children.Add($tb) | Out-Null
        if ($i -lt ($orderedMs.Count - 1)) {
            $sep = New-Object System.Windows.Controls.TextBlock
            $sep.Text = "  $($script:dot)  "
            $sep.FontSize = 13
            $sep.Foreground = $brushTextSubtle
            $zakMilestonesPanel.Children.Add($sep) | Out-Null
        }
    }
}

$zakRailContainer.Add_SizeChanged({ Update-ZakProgressRail $script:lastRoundForRail })
$squadBarsGrid.Add_SizeChanged({ Update-SquadBars $script:lastHpMap })

# Setup key-value helper
function Add-SetupRow {
    param(
        [string]$Key,
        [string]$Value,
        [bool]$IsLast = $false
    )
    $border = New-Object System.Windows.Controls.Border
    $border.BorderBrush = Convert-Brush "#26211C"
    $border.BorderThickness = if ($IsLast) { New-Object System.Windows.Thickness(0) } else { New-Object System.Windows.Thickness(0, 0, 0, 1) }
    $border.Padding = New-Object System.Windows.Thickness(0, 5, 0, 5)

    $grid = New-Object System.Windows.Controls.Grid
    $c0 = New-Object System.Windows.Controls.ColumnDefinition; $c0.Width = New-Object System.Windows.GridLength(122)
    $c1 = New-Object System.Windows.Controls.ColumnDefinition; $c1.Width = New-Object System.Windows.GridLength(1, [System.Windows.GridUnitType]::Star)
    $grid.ColumnDefinitions.Add($c0)
    $grid.ColumnDefinitions.Add($c1)

    $k = New-Object System.Windows.Controls.TextBlock
    $k.Text = Localize $Key
    $k.FontSize = 13.5
    $k.Foreground = $brushTextSubtle
    [System.Windows.Controls.Grid]::SetColumn($k, 0)
    $grid.Children.Add($k) | Out-Null

    $v = New-Object System.Windows.Controls.TextBlock
    $v.Text = Localize $Value
    $v.FontSize = 13.5
    $v.Foreground = $brushTextPrimary
    $v.TextWrapping = "Wrap"
    [System.Windows.Documents.Typography]::SetNumeralAlignment($v, [System.Windows.FontNumeralAlignment]::Tabular)
    [System.Windows.Controls.Grid]::SetColumn($v, 1)
    $grid.Children.Add($v) | Out-Null

    $border.Child = $grid
    $setupRowsPanel.Children.Add($border) | Out-Null
}

function Update-SetupSummary {
    $setupRowsPanel.Children.Clear()
    $config = Read-RulesConfigObject
    $mode = if ($config.PSObject.Properties.Name -contains "mode") { [string]$config.mode } else { "classic" }
    $boss = if ($config.PSObject.Properties.Name -contains "boss") { [string]$config.boss } else { "classic" }
    $gatesText = ((Read-LevelGates | Sort-Object round | ForEach-Object { "R$([int]$_.round) $($script:gte) $([int]$_.min_lv)" }) -join "  $($script:dot)  ")
    if (-not $gatesText) { $gatesText = "None" }

    if ($mode -eq "zak") {
        $goalRound = [int]$config.final_goal.round
        $goalLv = [int]$config.final_goal.lv
        Add-SetupRow "Mode" ((Localize "Zak pause target (R{0} LV{1}+)") -f $goalRound, $goalLv)
        Add-SetupRow "Required" (Localize "R8 LV60+  $($script:dot)  Bleed watch: 3, 7")
        Add-SetupRow "Pace gates" $gatesText
        $pace = if ($config.PSObject.Properties["adaptive_pace"] -and $config.adaptive_pace) { Read-PaceSnapshot }
        if ($pace -and $pace.PSObject.Properties.Name -contains "attempts") {
            $lastReason = if ($pace.last -and $pace.last.reason) { [string]$pace.last.reason } else { "none" }
            $lastR = if ($pace.last -and $pace.last.round) { "R$($pace.last.round) LV$($pace.last.lv)" } else { "" }
            $paceText = (Localize "{0} battles  $($script:dot)  Last: {1} {2}") -f $pace.attempts, $lastR, (Localize $lastReason)
            Add-SetupRow "Local history" $paceText $true
        }
        else {
            $adaptive = if ($config.PSObject.Properties.Name -contains "adaptive_pace" -and [bool]$config.adaptive_pace) { "Enabled" } else { "Disabled" }
            Add-SetupRow "Adaptive pace" $adaptive $true
        }
    }
    else {
        $roles = Read-FormationRoles
        $formLine = ((@("A", "B", "C", "D", "E") | ForEach-Object {
            "{0} {1}" -f $roleDisplayNames[$_], (Convert-SlotToGridNumber ([string]$roles[$_]))
        }) -join "  $($script:dot)  ")
        if ($script:settingsBoss -eq "red_boss") {
            Add-SetupRow "Mode" ((Localize "Adun: 5 alive at R{0} LV{1}") -f $config.require_all_allies_alive_through_round, $config.require_all_allies_alive_before_lv)
        } else {
            Add-SetupRow "Mode" (Get-BossLabel "classic")
            Add-SetupRow "Death LV" ((Localize "Abala < {0}  $($script:dot)  Idina < {1}") -f (Read-TreantReviveLv), (Read-IdinaDeathLv))
        }
        Add-SetupRow "LV gates" $gatesText
        Add-SetupRow "Formation" $formLine
        $pace = if ($chkAdaptive.IsChecked) { Read-PaceSnapshot }
        if ($pace) {
            $allowances = @($pace.next_grace.PSObject.Properties | ForEach-Object { "R$($_.Name) +$($_.Value)" })
            Add-SetupRow "Local history" ((Localize "{0} battles  $($script:dot)  {1}") -f $pace.attempts, ($allowances -join " / ")) $true
        } else { Add-SetupRow "Adaptive pace" $paceModeLabel.Text $true }
    }
}

# Run output + footer + summary modal
function Set-RunOutput {
    param([string]$Text)
    $script:lastRunOutput = $Text
    if ([string]::IsNullOrWhiteSpace($Text)) { return }
    $firstLine = ($Text -split "`r?`n" | Where-Object { $_ -ne "" } | Select-Object -First 1)
    if ($firstLine) {
        $footerActivityText.Text = Localize $firstLine
        if ($Text -match "^ERROR:") {
            $footerActivityText.Foreground = $brushDanger
        }
        elseif ($Text -match "passed|Saved|Reset") {
            $footerActivityText.Foreground = $brushSuccess
        }
        else {
            $footerActivityText.Foreground = $brushTextMuted
        }
    }
}

function Show-SummaryDialog {
    param([string]$Title, [string]$Body)
    if ($script:IsSelfTest) { return }
    $dlg = New-Object System.Windows.Window
    $dlg.Title = $Title
    $dlg.Owner = $window
    $dlg.Width = 560
    $dlg.Height = 440
    $dlg.WindowStartupLocation = "CenterOwner"
    $dlg.Background = $brushWindowBg
    $dlg.Foreground = $brushTextPrimary
    $dlg.FontFamily = $fontBody
    $dlg.WindowStyle = "None"
    $dlg.ResizeMode = "CanResizeWithGrip"

    $chrome = New-Object System.Windows.Shell.WindowChrome
    $chrome.CaptionHeight = 44
    $chrome.GlassFrameThickness = New-Object System.Windows.Thickness(0)
    $chrome.UseAeroCaptionButtons = $false
    [System.Windows.Shell.WindowChrome]::SetWindowChrome($dlg, $chrome)

    $outer = New-Object System.Windows.Controls.Border
    $outer.BorderBrush = $brushBorderStrong
    $outer.BorderThickness = New-Object System.Windows.Thickness(1)
    $outer.Background = $brushWindowBg

    $g = New-Object System.Windows.Controls.Grid
    $r0 = New-Object System.Windows.Controls.RowDefinition; $r0.Height = New-Object System.Windows.GridLength(44)
    $r1 = New-Object System.Windows.Controls.RowDefinition; $r1.Height = New-Object System.Windows.GridLength(1, [System.Windows.GridUnitType]::Star)
    $r2 = New-Object System.Windows.Controls.RowDefinition; $r2.Height = New-Object System.Windows.GridLength(58)
    $g.RowDefinitions.Add($r0); $g.RowDefinitions.Add($r1); $g.RowDefinitions.Add($r2)

    $hdr = New-Object System.Windows.Controls.Border
    $hdr.Background = $brushHeaderBg
    $hdr.BorderBrush = $brushBorder
    $hdr.BorderThickness = New-Object System.Windows.Thickness(0, 0, 0, 1)
    $hdr.Padding = New-Object System.Windows.Thickness(20, 0, 20, 0)
    $hdrText = New-Object System.Windows.Controls.TextBlock
    $hdrText.Text = $Title
    $hdrText.FontSize = 15
    $hdrText.FontWeight = "SemiBold"
    $hdrText.VerticalAlignment = "Center"
    $hdr.Child = $hdrText
    [System.Windows.Controls.Grid]::SetRow($hdr, 0)
    $g.Children.Add($hdr) | Out-Null

    $txt = New-Object System.Windows.Controls.TextBox
    $txt.IsReadOnly = $true
    $txt.Text = $Body
    $txt.Background = $brushRecessed
    $txt.Foreground = $brushTextPrimary
    $txt.BorderBrush = $brushBorder
    $txt.BorderThickness = New-Object System.Windows.Thickness(1)
    $txt.Margin = New-Object System.Windows.Thickness(20, 16, 20, 8)
    $txt.Padding = New-Object System.Windows.Thickness(14)
    $txt.FontSize = 13.5
    $txt.TextWrapping = "Wrap"
    $txt.VerticalScrollBarVisibility = "Auto"
    [System.Windows.Documents.Typography]::SetNumeralAlignment($txt, [System.Windows.FontNumeralAlignment]::Tabular)
    [System.Windows.Controls.Grid]::SetRow($txt, 1)
    $g.Children.Add($txt) | Out-Null

    $okBtn = New-Object System.Windows.Controls.Button
    $okBtn.Style = $window.FindResource("PrimaryButton")
    $okBtn.Content = Localize "Close"
    $okBtn.MinWidth = 96
    $okBtn.HorizontalAlignment = "Right"
    $okBtn.Margin = New-Object System.Windows.Thickness(0, 0, 20, 0)
    $okBtn.Tag = $dlg
    $okBtn.Add_Click({ $this.Tag.Close() })
    [System.Windows.Controls.Grid]::SetRow($okBtn, 2)
    $g.Children.Add($okBtn) | Out-Null

    $outer.Child = $g
    $dlg.Content = $outer
    [void]$dlg.ShowDialog()
}

function Set-StopButtonEmphasis {
    param([bool]$Active)
    $script:isRunnerActive = $Active
    if ($Active) {
        $btnStop.Background = $brushDangerSolid
        $btnStop.BorderBrush = $brushDanger
        $btnStop.Foreground = Convert-Brush "#FFF8F5"
    }
    else {
        $btnStop.Background = $brushDangerSoft
        $btnStop.BorderBrush = $brushDangerBorder
        $btnStop.Foreground = Convert-Brush "#EDACA3"
    }
}

function Set-StatusBadge {
    param([string]$RawText)

    $status = Get-ToolField $RawText "status"
    if (-not $status) { return }

    $lastLogLine = Get-ToolField $RawText "lastLogLine"
    $displayStatus = Convert-StatusText $status
    $runnerAlive = (Get-ToolField $RawText "runnerAlive") -eq "True"
    $isActive = ($status -in @("started", "running", "already_running", "starting", "launcher_only")) -or $runnerAlive
    Set-StopButtonEmphasis $isActive
    $runBoss = Get-ToolField $RawText "boss"
    if (-not $runBoss) { $runBoss = $script:settingsBoss }
    $liveBossLabel.Text = if ($isActive) { (Localize "Active: {0}") -f (Get-BossLabel $runBoss) } else { "" }
    $btnStart.IsEnabled = -not ($isActive -or $script:deviceDirty)
    $btnSelfTest.IsEnabled = -not $isActive
    $btnTestSaveDevice.IsEnabled = -not $isActive
    if ($runBoss -ne $script:settingsBoss) {
        $monitorStateMeta.Text = Localize $displayStatus
        $statusHeroText.Text = if ($isActive) { Get-BossLabel $runBoss } else { Localize "Not started" }
        $statusHeroText.Foreground = $brushAccentLight
        $statusDetailText.Text = if ($isActive) {
            (Localize "Editing {0}. Stop controls {1}.") -f (Get-BossLabel $script:settingsBoss), (Get-BossLabel $runBoss)
        } else { Localize "No result for this boss in the latest run." }
        return
    }

    $sampleText = ""
    if ($lastLogLine -match 'sample=(\d+)') {
        $sampleText = (Localize "sample {0}") -f $Matches[1]
    }
    $monitorStateMeta.Text = Localize $displayStatus

    if ($script:isZak -and $lastLogLine -match 'round=(\d+) lv=(\d+) action=(\w+) restarts=(\d+) reason=(\w*)') {
        $roundNum = [int]$Matches[1]
        $lvNum = [int]$Matches[2]
        $act = $Matches[3]
        $retries = $Matches[4]
        $reason = $Matches[5]
        $statusHeroText.Text = "R$roundNum  LV$lvNum"
        $statusHeroText.Foreground = if ($act -eq "handover") { $brushAccentLight } elseif ($isActive) { $brushSuccess } else { $brushAccentLight }
        $detailParts = @((Localize $act))
        if ($reason) { $detailParts += Localize $reason }
        $detailParts += (Localize "Retries {0}") -f $retries
        if ($sampleText) { $detailParts += $sampleText }
        $statusDetailText.Text = ($detailParts -join "  $($script:dot)  ")
        Update-ZakProgressRail $roundNum
        Update-SquadBars (Parse-HpMapFromLog $lastLogLine)
        return
    }

    if ($script:isZak) {
        Update-ZakProgressRail 0
        Update-SquadBars @{}
    }

    if ($displayStatus -eq "Running" -and $lastLogLine -match "(?:^|\s)action=handover(?:\s|$)") {
        $statusHeroText.Text = Localize "Handover"
        $statusHeroText.Foreground = $brushAccentLight
        $statusDetailText.Text = Localize "Manual control active. Resume or stop when finished."
        return
    }

    if (-not $script:isZak -and $isActive -and
        $lastLogLine -match 'scene=battle lv=(\d+) .*? round=(\d+) .*? action=(\w+) restarts=(\d+) reason=(.*)$') {
        $statusHeroText.Text = "R$($Matches[2])  LV$($Matches[1])"
        $statusHeroText.Foreground = $brushSuccess
        $action = if ($Matches[5].StartsWith("adaptive catch-up")) { "Adaptive catch-up" } else { $Matches[3] }
        $statusDetailText.Text = @((Localize $action), ((Localize "Retries {0}") -f $Matches[4]), $sampleText) -join "  $($script:dot)  "
        return
    }
    $statusHeroText.Text = Localize $displayStatus
    switch ($displayStatus) {
        "Running"         { $statusHeroText.Foreground = $brushSuccess; $statusDetailText.Text = Localize "Monitor active in background. Stop is always available here." }
        "Already running" { $statusHeroText.Foreground = $brushSuccess; $statusDetailText.Text = Localize "Monitor is already active." }
        "Starting"        { $statusHeroText.Foreground = $brushWarning; $statusDetailText.Text = Localize "Waiting for the runner process to initialize." }
        "Failed to start" { $statusHeroText.Foreground = $brushDanger;  $statusDetailText.Text = Localize "Could not start. Check console.out.log in the run folder." }
        "Exited early"    { $statusHeroText.Foreground = $brushDanger;  $statusDetailText.Text = Localize "Runner exited shortly after launch. Open the run folder to inspect." }
        default           { $statusHeroText.Foreground = $brushTextPrimary; $statusDetailText.Text = Localize "Start keeps this window open. Stop is always available from here." }
    }
}

function Get-VictoryInfoFromStatus {
    param([string]$Raw)

    $screenshot = Get-ToolField $Raw "victoryScreenshot"
    $rawScreenshot = Get-ToolField $Raw "victoryRawScreenshot"
    $topRightLvScreenshot = Get-ToolField $Raw "victoryTopRightLvScreenshot"
    $meta = Get-ToolField $Raw "victoryMeta"
    $lv = Get-ToolField $Raw "victoryLv"
    $round = Get-ToolField $Raw "victoryRound"
    $capturedAt = Get-ToolField $Raw "victoryCapturedAt"
    $runDir = Get-ToolField $Raw "runDir"

    if ((-not $screenshot) -and $runDir) {
        $candidateMeta = Join-Path $runDir "victory.json"
        $candidateScreenshot = Join-Path $runDir "victory.png"
        if (Test-Path -LiteralPath $candidateMeta) {
            try {
                $victory = Get-Content -LiteralPath $candidateMeta -Raw | ConvertFrom-Json
                $meta = $candidateMeta
                if ($victory.PSObject.Properties.Name -contains "display_screenshot") {
                    $screenshot = [string]$victory.display_screenshot
                }
                if ($victory.PSObject.Properties.Name -contains "top_right_lv_screenshot") {
                    $topRightLvScreenshot = [string]$victory.top_right_lv_screenshot
                    if ($topRightLvScreenshot -and (Test-Path -LiteralPath $topRightLvScreenshot)) {
                        $screenshot = $topRightLvScreenshot
                    }
                }
                if ($victory.PSObject.Properties.Name -contains "screenshot") {
                    $rawScreenshot = [string]$victory.screenshot
                    if (-not $screenshot) {
                        $screenshot = [string]$victory.screenshot
                    }
                }
                if ($screenshot -and -not (Test-Path -LiteralPath $screenshot) -and $rawScreenshot -and (Test-Path -LiteralPath $rawScreenshot)) {
                    $screenshot = $rawScreenshot
                }
                if ($victory.PSObject.Properties.Name -contains "lv") { $lv = [string]$victory.lv }
                if ($victory.PSObject.Properties.Name -contains "last_round") { $round = [string]$victory.last_round }
                if ($victory.PSObject.Properties.Name -contains "captured_at") { $capturedAt = [string]$victory.captured_at }
            }
            catch {
            }
        }
        if ((-not $screenshot) -and (Test-Path -LiteralPath $candidateScreenshot)) {
            $screenshot = $candidateScreenshot
        }
    }

    return [pscustomobject]@{
        Screenshot = $screenshot
        RawScreenshot = $rawScreenshot
        TopRightLvScreenshot = $topRightLvScreenshot
        Meta = $meta
        Lv = $lv
        Round = $round
        CapturedAt = $capturedAt
    }
}

function Set-PreviewImageFromFile {
    param([string]$Path)

    $script:currentCapturePath = ""
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) {
        $victoryImage.Source = $null
        $captureEmptyPanel.Visibility = "Visible"
        return
    }
    try {
        $bytes = [System.IO.File]::ReadAllBytes($Path)
        $stream = New-Object System.IO.MemoryStream -ArgumentList (,$bytes)
        try {
            $bmp = New-Object System.Windows.Media.Imaging.BitmapImage
            $bmp.BeginInit()
            $bmp.CacheOption = [System.Windows.Media.Imaging.BitmapCacheOption]::OnLoad
            $bmp.StreamSource = $stream
            $bmp.EndInit()
            $bmp.Freeze()
            $victoryImage.Source = $bmp
            $captureEmptyPanel.Visibility = "Collapsed"
            $script:currentCapturePath = $Path
        }
        finally {
            $stream.Dispose()
        }
    }
    catch {
        $victoryImage.Source = $null
        $captureEmptyPanel.Visibility = "Visible"
    }
}

$captureFrame.Add_MouseLeftButtonUp({
    if ($script:currentCapturePath -and (Test-Path -LiteralPath $script:currentCapturePath)) {
        Start-Process -FilePath $script:currentCapturePath | Out-Null
    }
})

function Update-VictoryPreviewFromStatus {
    param([string]$Raw)

    $runBoss = Get-ToolField $Raw "boss"
    if ($runBoss -and $runBoss -ne $script:settingsBoss) {
        Set-PreviewImageFromFile ""
        $captureEmptyText.Text = Localize "No result for this boss in the latest run."
        $victoryInfoText.Text = ""
        return
    }
    if ($script:isZak -and -not $script:IsSelfTest) {
        $dir = Get-ToolField $Raw "runDir"
        $file = if ($dir) { Join-Path $dir "zak-result.json" } else { "" }
        if ($file -and (Test-Path -LiteralPath $file)) {
            $result = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
            if (-not $result.paused) {
                Set-PreviewImageFromFile ""
                $captureEmptyText.Text = Localize "Pause not verified yet."
                $victoryInfoText.Text = "$(Localize 'Zak - manual control, pause unverified')`r`nR$($result.round) LV$($result.lv)`r`n$(Localize $result.reason)"
                $victoryInfoText.Foreground = $brushWarning
                return
            }
            $imagePath = Join-Path $dir "$($result.status)_$($result.restarts)_paused.png"
            Set-PreviewImageFromFile $imagePath
            $caption = (Localize "Zak - {0} - paused") -f (Localize $result.status)
            $victoryInfoText.Text = "$caption`r`nR$($result.round) LV$($result.lv)  $($script:dot)  $(Localize $result.reason)"
            $victoryInfoText.Foreground = if ($result.status -eq "goal") { $brushSuccess } else { $brushTextPrimary }
        }
        else {
            Set-PreviewImageFromFile ""
            $captureEmptyText.Text = Localize "No confirmed Zak pause in this run."
            $victoryInfoText.Text = Localize "No confirmed Zak pause in this run."
            $victoryInfoText.Foreground = $brushTextMuted
        }
        return
    }

    $hasStatusContext = (Get-ToolField $Raw "status") -or (Get-ToolField $Raw "runDir") -or (Get-ToolField $Raw "victoryScreenshot")
    if (-not $hasStatusContext) { return }

    $info = Get-VictoryInfoFromStatus $Raw
    if (-not $info.Screenshot -or -not (Test-Path -LiteralPath $info.Screenshot)) {
        Set-PreviewImageFromFile ""
        $captureEmptyText.Text = Localize "No victory screenshot yet."
        $victoryInfoText.Text = Localize "No victory screenshot yet."
        $victoryInfoText.Foreground = $brushTextMuted
        return
    }

    Set-PreviewImageFromFile $info.Screenshot
    $lines = @()
    if ($info.Lv) { $lines += (Localize "Final LV {0}") -f $info.Lv } else { $lines += Localize "Final LV: unreadable" }
    if ($info.Round) { $lines += (Localize "Last battle round: R{0}") -f $info.Round }
    if ($info.CapturedAt) { $lines += (Localize "Captured: {0}") -f $info.CapturedAt }
    if ($info.TopRightLvScreenshot -and (Test-Path -LiteralPath $info.TopRightLvScreenshot)) {
        $lines += Localize "View: top-right game LV crop"
    }
    $lines += (Localize "File: {0}") -f (Split-Path -Leaf $info.Screenshot)
    $victoryInfoText.Text = ($lines -join "`r`n")
    $victoryInfoText.Foreground = $brushTextPrimary
}

function Refresh-StatusQuietly {
    if ($script:statusRefreshInProgress) { return }
    $script:statusRefreshInProgress = $true
    try {
        $raw = Invoke-ToolOutput "Status-Background.ps1"
        Set-StatusBadge $raw
        Update-VictoryPreviewFromStatus $raw
        Update-SetupSummary
    }
    catch {
    }
    finally {
        $script:statusRefreshInProgress = $false
    }
}

function Invoke-UiAction {
    param(
        [string]$Label,
        [scriptblock]$Action
    )
    try {
        $window.Cursor = [System.Windows.Input.Cursors]::Wait
        Set-RunOutput "$(Localize $Label)..."
        $result = & $Action
        if ([string]::IsNullOrWhiteSpace($result)) {
            $result = "$Label completed."
        }
        Set-StatusBadge $result
        Update-VictoryPreviewFromStatus $result
        $formatted = Format-ToolOutputForDisplay $Label $result
        Set-RunOutput $formatted
        Update-SetupSummary
        if ($Label -eq "Summary" -and -not $script:IsSelfTest) {
            Show-SummaryDialog -Title (Localize "Latest run summary") -Body $formatted
        }
    }
    catch {
        Set-RunOutput "ERROR: $($_.Exception.Message)"
        $statusHeroText.Text = Localize "Error"
        $statusHeroText.Foreground = $brushDanger
        $statusDetailText.Text = $_.Exception.Message
    }
    finally {
        $window.Cursor = [System.Windows.Input.Cursors]::Arrow
    }
}

# Auto start toggle
$chkStartFromPrep.IsChecked = Read-StartFromPrepSetting
$chkStartFromPrep.Add_Checked({
    try {
        Save-StartFromPrepSetting -Enabled $true
        Update-SetupSummary
        Set-RunOutput "Auto start from prep enabled."
    }
    catch {
        Show-Error $_.Exception.Message
    }
})
$chkStartFromPrep.Add_Unchecked({
    try {
        Save-StartFromPrepSetting -Enabled $false
        Update-SetupSummary
        Set-RunOutput "Auto start from prep disabled."
    }
    catch {
        Show-Error $_.Exception.Message
    }
})

# Dialog helpers
function Show-Info {
    param([string]$Text)
    Set-RunOutput $Text
    if ($script:IsSelfTest) {
        Write-Host $Text
        return
    }
    [System.Windows.MessageBox]::Show($window, (Localize $Text), "SoulsAutoRunner", "OK", "Information") | Out-Null
}

function Show-Error {
    param([string]$Text)
    Set-RunOutput "ERROR: $Text"
    if ($script:IsSelfTest) {
        $script:SelfTestError = $Text
        Write-Host "ERROR: $Text"
        return
    }
    [System.Windows.MessageBox]::Show($window, $Text, "SoulsAutoRunner", "OK", "Error") | Out-Null
}

# Build LV Gates controls
$script:treantReviveLvInput = New-NumericStepper -Min 1 -Max 999 -Initial 55 -BoxWidth 54 -OnChanged { Save-LvControlsAutomatically }
$treantLvHost.Content = $script:treantReviveLvInput.Root

$script:idinaDeathLvInput = New-NumericStepper -Min 1 -Max 999 -Initial 60 -BoxWidth 54 -OnChanged { Save-LvControlsAutomatically }
$idinaLvHost.Content = $script:idinaDeathLvInput.Root
$script:confirmInput = New-NumericStepper -Min 1 -Max 99 -Initial 3 -BoxWidth 50 -OnChanged { Save-LvControlsAutomatically }
$window.FindName("ConfirmHost").Content = $script:confirmInput.Root
$chkAdaptive.Add_Click({ Save-LvControlsAutomatically })

function Update-GateRowVisual {
    param([int]$RoundIndex)
    if (-not $script:lvControls.ContainsKey($RoundIndex)) { return }
    $entry = $script:lvControls[$RoundIndex]
    $on = [bool]$entry.Check.IsChecked
    $entry.Row.Opacity = if ($on) { 1.0 } else { 0.58 }
    $entry.MinLabel.Foreground = if ($on) { $brushTextMuted } else { $brushTextSubtle }
}

for ($roundIndex = 1; $roundIndex -le 15; $roundIndex++) {
    $parentCol = if ($roundIndex -le 8) { $rulesColLeft } else { $rulesColRight }
    $row = New-Object System.Windows.Controls.Border
    $row.Padding = New-Object System.Windows.Thickness(0, 2, 0, 2)
    $row.BorderBrush = Convert-Brush "#231F1A"
    $row.BorderThickness = New-Object System.Windows.Thickness(0, 0, 0, 1)

    $grid = New-Object System.Windows.Controls.Grid
    $c0 = New-Object System.Windows.Controls.ColumnDefinition; $c0.Width = New-Object System.Windows.GridLength(1, [System.Windows.GridUnitType]::Star)
    $c1 = New-Object System.Windows.Controls.ColumnDefinition; $c1.Width = [System.Windows.GridLength]::Auto
    $c2 = New-Object System.Windows.Controls.ColumnDefinition; $c2.Width = [System.Windows.GridLength]::Auto
    $grid.ColumnDefinitions.Add($c0); $grid.ColumnDefinitions.Add($c1); $grid.ColumnDefinitions.Add($c2)

    $check = New-Object System.Windows.Controls.CheckBox
    $check.Style = $window.FindResource("GateCheck")
    $check.Content = "R$roundIndex"
    $check.Tag = $roundIndex
    [System.Windows.Controls.Grid]::SetColumn($check, 0)
    $grid.Children.Add($check) | Out-Null

    $minLabel = New-Object System.Windows.Controls.TextBlock
    $minLabel.Text = Localize "Min LV"
    $minLabel.FontSize = 13
    $minLabel.Foreground = $brushTextMuted
    $minLabel.VerticalAlignment = "Center"
    $minLabel.Margin = New-Object System.Windows.Thickness(0, 0, 6, 0)
    [System.Windows.Controls.Grid]::SetColumn($minLabel, 1)
    $grid.Children.Add($minLabel) | Out-Null

    $stepper = New-NumericStepper -Min 0 -Max 999 -Initial 0 -BoxWidth 46 -OnChanged { Save-LvControlsAutomatically }
    [System.Windows.Controls.Grid]::SetColumn($stepper.Root, 2)
    $grid.Children.Add($stepper.Root) | Out-Null

    $row.Child = $grid
    $parentCol.Children.Add($row) | Out-Null

    $script:lvControls[$roundIndex] = [pscustomobject]@{
        Row = $row
        Check = $check
        MinLabel = $minLabel
        Input = $stepper
    }

    $check.Add_Checked({
        Update-GateRowVisual ([int]$this.Tag)
        Save-LvControlsAutomatically
    })
    $check.Add_Unchecked({
        Update-GateRowVisual ([int]$this.Tag)
        Save-LvControlsAutomatically
    })
}

function Update-PaceChart {
    $paceChartCanvas.Children.Clear()
    $w = $paceChartCanvas.ActualWidth
    $h = $paceChartCanvas.ActualHeight
    if ($w -le 40) { $w = 310 }
    if ($h -le 40) { $h = 152 }

    $padL = 34.0; $padR = 20.0; $padT = 22.0; $padB = 28.0
    $plotW = [Math]::Max(10.0, $w - $padL - $padR)
    $plotH = [Math]::Max(10.0, $h - $padT - $padB)

    $gates = @(Read-LevelGates | Sort-Object round)
    $pts = @()
    foreach ($g in $gates) {
        $pts += [pscustomobject]@{ R = [int]$g.round; LV = [int]$g.min_lv; Kind = "gate" }
    }
    if ($script:isZak) {
        $pts += [pscustomobject]@{ R = 8; LV = 60; Kind = "req" }
        $goalR = [int]$profileConfig.final_goal.round
        $goalL = [int]$profileConfig.final_goal.lv
        $pts += [pscustomobject]@{ R = $goalR; LV = $goalL; Kind = "goal" }
    }

    $minLv = 40; $maxLv = 70
    if ($pts.Count -gt 0) {
        $vals = @($pts | ForEach-Object { $_.LV })
        $minLv = [Math]::Min($minLv, (($vals | Measure-Object -Minimum).Minimum - 4))
        $maxLv = [Math]::Max($maxLv, (($vals | Measure-Object -Maximum).Maximum + 3))
    }
    if ($maxLv -le $minLv) { $maxLv = $minLv + 10 }

    # Horizontal gridlines
    foreach ($lvTick in @($minLv, [int](($minLv + $maxLv) / 2), $maxLv)) {
        $y = $padT + $plotH * (1.0 - (($lvTick - $minLv) / [double]($maxLv - $minLv)))
        $gl = New-Object System.Windows.Shapes.Line
        $gl.X1 = $padL; $gl.X2 = $padL + $plotW; $gl.Y1 = $y; $gl.Y2 = $y
        $gl.Stroke = Convert-Brush "#26211C"
        $gl.StrokeThickness = 1
        $paceChartCanvas.Children.Add($gl) | Out-Null

        $lbl = New-Object System.Windows.Controls.TextBlock
        $lbl.Text = [string]$lvTick
        $lbl.FontSize = 13
        $lbl.Foreground = $brushTextSubtle
        [System.Windows.Documents.Typography]::SetNumeralAlignment($lbl, [System.Windows.FontNumeralAlignment]::Tabular)
        [System.Windows.Controls.Canvas]::SetLeft($lbl, 2)
        [System.Windows.Controls.Canvas]::SetTop($lbl, $y - 9)
        $paceChartCanvas.Children.Add($lbl) | Out-Null
    }

    # X axis labels
    foreach ($rx in @(1, 4, 8, 11, 14)) {
        $x = $padL + $plotW * (($rx - 1) / 14.0)
        $xl = New-Object System.Windows.Controls.TextBlock
        $xl.Text = "R$rx"
        $xl.FontSize = 13
        $xl.Foreground = $brushTextSubtle
        [System.Windows.Documents.Typography]::SetNumeralAlignment($xl, [System.Windows.FontNumeralAlignment]::Tabular)
        [System.Windows.Controls.Canvas]::SetLeft($xl, $x - 10)
        [System.Windows.Controls.Canvas]::SetTop($xl, $h - 20)
        $paceChartCanvas.Children.Add($xl) | Out-Null

        $vt = New-Object System.Windows.Shapes.Line
        $vt.X1 = $x; $vt.X2 = $x; $vt.Y1 = $padT + $plotH; $vt.Y2 = $padT + $plotH + 4
        $vt.Stroke = Convert-Brush "#3A332B"
        $vt.StrokeThickness = 1
        $paceChartCanvas.Children.Add($vt) | Out-Null
    }

    $sortedPts = @($pts | Sort-Object R, LV)
    if ($sortedPts.Count -eq 0) {
        $empty = New-Object System.Windows.Controls.TextBlock
        $empty.Text = Localize "No active gates"
        $empty.FontSize = 13
        $empty.Foreground = $brushTextSubtle
        [System.Windows.Controls.Canvas]::SetLeft($empty, $padL + 20)
        [System.Windows.Controls.Canvas]::SetTop($empty, $padT + ($plotH / 2) - 10)
        $paceChartCanvas.Children.Add($empty) | Out-Null
        return
    }

    $poly = New-Object System.Windows.Shapes.Polyline
    $poly.Stroke = $brushAccent
    $poly.StrokeThickness = 2
    $poly.StrokeLineJoin = "Round"
    $polyPoints = New-Object System.Windows.Media.PointCollection
    foreach ($pt in $sortedPts) {
        $x = $padL + $plotW * (($pt.R - 1) / 14.0)
        $y = $padT + $plotH * (1.0 - (($pt.LV - $minLv) / [double]($maxLv - $minLv)))
        $polyPoints.Add((New-Object System.Windows.Point($x, $y)))
    }
    $poly.Points = $polyPoints
    $paceChartCanvas.Children.Add($poly) | Out-Null

    foreach ($pt in $sortedPts) {
        $x = $padL + $plotW * (($pt.R - 1) / 14.0)
        $y = $padT + $plotH * (1.0 - (($pt.LV - $minLv) / [double]($maxLv - $minLv)))
        $dot = New-Object System.Windows.Shapes.Ellipse
        $dot.Width = if ($pt.Kind -eq "goal") { 10 } else { 7.5 }
        $dot.Height = $dot.Width
        $dot.Fill = if ($pt.Kind -eq "goal") { $brushAccentLight } elseif ($pt.Kind -eq "req") { $brushSuccess } else { $brushAccent }
        $dot.Stroke = $brushRecessed
        $dot.StrokeThickness = 1.5
        [System.Windows.Controls.Canvas]::SetLeft($dot, $x - ($dot.Width / 2.0))
        [System.Windows.Controls.Canvas]::SetTop($dot, $y - ($dot.Height / 2.0))
        $paceChartCanvas.Children.Add($dot) | Out-Null

        if ($pt.Kind -eq "goal" -or $pt.Kind -eq "req") {
            $ptLbl = New-Object System.Windows.Controls.TextBlock
            $ptLbl.Text = "$($pt.LV)"
            $ptLbl.FontSize = 12
            $ptLbl.FontWeight = "SemiBold"
            $ptLbl.Foreground = if ($pt.Kind -eq "goal") { $brushAccentLight } else { $brushSuccess }
            [System.Windows.Documents.Typography]::SetNumeralAlignment($ptLbl, [System.Windows.FontNumeralAlignment]::Tabular)
            [System.Windows.Controls.Canvas]::SetLeft($ptLbl, $x - 9)
            [System.Windows.Controls.Canvas]::SetTop($ptLbl, $y - 21)
            $paceChartCanvas.Children.Add($ptLbl) | Out-Null
        }
    }
}

$paceChartCanvas.Add_SizeChanged({ Update-PaceChart })

function Load-LvControls {
    $script:loadingLvControls = $true
    try {
        $script:profileConfig = Read-RulesConfigObject
        $chkAdaptive.IsChecked = $profileConfig.PSObject.Properties["adaptive_pace"] -and $profileConfig.adaptive_pace
        $script:confirmInput.Value = if ($profileConfig.PSObject.Properties["death_confirm_samples"]) { $profileConfig.death_confirm_samples } else { 3 }
        foreach ($roundIndex in 1..15) {
            $control = $script:lvControls[$roundIndex]
            $control.MinLabel.Text = Localize "Min LV"
            $control.Check.IsEnabled = $true
            $control.Input.Root.IsEnabled = $true
            $control.Input.Min = 0
            $script:lvControls[$roundIndex].Check.IsChecked = $false
            $script:lvControls[$roundIndex].Input.Value = 0
            Update-GateRowVisual $roundIndex
        }
        foreach ($gate in (Read-LevelGates | Sort-Object round)) {
            $round = [int]$gate.round
            if ($script:lvControls.ContainsKey($round)) {
                $script:lvControls[$round].Check.IsChecked = $true
                $script:lvControls[$round].Input.Value = [int]$gate.min_lv
                Update-GateRowVisual $round
            }
        }
        $script:treantReviveLvInput.Value = Read-TreantReviveLv
        $script:idinaDeathLvInput.Value = Read-IdinaDeathLv
        if ($script:settingsBoss -eq "red_boss") {
            $target = $script:lvControls[[int]$profileConfig.require_all_allies_alive_through_round]
            $target.Check.IsChecked = $true
            $target.Check.IsEnabled = $false
            $target.Input.Min = 1
            $target.Input.Value = [int]$profileConfig.require_all_allies_alive_before_lv
            foreach ($index in 1..15) {
                if ($index -gt $profileConfig.require_all_allies_alive_through_round -and $profileConfig.handover_on_gate_pass) {
                    $script:lvControls[$index].Check.IsEnabled = $false
                    $script:lvControls[$index].Input.Root.IsEnabled = $false
                }
            }
        }
        if ($script:isZak) {
            foreach ($fixed in @(8, 14, 15)) {
                $script:lvControls[$fixed].Check.IsEnabled = $false
                $script:lvControls[$fixed].Input.Root.IsEnabled = $false
            }
            foreach ($goal in @($profileConfig.required_goal, $profileConfig.final_goal)) {
                $script:lvControls[[int]$goal.round].Check.IsChecked = $true
                $script:lvControls[[int]$goal.round].Input.Value = $goal.lv
            }
        }
    }
    finally {
        $script:loadingLvControls = $false
    }
    Update-ProfileSummary
    $rulesInfoText.Text = Format-LevelGates
    Update-PaceChart
}

function Save-LvControls {
    $gates = @()
    foreach ($roundIndex in 1..15) {
        if ($script:isZak -and $roundIndex -in @(8,14,15)) { continue }
        if ([bool]$script:lvControls[$roundIndex].Check.IsChecked) {
            $gates += [pscustomobject]@{
                round = $roundIndex
                min_lv = [int]$script:lvControls[$roundIndex].Input.Value
            }
        }
    }
    $options = @{
        Gates = $gates
        TreantReviveLv = $script:treantReviveLvInput.Value
        IdinaDeathLv = $script:idinaDeathLvInput.Value
        DeathConfirmSamples = $script:confirmInput.Value
        AdaptivePace = [bool]$chkAdaptive.IsChecked
    }
    Save-RulesSettings @options | Out-Null
    $script:profileConfig = Read-RulesConfigObject
    Update-ProfileSummary
}

function Save-LvControlsAutomatically {
    if ($script:loadingLvControls) { return }
    try {
        Save-LvControls
        $rulesInfoText.Text = Format-LevelGates
        Update-PaceChart
        Update-SetupSummary
    }
    catch {
        $rulesInfoText.Text = "ERROR: $($_.Exception.Message)"
    }
}

$saveRulesHandler = {
    try {
        Save-LvControls
        Load-LvControls
        Update-SetupSummary
        if ($script:isZak) { Show-Info "Gates saved for the next battle." }
        else { Show-Info "Saved LV gates. Running monitors reload them on the next decision." }
    }
    catch {
        Show-Error $_.Exception.Message
    }
}
$btnSaveRules.Add_Click($saveRulesHandler)

$btnResetRules.Add_Click({
    try {
        Save-RulesSettings -Gates (Get-DefaultLevelGates) -TreantReviveLv (Get-DefaultTreantReviveLv) -IdinaDeathLv (Get-DefaultIdinaDeathLv) -AdaptivePace $true -DeathConfirmSamples 3 | Out-Null
        Load-LvControls
        Update-SetupSummary
        Show-Info "Reset LV rules to defaults."
    }
    catch {
        Show-Error $_.Exception.Message
    }
})

# Build Formation hex map & character rows
function Initialize-FormationHexMap {
    $formationHexCanvas.Children.Clear()
    $script:hexShapes = @{}

    $w = 104.0; $h = 84.0; $dx = 108.0; $dy = 76.0
    $x0 = 112.0; $y0 = 24.0
    $cells = @(
        @{ Slot = 1; Label = "1"; X = $x0; Y = $y0; IsPet = $false },
        @{ Slot = 2; Label = "2"; X = ($x0 + $dx); Y = $y0; IsPet = $false },
        @{ Slot = 3; Label = "3"; X = ($x0 + 2 * $dx); Y = $y0; IsPet = $false },
        @{ Slot = 0; Label = "P"; X = ($x0 - 0.5 * $dx); Y = ($y0 + $dy); IsPet = $true },
        @{ Slot = 4; Label = "4"; X = ($x0 + 0.5 * $dx); Y = ($y0 + $dy); IsPet = $false },
        @{ Slot = 5; Label = "5"; X = ($x0 + 1.5 * $dx); Y = ($y0 + $dy); IsPet = $false },
        @{ Slot = 6; Label = "6"; X = $x0; Y = ($y0 + 2 * $dy); IsPet = $false },
        @{ Slot = 7; Label = "7"; X = ($x0 + $dx); Y = ($y0 + 2 * $dy); IsPet = $false },
        @{ Slot = 8; Label = "8"; X = ($x0 + 2 * $dx); Y = ($y0 + 2 * $dy); IsPet = $false }
    )

    foreach ($c in $cells) {
        $cv = New-Object System.Windows.Controls.Canvas
        $cv.Width = $w
        $cv.Height = $h
        [System.Windows.Controls.Canvas]::SetLeft($cv, $c.X)
        [System.Windows.Controls.Canvas]::SetTop($cv, $c.Y)

        $poly = New-Object System.Windows.Shapes.Polygon
        $pts = New-Object System.Windows.Media.PointCollection
        $pts.Add((New-Object System.Windows.Point(($w * 0.5), 1)))
        $pts.Add((New-Object System.Windows.Point(($w - 2), ($h * 0.25))))
        $pts.Add((New-Object System.Windows.Point(($w - 2), ($h * 0.75))))
        $pts.Add((New-Object System.Windows.Point(($w * 0.5), ($h - 1))))
        $pts.Add((New-Object System.Windows.Point(2, ($h * 0.75))))
        $pts.Add((New-Object System.Windows.Point(2, ($h * 0.25))))
        $poly.Points = $pts
        $poly.StrokeThickness = 1.6
        $poly.Fill = if ($c.IsPet) { $brushHexPet } else { $brushHexEmpty }
        $poly.Stroke = if ($c.IsPet) { Convert-Brush "#2E2720" } else { $brushHexBorder }
        $cv.Children.Add($poly) | Out-Null

        $txt = New-Object System.Windows.Controls.TextBlock
        $txt.Width = $w - 14
        $txt.TextAlignment = "Center"
        $txt.TextWrapping = "Wrap"
        $txt.FontSize = 13.5
        $txt.FontWeight = "SemiBold"
        $txt.Foreground = if ($c.IsPet) { $brushTextSubtle } else { $brushTextMuted }
        $txt.Text = if ($c.IsPet) { "P`r`n$(Localize 'Pet')" } else { $c.Label }
        $txt.IsHitTestVisible = $false
        [System.Windows.Controls.Canvas]::SetLeft($txt, 7)
        [System.Windows.Controls.Canvas]::SetTop($txt, 22)
        $cv.Children.Add($txt) | Out-Null

        if (-not $c.IsPet) {
            $cv.Cursor = [System.Windows.Input.Cursors]::Hand
            $cv.Tag = $c.Slot
            $cv.Add_MouseLeftButtonUp({
                $targetSlot = [int]$this.Tag
                if ($script:selectedFormationRole -and $script:formationInputs.ContainsKey($script:selectedFormationRole)) {
                    $script:formationInputs[$script:selectedFormationRole].Value = $targetSlot
                }
            })
            $cv.Add_MouseEnter({
                $slotNum = [int]$this.Tag
                if ($script:hexShapes.ContainsKey($slotNum)) {
                    $script:hexShapes[$slotNum].Poly.Stroke = $brushAccentLight
                }
            })
            $cv.Add_MouseLeave({
                Update-FormationDiagramFromInputs
            })
            $script:hexShapes[$c.Slot] = @{ Poly = $poly; Text = $txt }
        }
        $formationHexCanvas.Children.Add($cv) | Out-Null
    }
}

function Set-SelectedFormationRole {
    param([string]$Role)
    $script:selectedFormationRole = $Role
    foreach ($r in @("A", "B", "C", "D", "E")) {
        if ($script:formationRoleBorders.ContainsKey($r)) {
            $b = $script:formationRoleBorders[$r]
            if ($r -eq $Role) {
                $b.Background = $brushAccentSoft
                $b.BorderBrush = $brushAccent
            }
            else {
                $b.Background = $brushTransparent
                $b.BorderBrush = Convert-Brush "#26211C"
            }
        }
    }
    $formationActiveHint.Text = (Localize "Click a hex to place {0}") -f $roleDisplayNames[$Role]
}

foreach ($role in @("A", "B", "C", "D", "E")) {
    $rowBorder = New-Object System.Windows.Controls.Border
    $rowBorder.BorderThickness = New-Object System.Windows.Thickness(1)
    $rowBorder.BorderBrush = Convert-Brush "#26211C"
    $rowBorder.CornerRadius = New-Object System.Windows.CornerRadius(6)
    $rowBorder.Padding = New-Object System.Windows.Thickness(12, 10, 12, 10)
    $rowBorder.Margin = New-Object System.Windows.Thickness(0, 0, 0, 8)
    $rowBorder.Cursor = [System.Windows.Input.Cursors]::Hand
    $rowBorder.Tag = $role

    $g = New-Object System.Windows.Controls.Grid
    $c0 = New-Object System.Windows.Controls.ColumnDefinition; $c0.Width = New-Object System.Windows.GridLength(1, [System.Windows.GridUnitType]::Star)
    $c1 = New-Object System.Windows.Controls.ColumnDefinition; $c1.Width = [System.Windows.GridLength]::Auto
    $g.ColumnDefinitions.Add($c0); $g.ColumnDefinitions.Add($c1)

    $leftStack = New-Object System.Windows.Controls.StackPanel
    $nameTxt = New-Object System.Windows.Controls.TextBlock
    $nameTxt.Text = $roleDisplayNames[$role]
    $nameTxt.FontSize = 13.5
    $nameTxt.FontWeight = "SemiBold"
    $nameTxt.Foreground = $brushTextPrimary
    $leftStack.Children.Add($nameTxt) | Out-Null

    $hintTxt = New-Object System.Windows.Controls.TextBlock
    $script:roleHintLabels[$role] = $hintTxt
    $hintTxt.Text = Localize $roleHints[$role]
    $hintTxt.FontSize = 13
    $hintTxt.Foreground = $brushTextSubtle
    $leftStack.Children.Add($hintTxt) | Out-Null
    [System.Windows.Controls.Grid]::SetColumn($leftStack, 0)
    $g.Children.Add($leftStack) | Out-Null

    $slotStepper = New-NumericStepper -Min 1 -Max 8 -Initial 1 -BoxWidth 34 -OnChanged {
        if (-not $script:loadingFormationControls) {
            $script:formationDirty = $true
            Update-FormationDiagramFromInputs
        }
    }
    [System.Windows.Controls.Grid]::SetColumn($slotStepper.Root, 1)
    $g.Children.Add($slotStepper.Root) | Out-Null

    $rowBorder.Child = $g
    $rowBorder.Add_MouseLeftButtonUp({
        Set-SelectedFormationRole ([string]$this.Tag)
    })
    $formationListPanel.Children.Add($rowBorder) | Out-Null
    $script:formationInputs[$role] = $slotStepper
    $script:formationRoleBorders[$role] = $rowBorder
}


function Update-FormationDiagram {
    param([hashtable]$RoleGridNumbers)

    foreach ($num in 1..8) {
        if ($script:hexShapes.ContainsKey($num)) {
            $script:hexShapes[$num].Poly.Fill = $brushHexEmpty
            $script:hexShapes[$num].Poly.Stroke = $brushHexBorder
            $script:hexShapes[$num].Text.Foreground = $brushTextMuted
            $script:hexShapes[$num].Text.Text = [string]$num
            [System.Windows.Controls.Canvas]::SetTop($script:hexShapes[$num].Text, 30)
        }
    }

    $slotRoles = @{}
    foreach ($role in @("A", "B", "C", "D", "E")) {
        if (-not $RoleGridNumbers.ContainsKey($role)) { continue }
        $gn = [int]$RoleGridNumbers[$role]
        if ($gn -lt 1 -or $gn -gt 8) { continue }
        if (-not $slotRoles.ContainsKey($gn)) { $slotRoles[$gn] = @() }
        $slotRoles[$gn] += $roleDisplayNames[$role]
    }

    $conflicts = @()
    foreach ($gn in ($slotRoles.Keys | Sort-Object)) {
        $names = @($slotRoles[$gn])
        $shape = $script:hexShapes[[int]$gn]
        $shape.Text.Text = "$gn`r`n$($names -join ', ')"
        [System.Windows.Controls.Canvas]::SetTop($shape.Text, 21)
        if ($names.Count -gt 1) {
            $shape.Poly.Fill = $brushWarningSoft
            $shape.Poly.Stroke = $brushWarning
            $shape.Text.Foreground = $brushWarning
            $conflicts += "Grid ${gn}: $($names -join ' & ')"
        }
        else {
            $shape.Poly.Fill = $brushAccentSoft
            $shape.Poly.Stroke = $brushAccent
            $shape.Text.Foreground = $brushAccentLight
        }
    }

    if ($conflicts.Count -gt 0) {
        $formationConflict.Text = (Localize "Overlap detected: ") + ($conflicts -join ", ")
    }
    else {
        $formationConflict.Text = ""
    }
}

function Update-FormationDiagramFromInputs {
    if (-not $script:formationInputs -or $script:formationInputs.Count -eq 0) { return }
    $roleGridNumbers = @{}
    foreach ($role in @("A", "B", "C", "D", "E")) {
        if ($script:formationInputs.ContainsKey($role)) {
            $roleGridNumbers[$role] = [int]$script:formationInputs[$role].Value
        }
    }
    Update-FormationDiagram $roleGridNumbers
}

function Load-FormationControls {
    $script:loadingFormationControls = $true
    try {
        $roles = Read-FormationRoles
        foreach ($role in @("A", "B", "C", "D", "E")) {
            $slotNumber = Convert-SlotToGridNumber ([string]$roles[$role])
            $script:formationInputs[$role].Value = $slotNumber
        }
    }
    finally {
        $script:loadingFormationControls = $false
    }
    Update-FormationDiagramFromInputs
    $formationInfoText.Text = Format-Formation
    $script:formationDirty = $false
}

function Save-FormationControls {
    if ($script:isZak) { return }
    $roles = [ordered]@{}
    $used = @{}
    foreach ($role in @("A", "B", "C", "D", "E")) {
        $gridNumber = [int]$script:formationInputs[$role].Value
        if ($used.ContainsKey($gridNumber)) {
            throw ((Localize "Grid {0} is assigned to both {1} and {2}.") -f $gridNumber, $used[$gridNumber], $role)
        }
        $used[$gridNumber] = $role
        $roles[$role] = Convert-GridNumberToSlot $gridNumber
    }
    Save-FormationRoles -Roles $roles | Out-Null
    $script:formationDirty = $false
}

$saveFormationHandler = {
    try {
        Save-FormationControls
        Load-FormationControls
        Update-SetupSummary
        Show-Info "Saved formation. Restart the monitor to apply changes."
    }
    catch {
        Show-Error $_.Exception.Message
    }
}
$btnSaveFormation.Add_Click($saveFormationHandler)

$btnResetFormation.Add_Click({
    try {
        Save-FormationRoles -Roles (Get-DefaultFormationRoles) | Out-Null
        Load-FormationControls
        Update-SetupSummary
        Show-Info "Default formation restored."
    }
    catch {
        Show-Error $_.Exception.Message
    }
})

# Bind Dashboard action handlers
$startHandler = { Invoke-UiAction "Start" { Save-LvControls; Save-FormationControls; Invoke-ToolOutput "Start-Background.ps1" } }
$statusHandler = { Invoke-UiAction "Status" { Invoke-ToolOutput "Status-Background.ps1" } }
$stopHandler = { Invoke-UiAction "Stop" { Invoke-ToolOutput "Stop-Background.ps1" } }
$summaryHandler = { Invoke-UiAction "Summary" { Invoke-ToolOutput "Show-LatestSummary.ps1" } }
$folderHandler = { Invoke-UiAction "Open Folder" { Invoke-ToolOutput "Open-LatestRun.ps1" } }
$selfTestHandler = { Invoke-UiAction "Self Test" { Invoke-ToolOutput "Self-Test.ps1" } }

$btnStart.Add_Click($startHandler)
$btnStatus.Add_Click($statusHandler)
$btnStop.Add_Click($stopHandler)
$btnSummary.Add_Click($summaryHandler)
$btnOpenFolder.Add_Click($folderHandler)
$btnSelfTest.Add_Click($selfTestHandler)

$script:runButtons = @{
    "Start" = $btnStart
    "Status" = $btnStatus
    "Stop" = $btnStop
    "Summary" = $btnSummary
    "Open Folder" = $btnOpenFolder
    "Self Test" = $btnSelfTest
}
$script:runButtonHandlers = @{
    "Start" = $startHandler
    "Status" = $statusHandler
    "Stop" = $stopHandler
    "Summary" = $summaryHandler
    "Open Folder" = $folderHandler
    "Self Test" = $selfTestHandler
}

function Update-ProfileSummary {
    $enabledGates = @($script:profileConfig.level_gates | Where-Object { [int]$_.min_lv -gt 0 } | Sort-Object round)
    if ($script:settingsBoss -eq "red_boss") {
        $limit = [int]$script:profileConfig.require_all_allies_alive_through_round
        $deathHintText.Text = (Localize "R{0} LV{1}+ with all five alive: manual control, no pause.") -f $limit, $script:profileConfig.require_all_allies_alive_before_lv
    } elseif ($script:isZak) {
        $limit = 14
    } else {
        $limit = if ($enabledGates.Count) { [int]$enabledGates[-1].round } else { 0 }
    }
    $eligible = @($enabledGates | Where-Object {
        if ($script:isZak) { $_.round -in @(11, 13) }
        else { $_.round -gt 1 -and $_.round -lt $limit }
    } | ForEach-Object { "R$($_.round)" })
    $paceModeLabel.Text = if (-not $chkAdaptive.IsChecked) { Localize "Adaptive off" }
        elseif (-not $eligible.Count) { Localize "No eligible gates" }
        else { (Localize "Adaptive: {0}") -f ($eligible -join " / ") }
    $paceModeLabel.Foreground = if ($eligible.Count -and $chkAdaptive.IsChecked) { $brushSuccess } else { $brushTextMuted }
}

function Update-ProfileView {
    param([switch]$LanguageOnly)
    foreach ($label in $script:uiStrings) {
        $element = $window.FindName($label.Name)
        $element.($label.Property) = Localize $label.Key
    }
    foreach ($button in $bossButtons) { $button.IsChecked = $button.Tag -eq $script:settingsBoss }
    foreach ($button in $languageButtons) { $button.IsChecked = $button.Tag -eq $script:uiLanguage }
    $script:isZak = $script:settingsBoss -eq "zak"
    $script:profileConfig = Read-RulesConfigObject
    $navFormation.Visibility = if ($script:isZak) { "Collapsed" } else { "Visible" }
    $navEmulator.Visibility = "Visible"
    $zakProgressPanel.Visibility = if ($script:isZak) { "Visible" } else { "Collapsed" }
    $classicDeathPanel.Visibility = if ($script:settingsBoss -eq "classic") { "Visible" } else { "Collapsed" }
    $redDeathPanel.Visibility = if ($script:settingsBoss -eq "red_boss") { "Visible" } else { "Collapsed" }
    if ($navFormation.IsChecked -and $script:isZak) {
        $navGates.IsChecked = $true
    }
    if (-not $LanguageOnly) {
        Import-MuMuConfig
        $script:savedTarget = $Serial
        $script:savedAdb = $AdbPath
        $script:savedKind = $DeviceKind
        $script:deviceChoices = $DeviceChoices
        Set-DeviceFields $DeviceKind
    }
    Set-DeviceHeadings
    if ($script:isZak) {
        $rulesListTitleText.Text = Localize "Zak survival rules"
        $deathHintText.Text = (Localize "Slot 2 alive once in R{0}. Watch bleed on slots 3 and 7.") -f $profileConfig.prefer_tank_through_round
        $rulesHintText.Text = Localize "Changes apply next battle. R8 LV60 and the R14 LV67 target are fixed."
        $victoryTitleText.Text = Localize "Zak paused result"
        $victoryHelpText.Text = Localize "The game stays paused at the target. Click preview to open full image."
        $captureEmptyText.Text = Localize "No confirmed Zak pause in this run."
    } else {
        $rulesHintText.Text = Localize "Same-round catch-up only. Final and survival checks stay fixed."
        if ($script:settingsBoss -eq "classic") {
            $rulesListTitleText.Text = Localize "Tree survival rules"
            $deathHintText.Text = Localize "Restart below these levels. After the tree threshold, check revival next round."
        } else {
            $rulesListTitleText.Text = Localize "All five must survive"
            $victoryTitleText.Text = Localize "Handover result"
        }
    }
    & $updateDeviceDirty
    foreach ($role in $roleHints.Keys) {
        $script:roleHintLabels[$role].Text = if ($script:settingsBoss -eq "red_boss") { Localize "All must survive" } else { Localize $roleHints[$role] }
    }
    Initialize-FormationHexMap
    Set-SelectedFormationRole $script:selectedFormationRole
    if (-not $LanguageOnly) { Load-FormationControls }
    else {
        Update-FormationDiagramFromInputs
        $formationInfoText.Text = Format-Formation
    }
    Load-LvControls
    Initialize-SquadBars
    Update-ZakProgressRail 0
    Update-SquadBars @{}
    Update-SetupSummary
}

function Select-DashboardOption {
    param([string]$Boss, [string]$Language)
    if ($script:loadingProfile) { return }
    $previousBoss = $script:settingsBoss
    $previousLanguage = $script:uiLanguage
    $script:loadingProfile = $true
    try {
        if ($Boss -ne $previousBoss -and ($script:deviceDirty -or $script:formationDirty)) {
            foreach ($b in $bossButtons) { $b.IsChecked = $b.Tag -eq $previousBoss }
            if ($script:deviceDirty) {
                Set-RunOutput "Save or revert device changes before switching bosses."
                $navEmulator.IsChecked = $true
            } else {
                Set-RunOutput "Save the formation before switching bosses."
                $navFormation.IsChecked = $true
            }
            return
        }
        $script:settingsBoss = $Boss
        $script:uiLanguage = $Language
        Update-ProfileView -LanguageOnly:($Boss -eq $previousBoss)
        if (-not $script:IsSelfTest) { Save-DashboardSettings }
        Refresh-StatusQuietly
    } catch {
        $message = $_.Exception.Message
        $script:settingsBoss = $previousBoss
        $script:uiLanguage = $previousLanguage
        Update-ProfileView -LanguageOnly:($Boss -eq $previousBoss)
        Show-Error $message
    } finally { $script:loadingProfile = $false }
}

function Set-DeviceHeadings {
    $phone = $usbMode.IsChecked
    $targetLabel.Text = if ($phone) { Localize "USB phone serial" } else { Localize "Local emulator or ADB port" }
    $deviceHint.Text = if ($phone) { Localize "USB debugging $($script:dot) Portrait SOULS $($script:dot) H.264 stream" }
        elseif ($script:isZak) { Localize "Portrait 9:16 fullscreen, minimum 540x960, using local ADB and an H.264 video stream." }
        else { Localize "MuMu layout: 720x1280 portrait" }
    $connectionHint.Text = if ($phone) { Localize "Use a data cable, authorize this computer and refresh the device list." }
        else { Localize "Specify one port when running multiple emulators instead of auto." }
    $headerMetaText.Text = if ($script:savedKind -eq "usb") { "USB: " + $script:savedTarget } else { $script:savedTarget }
    $headerMetaText.ToolTip = $headerMetaText.Text
}

function Set-DeviceFields {
    param([string]$Kind)
    $script:loadingDevice = $true
    try {
        $entry = $script:deviceChoices[$Kind]
        $usbMode.IsChecked = $Kind -eq "usb"
        $emulatorMode.IsChecked = $Kind -eq "emulator"
        $adbInput.Text = $entry.adb
        $deviceCombo.IsReadOnly = $usbMode.IsChecked
        $deviceCombo.Items.Clear()
        if (-not $usbMode.IsChecked) { [void]$deviceCombo.Items.Add("auto") }
        if ($entry.serial -and $entry.serial -ne "auto") { [void]$deviceCombo.Items.Add($entry.serial) }
        $deviceCombo.Text = $entry.serial
        if ($usbMode.IsChecked -and $entry.serial) { $deviceCombo.SelectedItem = $entry.serial }
        Set-DeviceHeadings
    }
    finally { $script:loadingDevice = $false }
    & $updateDeviceDirty
}

function Set-DeviceList {
    param($List)
    $selected = $deviceCombo.Text
    $deviceCombo.Items.Clear()
    if (-not $usbMode.IsChecked) { [void]$deviceCombo.Items.Add("auto") }
    foreach ($item in $List.devices) { [void]$deviceCombo.Items.Add([string]$item) }
    if ($usbMode.IsChecked) {
        if ($List.devices -ccontains $selected) { $deviceCombo.SelectedItem = $selected }
        else { $deviceCombo.SelectedIndex = -1; $deviceCombo.Text = "" }
        $state = @($List.phones | ForEach-Object {
            $name = if ($_.model) { $_.model } else { "USB" }
            "$name ($($_.serial)): $(Localize ('usb_' + $_.state))"
        })
        $message = if ($state.Count) { $state -join "  /  " } else { Localize "USB phone not found. Check the cable and USB debugging." }
    } else {
        $deviceCombo.Text = $selected
        $message = (Localize "Online local emulators: {0}") -f @($List.devices).Count
    }
    & $updateDeviceDirty
    $deviceMessageText.Text = $message
    if (@($List.devices).Count) { $deviceCombo.IsDropDownOpen = $true }
}

    $updateDeviceDirty = {
        if ($script:loadingDevice) { return }
        $kind = if ($usbMode.IsChecked) { "usb" } else { "emulator" }
        $changed = ($kind -ne $script:savedKind) -or ($deviceCombo.Text -cne $script:savedTarget) -or ($adbInput.Text -ne $script:savedAdb)
        $script:deviceDirty = $changed
        $btnStart.IsEnabled = -not ($changed -or $script:isRunnerActive)
        if ($changed) {
            $deviceStatusBorder.BorderBrush = $brushWarning
            $deviceMessageText.Foreground = $brushWarning
            $deviceMessageText.Text = Localize "Unsaved selection. Save or revert before starting. Active monitor keeps its current device."
            $startGuardText.Text = Localize "Unsaved device changes"
        }
        else {
            $deviceStatusBorder.BorderBrush = $brushAccent
            $deviceMessageText.Foreground = $brushTextMuted
            $deviceMessageText.Text = (Localize "Selected device: {0}") -f $script:savedTarget
            $startGuardText.Text = ""
        }
    }
    foreach ($modeButton in @($emulatorMode, $usbMode)) {
        $modeButton.Add_Checked({
            if (-not $script:loadingDevice) { Set-DeviceFields ([string]$this.Tag) }
        })
    }
    $adbInput.Add_TextChanged($updateDeviceDirty)
    $deviceComboTextDescriptor = [System.ComponentModel.DependencyPropertyDescriptor]::FromProperty([System.Windows.Controls.ComboBox]::TextProperty, [System.Windows.Controls.ComboBox])
    $deviceComboTextHandler = [System.EventHandler]{ & $updateDeviceDirty }
    $deviceComboTextDescriptor.AddValueChanged($deviceCombo, $deviceComboTextHandler)

    $btnRevertDevice.Add_Click({
        Set-DeviceFields $script:savedKind
    })

    $btnBrowseAdb.Add_Click({
        $dialog = New-Object Microsoft.Win32.OpenFileDialog
        $dialog.Filter = "Android Debug Bridge|adb.exe;HD-Adb.exe;nox_adb.exe"
        if ($dialog.ShowDialog($window) -eq $true) {
            $adbInput.Text = $dialog.FileName
        }
    })

    $btnRefreshDevices.Add_Click({
        try {
            $window.Cursor = [System.Windows.Input.Cursors]::Wait
            $deviceStatusBorder.BorderBrush = $brushAccent
            $deviceMessageText.Foreground = $brushTextMuted
            $deviceMessageText.Text = Localize "Reading local ADB devices..."
            $kind = if ($usbMode.IsChecked) { "usb" } else { "emulator" }
            $list = Invoke-EmulatorProbe -Adb $adbInput.Text.Trim() -List -Kind $kind
            Set-DeviceList $list
        }
        catch {
            $deviceStatusBorder.BorderBrush = $brushDanger
            $deviceMessageText.Foreground = $brushDanger
            $deviceMessageText.Text = Localize $_.Exception.Message
        }
        finally {
            $window.Cursor = [System.Windows.Input.Cursors]::Arrow
        }
    })

    $btnTestSaveDevice.Add_Click({
        try {
            $window.Cursor = [System.Windows.Input.Cursors]::Wait
            $deviceStatusBorder.BorderBrush = $brushAccent
            $deviceMessageText.Foreground = $brushTextMuted
            $deviceMessageText.Text = Localize "Checking SOULS video without sending input..."
            $adbValue = $adbInput.Text.Trim()
            if (Test-AutoConfigValue $adbValue) { $adbValue = "auto" }
            $kind = if ($usbMode.IsChecked) { "usb" } else { "emulator" }
            if ($kind -eq "usb" -and ($deviceCombo.SelectedIndex -lt 0 -or $deviceCombo.Text -cne $deviceCombo.SelectedItem)) {
                throw "Select a USB phone explicitly."
            }
            if ($adbValue -ne "auto") { $adbValue = Resolve-AdbPath $adbValue -Kind $kind }
            $check = Invoke-EmulatorProbe -Adb $adbValue -Target $deviceCombo.Text -Kind $kind
            $summary = "$($check.serial)  $($script:dot)  $($check.width)x$($check.height)  $($script:dot)  $(Localize $check.scene)"
            $prep = if ($script:isZak) { "zak_prep" } else { "prep" }
            if ($check.scene -notin @($prep, "battle", "menu")) {
                throw "$summary. $(Localize 'Open the selected boss preparation screen. Not saved.')"
            }
            Save-DeviceSettings -Target $check.serial -Adb $adbValue -Kind $kind
            $script:savedKind = $kind
            $script:savedTarget = $check.serial
            $script:savedAdb = $adbValue
            $script:deviceChoices[$kind] = [pscustomobject]@{ serial=$check.serial; adb=$adbValue }
            Set-DeviceFields $kind
            Update-SetupSummary
            $deviceStatusBorder.BorderBrush = $brushSuccess
            $deviceMessageText.Foreground = $brushSuccess
            $deviceMessageText.Text = "$summary. $(Localize 'Saved for the next start.')"
            Set-RunOutput ((Localize "Device saved: {0}") -f $script:savedTarget)
        }
        catch {
            $deviceStatusBorder.BorderBrush = $brushDanger
            $deviceMessageText.Foreground = $brushDanger
            $deviceMessageText.Text = Localize $_.Exception.Message
            Set-RunOutput "ERROR: $($deviceMessageText.Text)"
        }
        finally {
            $window.Cursor = [System.Windows.Input.Cursors]::Arrow
        }
    })
Update-ProfileView
foreach ($button in $bossButtons) {
    $button.Add_Checked({ Select-DashboardOption ([string]$this.Tag) $script:uiLanguage })
}
foreach ($button in $languageButtons) {
    $button.Add_Checked({ Select-DashboardOption $script:settingsBoss ([string]$this.Tag) })
}

# SelfTest verification
if ($SelfTest) {
    $window.Content.Measure((New-Object System.Windows.Size(960, 720)))
    $window.Content.Arrange((New-Object System.Windows.Rect(0, 0, 960, 720)))
    $window.UpdateLayout()

    $alternate = if ($script:savedKind -eq "usb") { $emulatorMode } else { $usbMode }
    $alternate.IsChecked = $true
    if ($btnStart.IsEnabled -or -not $script:deviceDirty) { throw "Unverified device was not blocked." }
    Set-DeviceFields $script:savedKind
    if ($navEmulator.Visibility -ne "Visible" -or $deviceCombo.Text -cne $script:savedTarget -or $script:deviceDirty) {
        throw "Restoring the selected device failed."
    }
    $navEmulator.IsChecked = $true
    $window.Content.UpdateLayout()
    if ($rulesColLeft.Children.Count -ne 8 -or $rulesColRight.Children.Count -ne 7) {
        throw "Round LV gates grid did not render all 15 rounds."
    }
    & $script:runButtonHandlers["Status"]
    if ($script:lastRunOutput -match "^ERROR:") {
        throw "Status button failed during self test: $script:lastRunOutput"
    }
    if (-not $script:lastRunOutput.Contains((Localize "Monitor"))) {
        throw "Status button did not update internal friendly status output."
    }
    $victoryTestImage = Join-Path (Get-PackageRoot) "work\mumu_vision_probe\lv54_roi.png"
    if (Test-Path -LiteralPath $victoryTestImage) {
        Update-VictoryPreviewFromStatus "status : running`nrunDir : test`nvictoryScreenshot : $victoryTestImage`nvictoryLv : 62`nvictoryRound : 15`nvictoryCapturedAt : self-test"
        if (-not $victoryImage.Source) {
            throw "Victory preview did not load the screenshot image."
        }
        if ($victoryInfoText.Text -notmatch "62") {
            throw "Victory preview did not show final LV text."
        }
        Set-PreviewImageFromFile ""
    }
    $originalBoss = $script:settingsBoss
    $originalLanguage = $script:uiLanguage
    try {
        foreach ($button in $bossButtons) {
            $button.IsChecked = $true
            if ($script:settingsBoss -ne $button.Tag -or (Get-ConfigBoss (Read-RulesConfigObject)) -ne $button.Tag) {
                throw "Boss button did not select $($button.Tag)."
            }
            foreach ($languageButton in $languageButtons) {
                $languageButton.IsChecked = $true
                if ($script:uiLanguage -ne $languageButton.Tag -or $navGates.Content -ne (Localize "LV Gates")) {
                    throw "Language switch failed."
                }
                if ($button.Tag -eq "red_boss" -and ($button.Content -notlike "*Adun*" -or $button.Content -ne (Get-BossLabel "red_boss"))) {
                    throw "Adun profile label and status do not match."
                }
                $navGates.IsChecked = $true
                $window.Content.UpdateLayout()
                if ($chkAdaptive.Visibility -ne "Visible" -or $rulesInfoText.Text.Length -lt 5) {
                    throw "Profile gates did not render."
                }
            }
        }
        Set-StatusBadge "status : running`nboss : classic`nrunnerAlive : True"
        if ($btnStart.IsEnabled -or $liveBossLabel.Text -notlike "*$(Get-BossLabel 'classic')*") { throw "Run guard failed." }
        if ($script:SelfTestError) { throw $script:SelfTestError }
    } finally {
        Select-DashboardOption $originalBoss $originalLanguage
    }
    Write-Host "Settings self test passed."
    exit 0
}

# Initial live status read
try {
    $initialStatus = Invoke-ToolOutput "Status-Background.ps1"
    Set-StatusBadge $initialStatus
    Update-VictoryPreviewFromStatus $initialStatus
    Set-RunOutput (Format-ToolOutputForDisplay "Status" $initialStatus)
}
catch {
    Set-RunOutput "ERROR: $($_.Exception.Message)"
}

$window.Add_Loaded({
    Update-ZakProgressRail $script:lastRoundForRail
    Update-SquadBars $script:lastHpMap
    Update-PaceChart
})

# Refresh timer
$statusTimer = New-Object System.Windows.Threading.DispatcherTimer
$statusTimer.Interval = [TimeSpan]::FromSeconds(5)
$statusTimer.Add_Tick({ Refresh-StatusQuietly })
$statusTimer.Start()

$window.Add_Closing({
    try {
        [void](Invoke-ToolOutput "Stop-Background.ps1")
    }
    catch {
    }
})

$window.Add_Closed({
    if ($statusTimer) {
        $statusTimer.Stop()
    }
    if ($deviceComboTextDescriptor -and $deviceComboTextHandler) {
        $deviceComboTextDescriptor.RemoveValueChanged($deviceCombo, $deviceComboTextHandler)
    }
    $victoryImage.Source = $null
})

[void]$window.ShowDialog()
