import hashlib
import logging
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid4

from dataflow.modules.identity.contracts import EmailVerification, SessionIdentity, User
from dataflow.platform.errors import ApplicationError


class Passwords(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, encoded: str, password: str) -> bool: ...


class IdentityRepository(Protocol):
    def find_credentials(self, email: str) -> tuple[User, str] | None: ...
    def create_user(self, user: User, password_hash: str) -> None: ...
    def save_session(self, identity: SessionIdentity) -> None: ...
    def find_session(self, token_hash: str) -> SessionIdentity | None: ...
    def delete_session(self, token_hash: str) -> None: ...
    def record_attempt(self, email: str, ip: str) -> bool: ...
    def save_verification(self, verification: EmailVerification) -> None: ...
    def verification(self, user_id: UUID) -> EmailVerification | None:
        """Con bloqueo de la fila hasta que se guarda."""
        ...


class DeliveryFailed(Exception):
    """El correo con el código no salió."""


# Envía el código (persona, código, minutos de validez); lanza `DeliveryFailed` si no sale.
CodeSender = Callable[[User, str, int], None]


@dataclass(frozen=True)
class VerificationPolicy:
    """Fase 35 (ADR-054): código de 6 dígitos, caducidad, intentos y espera entre envíos."""

    required: bool = False
    minutes: int = 15
    attempts: int = 5
    resend_seconds: int = 60


@dataclass(frozen=True)
class IssuedSession:
    identity: SessionIdentity
    token: str


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def code_hash(user_id: UUID, code: str) -> str:
    return hashlib.sha256(f"email-code:{user_id}:{code}".encode()).hexdigest()


logger = logging.getLogger(__name__)


class IdentityService:
    def __init__(
        self,
        repository: IdentityRepository,
        passwords: Passwords,
        hours: int,
        policy: VerificationPolicy | None = None,
        sender: CodeSender | None = None,
    ) -> None:
        self.repository = repository
        self.passwords = passwords
        self.hours = hours
        self.policy = policy or VerificationPolicy()
        self.sender = sender

    def authenticate(
        self, email: str, password: str, ip: str, name: str | None = None
    ) -> IssuedSession:
        email = email.strip().lower()
        if not self.repository.record_attempt(email, ip):
            raise ApplicationError("RATE_LIMITED", "Demasiados intentos. Inténtalo más tarde.", 429)
        credentials = self.repository.find_credentials(email)
        if name is not None:
            if credentials:
                raise ApplicationError("ACCOUNT_UNAVAILABLE", "No se puede crear esta cuenta.", 409)
            user = User(uuid4(), email, name.strip())
            self.repository.create_user(user, self.passwords.hash(password))
            # Sin verificación obligatoria no se escribe nada: una cuenta sin fila cuenta como
            # verificada (como las anteriores a 0031).
            if self.policy.required:
                self.repository.save_verification(
                    EmailVerification(user.id, None, None, 0, None, None)
                )
        else:
            # Misma comprobación costosa aunque no exista el correo.
            encoded = credentials[1] if credentials else DUMMY_PASSWORD_HASH
            valid = self.passwords.verify(encoded, password)
            if not credentials or not valid:
                raise ApplicationError(
                    "INVALID_CREDENTIALS", "Correo o contraseña incorrectos.", 401
                )
            user = credentials[0]
        token = secrets.token_urlsafe(48)
        identity = SessionIdentity(
            user,
            token_hash(token),
            secrets.token_urlsafe(32),
            datetime.now(UTC) + timedelta(hours=self.hours),
        )
        pending = name is not None and self.policy.required
        if pending:
            identity = SessionIdentity(
                user, identity.session_hash, identity.csrf_token, identity.expires_at, False
            )
        self.repository.save_session(identity)
        if pending:
            # El registro no falla si el correo no sale: la persona puede pedir otro código.
            try:
                self.send_code(user)
            except ApplicationError:
                logger.warning("identity.verification_not_sent")
        return IssuedSession(identity, token)

    def send_code(self, user: User) -> None:
        """Genera un código nuevo, lo envía y guarda su huella (el anterior deja de valer)."""
        verification = self.repository.verification(user.id)
        if verification is None or verification.verified_at is not None:
            if verification is not None:
                self.repository.save_verification(verification)
            raise ApplicationError("EMAIL_ALREADY_VERIFIED", "Tu correo ya está verificado.", 409)
        now = datetime.now(UTC)
        ready = (
            verification.sent_at + timedelta(seconds=self.policy.resend_seconds)
            if verification.sent_at is not None
            else now
        )
        if now < ready:
            self.repository.save_verification(verification)
            raise ApplicationError(
                "EMAIL_RESEND_TOO_SOON",
                f"Espera {max(1, round((ready - now).total_seconds()))} s para pedir otro código.",
                429,
            )
        if self.sender is None:
            self.repository.save_verification(verification)
            raise ApplicationError(
                "EMAIL_UNAVAILABLE", "El envío de correos no está configurado.", 503
            )
        code = f"{secrets.randbelow(10**6):06d}"
        try:
            self.sender(user, code, self.policy.minutes)
        except DeliveryFailed as exc:
            self.repository.save_verification(verification)
            raise ApplicationError(
                "EMAIL_UNAVAILABLE",
                "No pudimos enviar el correo. Inténtalo de nuevo en unos minutos.",
                503,
            ) from exc
        verification.code_hash = code_hash(user.id, code)
        verification.expires_at = now + timedelta(minutes=self.policy.minutes)
        verification.attempts = 0
        verification.sent_at = now
        self.repository.save_verification(verification)

    def verify_email(self, identity: SessionIdentity, code: str) -> SessionIdentity:
        verified = SessionIdentity(
            identity.user, identity.session_hash, identity.csrf_token, identity.expires_at
        )
        verification = self.repository.verification(identity.user.id)
        if verification is None or verification.verified_at is not None:
            if verification is not None:
                self.repository.save_verification(verification)
            return verified
        now = datetime.now(UTC)
        if (
            verification.code_hash is None
            or verification.expires_at is None
            or verification.expires_at <= now
            or verification.attempts >= self.policy.attempts
        ):
            self.repository.save_verification(verification)
            raise ApplicationError(
                "EMAIL_CODE_EXPIRED", "El código ya no es válido. Pide uno nuevo.", 422
            )
        if not secrets.compare_digest(verification.code_hash, code_hash(identity.user.id, code)):
            verification.attempts += 1
            self.repository.save_verification(verification)
            left = self.policy.attempts - verification.attempts
            raise ApplicationError(
                "EMAIL_CODE_INVALID",
                f"El código no es correcto. Te quedan {left} intentos."
                if left
                else "El código no es correcto. Pide uno nuevo.",
                422,
            )
        verification.verified_at = now
        verification.code_hash = None
        self.repository.save_verification(verification)
        return verified

    def current(self, token: str | None) -> SessionIdentity:
        identity = self.repository.find_session(token_hash(token)) if token else None
        if not identity or identity.expires_at <= datetime.now(UTC):
            raise ApplicationError("UNAUTHENTICATED", "Inicia sesión para continuar.", 401)
        return identity

    def logout(self, identity: SessionIdentity) -> None:
        self.repository.delete_session(identity.session_hash)


# Hash Argon2id de una contraseña aleatoria; nunca se acepta como credencial de usuario.
DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQxMjM0NTY3OA$"
    "6CbXU6jzb1O4T9PZ5WVypR7sLE4E21BCbRfOcNK5D/8"
)
