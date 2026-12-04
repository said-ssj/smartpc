#Requires -Version 5.1
<#
.SYNOPSIS
    Ejecuta el exportador solo lectura del primer lote de SmartPC (dry-run por defecto).
.DESCRIPTION
    Requiere la variable de entorno RYA_READONLY_DATABASE_URL o el parámetro -SourceDsn.
    Por seguridad nunca imprime credenciales ni escribe archivos salvo que se pase -Execute.
#>
param(
    [string]$SourceDsn = $env:RYA_READONLY_DATABASE_URL,
    [string]$OutputPath = '',
    [switch]$Execute,
    [switch]$AllowLocalFixture
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendDir = Join-Path $ProjectRoot 'backend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "No se encontró el entorno virtual en '$VenvPython'. Ejecuta primero .\scripts\setup.ps1"
}

$pyArgs = @('-m', 'app.migration.exporter')
if ($Execute) { $pyArgs += '--execute' }
if ($AllowLocalFixture) { $pyArgs += '--allow-local-fixture' }
if ($OutputPath) { $pyArgs += @('--output', $OutputPath) }

Push-Location $BackendDir
try {
    $previous = $env:RYA_READONLY_DATABASE_URL
    try {
        if ($SourceDsn) { $env:RYA_READONLY_DATABASE_URL = $SourceDsn }
        & $VenvPython @pyArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally {
        $env:RYA_READONLY_DATABASE_URL = $previous
    }
} finally {
    Pop-Location
}
