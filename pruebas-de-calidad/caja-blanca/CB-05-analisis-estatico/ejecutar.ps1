# CB-05 — Análisis estático del código (caja blanca).
# Ejecuta los analizadores sobre el código fuente sin ejecutarlo y mide la complejidad ciclomática.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    & $Py -m ruff --version *> "$Ev\ruff-version.txt"
    & $Py -m ruff check apps/api/src apps/api/tests apps/api/migrations apps/api/scripts *> "$Ev\ruff-check.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\ruff-check.txt"
    & $Py -m ruff format --check apps/api *> "$Ev\ruff-format.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\ruff-format.txt"
    Push-Location apps/api
    & $Py -m mypy *> "$Ev\mypy.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\mypy.txt"
    Pop-Location
    npm run lint *> "$Ev\eslint.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\eslint.txt"
    npm run typecheck *> "$Ev\tsc.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\tsc.txt"
    # Complejidad ciclomática (McCabe) de cada función del backend: umbral 1 para listarlas todas.
    & $Py -m ruff check apps/api/src --select C901 --config "lint.mccabe.max-complexity=1" --output-format concise *> "$Ev\complejidad-ruff.txt"
    & $Py "$PSScriptRoot\resumir.py" $Ev
}
finally { Pop-Location }
