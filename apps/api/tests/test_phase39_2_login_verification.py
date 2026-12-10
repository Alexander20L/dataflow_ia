"""Fase 39.2: defectos hallados en la prueba de caja negra del acceso.

- Al iniciar sesión, una cuenta que no verificó su correo debe seguir sin verificar. Antes, la
  respuesta de `POST /auth/login` decía `email_verified: true` (sólo el registro la marcaba como
  pendiente) y la web mostraba la aplicación en lugar de pedir el código.
- «Te queda 1 intento» en singular.
"""

from pathlib import Path

from fastapi.testclient import TestClient
from test_phase35_email_verification import PASSWORD, code_in, other, outbox, register

from dataflow.modules.identity.application import attempts_left

__all__ = ["outbox"]  # el fixture se usa por nombre


def login(client: TestClient, email: str) -> dict[str, object]:
    client.cookies.clear()
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def test_logging_in_keeps_an_unverified_account_unverified(
    client: TestClient, outbox: Path
) -> None:
    email, _, created = register(client)
    assert created["email_verified"] is False
    # Volver a entrar sin haber verificado: la sesión sigue pendiente, igual que /auth/me.
    body = login(client, email)
    assert body["email_verified"] is False
    assert client.get("/api/v1/auth/me").json()["email_verified"] is False
    assert client.get("/api/v1/projects").json()["code"] == "EMAIL_NOT_VERIFIED"
    # Tras verificar, el siguiente inicio de sesión ya dice verificada.
    headers = {"x-csrf-token": str(body["csrf_token"])}
    code = code_in(outbox, email)
    ok = client.post("/api/v1/auth/email-verification", json={"code": code}, headers=headers)
    assert ok.status_code == 200 and ok.json()["email_verified"] is True
    assert login(client, email)["email_verified"] is True


def test_the_last_attempt_is_singular(client: TestClient, outbox: Path) -> None:
    assert attempts_left(1) == "Te queda 1 intento."
    assert attempts_left(4) == "Te quedan 4 intentos."
    email, headers, _ = register(client)
    code = code_in(outbox, email)
    messages = [
        client.post(
            "/api/v1/auth/email-verification", json={"code": other(code)}, headers=headers
        ).json()["message"]
        for _ in range(4)
    ]
    assert messages[-1] == "El código no es correcto. Te queda 1 intento."
