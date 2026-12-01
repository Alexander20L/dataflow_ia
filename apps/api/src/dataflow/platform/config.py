from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DATAFLOW_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://dataflow:dataflow_local@127.0.0.1:55432/dataflow"
    allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3002",
        "http://127.0.0.1:3100",
    ]
    cookie_secure: bool = False
    session_hours: int = Field(default=12, ge=1, le=168)
    cookie_name: str = "dataflow_session"
    registration_enabled: bool = True
    storage_path: Path = Path(".data/objects")
    # Fase 34 (ADR-053): 50 MB y 1 000 000 de filas por archivo (antes 5 MB y 100 000).
    max_upload_bytes: int = Field(default=50 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
    # Fase 33: 1 GB, para que quepan todas las tablas de una base.
    max_owner_storage_bytes: int = Field(default=1024 * 1024 * 1024, ge=1)
    max_csv_rows: int = Field(default=1_000_000, ge=1, le=1_000_000)
    max_csv_columns: int = Field(default=128, ge=1, le=128)
    # Fase 34 (ADR-053): 300 s por defecto y hasta 600 (antes 45 y 60) para leer y calcular un
    # archivo de 50 MB / 1 M filas; la lease del trabajo cubre el plazo más el margen.
    processing_timeout_seconds: int = Field(default=300, ge=5, le=600)
    # Fase 18B: servidores SQL Server a los que se permite conectar (vacío: desactivado).
    sqlserver_allowed_hosts: list[str] = []
    # Fase 31: servidores PostgreSQL a los que se permite conectar (vacío: desactivado).
    postgresql_allowed_hosts: list[str] = []
    # Fase 32 (ADR-050): modo público. Además de la lista, cualquier servidor PostgreSQL cuyas
    # direcciones sean todas públicas y no estén denegadas (`database-destination-v1`). La base
    # de DataFlow siempre se deniega; `database_denied_hosts` añade nombres o CIDR propios.
    database_public_access: bool = False
    database_denied_hosts: list[str] = []
    # Direcciones de salida de DataFlow que la persona debe permitir en su base (sólo se muestran).
    database_egress_ips: list[str] = []
    # Límites frente a un servidor que no controlamos: bytes de una copia y celdas.
    # Fase 33: 200 MB (antes 50); al llegar se omiten las tablas restantes en vez de fallar. La
    # copia entera vive en la memoria del subproceso hasta que termina: no subirlo sin medir.
    database_max_bytes: int = Field(
        default=200 * 1024 * 1024, ge=1024 * 1024, le=1024 * 1024 * 1024
    )
    database_max_cell_bytes: int = Field(default=64 * 1024, ge=1024, le=1024 * 1024)
    # Intentos de conexión («Ver esquema» y «Analizar»): por usuario en 15 min, fallidos por
    # usuario y día, y hacia un mismo destino en 15 min (todas las cuentas).
    database_attempts_per_user: int = Field(default=10, ge=1, le=1000)
    database_failures_per_day: int = Field(default=30, ge=1, le=10000)
    database_attempts_per_target: int = Field(default=20, ge=1, le=10000)
    # Fase 32B: el modo público necesita el servicio `connector` (red de salida aislada, sin
    # credenciales de DataFlow), salvo que se reconozca que no está aislado (sólo desarrollo).
    database_public_unisolated: bool = False
    # Fase 33 (ADR-051): copias en segundo plano. Plazo de una copia (copia, lectura y relaciones)
    # e hilos por proceso de API; como mucho una copia en curso por cuenta.
    database_copy_timeout_seconds: int = Field(default=1800, ge=60, le=3600)
    database_copy_workers: int = Field(default=2, ge=1, le=8)
    # URL interna del servicio `connector` y su token compartido (variable o secreto de Docker).
    # En el conector, `connector_token*` es el que exige a la API.
    connector_url: str | None = None
    connector_token: SecretStr | None = None
    connector_token_file: Path | None = None
    connector_port: int = Field(default=8100, ge=1, le=65535)

    # Explicación IA (Fase 10, ADR-022; Fase 13B). `auto` (por defecto): Anthropic si hay clave
    # configurada; si no, desactivada (sin IA todo lo demás funciona). La clave nunca se registra
    # ni llega al frontend: DATAFLOW_AI_API_KEY (local, en un .env ignorado por git) o
    # DATAFLOW_AI_API_KEY_FILE (secreto de Docker en /run/secrets).
    ai_provider: Literal["auto", "disabled", "fake", "anthropic"] = "auto"
    ai_model: str = Field(default="claude-opus-5-5", min_length=1, max_length=80)
    ai_effort: Literal["low", "medium", "high"] = "low"
    ai_api_key: SecretStr | None = None
    ai_api_key_file: Path | None = None
    # Fase 29.1: una llamada de Claude Opus que propone un plan puede pasar de 30 s. Cada llamada
    # espera como mucho `ai_timeout_seconds` (y nunca más que lo que le queda a su trabajo); los
    # trabajos con IA tienen su propio plazo, `ai_job_timeout_seconds`, que cabe en la lease de
    # 120 s con margen para publicar. La lectura de archivos sigue con
    # `processing_timeout_seconds`.
    ai_timeout_seconds: int = Field(default=60, ge=5, le=120)
    ai_job_timeout_seconds: int = Field(default=100, ge=30, le=600)
    ai_max_output_tokens: int = Field(default=4000, ge=500, le=16000)
    # Fase 33: 1 000 000 (antes 200 000), unas 30 versiones analizadas al día.
    ai_user_daily_tokens: int = Field(default=1_000_000, ge=1)
    # Fase 33: 50 USD (antes 5), para analizar una base entera sin esperar al mes siguiente.
    ai_project_monthly_cost_usd: Decimal = Field(default=Decimal("50"), ge=0)
    # Fase 29 (ADR-047): en producción la IA debe estar activa. Con `true`, la API y el worker no
    # arrancan sin un proveedor activo (clave configurada); por defecto, `false` (sin IA todo
    # sigue funcionando y la interfaz avisa de que el análisis se hizo sin IA).
    ai_required: bool = False
    # Fase 35 (ADR-054): verificación del correo con un código de 6 dígitos. `auto` (por
    # defecto): obligatoria si hay un servidor de correo configurado; `required` no arranca sin
    # él; `off` la desactiva. El correo sale por SMTP (`smtp_host`; Gmail con una contraseña de
    # aplicación) o, en pruebas, a un buzón en disco (`outbox`). La contraseña nunca se registra:
    # DATAFLOW_SMTP_PASSWORD (local, en un .env ignorado) o DATAFLOW_SMTP_PASSWORD_FILE (secreto).
    email_verification: Literal["auto", "required", "off"] = "auto"
    email_provider: Literal["auto", "disabled", "smtp", "outbox"] = "auto"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_security: Literal["starttls", "ssl"] = "starttls"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_password_file: Path | None = None
    email_from: str | None = None
    email_outbox_path: Path = Path(".data/outbox")
    email_code_minutes: int = Field(default=15, ge=1, le=60)
    email_code_attempts: int = Field(default=5, ge=1, le=10)
    email_resend_seconds: int = Field(default=60, ge=0, le=3600)

    # Fase 16: límites de cada investigación automática (ADR-033).
    investigation_max_iterations: int = Field(default=3, ge=1, le=10)
    investigation_max_ai_calls: int = Field(default=4, ge=0, le=20)
    investigation_max_seconds: int = Field(default=60, ge=5, le=600)
    investigation_max_cost_usd: Decimal = Field(default=Decimal("0.05"), ge=0)

    def effective_ai_provider(self) -> Literal["disabled", "fake", "anthropic"]:
        """Proveedor efectivo: `auto` se resuelve según haya clave o no."""
        if self.ai_provider == "auto":
            return "anthropic" if self.ai_key() else "disabled"
        return self.ai_provider

    def require_ai(self) -> None:
        """Fase 29: con `DATAFLOW_AI_REQUIRED=true` y sin IA activa, no se arranca."""
        if not self.ai_required:
            return
        provider = self.effective_ai_provider()
        if provider == "disabled" or (provider == "anthropic" and self.ai_key() is None):
            raise RuntimeError(
                "DATAFLOW_AI_REQUIRED=true pero la IA no está activa: configura la clave "
                "(DATAFLOW_AI_API_KEY o DATAFLOW_AI_API_KEY_FILE) o desactiva el requisito."
            )

    def effective_email_provider(self) -> Literal["disabled", "smtp", "outbox"]:
        """`auto`: SMTP si hay servidor configurado; si no, sin correo."""
        if self.email_provider == "auto":
            return "smtp" if self.smtp_host else "disabled"
        return self.email_provider

    def email_verification_required(self) -> bool:
        if self.email_verification == "off":
            return False
        if self.email_verification == "required":
            return True
        return self.effective_email_provider() != "disabled"

    def require_email(self) -> None:
        """Fase 35: con la verificación obligatoria hace falta un correo que pueda salir."""
        if not self.email_verification_required():
            return
        provider = self.effective_email_provider()
        if provider == "disabled":
            raise RuntimeError(
                "DATAFLOW_EMAIL_VERIFICATION=required necesita un servidor de correo: configura "
                "DATAFLOW_SMTP_HOST (y su usuario y contraseña) o desactiva la verificación."
            )
        if provider == "smtp" and not (self.email_from or self.smtp_username):
            raise RuntimeError(
                "El correo por SMTP necesita un remitente: DATAFLOW_EMAIL_FROM o "
                "DATAFLOW_SMTP_USERNAME."
            )

    def smtp_secret(self) -> str | None:
        """Contraseña SMTP: el archivo (secreto de Docker) tiene prioridad. Vacía: ninguna."""
        if self.smtp_password_file is not None:
            try:
                value = self.smtp_password_file.read_text(encoding="utf-8").strip()
            except OSError:
                return None
            return value or None
        if self.smtp_password is not None:
            return self.smtp_password.get_secret_value().strip() or None
        return None

    def require_database_isolation(self) -> None:
        """Fase 32: el modo público de bases de datos no arranca sin el servicio `connector`
        (32B) salvo que se reconozca que es un entorno de desarrollo."""
        if not self.database_public_access or self.database_public_unisolated:
            return
        if not self.connector_url:
            raise RuntimeError(
                "DATAFLOW_DATABASE_PUBLIC_ACCESS=true necesita el servicio connector con la red de "
                "salida aislada (DATAFLOW_CONNECTOR_URL, Fase 32B). Para probar en local sin él, "
                "añade DATAFLOW_DATABASE_PUBLIC_UNISOLATED=true."
            )
        if self.connector_secret() is None:
            raise RuntimeError(
                "DATAFLOW_CONNECTOR_URL necesita el token compartido con el conector "
                "(DATAFLOW_CONNECTOR_TOKEN o DATAFLOW_CONNECTOR_TOKEN_FILE, de al menos 32 "
                "caracteres)."
            )

    def connector_secret(self) -> str | None:
        """Token compartido API ↔ connector: el archivo (secreto de Docker) tiene prioridad.
        Vacío, ilegible o de menos de 32 caracteres: ninguno."""
        value: str | None = None
        if self.connector_token_file is not None:
            try:
                value = self.connector_token_file.read_text(encoding="utf-8").strip()
            except OSError:
                return None
        elif self.connector_token is not None:
            value = self.connector_token.get_secret_value().strip()
        return value if value and len(value) >= 32 else None

    def ai_key(self) -> str | None:
        """Clave del proveedor: el archivo (secreto de Docker) tiene prioridad sobre la
        variable. Vacía o ilegible: sin clave."""
        if self.ai_api_key_file is not None:
            try:
                value = self.ai_api_key_file.read_text(encoding="utf-8").strip()
            except OSError:
                return None
            return value or None
        if self.ai_api_key is not None:
            return self.ai_api_key.get_secret_value().strip() or None
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
