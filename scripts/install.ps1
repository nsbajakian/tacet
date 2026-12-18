<#
.SYNOPSIS
    Create .venv and install Tacet into it (editable, with the dev tools).

.DESCRIPTION
    Finds Python 3.14+ (the py launcher first, then python on PATH), creates .venv in
    the repository root, upgrades pip, runs `pip install -e . --group dev`, and checks
    that tkinter works. Safe to run again: an existing .venv is reused.

.PARAMETER Python
    Path to a python.exe to use instead of searching.

.PARAMETER NoDev
    Install only the game, without pytest, hypothesis and ruff.

.PARAMETER Recreate
    Delete .venv first and build it from scratch.

.EXAMPLE
    .\install.cmd
    .\install.cmd -Recreate
    powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -NoDev
#>
[CmdletBinding()]
param(
    [string]$Python = "",
    [switch]$NoDev,
    [switch]$Recreate
)

$ErrorActionPreference = "Stop"
$MinVersion = [version]"3.14"
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root ".venv"
$VenvPy = Join-Path $Venv "Scripts\python.exe"

function Fail([string]$msg) {
    Write-Host "install: $msg" -ForegroundColor Red
    exit 1
}

function Step([string]$msg) {
    Write-Host "==> $msg"
}

# Run a native command and stop if it fails.
function Invoke-Checked([string]$exe, [string[]]$argv) {
    & $exe @argv
    if ($LASTEXITCODE -ne 0) {
        Fail "'$exe $($argv -join ' ')' failed (exit $LASTEXITCODE)"
    }
}

# The version of a Python command, or $null if it doesn't run (e.g. the Store alias).
function Get-PyVersion([string]$exe, [string[]]$pre) {
    try {
        $out = & $exe @pre -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { return [version]($out | Select-Object -Last 1) }
    } catch {}
    return $null
}

# Returns @(exe, prefix-args) for a Python >= 3.14.
function Find-Python {
    if ($Python) {
        $v = Get-PyVersion $Python @()
        if (-not $v) { Fail "cannot run '$Python'" }
        if ($v -lt $MinVersion) { Fail "'$Python' is Python $v; Tacet needs $MinVersion or newer" }
        return ,@($Python, @())
    }
    $candidates = @(
        @("py", @("-3.14")),
        @("py", @("-3")),
        @("python", @()),
        @("python3", @())
    )
    foreach ($c in $candidates) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
        $v = Get-PyVersion $c[0] $c[1]
        if ($v -and $v -ge $MinVersion) { return ,$c }
    }
    Fail ("Python $MinVersion or newer was not found. Install it from " +
          "https://www.python.org/downloads/windows/ (tick 'tcl/tk and IDLE' and " +
          "'py launcher'), then run this again, or pass -Python C:\path\to\python.exe")
}

Set-Location $Root

if ($Recreate -and (Test-Path $Venv)) {
    Step "Removing $Venv"
    Remove-Item -Recurse -Force $Venv
}

if (Test-Path $VenvPy) {
    $v = Get-PyVersion $VenvPy @()
    if (-not $v -or $v -lt $MinVersion) {
        Fail ".venv uses Python $v, which is too old or broken; run again with -Recreate"
    }
    Step "Reusing .venv (Python $v)"
} else {
    $py = Find-Python
    $exe, $pre = $py[0], $py[1]
    Step "Creating .venv with $exe $($pre -join ' ') (Python $(Get-PyVersion $exe $pre))"
    Invoke-Checked $exe ($pre + @("-m", "venv", $Venv))
}

Step "Upgrading pip (dependency groups need pip 25.1+)"
Invoke-Checked $VenvPy @("-m", "pip", "install", "--quiet", "--upgrade", "pip")

if ($NoDev) {
    Step "Installing tacet (editable)"
    Invoke-Checked $VenvPy @("-m", "pip", "install", "--quiet", "-e", ".")
} else {
    Step "Installing tacet (editable) with dev tools"
    Invoke-Checked $VenvPy @("-m", "pip", "install", "--quiet", "-e", ".", "--group", "dev")
}

Step "Checking tkinter"
# Windows PowerShell turns redirected stderr into errors, so catch them too.
$tkOk = $false
try {
    & $VenvPy -c "import tkinter; tkinter.Tcl()" 2>$null
    $tkOk = ($LASTEXITCODE -eq 0)
} catch {}
if (-not $tkOk) {
    Fail ("tkinter is missing. Re-run the python.org installer, choose Modify, tick " +
          "'tcl/tk and IDLE', then run this again with -Recreate")
}

Write-Host ""
Write-Host "Done. Run the game with:" -ForegroundColor Green
Write-Host "  .venv\Scripts\python -m tacet"
Write-Host "  .venv\Scripts\python -m tacet --viewer"
if (-not $NoDev) {
    Write-Host "Tests and lint:"
    Write-Host "  .venv\Scripts\pytest"
    Write-Host "  .venv\Scripts\ruff check ."
}
