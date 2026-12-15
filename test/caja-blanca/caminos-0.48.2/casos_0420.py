"""Casos de caja blanca: un caso por camino independiente de cada función.

Se ejecuta con `coverage run --branch` para medir la cobertura de sentencias y de ramas de las
funciones probadas. Guarda la entrada, lo esperado y lo obtenido de cada caso en casos.json.
"""

import json
import os
from datetime import UTC, datetime
from uuid import uuid4

from dataflow.modules.identity.application import IdentityService
from dataflow.modules.identity.contracts import User
from dataflow.platform.destinations import DestinationPolicy, decide, embedded_ipv4, is_public
from dataflow.platform.errors import ApplicationError
from dataflow.platform.regional import as_date
from dataflow.platform.timing import date_role, median

OUT = os.path.dirname(os.path.abspath(__file__))
results: list[dict[str, object]] = []


def case(esc: str, camino: str, recorrido: str, entrada: str, esperado: object, run) -> None:
    try:
        obtenido = run()
    except ApplicationError as e:
        obtenido = f"{e.code} ({e.status})"
    ok = obtenido == esperado
    results.append(
        {"esc": esc, "camino": camino, "recorrido": recorrido, "entrada": entrada,
         "esperado": str(esperado), "obtenido": str(obtenido), "ok": ok}
    )
    print(("PASA " if ok else "FALLA"), esc, camino, entrada, "->", obtenido)


# ---------------------------------------------------------------- 1. IdentityService.authenticate
class Repo:
    def __init__(self, allow: bool = True, existing: bool = False) -> None:
        self.allow = allow
        self.user = User(uuid4(), "ana@example.com", "Ana") if existing else None
        self.created: list[User] = []
        self.sessions: list[object] = []

    def record_attempt(self, email: str, ip: str) -> bool:
        return self.allow

    def find_credentials(self, email: str):
        return (self.user, "hash:clave-correcta-123") if self.user else None

    def create_user(self, user: User, password_hash: str) -> None:
        self.created.append(user)

    def save_session(self, identity) -> None:
        self.sessions.append(identity)


class Passwords:
    def hash(self, password: str) -> str:
        return f"hash:{password}"

    def verify(self, encoded: str, password: str) -> bool:
        return encoded == f"hash:{password}"


def login(repo: Repo, password: str, name: str | None = None) -> str:
    issued = IdentityService(repo, Passwords(), 12).authenticate(
        " Ana@Example.com ", password, "127.0.0.1", name
    )
    ok = issued.identity.expires_at > datetime.now(UTC) and len(issued.token) > 40
    kind = "cuenta creada y sesión" if repo.created else "sesión"
    return f"{kind} emitida" if ok else "sesión inválida"


E = "authenticate"
case(E, "C1", "1-2-3", "Intento por encima del límite (record_attempt = False)", "RATE_LIMITED (429)",
     lambda: login(Repo(allow=False), "clave-correcta-123"))
case(E, "C2", "1-2-4-5-6", "Registro con un correo ya existente", "ACCOUNT_UNAVAILABLE (409)",
     lambda: login(Repo(existing=True), "clave-correcta-123", name="Ana"))
case(E, "C3", "1-2-4-5-7-13", "Registro con un correo nuevo", "cuenta creada y sesión emitida",
     lambda: login(Repo(), "clave-correcta-123", name="Ana"))
case(E, "C4", "1-2-4-8-10-11-12", "Inicio de sesión con un correo no registrado", "INVALID_CREDENTIALS (401)",
     lambda: login(Repo(), "clave-correcta-123"))
case(E, "C5", "1-2-4-8-9-11-12", "Inicio de sesión con contraseña incorrecta", "INVALID_CREDENTIALS (401)",
     lambda: login(Repo(existing=True), "otra-clave-000"))
case(E, "C6", "1-2-4-8-9-11-13", "Inicio de sesión con credenciales correctas", "sesión emitida",
     lambda: login(Repo(existing=True), "clave-correcta-123"))

# ---------------------------------------------------------------- 3. as_date (y calendar)
E = "as_date"
case(E, "C1", "1-2-3-4", "«15/03/2024» con orden año-mes-día", None, lambda: as_date("15/03/2024", "year_month_day"))
case(E, "C2", "1-2-3-5", "«2024/03/15» con orden año-mes-día", "2024-03-15", lambda: as_date("2024/03/15", "year_month_day"))
case(E, "C3", "1-6-7-8", "«2024/03/15» con orden día-mes-año", None, lambda: as_date("2024/03/15", "day_month_year"))
case(E, "C4", "1-6-7-9-10-11", "«15/03/2024» con orden día-mes-año", "2024-03-15", lambda: as_date("15/03/2024", "day_month_year"))
case(E, "C5", "1-6-7-9-10-12", "«03/15/2024» con orden mes-día-año", "2024-03-15", lambda: as_date("03/15/2024", "month_day_year"))
case(E, "C6", "calendar: excepción", "«31/02/2024» (fecha imposible)", None, lambda: as_date("31/02/2024", "day_month_year"))
case(E, "C7", "calendar: año < 1", "«15/03/0000» (año cero)", None, lambda: as_date("15/03/0000", "day_month_year"))

# ---------------------------------------------------------------- 4. date_role (y median)
E = "date_role"
case(E, "C1", "1-2-3-4-5-6", "Sin clave única; meses [1, 1, 1]", "events", lambda: date_role(False, [1, 1, 1]))
case(E, "C2", "1-2-3-6", "Clave única; sin meses []", "events", lambda: date_role(True, []))
case(E, "C3", "1-2-3-4-6", "Clave única; meses [3, 4, 5] (mediana 4)", "events", lambda: date_role(True, [3, 4, 5]))
case(E, "C4", "1-2-3-4-5", "Clave única; meses [1, 1, 2] (mediana 1)", "attribute", lambda: date_role(True, [1, 1, 2]))
case(E, "M1", "median: lista vacía", "median([])", 0.0, lambda: median([]))
case(E, "M2", "median: cantidad impar", "median([5, 1, 3])", 3.0, lambda: median([5, 1, 3]))
case(E, "M3", "median: cantidad par", "median([4, 1, 3, 2])", 2.5, lambda: median([4, 1, 3, 2]))

# ---------------------------------------------------------------- 5. decide
E = "decide"
LISTA = DestinationPolicy(allowed_hosts=("db.interna",))
PUBLICO = DestinationPolicy(public=True, denied=("203.0.113.0/24",))


def show(r) -> str:
    return f"{type(r).__name__}({', '.join(str(v) for v in vars(r).values())})"


case(E, "C1", "1-2", "Sin lista ni modo público", "Denied(DISABLED)", lambda: show(decide("db", ["8.8.8.8"], DestinationPolicy())))
case(E, "C2", "1-3-4-5", "Servidor de la lista con dirección 10.0.0.5", "Allowed(10.0.0.5, allowlist)", lambda: show(decide("DB.interna", ["10.0.0.5"], LISTA)))
case(E, "C3", "1-3-4-6", "Servidor de la lista sin direcciones", "Denied(HOST_UNKNOWN)", lambda: show(decide("db.interna", [], LISTA)))
case(E, "C4", "1-3-7-8", "Servidor fuera de la lista, sin modo público", "Denied(HOST_NOT_ALLOWED)", lambda: show(decide("otro", ["8.8.8.8"], LISTA)))
case(E, "C5", "1-3-7-9-10", "Modo público, sin direcciones", "Denied(HOST_UNKNOWN)", lambda: show(decide("otro", [], PUBLICO)))
case(E, "C6", "1-3-7-9-11-12", "Modo público, dirección privada 10.0.0.5", "Denied(HOST_PRIVATE)", lambda: show(decide("otro", ["10.0.0.5"], PUBLICO)))
case(E, "C7", "1-3-7-9-11-13", "Modo público, dirección pública 8.8.8.8", "Allowed(8.8.8.8, public)", lambda: show(decide("otro", ["8.8.8.8"], PUBLICO)))
case(E, "C8", "1-3-7-9-11-12 (denegada)", "Modo público, 8.8.8.8 pública pero en la red denegada 8.8.8.0/24", "Denied(HOST_PRIVATE)", lambda: show(decide("otro", ["8.8.8.8"], DestinationPolicy(public=True, denied=("8.8.8.0/24",)))))

# ---------------------------------------------------------------- 6. embedded_ipv4 e is_public
import ipaddress  # noqa: E402

E = "embedded_ipv4"
ip = ipaddress.ip_address
case(E, "C1", "1-2", "IPv4 10.0.0.1", "None", lambda: str(embedded_ipv4(ip("10.0.0.1"))))
case(E, "C2", "1-3-4", "IPv6 mapeada ::ffff:10.0.0.1", "10.0.0.1", lambda: str(embedded_ipv4(ip("::ffff:10.0.0.1"))))
case(E, "C3", "1-3-5-6", "NAT64 64:ff9b::a00:1", "10.0.0.1", lambda: str(embedded_ipv4(ip("64:ff9b::a00:1"))))
case(E, "C4", "1-3-5-7-8", "6to4 2002:a00:1::", "10.0.0.1", lambda: str(embedded_ipv4(ip("2002:a00:1::"))))
case(E, "C5", "1-3-5-7-9", "IPv6 normal 2001:4860:4860::8888", "None", lambda: str(embedded_ipv4(ip("2001:4860:4860::8888"))))

E = "is_public"
case(E, "C1", "1-2", "Texto «no-es-ip»", False, lambda: is_public("no-es-ip"))
case(E, "C2", "1-3-4-5", "::ffff:10.0.0.1 (IPv4 privada dentro)", False, lambda: is_public("::ffff:10.0.0.1"))
case(E, "C3", "1-3-4-6", "8.8.8.8 (pública, sin IPv4 dentro)", True, lambda: is_public("8.8.8.8"))
case(E, "C4", "1-3-4-6", "192.168.1.10 (privada)", False, lambda: is_public("192.168.1.10"))
case(E, "C5", "1-3-4-6", "ff0e::1 (multidifusión global)", False, lambda: is_public("ff0e::1"))
case(E, "C6", "1-3-4-6", "64:ff9b::808:808 (NAT64 con IPv4 pública)", True, lambda: is_public("64:ff9b::808:808"))

with open(os.path.join(OUT, "casos.json"), "w", encoding="utf-8") as fh:
    json.dump(results, fh, ensure_ascii=False, indent=1)
print(f"\nTOTAL {sum(r['ok'] for r in results)}/{len(results)}")
