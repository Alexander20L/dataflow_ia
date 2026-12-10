# CB-11 — Seguridad estática y vulnerabilidades en dependencias

| Campo              | Valor                                                                                           |
| ------------------ | ----------------------------------------------------------------------------------------------- |
| Tipo               | Caja blanca (estática)                                                                          |
| Técnica            | Análisis estático de seguridad (SAST) y análisis de composición de software (SCA)               |
| Objeto de prueba   | `apps/api/src` (43 303 líneas), `apps/api/requirements.lock` (64 paquetes), `package-lock.json` |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                      |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                       |
| Resultado          | **OBSERVADO**: ningún riesgo alto explotable; 2 dependencias del backend por actualizar         |

## Objetivo

Encontrar patrones de código inseguro en el backend y vulnerabilidades públicas (CVE/GHSA) en las
dependencias fijadas, y clasificar cada hallazgo como riesgo real o falso positivo revisando el código.

## Herramientas

| Herramienta | Versión | Qué revisa                                                                   |
| ----------- | ------- | ---------------------------------------------------------------------------- |
| bandit      | 1.8.6   | Patrones inseguros en Python (inyección, XML, subprocess, secretos…)         |
| pip-audit   | 2.9.0   | Vulnerabilidades conocidas de los paquetes de `requirements.lock` (OSV/PyPI) |
| npm audit   | npm 11  | Vulnerabilidades conocidas de `package-lock.json` (registro de npm)          |

## Criterios de aceptación

1. Ningún hallazgo de bandit de severidad alta, y cada hallazgo medio revisado y justificado.
2. Ninguna vulnerabilidad conocida en las dependencias de producción; las que tengan corrección se
   documentan con la versión que la corrige.

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-11-seguridad-estatica-y-dependencias\ejecutar.ps1
```

pip-audit y npm audit consultan bases de datos públicas en línea: una ejecución posterior puede
encontrar vulnerabilidades publicadas después de esta fecha.

## Resultados — bandit (140 hallazgos: 0 altos, 6 medios, 134 bajos)

| Regla                         | Sev.  | N.º | Dónde                                                      | Revisión                                                                                                                                                                                                                                     | Riesgo         |
| ----------------------------- | ----- | --- | ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| B608 SQL construido con texto | Media | 3   | `postgresql_reader.py:121, 137`, `sqlserver_reader.py:308` | Los nombres de esquema, tabla y columna salen del catálogo de la base y pasan por `quote()`, que los encierra y duplica el delimitador (`"` en PostgreSQL, `]` en SQL Server); el límite es un entero. No hay datos del usuario sin escapar. | Falso positivo |
| B314 XML con `iterparse`      | Media | 2   | `xlsx_reader.py:276, 330`                                  | Python no resuelve entidades externas y la versión de expat enlazada (2.7.1) limita la expansión de entidades («billion laughs»). Además, el lector corre en el subproceso aislado con tiempo y memoria limitados.                           | Mitigado       |
| B104 escucha en 0.0.0.0       | Media | 1   | `bootstrap/connector.py:110`                               | Intencional y documentado (`noqa: S104`): el conector sólo está en la red interna de Compose, sin puertos publicados y con token obligatorio.                                                                                                | Aceptado       |
| B105 contraseña en el código  | Baja  | 1   | `identity/application.py:323`                              | Es un hash Argon2 de una contraseña aleatoria que se verifica cuando el correo no existe, para que el tiempo de respuesta no revele qué cuentas existen. Nunca se acepta como credencial.                                                    | Falso positivo |
| B404/B603 subprocess          | Baja  | 4   | `bootstrap/run.py`, `platform/isolation.py`                | Argumentos fijos (`python -P …`), sin `shell=True` ni datos del usuario en la línea de órdenes.                                                                                                                                              | Falso positivo |
| B405/B406 módulos XML         | Baja  | 2   | `xlsx_reader.py:25`, `delivery/pdf.py:11`                  | `pdf.py` sólo usa `escape` para escribir texto, no analiza XML; `xlsx_reader.py`, igual que B314.                                                                                                                                            | Mitigado       |
| B101 `assert`                 | Baja  | 127 | 30 archivos                                                | Invariantes internas; producción no usa `python -O` (ver `apps/api/Dockerfile`), así que no se eliminan.                                                                                                                                     | Aceptado       |

## Resultados — dependencias

| Ecosistema | Paquete                                                                         | Versión | Aviso                                        | Corregida en | Uso en DataFlow AI                                                                         | Riesgo                    |
| ---------- | ------------------------------------------------------------------------------- | ------- | -------------------------------------------- | ------------ | ------------------------------------------------------------------------------------------ | ------------------------- |
| PyPI       | opentelemetry-api                                                               | 1.45.1  | GHSA-mf5v-w3w3-f6cg (ReDoS en `traceparent`) | 1.45.2       | Dependencia indirecta de `anthropic` y `fastapi`; el código no configura trazas            | Bajo                      |
| PyPI       | dnspython                                                                       | 2.9.0   | GHSA-vvf4-9x63-8xvv (archivos de zona)       | 2.9.2        | Dependencia indirecta de `email-validator`; no se leen archivos de zona                    | Bajo                      |
| npm        | cross-spawn (1 crítica) y 7 paquetes de typescript-eslint/minimatch (moderadas) | —       | ver `evidencias/npm-audit.txt`               | Sí           | **Sólo herramientas de desarrollo** (eslint): `npm audit --omit=dev` da 0 vulnerabilidades | Sin impacto en producción |

## Hallazgos y recomendaciones

1. Actualizar en `apps/api/requirements.lock`: `opentelemetry-api` 1.45.2 y `dnspython` 2.9.2 (corrigen
   los dos avisos; no hay cambios de API esperados en versiones de parche).
2. Ejecutar `npm audit fix` para las dependencias de desarrollo (eslint y su cadena).
3. Opcional: añadir `# nosec` con su motivo a los falsos positivos B608 y B105 para que el análisis
   quede limpio en futuras ejecuciones.

## Conclusión

No hay vulnerabilidades explotables en el código del backend: los 6 hallazgos medios están escapados,
mitigados o son intencionales. Las dependencias de producción tienen 2 avisos de riesgo bajo con versión
corregida disponible, por eso el resultado es OBSERVADO y no PASA.

## Evidencias

| Archivo                                | Contenido                                            |
| -------------------------------------- | ---------------------------------------------------- |
| `evidencias/entorno.json`              | Commit, versiones, equipo y fecha                    |
| `evidencias/bandit.json`, `bandit.txt` | Informe completo de bandit                           |
| `evidencias/pip-audit.json`, `.txt`    | Informe completo de pip-audit                        |
| `evidencias/npm-audit.json`, `.txt`    | Informe completo de npm audit                        |
| `evidencias/npm-audit-produccion.txt`  | npm audit sólo de dependencias de producción (0)     |
| `hallazgos-bandit.csv`                 | Los 140 hallazgos (regla, severidad, archivo, línea) |
| `vulnerabilidades-dependencias.csv`    | Vulnerabilidades de dependencias por paquete         |
| `metricas.json`                        | Resumen y veredicto                                  |
