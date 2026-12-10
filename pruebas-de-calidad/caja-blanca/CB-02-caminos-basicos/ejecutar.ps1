# CB-02 — Caminos básicos (caja blanca): un caso por camino independiente y cobertura por función.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    $env:COVERAGE_FILE = "$Ev\.coverage"
    & $Py -m coverage run --branch --source dataflow -m pytest "$PSScriptRoot\test_caminos.py" -v -p no:cacheprovider --junitxml "$Ev\junit.xml" *> "$Ev\pytest.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest.txt"
    & $Py -m coverage json -o "$Ev\coverage.json" *> $null
    & $Py "$Calidad\comun\cobertura_funciones.py" "$Ev\coverage.json" "$PSScriptRoot\cobertura-funciones.csv" `
        "modules/copilot/domain.py:verify_explanation" "platform/canonical.py:canonical" `
        "modules/ingestion/relations.py:affinity" "modules/ingestion/relations.py:containment" *> "$Ev\cobertura-funciones.txt"
    Get-Content "$Ev\cobertura-funciones.txt"
    Remove-Item "$Ev\.coverage" -ErrorAction SilentlyContinue
}
finally { Pop-Location; Remove-Item Env:\COVERAGE_FILE -ErrorAction SilentlyContinue }
