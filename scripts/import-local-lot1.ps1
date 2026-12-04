#Requires -Version 5.1
<#
.SYNOPSIS
    Ejecuta el importador seguro e idempotente de SmartPC sobre un PostgreSQL local destino (dry-run por defecto).
.DESCRIPTION
    Rechaza automáticamente cualquier conexión hacia el proyecto RYA original.
    Sin -Execute ejecuta la validación e inserción en transacción con ROLLBACK.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$BundlePath,
    [string]$TargetDsn = $env:SMARTPC_LOCAL_DATABASE_URL,
    [switch]$ApplySchema,
    [switch]$Execute
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendDir = Join-Path $ProjectRoot 'backend'
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "No se encontró el entorno virtual en '$VenvPython'. Ejecuta primero .\scripts\setup.ps1"
}

$resolvedBundle = (Resolve-Path -LiteralPath $BundlePath).Path
$pyArgs = @('-m', 'app.migration.importer', '--bundle', $resolvedBundle)
if ($ApplySchema) { $pyArgs += '--apply-schema' }
if ($Execute) { $pyArgs += '--execute' }

Push-Location $BackendDir
try {
    $previous = $env:SMARTPC_LOCAL_DATABASE_URL
    try {
        if ($TargetDsn) { $env:SMARTPC_LOCAL_DATABASE_URL = $TargetDsn }
        & $VenvPython @pyArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally {
        $env:SMARTPC_LOCAL_DATABASE_URL = $previous
    }
} finally {
    Pop-Location
}
