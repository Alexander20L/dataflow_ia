# CN-04 — Pruebas de extremo a extremo del proyecto en un navegador real (Playwright, caja negra).
# Usa la configuración del proyecto (apps/web/playwright.config.ts): API en 8001, web en 3100, base
# dataflow_e2e (se crea si falta, nunca se vacía), IA falsa y buzón de correo en disco.
# Requiere `npm run build` hecho (Iniciar-Servidores ya lo hace); con -Compilar lo repite.
param([switch]$Compilar)
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
# Límites documentados (.env.example); el .env local de desarrollo los rebaja.
foreach ($k in "DATAFLOW_MAX_UPLOAD_BYTES", "DATAFLOW_MAX_CSV_ROWS", "DATAFLOW_PROCESSING_TIMEOUT_SECONDS") {
    Set-Item "Env:$k" $EnvServidor[$k]
}
$ApiPy = Join-Path $Raiz "apps\api\.venv\Scripts\python.exe"
Push-Location $Raiz
try {
    $ErrorActionPreference = "Continue"
    if ($Compilar) { npm run build --workspace @dataflow/web *> "$Ev\build.txt" }
    & $ApiPy apps/api/scripts/prepare_e2e_db.py *> "$Ev\preparar-base.txt"
    Push-Location apps/web
    $env:PLAYWRIGHT_JUNIT_OUTPUT_NAME = Join-Path $Ev "junit-e2e.xml"
    $inicio = Get-Date
    npx playwright test --reporter=list,junit *> "$Ev\playwright.txt"
    "exit=$LASTEXITCODE; duracion_s=$([int]((Get-Date) - $inicio).TotalSeconds)" | Add-Content "$Ev\playwright.txt"
    Pop-Location
    & $Py "$PSScriptRoot\resumir.py" $Ev
}
finally { Pop-Location }
