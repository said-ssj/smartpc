#Requires -Version 5.1
<#
.SYNOPSIS
    Inicia el backend FastAPI de SmartPC en http://127.0.0.1:8000 sin requerir activación manual del venv.
#>
param(
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 8000,
    [switch]$NoReload
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendDir = Join-Path $ProjectRoot 'backend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "No se encontró el entorno virtual en '$VenvPython'. Ejecuta primero .\scripts\setup.ps1"
}

Write-Host "Iniciando SmartPC Backend en http://${BindHost}:${Port} ..." -ForegroundColor Cyan
Write-Host "Documentación Swagger: http://${BindHost}:${Port}/docs" -ForegroundColor DarkCyan

$uvicornArgs = @('-m', 'uvicorn', 'app.main:app', '--host', $BindHost, '--port', "$Port")
if (-not $NoReload) {
    $uvicornArgs += '--reload'
}

Push-Location $BackendDir
try {
    & $VenvPython @uvicornArgs
} finally {
    Pop-Location
}
