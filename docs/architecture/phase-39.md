# Fase 39 — Correcciones del plan de pruebas de la web

Estado: **implementada** (API 0.48.0, sin migración). Decisión:
[ADR-058](../adr/058-test-plan-fixes.md).

## Origen

El plan de pruebas del 10/12/2026 (30 casos, plantilla del curso) dio 19 PASE y 11 OBSERVADO.
Esta fase corrige los observados que eran defectos.

| Caso | Observado                                                   | Corrección                                               |
| ---- | ----------------------------------------------------------- | -------------------------------------------------------- |
| 4.4  | «Ver los registros» con filtros abría la tabla entera       | `POST /versions/{id}/dashboard/records` y diálogo propio |
| 5.4  | Lista de proyectos con «Sin dataset» y sin registros        | `latest_version` en `ProjectResponse`                    |
| 2.5  | Diálogos pegados a la esquina superior izquierda            | `.dialog { margin: auto }`                               |
| 5.1  | «Estacionalidad» relevante con dos años y un salto de nivel | `automatic-report-v3`: relevante sólo con 36 meses       |
| 5    | Escalas y dimensiones en inglés en el informe               | Etiquetas en español                                     |
| 4    | Clase y decisión que no coincidían; preguntas iguales       | `relabel` y preguntas con la agregación                  |
| 4.1  | «48.8 %» en los textos; «Motivo retirado…» visible          | Coma decimal; el motivo con cifras propias se omite      |
| 4    | «de el %»                                                   | «del %» en la web                                        |
| 3.1  | «1 registros contienen»                                     | Singular y plural                                        |
| 4.2  | «1 llamadas»; sin acceso al plan anterior durante la cola   | Plural; botón a las investigaciones anteriores           |
| 4.4  | Casillas del filtro sin nombre; KPI «—» sin explicación     | `aria-label`; texto bajo el indicador sin valor          |
| 5.1  | «Aprobar» y «Rechazar» sin decir de qué hallazgo            | `aria-label` con el título                               |
| 1.5  | La URL seguía en `/settings` al cerrar sesión               | `router.replace("/login")` tras cerrar sesión            |

No se corrige el caso 2.4 (CSV vacío): el aviso existe; el script de la prueba no lo capturó.

## Implementación

- **API:**
  - `bootstrap/dashboard_job.py` (`DashboardAccess.records`): `subset` de la exploración y
    `PolarsPreview` de la ingesta.
  - `modules/delivery/presentation.py` (ruta) y `contracts.py` (`DashboardRecordsRequest`).
  - `bootstrap/project_data.py` (`ProjectData.latest`) y `modules/projects/presentation.py`
    (`LatestVersionResponse`).
  - `modules/exploration/plan.py` (`es`, `measure_words`, `relabel`), `investigator.py` y
    `bootstrap/exploration_job.py`.
  - `modules/delivery/report.py` (`insight_class`, `SCALE_LABELS`, `DIMENSION_LABELS`,
    `RULES = automatic-report-v3`).
- **Web:**
  - `features/dashboard/filtered-records.tsx` (diálogo) y `api.ts` (`useDashboardRecords`);
  - `features/projects/api.ts`;
  - `app/globals.css` (`.dialog`);
  - `features/identity/auth-provider.tsx`, `features/dataset/records.tsx`,
    `features/investigation/humanize.ts` e `investigation-tab.tsx`,
    `features/report/report-tab.tsx`.

## Pruebas

- `tests/test_phase39_test_plan_fixes.py`:
  - coma decimal, preguntas con la agregación y decisión reescrita;
  - estacionalidad con 24, 35 y 36 meses;
  - registros de una cifra filtrada por la API (con y sin filtros, filtro inválido);
  - lista de proyectos con la última versión.
- E2E:
  - `dashboard.spec.ts`: los registros filtrados y el diálogo centrado;
  - `csv.spec.ts`: la lista con «ventas_v2.csv · 2 versiones»;
  - `projects.spec.ts`: `/login` tras cerrar sesión;
  - `dataset.spec.ts`: «1 registro contiene».
- Las pruebas anteriores sólo cambian la versión del informe y un texto con coma decimal.

## Fase 39.1 — Detalles de la segunda ejecución (API 0.48.1)

La segunda ejecución del plan con la 0.48.0 dio 28 PASE y 2 OBSERVADO menores, que se corrigen:

- **Cuartiles con coma decimal.** `quartile_bands` (motor de la exploración) nombra los grupos
  como «Q2 (94,75 a 158)». El corte de cada cuartil no cambia; sólo el nombre del grupo.
- **Número de fila original en los registros filtrados.** `numbered` añade el número de fila
  del archivo antes de filtrar; la columna interna no se muestra.
- **Tarjetas de cifras con filtros.** Con filtros, el resultado recalculado tiene otras
  evidencias: la tarjeta busca la cifra equivalente (misma fila y misma etiqueta). Si no
  existe, explica por qué en lugar de mostrar sólo «—».

Pruebas: `tests/test_phase39_test_plan_fixes.py` (cuartiles con coma; números de fila
originales y sin columnas internas).

## Fase 39.2 — Defectos hallados en la prueba de caja negra (API 0.48.2)

El documento de pruebas de caja negra (anexo de la tesis, 10 escenarios) encontró dos defectos en
el acceso:

- **Inicio de sesión de una cuenta sin verificar.** `POST /auth/login` respondía
  `email_verified: true` (sólo el registro marcaba la sesión como pendiente), mientras `/auth/me`
  y el resto de rutas la trataban como no verificada (403 `EMAIL_NOT_VERIFIED`). La web mostraba
  la aplicación con errores de carga en lugar de pedir el código. Ahora el inicio de sesión aplica
  la misma regla que la sesión (`IdentityService.unverified`): una cuenta con verificación
  pendiente sigue sin verificar. Los datos nunca quedaron expuestos.
- **«Te quedan 1 intentos».** Ahora «Te queda 1 intento.» (`attempts_left`).

Pruebas: `tests/test_phase39_2_login_verification.py`.
