#Requires -Version 5.1
<#
.SYNOPSIS
    Instala las dependencias locales del backend (Python/uv) y frontend (npm) de SmartPC.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendDir = Join-Path $ProjectRoot 'backend'
$FrontendDir = Join-Path $ProjectRoot 'frontend'

function Find-SwiplBinDir {
    $cmd = Get-Command swipl -ErrorAction SilentlyContinue
    if ($cmd) { return Split-Path -Path $cmd.Source -Parent }

    $candidates = @(
        'C:\Program Files\swipl\bin',
        'C:\Program Files (x86)\swipl\bin',
        (Join-Path $env:LOCALAPPDATA 'Programs\swipl\bin')
    )
    foreach ($dir in $candidates) {
        if ($dir -and (Test-Path -LiteralPath (Join-Path $dir 'swipl.exe'))) {
            return $dir
        }
    }
    return $null
}

Write-Host '=== SmartPC — Instalación de Dependencias ===' -ForegroundColor Cyan

# 1. Backend
Write-Host "`n[1/2] Configurando entorno virtual y dependencias del backend..." -ForegroundColor Yellow
Push-Location $BackendDir
try {
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    $swiplBin = Find-SwiplBinDir

    if ($uvCmd) {
        $oldPath = $env:PATH
        try {
            if ($swiplBin) {
                $env:PATH = "$swiplBin;$oldPath"
                Write-Host "  SWI-Prolog detectado en '$swiplBin'. Ejecutando: uv sync --python 3.12 --extra prolog"
                uv sync --python 3.12 --extra prolog
            } else {
                Write-Host '  SWI-Prolog no detectado. Ejecutando: uv sync --python 3.12'
                uv sync --python 3.12
            }
        } finally {
            $env:PATH = $oldPath
        }
    } else {
        Write-Warning 'uv no está disponible. Usando alternativa py -3.12 -m venv + pip.'
        if (-not (Test-Path -LiteralPath (Join-Path $BackendDir '.venv\Scripts\python.exe'))) {
            py -3.12 -m venv .venv
        }
        & '.\.venv\Scripts\python.exe' -m pip install --upgrade pip
        & '.\.venv\Scripts\python.exe' -m pip install -e . pytest httpx ruff
    }
} finally {
    Pop-Location
}

# 2. Frontend
Write-Host "`n[2/2] Instalando dependencias del frontend Angular..." -ForegroundColor Yellow
Push-Location $FrontendDir
try {
    if (Test-Path -LiteralPath (Join-Path $FrontendDir 'package-lock.json')) {
        npm ci
    } else {
        npm install
    }
} finally {
    Pop-Location
}

Write-Host "`nInstalación completada correctamente." -ForegroundColor Green
