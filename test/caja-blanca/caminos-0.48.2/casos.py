"""Casos de caja blanca: un caso por camino independiente de cada función.

Se ejecuta con `coverage run --branch` para medir la cobertura de sentencias y de ramas de las
funciones probadas. Guarda la entrada, lo esperado y lo obtenido de cada caso en casos.json.
"""

import json
import os
from datetime import UTC, datetime
from uuid import uuid4

from dataflow.modules.identity.application import DeliveryFailed, IdentityService, VerificationPolicy
from dataflow.modules.identity.contracts import EmailVerification, User
from dataflow.platform.destinations import DestinationPolicy, decide, embedded_ipv4, is_public
from dataflow.modules.analytics.contracts import AutomaticInsight
from dataflow.modules.delivery.report import insight_class, seasonal_months
from dataflow.modules.exploration.engine import quartile_bands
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
    """Doble en memoria de IdentityRepository (sólo lo que usa authenticate y send_code)."""

    def __init__(self, allow: bool = True, existing: bool = False, pending: bool | None = None) -> None:
        self.allow = allow
        self.user = User(uuid4(), "ana@example.com", "Ana") if existing else None
        self.created: list[User] = []
        self.sessions: list[object] = []
        self.saved: list[EmailVerification] = []
        # pending: None = sin fila de verificación; True = pendiente; False = verificada.
        self.row = None
        if existing and pending is not None:
            self.row = EmailVerification(self.user.id, None, None, 0, None, None if pending else datetime.now(UTC))

    def record_attempt(self, email: str, ip: str) -> bool:
        return self.allow

    def find_credentials(self, email: str):
        return (self.user, "hash:clave-correcta-123") if self.user else None

    def create_user(self, user: User, password_hash: str) -> None:
        self.created.append(user)

    def save_verification(self, verification: EmailVerification) -> None:
        self.row = verification
        self.saved.append(verification)

    def verification(self, user_id):
        return self.row

    def save_session(self, identity) -> None:
        self.sessions.append(identity)


class Passwords:
    def hash(self, password: str) -> str:
        return f"hash:{password}"

    def verify(self, encoded: str, password: str) -> bool:
        return encoded == f"hash:{password}"


def sender_ok(user, code, minutes) -> None:
    return None


def sender_broken(user, code, minutes) -> None:
    raise DeliveryFailed("SMTP caído")


def login(repo: Repo, password: str, name: str | None = None, required: bool = False, sender=sender_ok) -> str:
    service = IdentityService(repo, Passwords(), 12, VerificationPolicy(required=required), sender)
    issued = service.authenticate(" Ana@Example.com ", password, "127.0.0.1", name)
    ok = issued.identity.expires_at > datetime.now(UTC) and len(issued.token) > 40
    kind = "cuenta creada y sesión" if repo.created else "sesión"
    state = "verificada" if issued.identity.email_verified else "sin verificar"
    sent = "" if not repo.created or not required else (", código enviado" if repo.row and repo.row.sent_at else ", código no enviado")
    return f"{kind} {state}{sent}" if ok else "sesión inválida"


E = "authenticate"
case(E, "C1", "1-2-3", "Intento por encima del límite (record_attempt = False)", "RATE_LIMITED (429)",
     lambda: login(Repo(allow=False), "clave-correcta-123"))
case(E, "C2", "1-2-4-5-6", "Registro con un correo ya existente", "ACCOUNT_UNAVAILABLE (409)",
     lambda: login(Repo(existing=True), "clave-correcta-123", name="Ana"))
case(E, "C3", "1-2-4-5-7-8-16-18-21", "Registro de un correo nuevo, sin verificación obligatoria", "cuenta creada y sesión verificada",
     lambda: login(Repo(), "clave-correcta-123", name="Ana"))
case(E, "C4", "1-2-4-5-7-8-9-16-17-18-19-21", "Registro con verificación obligatoria; el correo sale", "cuenta creada y sesión sin verificar, código enviado",
     lambda: login(Repo(), "clave-correcta-123", name="Ana", required=True))
case(E, "C5", "1-2-4-5-7-8-9-16-17-18-19-20-21", "Registro con verificación obligatoria; el correo falla", "cuenta creada y sesión sin verificar, código no enviado",
     lambda: login(Repo(), "clave-correcta-123", name="Ana", required=True, sender=sender_broken))
case(E, "C6", "1-2-4-10-12-13-14", "Inicio de sesión con un correo no registrado", "INVALID_CREDENTIALS (401)",
     lambda: login(Repo(), "clave-correcta-123"))
case(E, "C7", "1-2-4-10-11-13-14", "Inicio de sesión con contraseña incorrecta", "INVALID_CREDENTIALS (401)",
     lambda: login(Repo(existing=True, pending=False), "otra-clave-000"))
case(E, "C8", "1-2-4-10-11-13-15-16-18-21", "Inicio de sesión correcto, correo verificado", "sesión verificada",
     lambda: login(Repo(existing=True, pending=False), "clave-correcta-123"))
case(E, "C9", "1-2-4-10-11-13-15-16-17-18-21", "Inicio de sesión correcto, correo SIN verificar (Fase 39.2)", "sesión sin verificar",
     lambda: login(Repo(existing=True, pending=True), "clave-correcta-123"))
case(E, "C10", "1-2-4-10-11-13-15-16-18-21 (sin fila)", "Inicio de sesión correcto, cuenta anterior a la verificación (sin fila)", "sesión verificada",
     lambda: login(Repo(existing=True, pending=None), "clave-correcta-123"))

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

# ---------------------------------------------------------------- 7. quartile_bands
E = "quartile_bands"
case(E, "C1", "1-2-3", "Tres valores [1, 2, 3] (menos de 4)", "[None, None, None]", lambda: str(quartile_bands([1, 2, 3])))
case(E, "C3", "…-5-6-7-5", "Un valor no numérico («abc») y uno vacío entre otros", "None en «abc» y en el vacío",
     lambda: "None en «abc» y en el vacío" if (lambda r: r[4] is None and r[5] is None)(quartile_bands([1, 2, 3, 4, "abc", None])) else "otro")
case(E, "C4", "…-5-6-8-12-5", "[1, 2, 3, 4, 5]: el 1 (≤ Q1)", "Q1 (hasta 2)", lambda: str(quartile_bands([1, 2, 3, 4, 5])[0]))
case(E, "C5", "…-5-6-8-9-13-5", "[1, 2, 3, 4, 5]: el 3 (≤ mediana)", "Q2 (2 a 3)", lambda: str(quartile_bands([1, 2, 3, 4, 5])[2]))
case(E, "C6", "…-5-6-8-9-10-14-5", "[1, 2, 3, 4, 5]: el 4 (≤ Q3)", "Q3 (3 a 4)", lambda: str(quartile_bands([1, 2, 3, 4, 5])[3]))
case(E, "C7", "…-5-6-8-9-10-15-5", "[1, 2, 3, 4, 5]: el 5 (> Q3)", "Q4 (más de 4)", lambda: str(quartile_bands([1, 2, 3, 4, 5])[4]))
case(E, "L1", "límites con decimales", "[1.5, 2.25, 3.75, 4.5, 10]: límite Q1 con coma (Fase 39.1)", True,
     lambda: str(quartile_bands(["1.5", "2.25", "3.75", "4.5", "10"])[0]).startswith("Q1 (hasta 2,25"))
case(E, "L2", "valor igual al límite", "[7, 7, 7, 7]: todos iguales (Q1 = Q2 = Q3)", "Q1 (hasta 7)", lambda: str(quartile_bands([7, 7, 7, 7])[3]))

# ---------------------------------------------------------------- 8. insight_class (y seasonal_months)
def insight(kind: str, coverage: str, importance: int = 50) -> AutomaticInsight:
    return AutomaticInsight(id=f"{kind}:1", analysis_id=kind, kind=kind, title=kind, statement="s",
                            importance=importance, figures=[], coverage=coverage)


E = "insight_class"
case(E, "C1", "1-5-6", "Tendencia con importancia 60", "relevant", lambda: insight_class(insight("trend", "24 meses", 60)))
case(E, "C2", "1-5-7", "Tendencia con importancia 10", "None", lambda: str(insight_class(insight("trend", "24 meses", 10))))
case(E, "C3", "1-2-3-4", "Estacionalidad con «24 meses seguidos»", "descriptive", lambda: insight_class(insight("seasonality", "24 meses seguidos")))
case(E, "C4", "1-2-3-5-6", "Estacionalidad con «36 meses seguidos» (límite exacto) e importancia 50", "relevant", lambda: insight_class(insight("seasonality", "36 meses seguidos")))
case(E, "C5", "1-2-3-4 (sin meses)", "Estacionalidad sin cobertura legible («»)", "descriptive", lambda: insight_class(insight("seasonality", "")))
case(E, "C6", "1-2-3-4 (límite)", "Estacionalidad con «35 meses seguidos» (límite − 1)", "descriptive", lambda: insight_class(insight("seasonality", "35 meses seguidos")))
case(E, "S1", "seasonal_months: 1-2", "seasonal_months(«24 meses seguidos»)", 24, lambda: seasonal_months(insight("seasonality", "24 meses seguidos")))
case(E, "S2", "seasonal_months: 1-3", "seasonal_months(«sin datos»)", "None", lambda: str(seasonal_months(insight("seasonality", "sin datos"))))

with open(os.path.join(OUT, "casos.json"), "w", encoding="utf-8") as fh:
    json.dump(results, fh, ensure_ascii=False, indent=1)
print(f"\nTOTAL {sum(r['ok'] for r in results)}/{len(results)}")
