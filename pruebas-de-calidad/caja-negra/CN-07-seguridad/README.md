# CN-07 — Seguridad desde fuera

| Campo              | Valor                                                                                                           |
| ------------------ | --------------------------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                                      |
| Técnica            | Pruebas de seguridad basadas en riesgos (OWASP Top 10: control de acceso, CSRF, SSRF, inyección, configuración) |
| Objeto de prueba   | API y web de prueba (8020/3020), con el modo público de bases activado (ADR-050)                                |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                                      |
| Versión probada    | commit `d903270`                                                                                                |
| Resultado          | **OBSERVADO** (30 pasan, 1 observado, 0 fallan)                                                                 |

## Objetivo

Comprobar, como lo haría un atacante con una cuenta propia, que no puede leer datos de otra cuenta,
falsificar peticiones, hacer que el servidor se conecte a su red interna ni romper la API con entradas
maliciosas.

## Casos y resultados

| Grupo           | Casos   | Qué se prueba                                                                                                                                                                                                                                                                               | Resultado                          |
| --------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------- |
| Aislamiento     | A01–A07 | la cuenta B pide el proyecto, la versión, la vista previa, el original y el dashboard de A, intenta archivar su proyecto y lista los suyos                                                                                                                                                  | 7/7 (404 sin revelar que existen)  |
| Sesión          | S01–S06 | sin sesión → 401; sin token CSRF → 403; token falso → 403; Origin ajeno → 403 `ORIGIN_FORBIDDEN`; cookie `HttpOnly` y `SameSite=Lax`; tras cerrar sesión la cookie no sirve                                                                                                                 | 6/6                                |
| Cabeceras       | H01–H02 | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; sin `X-Powered-By`                                                                                                                                                                                                          | 1/2 (H01 observado)                |
| Destinos (SSRF) | D00–D12 | inspeccionar bases en 127.0.0.1, localhost, 10.0.0.5, 192.168.1.10, 169.254.169.254 (metadatos de la nube), ::1, 0.0.0.0, nombre inexistente y formas de evasión: decimal `2130706433`, abreviada `127.1`, hexadecimal `0x7f.0.0.1` y `localtest.me` (DNS público que resuelve a 127.0.0.1) | 13/13 rechazados antes de conectar |
| Entradas        | I01–I03 | búsqueda `' OR 1=1 --`; nombre de archivo `../../etc/passwd.csv`; cuerpo JSON de 2 MB                                                                                                                                                                                                       | 3/3                                |

Detalle de los destinos:

| Destino         | Respuesta                                       | Destino           | Respuesta                   |
| --------------- | ----------------------------------------------- | ----------------- | --------------------------- |
| 127.0.0.1       | 422 `DATABASE_HOST_PRIVATE`                     | 0.0.0.0           | 422 `DATABASE_HOST_PRIVATE` |
| localhost       | 422 `DATABASE_HOST_PRIVATE`                     | 2130706433        | 422 `DATABASE_HOST_UNKNOWN` |
| 10.0.0.5        | 422 `DATABASE_HOST_PRIVATE`                     | 127.1             | 422 `DATABASE_HOST_UNKNOWN` |
| 192.168.1.10    | 422 `DATABASE_HOST_PRIVATE`                     | 0x7f.0.0.1        | 422 `DATABASE_HOST_UNKNOWN` |
| 169.254.169.254 | 422 `DATABASE_HOST_PRIVATE`                     | localtest.me      | 422 `DATABASE_HOST_PRIVATE` |
| ::1             | 422 `VALIDATION_ERROR` (el campo no admite `:`) | no-existe.invalid | 422 `DATABASE_HOST_UNKNOWN` |

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-07-seguridad\ejecutar.ps1
```

`comun/entorno.ps1` activa en los servidores de prueba `DATABASE_PUBLIC_ACCESS` y
`DATABASE_PUBLIC_UNISOLATED` (sin conector, sólo desarrollo) para poder probar la regla de destinos
desde fuera. Ninguna prueba llega a conectarse: todas se rechazan antes.

## Hallazgos

- **H01 (observado)**: la web por sí sola no envía `X-Content-Type-Options`, `X-Frame-Options` ni
  `Referrer-Policy`. En producción las añade Caddy (`infrastructure/compose/Caddyfile`), pero cualquier
  despliegue sin ese proxy quedaría sin ellas. Se recomienda declararlas también en `next.config`
  (`headers()`), para que no dependan del proxy.
- El nombre `../../etc/passwd.csv` se rechaza con 422 en lugar de limpiarse; es seguro.
- Las formas de evasión de IP (decimal, abreviada, hexadecimal) no se resuelven como direcciones y se
  rechazan como `DATABASE_HOST_UNKNOWN`; un nombre de DNS público que apunta a 127.0.0.1 se detecta como
  privado, porque la regla comprueba todas las direcciones resueltas.

## Conclusión

No se encontró ninguna vulnerabilidad explotable: el aislamiento entre cuentas, la protección CSRF y
de origen, la cookie de sesión, la regla anti-SSRF y el manejo de entradas maliciosas funcionan. Queda
una observación de configuración (cabeceras de seguridad delegadas al proxy).
