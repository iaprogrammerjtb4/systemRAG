# Añade Node al PATH (instalación típica) y ejecuta Next.js.
# Uso:  powershell -ExecutionPolicy Bypass -File .\start-frontend.ps1
$ErrorActionPreference = "Stop"
$nodeDir = "C:\Program Files\nodejs"
if (Test-Path $nodeDir) {
    $env:Path = "$nodeDir;$env:Path"
}

Set-Location (Join-Path $PSScriptRoot "frontend")

try {
    $npm = (Get-Command npm -ErrorAction Stop).Source
} catch {
    Write-Host "No se encontró npm. Instala Node.js LTS o añade C:\Program Files\nodejs al PATH de usuario." -ForegroundColor Red
    exit 1
}

Write-Host "Usando: $npm" -ForegroundColor Cyan
& npm run dev
