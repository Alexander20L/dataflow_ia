"""Fase 35 (ADR-054): verificación del correo con un código de 6 dígitos.

- Con la verificación obligatoria, una cuenta nueva recibe un código y, hasta escribirlo, sólo
  puede consultar su sesión, verificar, pedir otro código o salir (403 `EMAIL_NOT_VERIFIED`).
- El código caduca, admite pocos intentos, se reenvía con una espera y sólo se guarda su huella.
- Las cuentas anteriores (sin fila de verificación) cuentan como verificadas.
- Si el correo no sale, el registro no falla: la persona pide otro código.
"""

import re
import smtplib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from dataflow.bootstrap.email import code_sender, mailer
from dataflow.integrations.email import EmailMessage, MailerError
from dataflow.integrations.email.outbox import latest_for
from dataflow.integrations.email.smtp import SmtpMailer
from dataflow.modules.identity.infrastructure import EmailVerificationRecord, UserRecord
from dataflow.platform.config import Settings, get_settings

PASSWORD = "Prueba-de-verificacion-123"


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "outbox")
    monkeypatch.setattr(settings, "email_verification", "auto")
    monkeypatch.setattr(settings, "email_outbox_path", tmp_path / "outbox")
    return tmp_path / "outbox"


def register(client: TestClient) -> tuple[str, dict[str, str], dict[str, Any]]:
    client.cookies.clear()
    email = f"{uuid4().hex}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Ana Analista", "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return email, {"x-csrf-token": body["csrf_token"]}, body


def code_in(outbox: Path, email: str) -> str:
    message = latest_for(outbox, email)
    assert message is not None
    found = re.search(r"\b(\d{6})\b", message.text)
    assert found and found.group(1) in message.subject
    return found.group(1)


def other(code: str) -> str:
    return f"{(int(code) + 1) % 10**6:06d}"


def test_a_new_account_must_verify_its_email_before_using_anything(
    client: TestClient, db: Session, outbox: Path
) -> None:
    email, headers, body = register(client)
    assert body["email_verified"] is False
    assert client.get("/api/v1/auth/me").json()["email_verified"] is False
    blocked = client.get("/api/v1/projects")
    assert blocked.status_code == 403 and blocked.json()["code"] == "EMAIL_NOT_VERIFIED"
    assert (
        client.post("/api/v1/projects", json={"name": "Ventas"}, headers=headers).status_code == 403
    )
    code = code_in(outbox, email)
    message = latest_for(outbox, email)
    assert message is not None and "Ana Analista" in message.text and "15 minutos" in message.text
    # Sólo la huella del código queda en la base.
    stored = db.get(EmailVerificationRecord, user_id_of(db, email))
    assert stored is not None and stored.code_hash and code not in stored.code_hash

    wrong = client.post(
        "/api/v1/auth/email-verification", json={"code": other(code)}, headers=headers
    )
    assert wrong.status_code == 422 and wrong.json()["code"] == "EMAIL_CODE_INVALID"
    assert "4 intentos" in wrong.json()["message"]
    assert (
        client.post(
            "/api/v1/auth/email-verification", json={"code": "12ab56"}, headers=headers
        ).status_code
        == 422
    )
    # Sin el token CSRF no se verifica.
    assert client.post("/api/v1/auth/email-verification", json={"code": code}).status_code == 403
    verified = client.post(
        "/api/v1/auth/email-verification", json={"code": f" {code} "}, headers=headers
    )
    assert verified.status_code == 200 and verified.json()["email_verified"] is True
    assert client.get("/api/v1/projects").status_code == 200
    assert client.get("/api/v1/auth/me").json()["email_verified"] is True
    # Verificar otra vez no falla y pedir otro código ya no tiene sentido.
    again = client.post("/api/v1/auth/email-verification", json={"code": code}, headers=headers)
    assert again.status_code == 200
    resend = client.post("/api/v1/auth/email-verification/resend", headers=headers)
    assert resend.status_code == 409 and resend.json()["code"] == "EMAIL_ALREADY_VERIFIED"
    # Iniciar sesión después conserva la verificación.
    client.cookies.clear()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200 and login.json()["email_verified"] is True


def user_id_of(db: Session, email: str) -> Any:
    record = db.query(UserRecord).filter(UserRecord.email == email).one()
    return record.id


def test_the_code_expires_runs_out_of_attempts_and_can_be_resent(
    client: TestClient, db: Session, outbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    email, headers, _ = register(client)
    first = code_in(outbox, email)
    # Reenvío inmediato: espera.
    soon = client.post("/api/v1/auth/email-verification/resend", headers=headers)
    assert soon.status_code == 429 and soon.json()["code"] == "EMAIL_RESEND_TOO_SOON"
    # Cinco intentos fallidos agotan el código, aunque luego llegue el bueno.
    for _ in range(5):
        client.post("/api/v1/auth/email-verification", json={"code": other(first)}, headers=headers)
    spent = client.post("/api/v1/auth/email-verification", json={"code": first}, headers=headers)
    assert spent.status_code == 422 and spent.json()["code"] == "EMAIL_CODE_EXPIRED"

    monkeypatch.setattr(get_settings(), "email_resend_seconds", 0)
    assert client.post("/api/v1/auth/email-verification/resend", headers=headers).status_code == 204
    second = code_in(outbox, email)
    # Un código caducado no vale.
    db.execute(
        update(EmailVerificationRecord)
        .where(EmailVerificationRecord.user_id == user_id_of(db, email))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    expired = client.post("/api/v1/auth/email-verification", json={"code": second}, headers=headers)
    assert expired.json()["code"] == "EMAIL_CODE_EXPIRED"
    assert client.post("/api/v1/auth/email-verification/resend", headers=headers).status_code == 204
    third = code_in(outbox, email)
    if third != second:
        # El código anterior deja de valer al pedir uno nuevo.
        old = client.post("/api/v1/auth/email-verification", json={"code": second}, headers=headers)
        assert old.json()["code"] == "EMAIL_CODE_INVALID"
    ok = client.post("/api/v1/auth/email-verification", json={"code": third}, headers=headers)
    assert ok.status_code == 200 and ok.json()["email_verified"] is True


def test_without_verification_or_before_0031_accounts_count_as_verified(
    client: TestClient, db: Session
) -> None:
    # Configuración de pruebas por defecto: verificación desactivada.
    email, _, body = register(client)
    assert body["email_verified"] is True
    assert client.get("/api/v1/projects").status_code == 200
    # Una cuenta anterior a 0031 no tiene fila: sigue entrando.
    db.query(EmailVerificationRecord).filter(
        EmailVerificationRecord.user_id == user_id_of(db, email)
    ).delete()
    db.commit()
    assert client.get("/api/v1/auth/me").json()["email_verified"] is True
    assert client.get("/api/v1/projects").status_code == 200


def test_registration_survives_a_mail_failure_and_resend_reports_it(
    client: TestClient, outbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: object, message: EmailMessage) -> None:
        raise MailerError("caído")

    monkeypatch.setattr("dataflow.integrations.email.outbox.OutboxMailer.send", broken)
    email, headers, body = register(client)
    assert body["email_verified"] is False and latest_for(outbox, email) is None
    # No se envió nada: se puede pedir otro código sin esperar, y el fallo se informa.
    failed = client.post("/api/v1/auth/email-verification/resend", headers=headers)
    assert failed.status_code == 503 and failed.json()["code"] == "EMAIL_UNAVAILABLE"
    monkeypatch.undo()
    settings = get_settings()
    monkeypatch.setattr(settings, "email_provider", "outbox")
    monkeypatch.setattr(settings, "email_verification", "auto")
    monkeypatch.setattr(settings, "email_outbox_path", outbox)
    assert client.post("/api/v1/auth/email-verification/resend", headers=headers).status_code == 204
    assert latest_for(outbox, email) is not None


def test_settings_choose_the_mailer_and_refuse_required_verification_without_one(
    tmp_path: Path,
) -> None:
    assert Settings(email_provider="auto").effective_email_provider() == "disabled"
    assert not Settings(email_provider="auto").email_verification_required()
    smtp = Settings(smtp_host="smtp.gmail.com", smtp_username="equipo@example.com")
    assert smtp.effective_email_provider() == "smtp" and smtp.email_verification_required()
    assert isinstance(mailer(smtp), SmtpMailer)
    assert not Settings(
        smtp_host="smtp.gmail.com", email_verification="off"
    ).email_verification_required()
    with pytest.raises(RuntimeError, match="DATAFLOW_SMTP_HOST"):
        Settings(email_provider="disabled", email_verification="required").require_email()
    with pytest.raises(RuntimeError, match="remitente"):
        Settings(smtp_host="smtp.example.com").require_email()
    secret = tmp_path / "smtp_password.txt"
    secret.write_text("  clave-de-aplicacion  \n", encoding="utf-8")
    assert Settings(smtp_password_file=secret).smtp_secret() == "clave-de-aplicacion"
    assert code_sender(Settings(email_provider="disabled")) is None


def test_smtp_mailer_uses_starttls_login_and_never_leaks_server_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[Any] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: float) -> None:
            sent.append(("connect", host, port))

        def __enter__(self) -> "FakeSMTP":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def starttls(self, context: object) -> None:
            sent.append("starttls")

        def login(self, user: str, password: str) -> None:
            sent.append(("login", user))

        def send_message(self, message: Any) -> None:
            sent.append(("send", message["To"], message["Subject"], message["From"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    mail = SmtpMailer(
        "smtp.gmail.com", 587, "starttls", "equipo@example.com", "clave", "equipo@example.com"
    )
    mail.send(EmailMessage("ana@example.com", "123456 es tu código", "Hola"))
    assert sent[0] == ("connect", "smtp.gmail.com", 587) and sent[1] == "starttls"
    assert sent[2] == ("login", "equipo@example.com")
    assert sent[3][:3] == ("send", "ana@example.com", "123456 es tu código")
    assert "DataFlow AI" in sent[3][3]

    class Refused(FakeSMTP):
        def login(self, user: str, password: str) -> None:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")

    monkeypatch.setattr(smtplib, "SMTP", Refused)
    with pytest.raises(MailerError) as error:
        mail.send(EmailMessage("ana@example.com", "x", "y"))
    assert "Username" not in str(error.value) and "SMTPAuthenticationError" in str(error.value)
