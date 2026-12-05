[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Root,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path -LiteralPath $Root).Path
$python = Join-Path $Root 'runtime\venv\Scripts\python.exe'
$reference = Join-Path $Root 'upstream-integration'
$target = Join-Path $Root 'cli'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Existing Python runtime not found: $python"
}
if (-not (Test-Path -LiteralPath (Join-Path $reference 'src\reco\coders\encoder.py') -PathType Leaf)) {
    throw "Patched reference checkout not found: $reference"
}

$source = $PSScriptRoot
$names = @('jai.py', 'jai.cmd')
foreach ($name in $names) {
    $from = Join-Path $source $name
    $to = Join-Path $target $name
    if (-not (Test-Path -LiteralPath $from -PathType Leaf)) {
        throw "Missing distribution file: $from"
    }
    if ((Test-Path -LiteralPath $to) -and -not $Force) {
        if ((Get-FileHash -LiteralPath $from).Hash -ne (Get-FileHash -LiteralPath $to).Hash) {
            throw "Existing CLI differs: $to. Review it before using -Force."
        }
    }
}

New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in $names) {
    $from = Join-Path $source $name
    $to = Join-Path $target $name
    if ($from -ne $to) {
        Copy-Item -LiteralPath $from -Destination $to -Force
    }
}

& $python (Join-Path $target 'jai.py') --version
if ($LASTEXITCODE -ne 0) {
    throw "CLI startup check failed."
}

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $target) {
    $newPath = (@($userPath, $target) | Where-Object { $_ }) -join ';'
    [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
}

# Also activate the command in this PowerShell process.
if (($env:Path -split ';') -notcontains $target) {
    $env:Path = "$target;$env:Path"
}

Write-Host "Installed: $target\jai.cmd"
Write-Host 'Run jai --help and jai doctor. Reopen other sessions to pick up PATH.'
