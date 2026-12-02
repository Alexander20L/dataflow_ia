"""Fase 36 (ADR-055): cambiar la contraseña olvidada con un código enviado al correo.

- La petición responde igual exista o no la cuenta (no revela qué correos están registrados).
- El código caduca, admite pocos intentos y sólo se guarda su huella.
- Al cambiarla se cierran todas las sesiones de la cuenta, el correo queda verificado y se abre
  una sesión nueva; la contraseña anterior deja de servir.
"""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from dataflow.integrations.email import EmailMessage, MailerError
from dataflow.integrations.email.outbox import latest_for
from dataflow.modules.identity.infrastructure import (
    EmailVerificationRecord,
    PasswordResetRecord,
    SessionRecord,
    UserRecord,
)
from dataflow.platform.config import get_settings

OLD = "Contrasena-antigua-123"
NEW = "Contrasena-nueva-456789"


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "outbox")
    monkeypatch.setattr(settings, "email_verification", "off")
    monkeypatch.setattr(settings, "email_outbox_path", tmp_path / "outbox")
    return tmp_path / "outbox"


def register(client: TestClient) -> str:
    client.cookies.clear()
    email = f"{uuid4().hex}@example.com"
    response = client.post(
        "/api/v1/auth/register", json={"name": "Rosa", "email": email, "password": OLD}
    )
    assert response.status_code == 201
    return email


def reset_code(outbox: Path, email: str) -> str:
    message = latest_for(outbox, email)
    assert message is not None and "contraseña" in message.subject
    found = re.search(r"\b(\d{6})\b", message.text)
    assert found
    return found.group(1)


def user_id(db: Session, email: str) -> Any:
    return db.query(UserRecord).filter(UserRecord.email == email).one().id


def confirm(client: TestClient, email: str, code: str, password: str = NEW) -> Any:
    return client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": email, "code": code, "password": password},
    )


def test_a_forgotten_password_is_replaced_with_the_emailed_code(
    client: TestClient, db: Session, outbox: Path
) -> None:
    email = register(client)
    other_session = client.cookies.get("dataflow_session")
    client.cookies.clear()
    # Sin sesión y con el correo en mayúsculas: se acepta.
    assert (
        client.post("/api/v1/auth/password-reset", json={"email": email.upper()}).status_code == 202
    )
    code = reset_code(outbox, email)
    stored = db.get(PasswordResetRecord, user_id(db, email))
    assert stored is not None and stored.code_hash and code not in stored.code_hash

    wrong = confirm(client, email, f"{(int(code) + 1) % 10**6:06d}")
    assert wrong.status_code == 422 and wrong.json()["code"] == "RESET_CODE_INVALID"
    assert "4 intentos" in wrong.json()["message"]
    assert confirm(client, email, code, "corta").status_code == 422

    done = confirm(client, email, code)
    assert done.status_code == 200 and done.json()["user"]["email"] == email
    # La sesión nueva sirve; la que había antes, no.
    assert client.get("/api/v1/projects").status_code == 200
    assert db.query(SessionRecord).filter(SessionRecord.user_id == user_id(db, email)).count() == 1
    client.cookies.clear()
    client.cookies.set("dataflow_session", str(other_session), path="/api/v1")
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()
    # La contraseña anterior ya no sirve; la nueva, sí. El código no se puede reutilizar.
    old = client.post("/api/v1/auth/login", json={"email": email, "password": OLD})
    assert old.status_code == 401
    assert (
        client.post("/api/v1/auth/login", json={"email": email, "password": NEW}).status_code == 200
    )
    assert confirm(client, email, code, "Otra-contrasena-789012").json()["code"] == (
        "RESET_CODE_INVALID"
    )
    assert db.get(PasswordResetRecord, user_id(db, email)) is None


def test_the_request_never_reveals_whether_an_account_exists(
    client: TestClient, outbox: Path
) -> None:
    unknown = f"{uuid4().hex}@example.com"
    response = client.post("/api/v1/auth/password-reset", json={"email": unknown})
    assert response.status_code == 202 and not response.content
    assert latest_for(outbox, unknown) is None
    invented = confirm(client, unknown, "123456")
    assert invented.status_code == 422 and invented.json()["code"] == "RESET_CODE_INVALID"


def test_the_code_expires_runs_out_and_is_resent_only_after_waiting(
    client: TestClient, db: Session, outbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = register(client)
    client.post("/api/v1/auth/password-reset", json={"email": email})
    first = reset_code(outbox, email)
    # Pedirlo otra vez enseguida responde igual pero no envía otro código.
    assert client.post("/api/v1/auth/password-reset", json={"email": email}).status_code == 202
    assert reset_code(outbox, email) == first
    for _ in range(5):
        confirm(client, email, f"{(int(first) + 1) % 10**6:06d}")
    assert "caducó" in confirm(client, email, first).json()["message"]

    monkeypatch.setattr(get_settings(), "email_resend_seconds", 0)
    client.post("/api/v1/auth/password-reset", json={"email": email})
    second = reset_code(outbox, email)
    db.execute(
        update(PasswordResetRecord)
        .where(PasswordResetRecord.user_id == user_id(db, email))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    assert confirm(client, email, second).json()["code"] == "RESET_CODE_INVALID"


def test_resetting_verifies_a_pending_email_and_mail_failures_stay_silent(
    client: TestClient, db: Session, outbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "email_verification", "required")
    email = register(client)
    client.cookies.clear()
    record = db.get(EmailVerificationRecord, user_id(db, email))
    assert record is not None and record.verified_at is None
    client.post("/api/v1/auth/password-reset", json={"email": email})
    done = confirm(client, email, reset_code(outbox, email))
    assert done.status_code == 200 and done.json()["email_verified"] is True
    assert client.get("/api/v1/projects").status_code == 200

    def broken(self: object, message: EmailMessage) -> None:
        raise MailerError("caído")

    monkeypatch.setattr("dataflow.integrations.email.outbox.OutboxMailer.send", broken)
    monkeypatch.setattr(get_settings(), "email_resend_seconds", 0)
    # Si el correo no sale, la respuesta es la misma (no revela que la cuenta existe).
    assert client.post("/api/v1/auth/password-reset", json={"email": email}).status_code == 202


def test_without_mail_the_reset_is_unavailable(client: TestClient) -> None:
    # Configuración de pruebas: sin correo.
    response = client.post(
        "/api/v1/auth/password-reset", json={"email": f"{uuid4().hex}@example.com"}
    )
    assert response.status_code == 503 and response.json()["code"] == "EMAIL_UNAVAILABLE"
