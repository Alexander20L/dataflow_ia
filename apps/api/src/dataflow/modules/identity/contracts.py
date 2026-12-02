from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class User:
    id: UUID
    email: str
    name: str


@dataclass(frozen=True)
class SessionIdentity:
    user: User
    session_hash: str
    csrf_token: str
    expires_at: datetime
    # Fase 35 (ADR-054): sin verificar sólo puede verificar, pedir otro código o salir.
    email_verified: bool = True


@dataclass
class PasswordReset:
    """Fase 36 (ADR-055): petición de cambio de contraseña de una cuenta (sólo la huella del
    código)."""

    user_id: UUID
    code_hash: str | None
    expires_at: datetime | None
    attempts: int
    sent_at: datetime | None


@dataclass
class EmailVerification:
    """Estado de la verificación del correo de una cuenta. Del código sólo se guarda su huella."""

    user_id: UUID
    code_hash: str | None
    expires_at: datetime | None
    attempts: int
    sent_at: datetime | None
    verified_at: datetime | None
