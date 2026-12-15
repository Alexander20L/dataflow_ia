# CB-06 — Reglas de arquitectura (caja blanca): pruebas AST del proyecto + oráculo independiente.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    & $Py -m pytest apps/api/tests/test_architecture.py -v -p no:cacheprovider --junitxml "$Ev\junit-arquitectura.xml" *> "$Ev\pytest-arquitectura.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest-arquitectura.txt"
    & $Py "$PSScriptRoot\grafo_dependencias.py" $Ev *> "$Ev\oraculo.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\oraculo.txt"
    & $Py "$PSScriptRoot\resumir.py" $Ev
}
finally { Pop-Location }
