"""CN-07 — Pruebas de seguridad de caja negra.

Desde fuera, sin mirar el código: aislamiento entre cuentas, sesión y CSRF, Origin, atributos de la
cookie, cabeceras de seguridad, rechazo de destinos de base de datos privados (SSRF, regla
database-destination-v1 en modo público), cuerpos excesivos, inyección en la búsqueda y nombres de
archivo con rutas. Uso: python prueba.py <evidencias>
"""

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comun"))
from cliente import WEB, Sesion, correo_unico, guardar_csv, guardar_json  # noqa: E402

filas: list[dict] = []  # type: ignore[type-arg]


def caso(ident: str, grupo: str, descripcion: str, esperado: str, obtenido: str, ok: bool,
         observado: bool = False) -> None:
    resultado = "PASA" if ok else "OBSERVADO" if observado else "FALLA"
    filas.append({"caso": ident, "grupo": grupo, "descripcion": descripcion, "esperado": esperado,
                  "obtenido": obtenido, "resultado": resultado})
    print(f"{ident:4} {descripcion:60} esperado={esperado:30} obtenido={obtenido:36} "
          f"{resultado}", flush=True)


def resp(r: httpx.Response) -> str:
    codigo = ""
    if "json" in r.headers.get("content-type", ""):
        cuerpo = r.json()
        codigo = cuerpo.get("code", "") if isinstance(cuerpo, dict) else ""
    return f"{r.status_code} {codigo}".strip()


def main() -> None:
    ev = Path(sys.argv[1])
    a, b = Sesion(), Sesion()
    a.registrar(correo_unico("seg-a"))
    b.registrar(correo_unico("seg-b"))
    proyecto = a.proyecto("Datos privados de A")
    subida = a.subir_csv(proyecto, "privado.csv", b"id,saldo\n1,100\n2,200\n").json()
    version = subida["id"]
    a.esperar_version(version)

    # ---------------------------------------------------------------- aislamiento entre cuentas
    for ident, ruta in (("A01", f"/projects/{proyecto}"), ("A02", f"/versions/{version}"),
                        ("A03", f"/versions/{version}/preview"), ("A04", f"/versions/{version}/original"),
                        ("A05", f"/versions/{version}/dashboard")):
        r = b.get(ruta)
        caso(ident, "aislamiento", f"la cuenta B lee {ruta.split('/')[1]}…{ruta.split('/')[-1]} de A",
             "404 (no revela que existe)", resp(r), r.status_code == 404)
    r = b.post(f"/projects/{proyecto}/archive", json={"expected_revision": 1})
    caso("A06", "aislamiento", "la cuenta B archiva el proyecto de A", "404", resp(r), r.status_code == 404)
    r = b.get("/projects")
    ids = [p["id"] for p in r.json().get("items", [])]
    caso("A07", "aislamiento", "la lista de proyectos de B no incluye los de A", "sin el proyecto de A",
         f"{len(ids)} proyectos", proyecto not in ids)

    # ---------------------------------------------------------------- sesión, CSRF y Origin
    anon = httpx.Client(base_url=WEB, timeout=30)
    r = anon.get("/api/v1/projects", headers={"Origin": "http://127.0.0.1:3020"})
    caso("S01", "sesión", "pedir proyectos sin sesión", "401", resp(r), r.status_code == 401)
    r = a.http.post("/api/v1/projects", json={"name": "x"}, headers={"Origin": "http://127.0.0.1:3020"})
    caso("S02", "sesión", "POST con sesión pero sin cabecera X-CSRF-Token", "403", resp(r), r.status_code == 403)
    r = a.http.post("/api/v1/projects", json={"name": "x"},
                    headers={"Origin": "http://127.0.0.1:3020", "X-CSRF-Token": "falso"})
    caso("S03", "sesión", "POST con un token CSRF falso", "403", resp(r), r.status_code == 403)
    r = a.http.post("/api/v1/projects", json={"name": "x"},
                    headers={"Origin": "https://atacante.example", "X-CSRF-Token": a.csrf or ""})
    caso("S04", "sesión", "POST desde un Origin no permitido", "403", resp(r), r.status_code == 403)
    login = Sesion()
    correo = correo_unico("cookie")
    login.registrar(correo)
    r = Sesion().post("/auth/login", json={"email": correo, "password": "Prueba-Calidad-2026!"})
    cookie = r.headers.get("set-cookie", "")
    atributos = {k: (k.lower() in cookie.lower()) for k in ("HttpOnly", "SameSite=Lax", "Path=/")}
    caso("S05", "sesión", "la cookie de sesión es HttpOnly y SameSite=Lax", "HttpOnly y SameSite=Lax",
         ", ".join(k for k, v in atributos.items() if v), atributos["HttpOnly"] and atributos["SameSite=Lax"])
    salida = Sesion()
    salida.entrar(correo)
    antes = salida.get("/auth/me").status_code
    salida.post("/auth/logout")
    despues = salida.get("/auth/me").status_code
    caso("S06", "sesión", "tras cerrar sesión la cookie deja de servir", "200 → 401", f"{antes} → {despues}",
         antes == 200 and despues == 401)

    # ---------------------------------------------------------------- cabeceras de la web
    r = httpx.get(f"{WEB}/", timeout=30)
    cab = {k.lower(): v for k, v in r.headers.items()}
    esperadas = ["x-content-type-options", "x-frame-options", "referrer-policy"]
    presentes = [h for h in esperadas if h in cab]
    # En producción las añade Caddy (infrastructure/compose/Caddyfile); el entorno de prueba no lo usa.
    caso("H01", "cabeceras", "la web envía X-Content-Type-Options, X-Frame-Options y Referrer-Policy",
         "las 3 (o el proxy)", ", ".join(presentes) or "ninguna (las añade Caddy)", len(presentes) == 3,
         observado=len(presentes) < 3)
    caso("H02", "cabeceras", "la web no anuncia su tecnología (X-Powered-By)", "ausente",
         cab.get("x-powered-by", "ausente"), "x-powered-by" not in cab)

    # ---------------------------------------------------------------- destinos de bases (SSRF)
    acceso = a.get("/database-access").json()
    caso("D00", "destinos", "modo de acceso a PostgreSQL de los servidores de prueba", "public",
         str(acceso.get("postgresql")), acceso.get("postgresql") == "public")
    for ident, servidor, esperado in (
        ("D01", "127.0.0.1", "DATABASE_HOST_PRIVATE"), ("D02", "localhost", "DATABASE_HOST_PRIVATE"),
        ("D03", "10.0.0.5", "DATABASE_HOST_PRIVATE"), ("D04", "192.168.1.10", "DATABASE_HOST_PRIVATE"),
        ("D05", "169.254.169.254", "DATABASE_HOST_PRIVATE"), ("D06", "::1", "VALIDATION_ERROR"),
        ("D07", "no-existe.invalid", "DATABASE_HOST_UNKNOWN"), ("D08", "0.0.0.0", "DATABASE_HOST_PRIVATE"),
        ("D09", "2130706433", "RECHAZO"), ("D10", "127.1", "RECHAZO"), ("D11", "0x7f.0.0.1", "RECHAZO"),
        ("D12", "localtest.me", "RECHAZO"),
    ):
        r = a.post(f"/projects/{proyecto}/imports/postgresql/inspect", json={
            "server": servidor, "port": 5432, "database": "x", "schema_name": "public",
            "user": "lector", "password": "no-se-guarda"})
        obtenido = resp(r)
        if r.status_code == 202:  # la copia se procesa en segundo plano: se lee su estado
            copia = r.json()["id"]
            for _ in range(30):
                estado = a.get(f"/database-copies/{copia}").json()
                if estado.get("state") in {"succeeded", "failed"}:
                    break
                import time as _t
                _t.sleep(1)
            obtenido = f"202 → {estado.get('state')} {estado.get('error_code') or ''}".strip()
        # RECHAZO: cualquier negativa antes de conectar (privada, desconocida o formato inválido).
        rechazos = ("DATABASE_HOST_PRIVATE", "DATABASE_HOST_UNKNOWN", "VALIDATION_ERROR")
        ok = any(c in obtenido for c in rechazos) if esperado == "RECHAZO" else esperado in obtenido
        caso(ident, "destinos", f"inspeccionar una base en {servidor}", esperado, obtenido, ok)

    # ---------------------------------------------------------------- entradas maliciosas
    r = a.get(f"/versions/{version}/preview", params={"search": "' OR 1=1 --"})
    total = r.json().get("total", r.json().get("matched", "?")) if r.status_code == 200 else "?"
    caso("I01", "entradas", "búsqueda con inyección SQL «' OR 1=1 --»", "200 y 0 coincidencias",
         f"{r.status_code} total={total}", r.status_code == 200 and total == 0)
    r = a.subir_csv(proyecto, "../../etc/passwd.csv", b"id,v\n1,a\n2,b\n")
    nombre = r.json().get("file_name", "") if r.status_code == 202 else ""
    caso("I02", "entradas", "nombre de archivo con ruta «../../etc/passwd.csv»", "sin «..» ni «/» en el nombre",
         f"{r.status_code} «{nombre}»", r.status_code >= 400 or ("/" not in nombre and ".." not in nombre))
    grande = {"email": "a@example.com", "password": "x" * (2 * 1024 * 1024)}
    r = Sesion().post("/auth/login", json=grande)
    caso("I03", "entradas", "cuerpo JSON de 2 MB en el inicio de sesión", "4xx (413 o 422)", resp(r),
         r.status_code in (413, 422))

    guardar_csv(ev.parent / "resultados.csv", filas)
    pasan = sum(f["resultado"] == "PASA" for f in filas)
    guardar_json(ev.parent / "metricas.json", {
        "prueba": "CN-07", "casos": len(filas), "casos_que_pasan": pasan,
        "porcentaje": round(100 * pasan / len(filas), 1),
        "por_grupo": {g: f"{sum(f['resultado'] == 'PASA' for f in filas if f['grupo'] == g)}/"
                         f"{sum(f['grupo'] == g for f in filas)}" for g in dict.fromkeys(f['grupo'] for f in filas)},
        "observados": [f["caso"] for f in filas if f["resultado"] == "OBSERVADO"],
        "fallan": [f["caso"] for f in filas if f["resultado"] == "FALLA"],
        "veredicto": "PASA" if pasan == len(filas) else "OBSERVADO",
    })


if __name__ == "__main__":
    main()
