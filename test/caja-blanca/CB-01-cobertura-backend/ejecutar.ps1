# CB-01 — Cobertura de sentencias y de ramas del backend (caja blanca).
# Ejecuta la batería completa de pytest del proyecto bajo coverage.py (ramas activadas).
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    $rc = Join-Path $PSScriptRoot ".coveragerc"
    $inicio = Get-Date
    & $Py -m coverage run --rcfile $rc -m pytest apps/api/tests -q -p no:cacheprovider --junitxml "$Ev\junit-pytest.xml" *> "$Ev\pytest.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest.txt"
    "duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\pytest.txt"
    & $Py -m coverage report --rcfile $rc *> "$Ev\coverage-report.txt"
    & $Py -m coverage json --rcfile $rc -o "$Ev\coverage.json" *> $null
    & $Py -m coverage xml --rcfile $rc -o "$Ev\coverage.xml" *> $null
    & $Py "$PSScriptRoot\resumir.py" $Ev
}
finally { Pop-Location }
