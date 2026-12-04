#Requires -Version 5.1
<#
.SYNOPSIS
    Inicia el frontend Angular de SmartPC en http://localhost:4200.
#>
param(
    [int]$Port = 4200
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$FrontendDir = Join-Path $ProjectRoot 'frontend'

if (-not (Test-Path -LiteralPath (Join-Path $FrontendDir 'node_modules'))) {
    throw "No se encontró 'frontend\node_modules'. Ejecuta primero .\scripts\setup.ps1"
}

Write-Host "Iniciando SmartPC Frontend en http://localhost:${Port} ..." -ForegroundColor Cyan

Push-Location $FrontendDir
try {
    $env:NG_CLI_ANALYTICS = 'false'
    npm start -- --port $Port
} finally {
    Pop-Location
}
