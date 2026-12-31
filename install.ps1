<#
.SYNOPSIS
  One-command Windows installer for LEGO JW Dino Studio V11 (auto-detects agents & GPU).
.EXAMPLE
  .\install.ps1
  .\install.ps1 -Target all
  .\install.ps1 -Target claude,codex,muse -DryRun
#>
param(
    [string]$Target = "auto",
    [switch]$SkipPip,
    [switch]$DryRun,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$argsList = @("scripts/install.py", "--target", $Target)
if ($SkipPip)   { $argsList += "--skip-pip" }
if ($DryRun)    { $argsList += "--dry-run" }
if ($Uninstall) { $argsList += "--uninstall" }

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }
if (-not $py) { throw "Python 3.10+ not found on PATH. Install Python first." }

& $py.Source @argsList
