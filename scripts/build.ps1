param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Create the Python 3.12 venv and install requirements-dev.txt first. See README.md.'
}
if (-not $SkipTests) {
    & $pythonPath -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed; packaging stopped.' }
}
& $pythonPath -m PyInstaller --noconfirm --clean FVTTMapForge.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
Write-Output (Join-Path $projectRoot 'dist\FVTTMapForge.exe')
