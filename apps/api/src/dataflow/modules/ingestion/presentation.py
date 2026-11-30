from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.concurrency import run_in_threadpool

from dataflow.bootstrap.database_copies import copy_job
from dataflow.bootstrap.dependencies import (
    Analysis,
    CopyRunnerDep,
    CurrentIdentity,
    Ingestion,
    Objects,
)
from dataflow.modules.analytics.contracts import AutomaticAnalysis, AutomaticEvidence
from dataflow.modules.ingestion.application import ConnectionAccess, CopyKind, DatabaseEngine
from dataflow.modules.ingestion.contracts import (
    DatabaseAccess,
    DatabaseCopy,
    DataModel,
    Diagnostic,
    IngestionSummary,
    PostgresConnection,
    ReadXlsxParameters,
    RecordsPage,
    RelatedFilesRequest,
    SourceOrigin,
    SourceReview,
    SqlServerConnection,
    XlsxInspection,
    XlsxSelection,
)
from dataflow.modules.ingestion.domain import ImportState
from dataflow.modules.quality.contracts import QualityReport
from dataflow.modules.understanding.contracts import DatasetProfile
from dataflow.platform import destinations
from dataflow.platform.config import get_settings
from dataflow.platform.csv_export import CsvProfile
from dataflow.platform.errors import ApplicationError

router = APIRouter(prefix="/api/v1", tags=["Datasets"])


def connection_access(request: Request, allowed_hosts: list[str]) -> ConnectionAccess:
    """Fase 32 (ADR-050): la política de destinos de este entorno. En el modo público se
    deniegan siempre la base de DataFlow y `DATAFLOW_DATABASE_DENIED_HOSTS`, ya resueltas."""
    settings = get_settings()
    denied: tuple[str, ...] = ()
    if settings.database_public_access:
        own = urlsplit(settings.database_url).hostname or ""
        denied = destinations.denied_networks([own, *settings.database_denied_hosts])
    policy = destinations.DestinationPolicy(
        tuple(allowed_hosts), settings.database_public_access, denied
    )
    return ConnectionAccess(policy, request.client.host if request.client else "")


@router.get("/database-access", response_model=DatabaseAccess, operation_id="getDatabaseAccess")
def database_access(identity: CurrentIdentity) -> DatabaseAccess:
    """Fase 32: a qué bases se puede conectar en este entorno y, en el modo público, desde qué
    direcciones sale DataFlow (la persona debe permitirlas en su base)."""
    del identity  # sólo para personas con sesión
    settings = get_settings()
    listed = any(h.strip() for h in settings.postgresql_allowed_hosts)
    postgresql: Literal["disabled", "allowlist", "public"] = (
        "public" if settings.database_public_access else "allowlist" if listed else "disabled"
    )
    sqlserver: Literal["disabled", "allowlist"] = (
        "allowlist" if any(h.strip() for h in settings.sqlserver_allowed_hosts) else "disabled"
    )
    return DatabaseAccess(
        postgresql=postgresql,
        sqlserver=sqlserver,
        egress_ips=settings.database_egress_ips if postgresql == "public" else [],
    )


class VersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    dataset_id: UUID
    project_id: UUID
    number: int
    file_name: str
    sha256: str
    byte_size: int
    created_at: datetime
    execution_id: UUID
    state: ImportState
    row_count: int | None
    column_count: int | None
    error_code: str | None
    error_message: str | None
    attempts: int
    kind: Literal["imported", "derived"]
    parent_version_id: UUID | None
    source_selection: XlsxSelection | None = None
    source_origin: SourceOrigin | None = None


class VersionPage(BaseModel):
    items: list[VersionResponse]
    total: int
    limit: int
    offset: int


@router.get(
    "/datasets/summary", response_model=IngestionSummary, operation_id="getIngestionSummary"
)
def summary(identity: CurrentIdentity, service: Ingestion) -> IngestionSummary:
    return service.summary(identity.user.id)


@router.post(
    "/projects/{project_id}/imports",
    status_code=202,
    response_model=VersionResponse,
    operation_id="uploadCsv",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_csv(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    file_name: Annotated[str, Query(min_length=1, max_length=255)],
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    separator: Literal["auto", ",", ";", "tab"] = "auto",
) -> VersionResponse:
    if request.headers.get("content-type", "").split(";")[0].strip() != "text/csv":
        raise ApplicationError(
            "CSV_CONTENT_TYPE", "Envía el contenido CSV con Content-Type text/csv.", 415
        )
    maximum = get_settings().max_upload_bytes
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > maximum:
            raise ApplicationError(
                "FILE_TOO_LARGE", f"El CSV supera el límite de {megabytes(maximum)} MB.", 413
            )
        chunks.append(chunk)
    version = await run_in_threadpool(
        service.submit,
        identity.user.id,
        project_id,
        file_name,
        b"".join(chunks),
        separator,
        request_key,
        request.state.correlation_id,
    )
    return VersionResponse.model_validate(version)


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
XLSX_BODY = {
    "requestBody": {
        "required": True,
        "content": {XLSX_MIME: {"schema": {"type": "string", "format": "binary"}}},
    }
}


PDF_MIME = "application/pdf"
PDF_BODY = {
    "requestBody": {
        "required": True,
        "content": {PDF_MIME: {"schema": {"type": "string", "format": "binary"}}},
    }
}


async def xlsx_body(request: Request) -> bytes:
    if request.headers.get("content-type", "").split(";")[0].strip() != XLSX_MIME:
        raise ApplicationError(
            "XLSX_CONTENT_TYPE", f"Envía el libro con Content-Type {XLSX_MIME}.", 415
        )
    return await limited_body(request)


def megabytes(size: int) -> int:
    return size // (1024 * 1024)


async def limited_body(request: Request) -> bytes:
    maximum = get_settings().max_upload_bytes
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > maximum:
            raise ApplicationError(
                "FILE_TOO_LARGE", f"El libro supera el límite de {megabytes(maximum)} MB.", 413
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/projects/{project_id}/imports/xlsx/inspect",
    response_model=XlsxInspection,
    operation_id="inspectXlsx",
    openapi_extra=XLSX_BODY,
)
async def inspect_xlsx(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    file_name: Annotated[str, Query(min_length=1, max_length=255)],
    sheet: Annotated[str | None, Query(min_length=1, max_length=31)] = None,
    table: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
    header_row: Annotated[int, Query(ge=1, le=1_048_576)] = 1,
) -> XlsxInspection:
    """Hojas, tablas con nombre y vista previa; no guarda nada. Sin `sheet` ni `table`
    muestra la elección automática del sistema (`selection`, Fase 13B)."""
    content = await xlsx_body(request)
    return await run_in_threadpool(
        service.inspect_xlsx,
        identity.user.id,
        project_id,
        file_name,
        content,
        sheet,
        table,
        header_row,
    )


@router.post(
    "/projects/{project_id}/imports/xlsx",
    status_code=202,
    response_model=VersionResponse,
    operation_id="uploadXlsx",
    openapi_extra=XLSX_BODY,
)
async def upload_xlsx(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    file_name: Annotated[str, Query(min_length=1, max_length=255)],
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    sheet: Annotated[str | None, Query(min_length=1, max_length=31)] = None,
    table: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
    header_row: Annotated[int, Query(ge=1, le=1_048_576)] = 1,
) -> VersionResponse:
    """Importa un libro con ingestion.read_xlsx@1. Sin `sheet` ni `table` (Fase 13B), el
    sistema elige la hoja o tabla y la cabecera (`xlsx-selection-v1`) y lo informa en
    `source_selection`; con `table` hay que indicar también su `sheet`."""
    if sheet is None and table is not None:
        raise ApplicationError(
            "XLSX_SHEET_REQUIRED", "Indica la hoja de la tabla o deja que el sistema elija.", 422
        )
    content = await xlsx_body(request)
    version = await run_in_threadpool(
        service.submit_xlsx,
        identity.user.id,
        project_id,
        file_name,
        content,
        ReadXlsxParameters(sheet=sheet, table=table, header_row=header_row) if sheet else None,
        request_key,
        request.state.correlation_id,
    )
    return VersionResponse.model_validate(version)


@router.post(
    "/projects/{project_id}/imports/pdf",
    status_code=202,
    response_model=VersionResponse,
    operation_id="uploadPdf",
    openapi_extra=PDF_BODY,
)
async def upload_pdf(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    file_name: Annotated[str, Query(min_length=1, max_length=255)],
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> VersionResponse:
    """Fase 18B: importa las tablas de un PDF con texto (`pdf-selection-v1`). Devuelve la
    versión de la tabla principal; las demás tablas se registran como versiones propias y se
    indican en `source_origin`. PDF escaneado: 422 `PDF_NO_TEXT`; sin tablas: `PDF_NO_TABLES`."""
    if request.headers.get("content-type", "").split(";")[0].strip() != PDF_MIME:
        raise ApplicationError(
            "PDF_CONTENT_TYPE", f"Envía el PDF con Content-Type {PDF_MIME}.", 415
        )
    content = await limited_body(request)
    version = await run_in_threadpool(
        service.submit_pdf,
        identity.user.id,
        project_id,
        file_name,
        content,
        request_key,
        request.state.correlation_id,
    )
    return VersionResponse.model_validate(version)


async def start_copy(
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    runner: CopyRunnerDep,
    objects: Objects,
    project_id: UUID,
    engine: DatabaseEngine,
    kind: CopyKind,
    connection: PostgresConnection | SqlServerConnection,
    key: UUID,
) -> DatabaseCopy:
    """Fase 33 (ADR-051): comprobación previa e intento en la petición; la copia sigue en
    segundo plano (la contraseña sólo vive en memoria) y se consulta con `getDatabaseCopy`."""
    allowed = (
        get_settings().postgresql_allowed_hosts
        if engine == "postgresql"
        else get_settings().sqlserver_allowed_hosts
    )
    owner = identity.user.id
    copy, ticket = await run_in_threadpool(
        service.start_database_copy,
        owner,
        project_id,
        engine,
        kind,
        connection,
        connection_access(request, allowed),
    )
    job = copy_job(
        objects,
        owner,
        project_id,
        engine,
        kind,
        connection,
        ticket,
        key,
        request.state.correlation_id,
    )
    await run_in_threadpool(runner.submit, owner, copy.id, job)
    return await run_in_threadpool(service.database_copy, owner, copy.id)


@router.post(
    "/projects/{project_id}/imports/sqlserver",
    status_code=202,
    response_model=DatabaseCopy,
    operation_id="importSqlServer",
)
async def import_sqlserver(
    project_id: UUID,
    body: SqlServerConnection,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    runner: CopyRunnerDep,
    objects: Objects,
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> DatabaseCopy:
    """Fase 18B: copia de un solo uso de las tablas de una base de SQL Server. Fase 33
    (`sqlserver-selection-v3`): todas las tablas que caben, en segundo plano; cada tabla y cada
    vista es una versión. La contraseña se usa para la copia y se descarta. Sólo servidores de
    `DATAFLOW_SQLSERVER_ALLOWED_HOSTS`."""
    return await start_copy(
        request,
        identity,
        service,
        runner,
        objects,
        project_id,
        "sqlserver",
        "import",
        body,
        request_key,
    )


@router.post(
    "/projects/{project_id}/imports/postgresql",
    status_code=202,
    response_model=DatabaseCopy,
    operation_id="importPostgresql",
)
async def import_postgresql(
    project_id: UUID,
    body: PostgresConnection,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    runner: CopyRunnerDep,
    objects: Objects,
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> DatabaseCopy:
    """Fase 31: copia de un solo uso de las tablas de un esquema de PostgreSQL. Fase 33
    (`postgresql-selection-v2`): todas las tablas que caben, en segundo plano; la versión
    principal queda en la copia al terminar. La contraseña se usa para la copia y se descarta.
    Servidores de `DATAFLOW_POSTGRESQL_ALLOWED_HOSTS` o, con el modo público (Fase 32),
    cualquiera con direcciones públicas (`database-destination-v1`)."""
    return await start_copy(
        request,
        identity,
        service,
        runner,
        objects,
        project_id,
        "postgresql",
        "import",
        body,
        request_key,
    )


@router.get(
    "/database-copies/{copy_id}", response_model=DatabaseCopy, operation_id="getDatabaseCopy"
)
async def database_copy(
    copy_id: UUID, identity: CurrentIdentity, service: Ingestion
) -> DatabaseCopy:
    """Fase 33: estado de una copia en segundo plano; con `succeeded`, la versión principal
    (`import`) o el modelo de datos (`photo`)."""
    return await run_in_threadpool(service.database_copy, identity.user.id, copy_id)


def inline_schema() -> dict[str, object]:
    """Esquema de RelatedFilesRequest con RelatedFile dentro (sin referencias): el cuerpo se lee
    con límite de tamaño, así que la ruta no declara el modelo como parámetro."""
    schema = RelatedFilesRequest.model_json_schema()
    definitions = schema.pop("$defs")
    schema["properties"]["files"]["items"] = definitions["RelatedFile"]
    return schema


RELATED_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/json": {"schema": inline_schema()}},
    }
}


async def related_body(request: Request) -> RelatedFilesRequest:
    """Cuerpo JSON de un conjunto relacionado, leído con límite de tamaño."""
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise ApplicationError(
            "RELATED_CONTENT_TYPE", "Envía los archivos con Content-Type application/json.", 415
        )
    maximum = get_settings().max_upload_bytes * 3 + 65536  # base64 de dos veces el límite
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > maximum:
            raise ApplicationError(
                "RELATED_TOO_LARGE", "Los archivos juntos superan el límite permitido.", 413
            )
        chunks.append(chunk)
    try:
        return RelatedFilesRequest.model_validate_json(b"".join(chunks))
    except ValidationError as exc:
        raise ApplicationError(
            "RELATED_INVALID", "Elige entre 2 y 5 archivos CSV o .xlsx.", 422
        ) from exc


@router.post(
    "/projects/{project_id}/imports/related",
    status_code=202,
    response_model=VersionResponse,
    operation_id="uploadRelatedFiles",
    openapi_extra=RELATED_BODY,
)
async def upload_related(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    request_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> VersionResponse:
    """Fase 31: de 2 a 5 archivos CSV o .xlsx relacionados (en base64). Cada uno se analiza como
    versión propia y, con el modelo de datos de `relations-v1`, cada vista (la de cada tabla de
    hechos y la vista general por entidad) también; se devuelve la vista principal, con el modelo
    en `source_origin`. Sin relaciones, la tabla con más registros."""
    body = await related_body(request)
    version = await run_in_threadpool(
        service.submit_related,
        identity.user.id,
        project_id,
        body,
        request_key,
        request.state.correlation_id,
    )
    return VersionResponse.model_validate(version)


@router.post(
    "/projects/{project_id}/imports/related/inspect",
    response_model=DataModel,
    operation_id="inspectRelatedFiles",
    openapi_extra=RELATED_BODY,
)
async def inspect_related(
    project_id: UUID,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
) -> DataModel:
    """Fase 31: «foto» del modelo de datos de los archivos (tablas, claves, relaciones y vistas
    que se analizarían) sin guardar nada."""
    body = await related_body(request)
    return await run_in_threadpool(service.inspect_related, identity.user.id, project_id, body)


@router.post(
    "/imports/related/inspect",
    response_model=DataModel,
    operation_id="inspectRelatedFilesWithoutProject",
    openapi_extra=RELATED_BODY,
)
async def inspect_related_without_project(
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
) -> DataModel:
    """«Ver esquema» antes de crear el proyecto: la misma foto que la ruta con proyecto, sin
    crear ni guardar nada (el proyecto sólo se crea al continuar al análisis)."""
    body = await related_body(request)
    return await run_in_threadpool(service.inspect_related_files, identity.user.id, body)


@router.post(
    "/projects/{project_id}/imports/sqlserver/inspect",
    status_code=202,
    response_model=DatabaseCopy,
    operation_id="inspectSqlServer",
)
async def inspect_sqlserver(
    project_id: UUID,
    body: SqlServerConnection,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    runner: CopyRunnerDep,
    objects: Objects,
) -> DatabaseCopy:
    """Fase 31: «foto» del esquema de SQL Server sin guardar nada (Fase 33: en segundo plano;
    el modelo queda en la copia al terminar). La contraseña se usa para leer y se descarta."""
    return await start_copy(
        request,
        identity,
        service,
        runner,
        objects,
        project_id,
        "sqlserver",
        "photo",
        body,
        uuid4(),
    )


@router.post(
    "/projects/{project_id}/imports/postgresql/inspect",
    status_code=202,
    response_model=DatabaseCopy,
    operation_id="inspectPostgresql",
)
async def inspect_postgresql(
    project_id: UUID,
    body: PostgresConnection,
    request: Request,
    identity: CurrentIdentity,
    service: Ingestion,
    runner: CopyRunnerDep,
    objects: Objects,
) -> DatabaseCopy:
    """Fase 31: «foto» del esquema de PostgreSQL sin guardar nada (Fase 33: en segundo plano)."""
    return await start_copy(
        request,
        identity,
        service,
        runner,
        objects,
        project_id,
        "postgresql",
        "photo",
        body,
        uuid4(),
    )


@router.get(
    "/projects/{project_id}/versions", response_model=VersionPage, operation_id="listVersions"
)
def list_versions(
    project_id: UUID,
    identity: CurrentIdentity,
    service: Ingestion,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> VersionPage:
    items, total = service.versions(identity.user.id, project_id, limit, offset)
    return VersionPage(
        items=[VersionResponse.model_validate(v) for v in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/versions/{version_id}", response_model=VersionResponse, operation_id="getVersion")
def get_version(version_id: UUID, identity: CurrentIdentity, service: Ingestion) -> VersionResponse:
    return VersionResponse.model_validate(service.version(identity.user.id, version_id))


@router.get(
    "/versions/{version_id}/diagnostic", response_model=Diagnostic, operation_id="getDiagnostic"
)
def diagnostic(version_id: UUID, identity: CurrentIdentity, service: Ingestion) -> Diagnostic:
    return service.diagnostic(identity.user.id, version_id)


@router.get(
    "/versions/{version_id}/reading", response_model=SourceReview, operation_id="getSourceReview"
)
def source_review(version_id: UUID, identity: CurrentIdentity, service: Ingestion) -> SourceReview:
    """Cómo se leyó el archivo (codificación, separador, valores regionales) y qué columnas
    cambiaron respecto de la versión anterior del mismo archivo (Fase 18). Sólo lectura."""
    return service.review(identity.user.id, version_id)


@router.get(
    "/versions/{version_id}/automatic-analysis",
    response_model=AutomaticAnalysis,
    operation_id="getAutomaticAnalysis",
)
def automatic_analysis(
    version_id: UUID, identity: CurrentIdentity, service: Ingestion
) -> AutomaticAnalysis:
    """Plan analítico automático y hallazgos con evidencia, guardados al importar."""
    return service.automatic_analysis(identity.user.id, version_id)


@router.get(
    "/versions/{version_id}/automatic-analysis/evidence/{evidence_id}",
    response_model=AutomaticEvidence,
    operation_id="getAutomaticEvidence",
)
def automatic_evidence(
    version_id: UUID,
    evidence_id: Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")],
    identity: CurrentIdentity,
    service: Ingestion,
) -> AutomaticEvidence:
    """Procedencia exacta de una cifra del análisis automático (método y entradas)."""
    return service.automatic_evidence(identity.user.id, version_id, evidence_id)


@router.get(
    "/versions/{version_id}/preview", response_model=RecordsPage, operation_id="previewVersion"
)
def preview(
    version_id: UUID,
    identity: CurrentIdentity,
    service: Ingestion,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    issue_id: Annotated[str | None, Query(max_length=100)] = None,
    sort: Annotated[UUID | None, Query()] = None,
    descending: Annotated[bool, Query()] = False,
    search: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> RecordsPage:
    """Registros tal como se leyeron, paginados en el servidor. `sort` es el identificador de
    una columna; `search` busca el texto literal (sin distinguir mayúsculas) en todas."""
    return service.preview(
        identity.user.id, version_id, limit, offset, issue_id, sort, descending, search
    )


@router.get(
    "/versions/{version_id}/original",
    response_class=Response,
    operation_id="downloadOriginal",
    responses={
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        }
    },
)
def original(version_id: UUID, identity: CurrentIdentity, service: Ingestion) -> Response:
    filename, content = service.original(identity.user.id, version_id)
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename, safe="")},
    )


CSV_RESPONSE = {200: {"content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}}}}


@router.get(
    "/versions/{version_id}/export.csv",
    response_class=Response,
    operation_id="exportVersionCsv",
    responses=CSV_RESPONSE,  # type: ignore[arg-type]
)
def export_version(
    version_id: UUID,
    identity: CurrentIdentity,
    service: Ingestion,
    profile: Annotated[CsvProfile, Query()] = "standard",
) -> Response:
    """Tabla de la versión (también derivada) en el perfil `standard` o `excel_regional`."""
    filename, content = service.export_csv(identity.user.id, version_id, profile)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename, safe="")},
    )


@router.post(
    "/executions/{execution_id}/cancel", response_model=VersionResponse, operation_id="cancelImport"
)
def cancel(execution_id: UUID, identity: CurrentIdentity, service: Ingestion) -> VersionResponse:
    return VersionResponse.model_validate(service.cancel(identity.user.id, execution_id))


# Rutas de análisis de sistema: viven aquí para que executions no importe quality/understanding.
# Conservan prefijo, etiqueta y operation_id del contrato 0.5.
analysis_router = APIRouter(prefix="/api/v1", tags=["Executions"])


@analysis_router.get(
    "/executions/{execution_id}/quality",
    response_model=QualityReport,
    operation_id="getExecutionQuality",
)
def execution_quality(
    execution_id: UUID, identity: CurrentIdentity, service: Analysis
) -> QualityReport:
    return service.quality(identity.user.id, execution_id)


@analysis_router.get(
    "/executions/{execution_id}/profile",
    response_model=DatasetProfile,
    operation_id="getExecutionProfile",
)
def execution_profile(
    execution_id: UUID, identity: CurrentIdentity, service: Analysis
) -> DatasetProfile:
    return service.profile(identity.user.id, execution_id)
