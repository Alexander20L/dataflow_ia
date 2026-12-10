# CB-11 — Seguridad estática (bandit) y vulnerabilidades conocidas en dependencias (pip-audit, npm audit).
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    & $Py -m bandit --version *> "$Ev\bandit-version.txt"
    # Todo el código del backend (no las pruebas: usan assert y datos de prueba a propósito).
    & $Py -m bandit -r apps/api/src -f json -o "$Ev\bandit.json" -q
    "exit=$LASTEXITCODE" | Set-Content "$Ev\bandit-exit.txt"
    & $Py -m bandit -r apps/api/src -f txt -o "$Ev\bandit.txt" -q
    # Dependencias Python fijadas del backend (requirements.lock) contra la base de datos de PyPI/OSV.
    & $Py -m pip_audit -r apps/api/requirements.lock -f json -o "$Ev\pip-audit.json" --progress-spinner off *> "$Ev\pip-audit.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pip-audit.txt"
    # Dependencias JavaScript (package-lock.json) contra el registro de npm.
    npm audit --json *> "$Ev\npm-audit.json"
    npm audit *> "$Ev\npm-audit.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\npm-audit.txt"
    # Sólo las dependencias que llegan a producción (sin herramientas de desarrollo).
    npm audit --omit=dev *> "$Ev\npm-audit-produccion.txt"
    & $Py "$PSScriptRoot\resumir.py" $Ev
}
finally { Pop-Location }
