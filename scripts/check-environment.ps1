#Requires -Version 5.1
<#
.SYNOPSIS
    Verifica las herramientas del entorno local requeridas por SmartPC sin modificar el sistema.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

$ProjectRoot = Split-Path -Path $PSScriptRoot -Parent
$BackendVenvPython = Join-Path $ProjectRoot 'backend\.venv\Scripts\python.exe'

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

Write-Host '=== SmartPC — Verificación de Entorno ===' -ForegroundColor Cyan
Write-Host "Directorio del proyecto: $ProjectRoot"

Write-Host "`n[Python]" -ForegroundColor Yellow
if (Test-Path -LiteralPath $BackendVenvPython) {
    $venvVer = & $BackendVenvPython --version 2>&1
    Write-Host "  backend\.venv : $venvVer ($BackendVenvPython)"
} else {
    Write-Host '  backend\.venv : No creado todavía (ejecuta scripts\setup.ps1)' -ForegroundColor DarkYellow
}
if (Get-Command py -ErrorAction SilentlyContinue) {
    py --list-paths | ForEach-Object { Write-Host "  $_" }
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    Write-Host "  python        : $(python --version 2>&1)"
}

Write-Host "`n[Gestores Python]" -ForegroundColor Yellow
if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Host "  uv            : $(uv --version 2>&1)"
} else {
    Write-Host '  uv            : No disponible (se puede usar python -m venv + pip)' -ForegroundColor DarkYellow
}

Write-Host "`n[Node / Angular]" -ForegroundColor Yellow
if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Host "  node          : $(node --version 2>&1)"
} else {
    Write-Host '  node          : NO INSTALADO' -ForegroundColor Red
}
if (Get-Command npm -ErrorAction SilentlyContinue) {
    Write-Host "  npm           : $(npm --version 2>&1)"
} else {
    Write-Host '  npm           : NO INSTALADO' -ForegroundColor Red
}
if (Get-Command ng -ErrorAction SilentlyContinue) {
    Write-Host "  ng            : $((Get-Command ng).Source)"
} else {
    Write-Host '  ng            : No disponible globalmente (puede usarse npx ng dentro de frontend/)' -ForegroundColor DarkYellow
}

Write-Host "`n[Git / Supabase / Docker]" -ForegroundColor Yellow
if (Get-Command git -ErrorAction SilentlyContinue) {
    Write-Host "  git           : $(git --version 2>&1)"
} else {
    Write-Host '  git           : NO INSTALADO' -ForegroundColor Red
}
if (Get-Command supabase -ErrorAction SilentlyContinue) {
    $supaVer = (supabase --version 2>&1 | Select-Object -First 1)
    Write-Host "  supabase      : $supaVer"
} else {
    Write-Host '  supabase      : No instalado (opcional en Fase 1)' -ForegroundColor DarkYellow
}
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Host "  docker        : $(docker --version 2>&1)"
} else {
    Write-Host '  docker        : No instalado (opcional en Fase 1)' -ForegroundColor DarkYellow
}

Write-Host "`n[SWI-Prolog / Janus]" -ForegroundColor Yellow
$swipl = Find-SwiplExecutable
if ($swipl) {
    $swiplVer = & $swipl --version 2>&1
    Write-Host "  swipl         : $swiplVer ($swipl)"
} else {
    Write-Host '  swipl         : NO DETECTADO' -ForegroundColor DarkYellow
}

if (Test-Path -LiteralPath $BackendVenvPython) {
    $probe = & $BackendVenvPython -c "import sys; sys.path.insert(0, r'$ProjectRoot\backend'); from app.logic.engine import probe_prolog_runtime; s = probe_prolog_runtime(); print(f'mode={s.mode} available={s.available} janus={s.janus_available} smoke={s.smoke_check_passed}')" 2>&1
    Write-Host "  backend probe : $probe"
}
