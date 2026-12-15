param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$env:PYINSTALLER_CONFIG_DIR = Join-Path $projectRoot 'build-v2\cache'
$env:MAPFORGE_EXE_NAME = 'FVTTMapForgeV2'
if (-not $SkipTests) {
    & $pythonPath -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed; packaging stopped.' }
}
& $pythonPath -m PyInstaller --noconfirm --distpath dist-v2 --workpath build-v2 FVTTMapForge.spec
if ($LASTEXITCODE -ne 0) { throw 'V2 build failed.' }
& $pythonPath -m scripts.make_release --v2
if ($LASTEXITCODE -ne 0) { throw 'V2 release assembly failed.' }
