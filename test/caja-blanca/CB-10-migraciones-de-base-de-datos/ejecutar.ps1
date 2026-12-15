# CB-10 — Migraciones de base de datos (caja blanca).
# 1) Pruebas de migración del proyecto (ida y vuelta, compare_metadata, inmutabilidad, bloqueo).
# 2) Verificación independiente sobre una base vacía creada para esta ejecución: upgrade a head,
#    `alembic check` (modelo y esquema idénticos), triggers de inmutabilidad, prueba de que un
#    UPDATE sobre un registro inmutable se rechaza y downgrade completo a base.
. "$PSScriptRoot\..\..\comun\entorno.ps1"
$Ev = Join-Path $PSScriptRoot "evidencias"
New-Item -ItemType Directory -Force $Ev | Out-Null
Registrar-Entorno $PSScriptRoot
$ErrorActionPreference = "Continue"
$Base = "dataflow_migraciones_" + (Get-Date -Format "yyyyMMddHHmmss")
function Sql([string]$Db, [string]$Consulta) {
    docker exec dataflow-postgres-1 psql -U dataflow -d $Db -v ON_ERROR_STOP=1 -Atc $Consulta 2>&1
}
Push-Location $Raiz
try {
    & $Py -m pytest (Get-ChildItem apps/api/tests/test_migration_*.py).FullName -v -p no:cacheprovider --junitxml "$Ev\junit-migraciones.xml" *> "$Ev\pytest-migraciones.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\pytest-migraciones.txt"

    Sql "postgres" "CREATE DATABASE $Base" | Out-File "$Ev\base-creada.txt"
    $env:DATAFLOW_DATABASE_URL = "postgresql+psycopg://dataflow:dataflow_local@127.0.0.1:55432/$Base"
    Push-Location apps/api
    $t = Measure-Command { & $Py -m alembic upgrade head *> "$Ev\alembic-upgrade.txt" }
    "exit=$LASTEXITCODE; duracion_s=$([math]::Round($t.TotalSeconds, 2))" | Add-Content "$Ev\alembic-upgrade.txt"
    & $Py -m alembic current *> "$Ev\alembic-current.txt"
    & $Py -m alembic history *> "$Ev\alembic-history.txt"
    & $Py -m alembic check *> "$Ev\alembic-check.txt"
    "exit=$LASTEXITCODE" | Add-Content "$Ev\alembic-check.txt"
    Pop-Location

    Sql $Base "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'" | Out-File "$Ev\tablas.txt"
    Sql $Base "SELECT event_object_table || ' ' || action_timing || ' ' || string_agg(event_manipulation, '/') FROM information_schema.triggers WHERE action_statement LIKE '%dataflow_immutable_record%' GROUP BY event_object_table, action_timing ORDER BY 1" | Out-File "$Ev\triggers-inmutables.txt"
    # La función de los triggers rechaza UPDATE y DELETE: se prueba sobre una tabla de prueba con
    # el mismo trigger (las tablas reales exigen filas relacionadas para insertar).
    Sql $Base "CREATE TABLE cb10_prueba (x int); CREATE TRIGGER immutable_record BEFORE UPDATE OR DELETE ON cb10_prueba FOR EACH ROW EXECUTE FUNCTION dataflow_immutable_record(); INSERT INTO cb10_prueba VALUES (1)" | Out-File "$Ev\inmutabilidad.txt"
    "--- UPDATE (debe fallar con IMMUTABLE_RECORD)" | Add-Content "$Ev\inmutabilidad.txt"
    Sql $Base "UPDATE cb10_prueba SET x = 2" | Add-Content "$Ev\inmutabilidad.txt"
    "--- DELETE (debe fallar con IMMUTABLE_RECORD)" | Add-Content "$Ev\inmutabilidad.txt"
    Sql $Base "DELETE FROM cb10_prueba" | Add-Content "$Ev\inmutabilidad.txt"
    "--- valor que sigue intacto" | Add-Content "$Ev\inmutabilidad.txt"
    Sql $Base "SELECT x FROM cb10_prueba" | Add-Content "$Ev\inmutabilidad.txt"
    Sql $Base "DROP TABLE cb10_prueba" | Out-Null

    Push-Location apps/api
    $t = Measure-Command { & $Py -m alembic downgrade base *> "$Ev\alembic-downgrade.txt" }
    "exit=$LASTEXITCODE; duracion_s=$([math]::Round($t.TotalSeconds, 2))" | Add-Content "$Ev\alembic-downgrade.txt"
    Pop-Location
    Sql $Base "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'" | Out-File "$Ev\tablas-tras-downgrade.txt"
}
finally {
    Pop-Location
    # Sólo se elimina la base vacía creada en esta misma ejecución.
    Sql "postgres" "DROP DATABASE IF EXISTS $Base" | Out-File "$Ev\base-eliminada.txt"
    $env:DATAFLOW_DATABASE_URL = "postgresql+psycopg://dataflow:dataflow_local@127.0.0.1:55432/dataflow_calidad"
}
& $Py "$PSScriptRoot\resumir.py" $Ev
