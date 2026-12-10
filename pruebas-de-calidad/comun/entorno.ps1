# Entorno común de las pruebas de calidad. Cada ejecutar.ps1 lo carga con:
#   . "$PSScriptRoot\..\..\comun\entorno.ps1"
# Usa una base de datos aislada (dataflow_calidad) y la IA determinista de pruebas: los
# resultados no dependen de un proveedor externo ni tocan los datos de desarrollo.

$ErrorActionPreference = "Stop"
$Global:Raiz = (Resolve-Path "$PSScriptRoot\..\..").Path
$Global:Calidad = Join-Path $Raiz "pruebas-de-calidad"
$Global:Py = Join-Path $Calidad ".venv\Scripts\python.exe"
$Global:Api = Join-Path $Raiz "apps\api"

$env:DATAFLOW_DATABASE_URL = "postgresql+psycopg://dataflow:dataflow_local@127.0.0.1:55432/dataflow_calidad"
$env:DATAFLOW_TEST_DATABASE_URL = $env:DATAFLOW_DATABASE_URL
$env:DATAFLOW_STORAGE_PATH = Join-Path $Raiz ".data\calidad-objects"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
# La batería del proyecto (CB-01, CB-10) corre con sus valores por defecto: sin IA ni correo.
Remove-Item Env:\DATAFLOW_AI_PROVIDER, Env:\DATAFLOW_EMAIL_PROVIDER, Env:\DATAFLOW_EMAIL_OUTBOX_PATH -ErrorAction SilentlyContinue

# Servidores de las pruebas de caja negra: IA determinista de pruebas y correo a un buzón en disco
# (la verificación por código queda obligatoria, como en producción con SMTP).
$Global:Outbox = Join-Path $Raiz ".data\calidad-outbox"
$Global:EnvServidor = @{
    DATAFLOW_AI_PROVIDER = "fake"
    DATAFLOW_EMAIL_PROVIDER = "outbox"
    DATAFLOW_EMAIL_OUTBOX_PATH = $Outbox
    DATAFLOW_EMAIL_FROM = "DataFlow AI <no-responder@example.com>"
    # CN-07: modo público de bases (ADR-050) para probar desde fuera la regla de destinos (SSRF).
    # Sin conector (sólo desarrollo); los destinos privados se rechazan antes de conectar.
    DATAFLOW_DATABASE_PUBLIC_ACCESS = "true"
    DATAFLOW_DATABASE_PUBLIC_UNISOLATED = "true"
    # Límites documentados (apps/api/.env.example, ADR-053). El .env local de desarrollo los rebaja
    # (5 MiB, 100 000 filas, 45 s); las variables de entorno tienen prioridad sobre ese archivo.
    DATAFLOW_MAX_UPLOAD_BYTES = "52428800"
    DATAFLOW_MAX_CSV_ROWS = "1000000"
    DATAFLOW_PROCESSING_TIMEOUT_SECONDS = "300"
}

if (-not (Test-Path $Py)) {
    throw "Falta el entorno de calidad. Ver pruebas-de-calidad/README.md (Preparación)."
}

function Registrar-Entorno([string]$Carpeta) {
    # Guarda commit, versiones y equipo en evidencias/entorno.json.
    & $Py (Join-Path $Calidad "comun\registrar_entorno.py") (Join-Path $Carpeta "evidencias\entorno.json")
}

function Esperar-Intentos([int]$Necesarios = 10) {
    # Todas las pruebas de caja negra llegan desde 127.0.0.1 y la API admite 100 intentos de acceso
    # (registro, inicio de sesión y restablecimiento) por IP cada 15 min. Antes de empezar se espera a
    # que queden al menos $Necesarios; la consulta es de sólo lectura sobre la base de prueba.
    while ($true) {
        $usados = [int](docker exec dataflow-postgres-1 psql -U dataflow -d dataflow_calidad -tAc `
            "select count(*) from identity_attempts where created_at > now() - interval '15 minutes'")
        if ((100 - $usados) -ge $Necesarios) { break }
        Write-Host "Intentos de acceso usados en 15 min: $usados/100; se necesitan $Necesarios. Esperando 30 s…"
        Start-Sleep -Seconds 30
    }
}
