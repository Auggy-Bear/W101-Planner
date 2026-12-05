# Rebuild the Wizard404 planner.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python build.py
