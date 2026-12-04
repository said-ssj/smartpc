#Requires -Version 5.1
<#
.SYNOPSIS
    Ejecuta verificaciones de calidad y pruebas del monorepo SmartPC (Ruff, Pytest, SWI-Prolog y Angular).
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendDir = Join-Path $ProjectRoot 'backend'
$FrontendDir = Join-Path $ProjectRoot 'frontend'
$PrologTestsDir = Join-Path $ProjectRoot 'prolog\tests'

$VenvRuff = Join-Path $BackendDir '.venv\Scripts\ruff.exe'
$VenvPytest = Join-Path $BackendDir '.venv\Scripts\pytest.exe'

function Find-SwiplExecutable {
    $cmd = Get-Command swipl -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $candidates = @(
        'C:\Program Files\swipl\bin\swipl.exe',
        'C:\Program Files (x86)\swipl\bin\swipl.exe',
        (Join-Path $env:LOCALAPPDATA 'Programs\swipl\bin\swipl.exe')
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
    }
    return $null
}

Write-Host '=== SmartPC — Suite de Pruebas ===' -ForegroundColor Cyan

# 1. Backend Ruff + Pytest
Write-Host "`n[1/3] Backend: Ruff (lint + format) y Pytest..." -ForegroundColor Yellow
if (-not (Test-Path -LiteralPath $VenvPytest)) {
    throw "No se encontró Pytest en '$VenvPytest'. Ejecuta primero .\scripts\setup.ps1"
}

Push-Location $BackendDir
try {
    & $VenvRuff check app tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff check falló con código $LASTEXITCODE" }

    & $VenvRuff format --check app tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff format --check falló con código $LASTEXITCODE" }

    & $VenvPytest
    if ($LASTEXITCODE -ne 0) { throw "Pytest falló con código $LASTEXITCODE" }
} finally {
    Pop-Location
}

# 2. SWI-Prolog PLUnit
Write-Host "`n[2/3] Prolog: Pruebas PLUnit aisladas..." -ForegroundColor Yellow
$swipl = Find-SwiplExecutable
if ($swipl) {
    $prologTestFiles = Get-ChildItem -LiteralPath $PrologTestsDir -Filter '*_test.pl' | Sort-Object Name
    if (-not $prologTestFiles) {
        throw "No se encontraron archivos *_test.pl en '$PrologTestsDir'."
    }
    foreach ($testFile in $prologTestFiles) {
        Write-Host "  -> Ejecutando $($testFile.Name)..." -ForegroundColor DarkCyan
        & $swipl -q -s $testFile.FullName -g 'run_tests, halt'
        if ($LASTEXITCODE -ne 0) {
            throw "Las pruebas PLUnit de '$($testFile.Name)' fallaron con código $LASTEXITCODE"
        }
    }
} else {
    Write-Warning 'SWI-Prolog no fue detectado; se omiten las pruebas PLUnit directas.'
}

# 3. Frontend Angular unit tests
Write-Host "`n[3/3] Frontend: Pruebas unitarias Angular (Vitest)..." -ForegroundColor Yellow
Push-Location $FrontendDir
try {
    $env:NG_CLI_ANALYTICS = 'false'
    npx ng test --watch=false
    if ($LASTEXITCODE -ne 0) { throw "Las pruebas de Angular fallaron con código $LASTEXITCODE" }
} finally {
    Pop-Location
}

Write-Host "`nTodas las verificaciones finalizaron correctamente." -ForegroundColor Green
