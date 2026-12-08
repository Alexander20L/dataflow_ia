# CB-08 — Pruebas basadas en propiedades (caja blanca) con Hypothesis (semilla fija).
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    & $Py -m pytest "$PSScriptRoot\test_propiedades.py" -v -p no:cacheprovider --hypothesis-show-statistics --junitxml "$Ev\junit.xml" *> "$Ev\pytest.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest.txt"
    Select-String -Path "$Ev\pytest.txt" -Pattern "passing examples|passed|failed" | ForEach-Object { $_.Line }
}
finally { Pop-Location }
