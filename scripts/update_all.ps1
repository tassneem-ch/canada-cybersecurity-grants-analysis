param(
    [switch]$Full,
    [switch]$Discovery,
    [int[]]$Years
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

$common = @()
if ($Years) { $common += @("--years") + $Years }

if ($Full) {
    python main.py full @common
} else {
    python main.py incremental @common
}

if ($Discovery) {
    python main.py discovery
}

python main.py classify
python main.py validate
python main.py dedup
python main.py report
python main.py export
python main.py inventory
python main.py analysis
python main.py status
