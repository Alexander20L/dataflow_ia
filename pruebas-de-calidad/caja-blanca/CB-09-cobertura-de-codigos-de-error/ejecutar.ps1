# CB-09 — Cobertura de los códigos de error estables (caja blanca).
# Requiere haber ejecutado antes CB-01 (usa su evidencias/coverage.json).
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
$Cov = Join-Path $Calidad "caja-blanca\CB-01-cobertura-backend\evidencias\coverage.json"
if (-not (Test-Path $Cov)) { throw "Falta ${Cov}: ejecuta antes CB-01." }
Push-Location $Raiz
try {
    & $Py "$PSScriptRoot\codigos.py" $Ev $Cov *> "$Ev\codigos.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\codigos.txt"
    Get-Content "$Ev\codigos.txt"
}
finally { Pop-Location }
