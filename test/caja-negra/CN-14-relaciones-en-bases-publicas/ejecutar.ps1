# CN-14 — Relaciones entre tablas en bases públicas (caja negra).
# No necesita los servidores de prueba: basta PostgreSQL de Docker en marcha.
# -Datos: carpeta con chinook.sqlite e instnwnd.sql (enlaces en el README de la prueba).
param([Parameter(Mandatory)][string]$Datos)
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
$inicio = Get-Date
& $Py -B "$PSScriptRoot\prueba.py" $Datos *> "$Ev\ejecucion.txt"
"exit=$LASTEXITCODE; duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\ejecucion.txt"
Get-Content "$Ev\ejecucion.txt"
