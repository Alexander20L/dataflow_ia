# CB-07 — Pruebas de mutación (caja blanca) con la herramienta propia mutar.py.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    $inicio = Get-Date
    & $Py "$PSScriptRoot\mutar.py" $Ev *> "$Ev\mutacion.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\mutacion.txt"
    "duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\mutacion.txt"
    Get-Content "$Ev\resumen-mutacion.json"
}
finally { Pop-Location }
