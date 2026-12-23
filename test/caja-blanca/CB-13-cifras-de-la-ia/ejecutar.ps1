# CB-13 — Verificación de las cifras escritas por la IA (caja blanca).
# No necesita los servidores de prueba: basta PostgreSQL de Docker en marcha.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
$inicio = Get-Date
& $Py -B "$PSScriptRoot\prueba.py" *> "$Ev\ejecucion.txt"
"exit=$LASTEXITCODE; duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\ejecucion.txt"
Get-Content "$Ev\ejecucion.txt"
