# CN-07 — Seguridad desde fuera: aislamiento, sesión, CSRF, Origin, cabeceras, destinos de bases (SSRF) y entradas maliciosas (caja negra).
# Requiere los servidores de prueba en marcha:
#   . .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
Esperar-Intentos 15
$inicio = Get-Date
& $Py "$PSScriptRoot\prueba.py" $Ev *> "$Ev\ejecucion.txt"
"exit=$LASTEXITCODE; duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\ejecucion.txt"
Get-Content "$Ev\ejecucion.txt"
