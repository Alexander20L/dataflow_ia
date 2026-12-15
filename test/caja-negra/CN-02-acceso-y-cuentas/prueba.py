"""CN-02 — Registro, verificación del correo, inicio de sesión y recuperación de contraseña.

Clases de equivalencia y valores límite tomados de la especificación (Fases 1, 35 y 36; contrato
OpenAPI): nombre 2–80 caracteres, contraseña 12–128, correo válido de hasta 254, código de 6 dígitos
con 5 intentos, reenvío cada 60 s, mensajes que no revelan si una cuenta existe.
Uso: python prueba.py <evidencias>
"""

import sys
import uuid
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import CLAVE, Sesion, codigo_del_buzon, correo_unico, guardar_csv, guardar_json  # noqa: E402

filas: list[dict] = []  # type: ignore[type-arg]


def caso(ident: str, grupo: str, descripcion: str, esperado: str, obtenido: str, ok: bool) -> None:
    filas.append({"caso": ident, "grupo": grupo, "descripcion": descripcion, "esperado": esperado,
                  "obtenido": obtenido, "resultado": "PASA" if ok else "FALLA"})
    print(f"{ident:4} {descripcion:62} esperado={esperado:28} obtenido={obtenido:30} "
          f"{'PASA' if ok else 'FALLA'}", flush=True)


def resp(r) -> str:  # type: ignore[no-untyped-def]
    codigo = ""
    if "json" in r.headers.get("content-type", ""):
        cuerpo = r.json()
        codigo = cuerpo.get("code", "") if isinstance(cuerpo, dict) else ""
    return f"{r.status_code} {codigo}".strip()


def registro(ident: str, descripcion: str, nombre: str, correo: str, clave: str, esperado: int) -> None:
    s = Sesion()
    r = s.post("/auth/register", json={"name": nombre, "email": correo, "password": clave})
    caso(ident, "registro", descripcion, str(esperado), resp(r), r.status_code == esperado)


def main() -> None:
    ev = Path(sys.argv[1])

    # ---------------------------------------------------------------- registro
    registro("R01", "datos válidos", "Ana Pérez", correo_unico("r01"), CLAVE, 201)
    registro("R02", "nombre de 1 carácter (bajo el mínimo)", "A", correo_unico("r02"), CLAVE, 422)
    registro("R03", "nombre de 2 caracteres (mínimo)", "Al", correo_unico("r03"), CLAVE, 201)
    registro("R04", "nombre de 80 caracteres (máximo)", "N" * 80, correo_unico("r04"), CLAVE, 201)
    registro("R05", "nombre de 81 caracteres (sobre el máximo)", "N" * 81, correo_unico("r05"), CLAVE, 422)
    registro("R06", "nombre sólo con espacios", "    ", correo_unico("r06"), CLAVE, 422)
    registro("R07", "contraseña de 11 caracteres (bajo el mínimo)", "Ana", correo_unico("r07"), "a" * 11, 422)
    registro("R08", "contraseña de 12 caracteres (mínimo)", "Ana", correo_unico("r08"), "a" * 12, 201)
    registro("R09", "contraseña de 128 caracteres (máximo)", "Ana", correo_unico("r09"), "a" * 128, 201)
    registro("R10", "contraseña de 129 caracteres (sobre el máximo)", "Ana", correo_unico("r10"), "a" * 129, 422)
    registro("R11", "correo sin @", "Ana", "sin-arroba.example.com", CLAVE, 422)
    dominio = ".".join(["d" * 61] * 3) + ".com"  # 189 caracteres, etiquetas de 61
    correo_254 = (uuid.uuid4().hex + "a" * 32) + "@" + dominio  # parte local única de 64 caracteres
    assert len(correo_254) == 254
    registro("R12", "correo de 254 caracteres (máximo)", "Ana", correo_254, CLAVE, 201)
    registro("R13", "correo de 255 caracteres (sobre el máximo)", "Ana", "b" + correo_254, CLAVE, 422)
    repetido = correo_unico("r14")
    Sesion().post("/auth/register", json={"name": "Ana", "email": repetido, "password": CLAVE})
    s = Sesion()
    r = s.post("/auth/register", json={"name": "Otra", "email": repetido, "password": CLAVE})
    caso("R14", "registro", "correo ya registrado", "4xx (no crea otra cuenta)", resp(r), 400 <= r.status_code < 500)

    # ---------------------------------------------------------------- verificación del correo
    s, correo = Sesion(), correo_unico("v")
    desde = time.time()
    s.post("/auth/register", json={"name": "Vera", "email": correo, "password": CLAVE})
    s.refrescar_csrf()
    r = s.post("/projects", json={"name": "Sin verificar"})
    caso("V01", "verificación", "sin verificar no se puede crear un proyecto", "4xx", resp(r), 400 <= r.status_code < 500)
    r = s.post("/auth/email-verification", json={"code": "12345"})
    caso("V02", "verificación", "código de 5 dígitos (formato inválido)", "422", resp(r), r.status_code == 422)
    r = s.post("/auth/email-verification/resend")
    caso("V03", "verificación", "reenviar antes de 60 s", "429", resp(r), r.status_code == 429)
    codigo = codigo_del_buzon(correo, desde)
    erroneo = f"{(int(codigo) + 1) % 1_000_000:06d}"
    respuestas = [resp(s.post("/auth/email-verification", json={"code": erroneo})) for _ in range(5)]
    caso("V04", "verificación", "5 códigos incorrectos", "rechazados (4xx)", " / ".join(sorted(set(respuestas))),
         all(x.split()[0].startswith("4") for x in respuestas))
    r = s.post("/auth/email-verification", json={"code": codigo})
    caso("V05", "verificación", "código correcto tras agotar los 5 intentos", "4xx (bloqueado)", resp(r), 400 <= r.status_code < 500)
    s2, correo2 = Sesion(), correo_unico("v6")
    desde = time.time()
    s2.post("/auth/register", json={"name": "Vera", "email": correo2, "password": CLAVE})
    s2.refrescar_csrf()
    r = s2.post("/auth/email-verification", json={"code": codigo_del_buzon(correo2, desde)})
    caso("V06", "verificación", "código correcto al primer intento", "200", resp(r), r.status_code == 200)
    s2.refrescar_csrf()
    r = s2.post("/projects", json={"name": "Verificada"})
    caso("V07", "verificación", "verificada ya puede crear un proyecto", "201", resp(r), r.status_code == 201)

    # ---------------------------------------------------------------- inicio de sesión
    s, correo = Sesion(), correo_unico("l")
    s.registrar(correo)
    r = Sesion().entrar(correo)
    caso("L01", "inicio de sesión", "credenciales correctas", "200", resp(r), r.status_code == 200)
    r = Sesion().post("/auth/login", json={"email": correo, "password": "Clave-incorrecta-1"})
    caso("L02", "inicio de sesión", "contraseña incorrecta", "401", resp(r), r.status_code == 401)
    r2 = Sesion().post("/auth/login", json={"email": correo_unico("noexiste"), "password": "Clave-incorrecta-1"})
    mismo = r.json().get("message") == r2.json().get("message") and r.status_code == r2.status_code
    caso("L03", "inicio de sesión", "correo inexistente: misma respuesta que L02", "401 y mismo mensaje",
         f"{resp(r2)} mismo_mensaje={mismo}", mismo)
    # El límite cuenta todos los intentos de un correo en 15 min: se usa un correo sin intentos previos.
    bloqueo, sin_intentos = Sesion(), correo_unico("bloqueo")
    codigos = [bloqueo.post("/auth/login", json={"email": sin_intentos, "password": "Clave-incorrecta-1"}).status_code
               for _ in range(16)]
    caso("L04", "inicio de sesión", "16 intentos seguidos con un correo (límite 15)", "15×401 y 429 en el 16.º",
         f"{codigos[:-1].count(401)}×401, 16.º={codigos[-1]}", codigos[:-1] == [401] * 15 and codigos[-1] == 429)

    # ---------------------------------------------------------------- recuperación de contraseña
    s, correo = Sesion(), correo_unico("p")
    s.registrar(correo)
    anonimo = Sesion()
    desde = time.time()
    r = anonimo.post("/auth/password-reset", json={"email": correo})
    r_no = anonimo.post("/auth/password-reset", json={"email": correo_unico("p-noexiste")})
    caso("P01", "recuperación", "pedir código para un correo existente", "202", resp(r), r.status_code == 202)
    caso("P02", "recuperación", "pedir código para un correo inexistente", "202 (no revela)", resp(r_no), r_no.status_code == 202)
    codigo = codigo_del_buzon(correo, desde)
    r = anonimo.post("/auth/password-reset/confirm", json={"email": correo, "code": codigo, "password": "a" * 11})
    caso("P03", "recuperación", "nueva contraseña de 11 caracteres", "422", resp(r), r.status_code == 422)
    nueva = "Nueva-Clave-Calidad-1"
    r = anonimo.post("/auth/password-reset/confirm", json={"email": correo, "code": codigo, "password": nueva})
    caso("P04", "recuperación", "código correcto y contraseña válida", "200", resp(r), r.status_code == 200)
    r_vieja = Sesion().post("/auth/login", json={"email": correo, "password": CLAVE})
    r_nueva = Sesion().post("/auth/login", json={"email": correo, "password": nueva})
    caso("P05", "recuperación", "la contraseña anterior deja de servir", "401", resp(r_vieja), r_vieja.status_code == 401)
    caso("P06", "recuperación", "la contraseña nueva sirve", "200", resp(r_nueva), r_nueva.status_code == 200)
    r = anonimo.post("/auth/password-reset/confirm", json={"email": correo, "code": codigo, "password": "Otra-Clave-Calidad-2"})
    caso("P07", "recuperación", "reutilizar el mismo código", "4xx", resp(r), 400 <= r.status_code < 500)

    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-02", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "por_grupo": {g: f"{sum(f['resultado'] == 'PASA' for f in filas if f['grupo'] == g)}/"
                         f"{sum(f['grupo'] == g for f in filas)}" for g in dict.fromkeys(f['grupo'] for f in filas)},
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
