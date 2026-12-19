param(
    [switch]$List,
    [switch]$ResetDefault,
    [string]$Layout = "",
    [string]$SetRole = "",
    [string]$SetSlot = ""
)

. "$PSScriptRoot\Common.ps1"

$ErrorActionPreference = "Stop"

$validRoles = @("A", "B", "C", "D", "E")

function Normalize-Slot {
    param([string]$Slot)

    $value = $Slot.Trim().ToLowerInvariant().Replace("-", "_").Replace(" ", "_")
    $aliases = @{
        "1" = "left"
        "grid1" = "left"
        "hex1" = "left"
        "left" = "left"
        "other_left" = "left"
        "2" = "center"
        "grid2" = "center"
        "hex2" = "center"
        "center" = "center"
        "middle" = "center"
        "other_center" = "center"
        "3" = "right"
        "grid3" = "right"
        "hex3" = "right"
        "right" = "right"
        "icegirl" = "right"
        "4" = "lower_left"
        "grid4" = "lower_left"
        "hex4" = "lower_left"
        "lower_left" = "lower_left"
        "left_bottom" = "lower_left"
        "bottom_left" = "lower_left"
        "other_lower_left" = "lower_left"
        "5" = "grid5"
        "grid5" = "grid5"
        "hex5" = "grid5"
        "6" = "grid6"
        "grid6" = "grid6"
        "hex6" = "grid6"
        "7" = "bottom"
        "grid7" = "bottom"
        "hex7" = "bottom"
        "bottom" = "bottom"
        "lower_center" = "bottom"
        "bottom_center" = "bottom"
        "treant" = "bottom"
        "8" = "grid8"
        "grid8" = "grid8"
        "hex8" = "grid8"
    }
    if (-not $aliases.ContainsKey($value)) {
        throw "Unknown slot: $Slot. Use left, center, right, lower_left, or bottom."
    }
    return $aliases[$value]
}

function Show-Formation {
    param([hashtable]$Roles)

    Write-Host ""
    Write-Host "Current formation role slots:"
    foreach ($role in @("A", "B", "C", "D", "E")) {
        Write-Host ("  {0}: {1}" -f $role, [string]$Roles[$role])
    }
    Write-Host ""
    Write-Host "Grid order:"
    Write-Host "  1 2 3"
    Write-Host "  P 4 5"
    Write-Host "  6 7 8"
    Write-Host "P is pet-only and excluded from A/B/C/D/E."
    Write-Host "Slot names: left, center, right, lower_left, bottom"
}

function Save-ValidatedFormation {
    param($Roles)

    $used = @{}
    foreach ($role in $validRoles) {
        if ($Roles.Keys -notcontains $role) {
            throw "Missing role: $role"
        }
        $slot = Normalize-Slot ([string]$Roles[$role])
        if ($used.ContainsKey($slot)) {
            throw "Slot $slot is assigned to both $($used[$slot]) and $role."
        }
        $used[$slot] = $role
        $Roles[$role] = $slot
    }
    Save-FormationRoles -Roles $Roles | Out-Null
}

function Convert-LayoutToRoles {
    param([string]$LayoutText)

    $upper = $LayoutText.Trim().ToUpperInvariant()
    $rows = @(
        $upper -split "[/\\,; ]+" |
            Where-Object { $_ -ne "" }
    )
    if ($rows.Count -eq 1 -and $rows[0].Length -eq 5) {
        $rows = @($rows[0].Substring(0, 3), $rows[0].Substring(3, 1), $rows[0].Substring(4, 1))
    }

    $slotToRole = [ordered]@{}
    if ($rows.Count -eq 2 -and $rows[0].Length -eq 3 -and $rows[1].Length -eq 2) {
        $slotToRole["left"] = $rows[0][0].ToString()
        $slotToRole["center"] = $rows[0][1].ToString()
        $slotToRole["right"] = $rows[0][2].ToString()
        $slotToRole["lower_left"] = $rows[1][0].ToString()
        $slotToRole["bottom"] = $rows[1][1].ToString()
    }
    elseif ($rows.Count -eq 3 -and $rows[0].Length -eq 3 -and $rows[1].Length -eq 1 -and $rows[2].Length -eq 1) {
        $slotToRole["left"] = $rows[0][0].ToString()
        $slotToRole["center"] = $rows[0][1].ToString()
        $slotToRole["right"] = $rows[0][2].ToString()
        $slotToRole["grid5"] = $rows[1][0].ToString()
        $slotToRole["bottom"] = $rows[2][0].ToString()
    }
    else {
        throw "Layout must look like DBC/A/E, ABC/DE, or DBCAE."
    }

    $roles = @{}
    foreach ($role in $validRoles) {
        $roles[$role] = ""
    }
    foreach ($slot in $slotToRole.Keys) {
        $role = [string]$slotToRole[$slot]
        if ($validRoles -notcontains $role) {
            throw "Layout contains unknown role: $role"
        }
        if ($roles[$role]) {
            throw "Layout contains duplicate role: $role"
        }
        $roles[$role] = $slot
    }
    foreach ($role in $validRoles) {
        if (-not $roles[$role]) {
            throw "Layout is missing role: $role"
        }
    }
    return $roles
}

function Set-FormationRole {
    param(
        [string]$Role,
        [string]$Slot
    )

    $roleName = $Role.Trim().ToUpperInvariant()
    if ($validRoles -notcontains $roleName) {
        throw "Unknown role: $Role. Use A, B, C, D, or E."
    }
    $roles = Read-FormationRoles
    $roles[$roleName] = Normalize-Slot $Slot
    Save-ValidatedFormation -Roles $roles
}

Ensure-FormationConfig | Out-Null

if ($ResetDefault) {
    Save-FormationRoles -Roles (Get-DefaultFormationRoles) | Out-Null
    Show-Formation -Roles (Read-FormationRoles)
    exit 0
}

if ($Layout) {
    $roles = Convert-LayoutToRoles -LayoutText $Layout
    Save-ValidatedFormation -Roles $roles
    Show-Formation -Roles (Read-FormationRoles)
    exit 0
}

if ($SetRole) {
    if (-not $SetSlot) {
        throw "-SetSlot is required when -SetRole is used."
    }
    Set-FormationRole -Role $SetRole -Slot $SetSlot
    Show-Formation -Roles (Read-FormationRoles)
    exit 0
}

if ($List) {
    Show-Formation -Roles (Read-FormationRoles)
    exit 0
}

while ($true) {
    Show-Formation -Roles (Read-FormationRoles)
    Write-Host ""
    Write-Host "1. Set role slot"
    Write-Host "2. Set full layout"
    Write-Host "3. Reset default formation"
    Write-Host "0. Back"
    $choice = Read-Host "Select"

    switch ($choice) {
        "1" {
            $role = Read-Host "Role (A/B/C/D/E)"
            $slot = Read-Host "Slot (1-8, except pet P)"
            Set-FormationRole -Role $role -Slot $slot
        }
        "2" {
            $layoutText = Read-Host "Layout, for example DBC/A/E or ABC/DE"
            $roles = Convert-LayoutToRoles -LayoutText $layoutText
            Save-ValidatedFormation -Roles $roles
        }
        "3" {
            Save-FormationRoles -Roles (Get-DefaultFormationRoles) | Out-Null
        }
        "0" { break }
        default { Write-Host "Unknown option: $choice" }
    }
}
