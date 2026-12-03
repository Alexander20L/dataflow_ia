import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    delete,
    func,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from dataflow.modules.identity.contracts import (
    EmailVerification,
    PasswordReset,
    SessionIdentity,
    User,
)
from dataflow.platform.database import Base
from dataflow.platform.errors import ApplicationError


class UserRecord(Base):
    __tablename__ = "identity_users"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(256))


class SessionRecord(Base):
    __tablename__ = "identity_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("identity_users.id"), index=True)
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class EmailVerificationRecord(Base):
    """Fase 35 (ADR-054, migración 0031): verificación del correo de cada cuenta. Del código
    sólo se guarda su huella; una cuenta sin fila (anterior a 0031) cuenta como verificada."""

    __tablename__ = "identity_email_verifications"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("identity_users.id"), primary_key=True)
    code_hash: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PasswordResetRecord(Base):
    """Fase 36 (ADR-055, migración 0032): petición de cambio de contraseña de una cuenta. Del
    código sólo se guarda su huella; se borra al cambiar la contraseña."""

    __tablename__ = "identity_password_resets"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("identity_users.id"), primary_key=True)
    code_hash: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AttemptRecord(Base):
    __tablename__ = "identity_attempts"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email_key: Mapped[str] = mapped_column(String(64), index=True)
    ip_key: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ArgonPasswords:
    def __init__(self) -> None:
        self.hasher = PasswordHasher()

    def hash(self, password: str) -> str:
        return self.hasher.hash(password)

    def verify(self, encoded: str, password: str) -> bool:
        try:
            return self.hasher.verify(encoded, password)
        except (VerificationError, InvalidHashError):
            return False


class SQLIdentityRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def user(record: UserRecord) -> User:
        return User(record.id, record.email, record.name)

    def find_credentials(self, email: str) -> tuple[User, str] | None:
        record = self.db.scalar(select(UserRecord).where(UserRecord.email == email))
        return (self.user(record), record.password_hash) if record else None

    def create_user(self, user: User, password_hash: str) -> None:
        self.db.add(
            UserRecord(id=user.id, email=user.email, name=user.name, password_hash=password_hash)
        )
        try:
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            raise ApplicationError(
                "ACCOUNT_UNAVAILABLE", "No se puede crear esta cuenta.", 409
            ) from exc

    def save_session(self, identity: SessionIdentity) -> None:
        self.db.add(
            SessionRecord(
                token_hash=identity.session_hash,
                user_id=identity.user.id,
                csrf_token=identity.csrf_token,
                expires_at=identity.expires_at,
            )
        )
        self.db.commit()

    def find_session(self, token_hash: str) -> SessionIdentity | None:
        row = self.db.execute(
            select(
                SessionRecord,
                UserRecord,
                EmailVerificationRecord.user_id,
                EmailVerificationRecord.verified_at,
            )
            .select_from(SessionRecord)
            .join(UserRecord, UserRecord.id == SessionRecord.user_id)
            .outerjoin(EmailVerificationRecord, EmailVerificationRecord.user_id == UserRecord.id)
            .where(SessionRecord.token_hash == token_hash)
        ).first()
        if not row:
            return None
        record, user, pending_user, verified_at = row
        verified = pending_user is None or verified_at is not None
        return SessionIdentity(
            self.user(user), record.token_hash, record.csrf_token, record.expires_at, verified
        )

    def verification(self, user_id: UUID) -> EmailVerification | None:
        record = self.db.scalar(
            select(EmailVerificationRecord)
            .where(EmailVerificationRecord.user_id == user_id)
            .with_for_update()
        )
        if record is None:
            return None
        return EmailVerification(
            record.user_id,
            record.code_hash,
            record.expires_at,
            record.attempts,
            record.sent_at,
            record.verified_at,
        )

    def save_verification(self, verification: EmailVerification) -> None:
        record = self.db.get(EmailVerificationRecord, verification.user_id)
        if record is None:
            record = EmailVerificationRecord(
                user_id=verification.user_id, created_at=datetime.now(UTC)
            )
            self.db.add(record)
        record.code_hash = verification.code_hash
        record.expires_at = verification.expires_at
        record.attempts = verification.attempts
        record.sent_at = verification.sent_at
        record.verified_at = verification.verified_at
        self.db.commit()

    def password_reset(self, user_id: UUID) -> PasswordReset | None:
        record = self.db.scalar(
            select(PasswordResetRecord)
            .where(PasswordResetRecord.user_id == user_id)
            .with_for_update()
        )
        if record is None:
            return None
        return PasswordReset(
            record.user_id, record.code_hash, record.expires_at, record.attempts, record.sent_at
        )

    def save_password_reset(self, reset: PasswordReset) -> None:
        record = self.db.get(PasswordResetRecord, reset.user_id)
        if record is None:
            if reset.sent_at is None:
                self.db.commit()
                return
            record = PasswordResetRecord(user_id=reset.user_id, created_at=datetime.now(UTC))
            self.db.add(record)
        record.code_hash = reset.code_hash
        record.expires_at = reset.expires_at
        record.attempts = reset.attempts
        record.sent_at = reset.sent_at
        self.db.commit()

    def replace_password(self, user_id: UUID, password_hash: str) -> None:
        now = datetime.now(UTC)
        self.db.execute(
            update(UserRecord).where(UserRecord.id == user_id).values(password_hash=password_hash)
        )
        self.db.execute(delete(PasswordResetRecord).where(PasswordResetRecord.user_id == user_id))
        self.db.execute(delete(SessionRecord).where(SessionRecord.user_id == user_id))
        self.db.execute(
            update(EmailVerificationRecord)
            .where(
                EmailVerificationRecord.user_id == user_id,
                EmailVerificationRecord.verified_at.is_(None),
            )
            .values(verified_at=now, code_hash=None)
        )
        self.db.commit()

    def delete_session(self, token_hash: str) -> None:
        self.db.execute(delete(SessionRecord).where(SessionRecord.token_hash == token_hash))
        self.db.commit()

    def record_attempt(self, email: str, ip: str) -> bool:
        now = datetime.now(UTC)
        cutoff = now - timedelta(minutes=15)
        email_key = hashlib.sha256(email.encode()).hexdigest()
        ip_key = hashlib.sha256(ip.encode()).hexdigest()
        # Serializar buckets compartidos para que los límites resistan solicitudes concurrentes.
        for key in sorted([email_key, ip_key]):
            lock_id = int.from_bytes(bytes.fromhex(key)[:8], signed=True)
            self.db.execute(select(func.pg_advisory_xact_lock(lock_id)))
        self.db.execute(delete(AttemptRecord).where(AttemptRecord.created_at < cutoff))
        email_count = (
            self.db.scalar(
                select(func.count())
                .select_from(AttemptRecord)
                .where(
                    AttemptRecord.email_key == email_key,
                    AttemptRecord.created_at >= cutoff,
                )
            )
            or 0
        )
        ip_count = (
            self.db.scalar(
                select(func.count())
                .select_from(AttemptRecord)
                .where(
                    AttemptRecord.ip_key == ip_key,
                    AttemptRecord.created_at >= cutoff,
                )
            )
            or 0
        )
        allowed = email_count < 15 and ip_count < 100
        if allowed:
            self.db.add(AttemptRecord(email_key=email_key, ip_key=ip_key, created_at=now))
        # Persistir también cuando la posterior autenticación falla.
        self.db.commit()
        return allowed
