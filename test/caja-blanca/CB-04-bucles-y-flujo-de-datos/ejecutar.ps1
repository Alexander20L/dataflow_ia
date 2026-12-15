# CB-04 — Bucles y flujo de datos (caja blanca) en la estadística del motor, con SciPy como oráculo.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    $env:COVERAGE_FILE = "$Ev\.coverage"
    & $Py -m coverage run --branch --source dataflow -m pytest "$PSScriptRoot\test_bucles.py" -v -p no:cacheprovider --junitxml "$Ev\junit.xml" *> "$Ev\pytest.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest.txt"
    & $Py -m coverage json -o "$Ev\coverage.json" *> $null
    & $Py "$Calidad\comun\cobertura_funciones.py" "$Ev\coverage.json" "$PSScriptRoot\cobertura-funciones.csv" `
        "modules/exploration/statistics.py:benjamini_hochberg" "modules/exploration/statistics.py:chi_square" `
        "modules/exploration/statistics.py:kruskal_wallis" *> "$Ev\cobertura-funciones.txt"
    Get-Content "$Ev\cobertura-funciones.txt"
    Remove-Item "$Ev\.coverage" -ErrorAction SilentlyContinue
}
finally { Pop-Location; Remove-Item Env:\COVERAGE_FILE -ErrorAction SilentlyContinue }
