$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

$python = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Virtual environment not found."
}

Write-Host "Installing PyInstaller..."
& $python -m pip install pyinstaller

if ($LASTEXITCODE -ne 0) {
    throw "Installation failed."
}

Write-Host "Building PostureAI..."
& $python -m PyInstaller --clean --noconfirm PostureAI.spec

if ($LASTEXITCODE -ne 0) {
    throw "Build failed."
}

Write-Host "Build successfully completed!" -ForegroundColor Green
Write-Host "Output: dist\PostureAI\PostureAI.exe"