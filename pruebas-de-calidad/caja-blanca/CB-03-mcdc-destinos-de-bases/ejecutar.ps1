# CB-03 — MC/DC de la regla de destinos de bases (caja blanca) y cobertura de sus funciones.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    $env:COVERAGE_FILE = "$Ev\.coverage"
    & $Py -m coverage run --branch --source dataflow -m pytest "$PSScriptRoot\test_mcdc.py" -v -p no:cacheprovider --junitxml "$Ev\junit.xml" *> "$Ev\pytest.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest.txt"
    & $Py -m coverage json -o "$Ev\coverage.json" *> $null
    & $Py "$Calidad\comun\cobertura_funciones.py" "$Ev\coverage.json" "$PSScriptRoot\cobertura-funciones.csv" `
        "platform/destinations.py:decide" "platform/destinations.py:is_public" `
        "platform/destinations.py:is_denied" "platform/destinations.py:embedded_ipv4" *> "$Ev\cobertura-funciones.txt"
    Get-Content "$Ev\cobertura-funciones.txt"
    Remove-Item "$Ev\.coverage" -ErrorAction SilentlyContinue
}
finally { Pop-Location; Remove-Item Env:\COVERAGE_FILE -ErrorAction SilentlyContinue }
