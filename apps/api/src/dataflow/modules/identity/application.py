import hashlib
import logging
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid4

from dataflow.modules.identity.contracts import (
    EmailVerification,
    PasswordReset,
    SessionIdentity,
    User,
)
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

    def password_reset(self, user_id: UUID) -> PasswordReset | None:
        """Con bloqueo de la fila hasta que se guarda o se borra."""
        ...

    def save_password_reset(self, reset: PasswordReset) -> None: ...
    def replace_password(self, user_id: UUID, password_hash: str) -> None:
        """Nueva contraseña: borra la petición y todas las sesiones de la cuenta y da su
        correo por verificado, en una sola transacción."""
        ...


class DeliveryFailed(Exception):
    """El correo con el código no salió."""


# Envía el código (persona, código, minutos de validez); lanza `DeliveryFailed` si no sale.
CodeSender = Callable[[User, str, int], None]
# Fase 36: el mensaje del código de cambio de contraseña (mismo contrato).
ResetSender = CodeSender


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


def reset_hash(user_id: UUID, code: str) -> str:
    return hashlib.sha256(f"password-reset:{user_id}:{code}".encode()).hexdigest()


RESET_INVALID = "El código no es correcto o ya caducó. Pide uno nuevo si hace falta."


logger = logging.getLogger(__name__)


class IdentityService:
    def __init__(
        self,
        repository: IdentityRepository,
        passwords: Passwords,
        hours: int,
        policy: VerificationPolicy | None = None,
        sender: CodeSender | None = None,
        reset_sender: ResetSender | None = None,
    ) -> None:
        self.repository = repository
        self.passwords = passwords
        self.hours = hours
        self.policy = policy or VerificationPolicy()
        self.sender = sender
        self.reset_sender = reset_sender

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
        issued = self.new_session(user)
        identity, token = issued.identity, issued.token
        pending = name is not None and self.policy.required
        # Fase 39.2: al iniciar sesión, una cuenta que no verificó su correo sigue sin verificar
        # (antes la respuesta decía `email_verified: true` y la web mostraba la aplicación).
        unverified = pending or (name is None and self.unverified(user))
        if unverified:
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

    def unverified(self, user: User) -> bool:
        """Misma regla que la sesión (`SQLIdentityRepository`): sin fila cuenta como verificada."""
        found = self.repository.verification(user.id)
        return found is not None and found.verified_at is None

    def new_session(self, user: User) -> IssuedSession:
        token = secrets.token_urlsafe(48)
        identity = SessionIdentity(
            user,
            token_hash(token),
            secrets.token_urlsafe(32),
            datetime.now(UTC) + timedelta(hours=self.hours),
        )
        return IssuedSession(identity, token)

    def request_password_reset(self, email: str, ip: str) -> None:
        """Fase 36 (ADR-055): envía un código para cambiar la contraseña. La respuesta es la
        misma exista o no la cuenta, y aunque el correo no salga o haya que esperar: así no se
        puede averiguar qué correos están registrados."""
        email = email.strip().lower()
        if self.reset_sender is None:
            raise ApplicationError(
                "EMAIL_UNAVAILABLE", "El envío de correos no está configurado.", 503
            )
        if not self.repository.record_attempt(email, ip):
            raise ApplicationError("RATE_LIMITED", "Demasiados intentos. Inténtalo más tarde.", 429)
        credentials = self.repository.find_credentials(email)
        if credentials is None:
            return
        user = credentials[0]
        now = datetime.now(UTC)
        reset = self.repository.password_reset(user.id) or PasswordReset(
            user.id, None, None, 0, None
        )
        if reset.sent_at is not None and now < reset.sent_at + timedelta(
            seconds=self.policy.resend_seconds
        ):
            self.repository.save_password_reset(reset)
            return
        code = f"{secrets.randbelow(10**6):06d}"
        try:
            self.reset_sender(user, code, self.policy.minutes)
        except DeliveryFailed:
            self.repository.save_password_reset(reset)
            logger.warning("identity.password_reset_not_sent")
            return
        reset.code_hash = reset_hash(user.id, code)
        reset.expires_at = now + timedelta(minutes=self.policy.minutes)
        reset.attempts = 0
        reset.sent_at = now
        self.repository.save_password_reset(reset)

    def reset_password(self, email: str, code: str, password: str, ip: str) -> IssuedSession:
        """Fase 36: con el código, una contraseña nueva. Cierra todas las sesiones de la
        cuenta, da su correo por verificado (recibió el código) y abre una sesión nueva."""
        email = email.strip().lower()
        if not self.repository.record_attempt(email, ip):
            raise ApplicationError("RATE_LIMITED", "Demasiados intentos. Inténtalo más tarde.", 429)
        credentials = self.repository.find_credentials(email)
        reset = self.repository.password_reset(credentials[0].id) if credentials else None
        if credentials is None or reset is None:
            raise ApplicationError("RESET_CODE_INVALID", RESET_INVALID, 422)
        user = credentials[0]
        now = datetime.now(UTC)
        if (
            reset.code_hash is None
            or reset.expires_at is None
            or reset.expires_at <= now
            or reset.attempts >= self.policy.attempts
        ):
            self.repository.save_password_reset(reset)
            raise ApplicationError("RESET_CODE_INVALID", RESET_INVALID, 422)
        if not secrets.compare_digest(reset.code_hash, reset_hash(user.id, code)):
            reset.attempts += 1
            self.repository.save_password_reset(reset)
            left = self.policy.attempts - reset.attempts
            raise ApplicationError(
                "RESET_CODE_INVALID",
                f"El código no es correcto. {attempts_left(left)}"
                if left
                else "El código no es correcto. Pide uno nuevo.",
                422,
            )
        self.repository.replace_password(user.id, self.passwords.hash(password))
        issued = self.new_session(user)
        self.repository.save_session(issued.identity)
        return issued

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
                f"El código no es correcto. {attempts_left(left)}"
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


def attempts_left(left: int) -> str:
    """Fase 39.2: «Te queda 1 intento.» / «Te quedan N intentos.»."""
    return "Te queda 1 intento." if left == 1 else f"Te quedan {left} intentos."
