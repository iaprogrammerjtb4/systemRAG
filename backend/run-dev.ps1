# Arranca FastAPI sin necesidad de npm.
# Uso (desde la raíz del repo):  powershell -ExecutionPolicy Bypass -File .\backend\run-dev.ps1
$ErrorActionPreference = "Stop"
$backendRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $backendRoot

$python = $null
try {
    $python = (Get-Command python -ErrorAction Stop).Source
} catch {
    # ignorar
}

if (-not $python) {
    foreach ($p in @(
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
            (Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe")
        )) {
        if (Test-Path -LiteralPath $p) {
            $python = $p
            break
        }
    }
}

if (-not $python) {
    Write-Host "No se encontró Python. Instálalo o añade python.exe al PATH." -ForegroundColor Red
    exit 1
}

Write-Host "Usando: $python" -ForegroundColor Cyan
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
