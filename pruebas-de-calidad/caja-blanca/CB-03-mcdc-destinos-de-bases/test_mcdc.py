"""CB-03 — Cobertura de condición/decisión modificada (MC/DC) de la regla database-destination-v1.

Para cada decisión compuesta se eligen pares de casos que difieren en una sola condición y cambian el
resultado: así se demuestra que cada condición influye por sí misma (ver la matriz en README.md).
"""

import pytest

from dataflow.platform.destinations import (
    Allowed,
    Denied,
    DestinationPolicy,
    decide,
    is_denied,
    is_public,
)

PUBLICO = DestinationPolicy(public=True)
LISTA = DestinationPolicy(allowed_hosts=("db.local",))


# --- Decisión A: policy.enabled = public OR (hay algún servidor en la lista) ----------------


@pytest.mark.parametrize(
    ("caso", "politica", "esperado"),
    [
        ("A1 public=F, lista=F → desactivado", DestinationPolicy(), Denied("DISABLED")),
        ("A2 public=V, lista=F → habilitado", PUBLICO, Allowed("8.8.8.8", "public")),
        ("A3 public=F, lista=V → habilitado", DestinationPolicy(allowed_hosts=("otro",)),
         Denied("HOST_NOT_ALLOWED")),
        ("A4 lista sólo con espacios cuenta como vacía", DestinationPolicy(allowed_hosts=("  ",)),
         Denied("DISABLED")),
    ],
)
def test_decision_A_habilitada(caso: str, politica: DestinationPolicy, esperado: object) -> None:
    assert decide("db.ejemplo.com", ["8.8.8.8"], politica) == esperado, caso


# --- Decisión B: servidor de la lista (y, dentro, ¿hay direcciones?) -------------------------


def test_B1_servidor_de_la_lista_se_permite_aunque_sea_privado() -> None:
    assert decide("db.local", ["10.0.0.5"], LISTA) == Allowed("10.0.0.5", "allowlist")


def test_B2_comparacion_sin_mayusculas_ni_espacios() -> None:
    assert decide(" DB.Local ", ["10.0.0.5"], LISTA) == Allowed("10.0.0.5", "allowlist")


def test_B3_servidor_de_la_lista_sin_direcciones() -> None:
    assert decide("db.local", [], LISTA) == Denied("HOST_UNKNOWN")


# --- Decisión C: fuera de la lista sin modo público --------------------------------------------


def test_C1_fuera_de_la_lista_sin_modo_publico() -> None:
    assert decide("db.ejemplo.com", ["8.8.8.8"], LISTA) == Denied("HOST_NOT_ALLOWED")


def test_C2_fuera_de_la_lista_con_modo_publico_sigue() -> None:
    both = DestinationPolicy(allowed_hosts=("db.local",), public=True)
    assert decide("db.ejemplo.com", ["8.8.8.8"], both) == Allowed("8.8.8.8", "public")


# --- Decisión D: sin direcciones en modo público -----------------------------------------------


def test_D1_modo_publico_sin_direcciones() -> None:
    assert decide("no-existe.ejemplo", [], PUBLICO) == Denied("HOST_UNKNOWN")


# --- Decisión E: alguna dirección (NOT is_public OR is_denied) ---------------------------------


@pytest.mark.parametrize(
    ("caso", "direcciones", "denegadas", "esperado"),
    [
        ("E1 pública y no denegada → permitida", ["8.8.8.8"], (), Allowed("8.8.8.8", "public")),
        ("E2 no pública (cambia sólo is_public)", ["10.0.0.1"], (), Denied("HOST_PRIVATE")),
        ("E3 pública pero denegada (cambia sólo is_denied)", ["8.8.8.8"], ("8.8.8.0/24",),
         Denied("HOST_PRIVATE")),
        ("E4 una privada entre públicas rechaza el nombre entero", ["8.8.8.8", "192.168.1.1"], (),
         Denied("HOST_PRIVATE")),
        ("E5 metadatos de la nube", ["169.254.169.254"], (), Denied("HOST_PRIVATE")),
        ("E6 denegada por la IPv4 dentro de una IPv6 mapeada", ["::ffff:8.8.8.8"], ("8.8.8.8/32",),
         Denied("HOST_PRIVATE")),
        ("E7 varias públicas → se fija la primera", ["1.1.1.1", "8.8.8.8"], (),
         Allowed("1.1.1.1", "public")),
        # Añadido tras CB-07 (mutante destinations-017): una red denegada no debe afectar a una
        # dirección pública de la misma versión que está fuera de ella.
        ("E8 pública fuera de la red denegada → permitida", ["8.8.8.8"], ("10.9.0.0/16",),
         Allowed("8.8.8.8", "public")),
    ],
)
def test_decision_E_direcciones(caso: str, direcciones: list[str], denegadas: tuple[str, ...],
                                esperado: object) -> None:
    politica = DestinationPolicy(public=True, denied=denegadas)
    assert decide("db.ejemplo.com", direcciones, politica) == esperado, caso


# --- Decisión F: is_public = NOT(IPv4 interna no global) AND global AND NOT multicast ---------


@pytest.mark.parametrize(
    ("caso", "direccion", "esperado"),
    [
        ("F1 global, sin IPv4 interna, no multicast → pública", "8.8.8.8", True),
        ("F2 cambia sólo global (privada)", "10.0.0.1", False),
        ("F3 cambia sólo multicast", "224.0.1.1", False),
        ("F4 cambia sólo la IPv4 interna (NAT64 con 10.0.0.1)", "64:ff9b::a00:1", False),
        ("F5 NAT64 con IPv4 pública", "64:ff9b::808:808", True),
        ("F6 no es una dirección", "no-es-ip", False),
        ("F7 IPv6 global", "2001:4860:4860::8888", True),
        ("F8 enlace local con zona", "fe80::1%eth0", False),
        ("F9 6to4 (2002::/16) no se considera global", "2002:808:808::", False),
    ],
)
def test_decision_F_is_public(caso: str, direccion: str, esperado: bool) -> None:
    assert is_public(direccion) is esperado, caso


# --- Rama defensiva de is_denied: inalcanzable desde decide (el `or` corta antes) -------------


def test_G1_is_denied_con_direccion_ilegible_deniega() -> None:
    # decide evalúa `not is_public(a) or is_denied(a, …)`: una dirección ilegible ya da
    # `not is_public = True`, así que is_denied nunca la recibe por esa vía. Se prueba directo.
    assert is_denied("no-es-ip", []) is True
