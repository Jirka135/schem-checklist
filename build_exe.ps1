# Postaví jednosouborové SchemChecklist.exe do dist\
# Použití:  .\build_exe.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .venv-build)) {
    python -m venv .venv-build
}
.\.venv-build\Scripts\python -m pip install --upgrade pip --quiet
.\.venv-build\Scripts\pip install -r requirements.txt pyinstaller --quiet

.\.venv-build\Scripts\pyinstaller `
    --onefile `
    --name SchemChecklist `
    --add-data "app/static;app/static" `
    --hidden-import anyio._backends._asyncio `
    --hidden-import python_multipart `
    --clean `
    --noconfirm `
    launcher.py

Write-Host ""
Write-Host "Hotovo: dist\SchemChecklist.exe"
