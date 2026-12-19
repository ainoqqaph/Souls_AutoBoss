param(
    [switch]$List,
    [switch]$ResetDefault,
    [int]$SetRound = 0,
    [int]$SetMinLv = -1,
    [int]$SetTreantReviveLv = 0,
    [int]$SetIdinaDeathLv = 0,
    [int]$DeleteRound = 0
)

. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"

function Show-LevelGates {
    param([object[]]$Gates)

    Write-Host ""
    Write-Host "Current LV gates:"
    if ($Gates.Count -eq 0) {
        Write-Host "  No LV gates configured."
    }
    else {
        foreach ($gate in ($Gates | Sort-Object round)) {
            Write-Host ("  Round {0}: LV >= {1}" -f [int]$gate.round, [int]$gate.min_lv)
        }
    }
    $config = Read-RulesConfigObject
    if ($config.final_goal) { Write-Host "  Pause: R$($config.final_goal.round) LV$($config.final_goal.lv)+" }
    if ($config.PSObject.Properties["mode"] -and $config.mode -eq "zak") {
        if ($config.required_goal -and $config.final_goal.round -gt 8) { Write-Host "  Zak: required R8 LV60+" }
        Write-Host "  Slot 2 alive once in R$($config.prefer_tank_through_round); bleed guard: 3, 7."
        return
    }
    if ($script:settingsBoss -eq "red_boss") {
        Write-Host "  Adun: all five allies must survive."
        return
    }
    Write-Host ("  Abala death restarts before: LV < {0}" -f (Read-TreantReviveLv))
    Write-Host ("  Idina death restarts before: LV < {0}" -f (Read-IdinaDeathLv))
}

function Read-MenuInt {
    param(
        [string]$Prompt,
        [int]$Min,
        [int]$Max
    )

    while ($true) {
        $text = Read-Host $Prompt
        $value = 0
        if ([int]::TryParse($text, [ref]$value) -and $value -ge $Min -and $value -le $Max) {
            return $value
        }
        Write-Host "Please enter a number from $Min to $Max."
    }
}

function Set-LevelGate {
    param(
        [int]$Round,
        [int]$MinLv
    )

    if ($Round -lt 1 -or $Round -gt 15) {
        throw "Round must be 1 to 15."
    }
    if ($MinLv -lt 0 -or $MinLv -gt 99) {
        throw "LV must be 0 to 99."
    }

    $byRound = @{}
    foreach ($gate in (Read-LevelGates)) {
        $byRound[[int]$gate.round] = [int]$gate.min_lv
    }
    $byRound[$Round] = $MinLv
    $gates = @(
        foreach ($key in $byRound.Keys) {
            [pscustomobject]@{ round = [int]$key; min_lv = [int]$byRound[$key] }
        }
    )
    Save-LevelGates -Gates $gates | Out-Null
}

function Remove-LevelGate {
    param([int]$Round)

    if ($Round -lt 1 -or $Round -gt 15) {
        throw "Round must be 1 to 15."
    }

    $gates = @(
        Read-LevelGates |
            Where-Object { [int]$_.round -ne $Round } |
            ForEach-Object { [pscustomobject]@{ round = [int]$_.round; min_lv = [int]$_.min_lv } }
    )
    Save-LevelGates -Gates $gates | Out-Null
}

Ensure-RulesConfig | Out-Null

if ($ResetDefault) {
    Save-RulesSettings -Gates (Get-DefaultLevelGates) -TreantReviveLv (Get-DefaultTreantReviveLv) -IdinaDeathLv (Get-DefaultIdinaDeathLv) -RequireRound8 $true -AdaptivePace $true -DeathConfirmSamples 3 | Out-Null
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

if ($SetRound -gt 0) {
    Set-LevelGate -Round $SetRound -MinLv $SetMinLv
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

if ($SetTreantReviveLv -gt 0) {
    Save-TreantReviveLv -Level $SetTreantReviveLv | Out-Null
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

if ($SetIdinaDeathLv -gt 0) {
    Save-IdinaDeathLv -Level $SetIdinaDeathLv | Out-Null
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

if ($DeleteRound -gt 0) {
    Remove-LevelGate -Round $DeleteRound
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

if ($List) {
    Show-LevelGates -Gates (Read-LevelGates)
    exit 0
}

while ($true) {
    Show-LevelGates -Gates (Read-LevelGates)
    Write-Host ""
    Write-Host "1. Add or update LV gate"
    Write-Host "2. Delete LV gate"
    Write-Host "3. Reset default LV gates"
    Write-Host "4. Set Abala death-before LV"
    Write-Host "5. Set Idina death-before LV"
    Write-Host "0. Back"
    $choice = Read-Host "Select"

    switch ($choice) {
        "1" {
            $round = Read-MenuInt -Prompt "Round number (1-15)" -Min 1 -Max 15
            $minLv = Read-MenuInt -Prompt "Minimum LV for this round" -Min 0 -Max 99
            Set-LevelGate -Round $round -MinLv $minLv
        }
        "2" {
            $round = Read-MenuInt -Prompt "Round number to delete (1-15)" -Min 1 -Max 15
            Remove-LevelGate -Round $round
        }
        "3" {
            Save-RulesSettings -Gates (Get-DefaultLevelGates) -TreantReviveLv (Get-DefaultTreantReviveLv) -IdinaDeathLv (Get-DefaultIdinaDeathLv) -RequireRound8 $true -AdaptivePace $true -DeathConfirmSamples 3 | Out-Null
        }
        "4" {
            $level = Read-MenuInt -Prompt "Abala death restarts before LV (1-999)" -Min 1 -Max 999
            Save-TreantReviveLv -Level $level | Out-Null
        }
        "5" {
            $level = Read-MenuInt -Prompt "Idina death restarts before LV (1-999)" -Min 1 -Max 999
            Save-IdinaDeathLv -Level $level | Out-Null
        }
        "0" { break }
        default { Write-Host "Unknown option: $choice" }
    }
}
