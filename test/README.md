# Pruebas de DataFlow AI (`test/`)

Todas las pruebas del proyecto en un solo lugar: los **documentos** que las describen (anexos del
informe técnico), el **código** que las ejecuta y los **resultados y logs** de cada ejecución, para
que cualquiera pueda revisarlas o repetirlas.

```text
test/
├── README.md            este índice
├── documentos/          los 7 anexos de pruebas (Word y PDF)
├── unitarias/           pytest sin base de datos: clasificación, resultados y cobertura
├── integracion/         pytest con PostgreSQL, cola y worker; integ.py sobre el entorno completo
├── caja-negra/          CN-01 a CN-12 (0.47.0), CN-13 a CN-18 (0.48.2) y escenarios-0.48.2/ (anexo, Playwright)
├── caja-blanca/         CB-01 a CB-11 (0.47.0), CB-12 y CB-13 (0.48.2) y caminos-0.48.2/ (anexo, caminos de 8 funciones)
├── funcionales/         40 casos de historias de usuario (Playwright)
├── humo/                16 comprobaciones sobre el despliegue en Docker (Playwright)
├── carga/               9 escenarios de usuarios concurrentes (httpx asíncrono)
├── determinismo/        todo repetido desde cero y comparado: un comando, PASA o FALLA
├── antecedentes/        comparación con el estado del arte: mediciones, resultados y documento
├── evaluacion/          experimentos A a E de la Sección 5 del informe técnico (scripts y JSON)
├── comun/               entorno y servidores de prueba compartidos (CN/CB)
├── plan-de-pruebas.xlsx matriz de pruebas
└── requirements.txt     herramientas sólo de calidad
```

## Empezar por aquí: pruebas deterministas

[`determinismo/`](determinismo/README.md) ejecuta con un solo comando los análisis completos, las
condiciones de caja negra y los caminos de caja blanca varias veces desde cero, sin IA real ni cuentas,
y comprueba que el resultado es siempre idéntico:

```powershell
docker compose -f infrastructure/compose/compose.yaml up -d postgres
apps/api/.venv/Scripts/python.exe test/determinismo/ejecutar.py
```

## Pruebas del informe técnico (API 0.48.2)

| Prueba      | Documento (en `documentos/`)                | Código                                        | Resultados y logs                                         | Resultado                                     |
| ----------- | ------------------------------------------- | --------------------------------------------- | --------------------------------------------------------- | --------------------------------------------- |
| Unitarias   | Anexo - Documento de Pruebas Unitarias      | `unitarias/clasificar.py` + `apps/api/tests`  | `unitarias.xml`, `unitarias.txt`, `total.log`, cobertura  | 592/592; 65,0 % de sentencias                 |
| Integración | Anexo - Documento de Pruebas de Integración | `integracion/integ.py` + `apps/api/tests`     | `integracion.xml`, `integracion.log`, cobertura           | 250/250; 92,8 % con las unitarias             |
| Caja negra  | Anexo - Documento de Pruebas de Caja Negra  | `caja-negra/escenarios-0.48.2/escenarios.cjs` | `resultados.json`, `integridad.json`, `shots/`            | 57 condiciones; 1 defecto corregido en 0.48.2 |
| Caja blanca | Anexo - Documento de Pruebas de Caja Blanca | `caja-blanca/caminos-0.48.2/casos.py`         | `casos.json`, `coverage.json`, `salida_py.txt`, `graphs/` | 65/65; 100 % de las funciones                 |
| Funcionales | Anexo - Documento de Pruebas Funcionales    | `funcionales/funcional2.js`, `repetir2.cjs`   | `resultados.json`, `ejecucion2.log`, `shots/`             | 40/40                                         |
| Humo        | Anexo - Documento de Pruebas de Humo        | `humo/humo.js`                                | `resultados.json`, `ejecucion.log`, `shots/`              | 16/16 en 112,6 s                              |
| Carga       | Anexo - Documento de Pruebas de Carga       | `carga/preparar.py`, `carga/cargar.py`        | `resultados/PC-*.json`, `metricas.json`, `ejecucion.log`  | 7 pasan, 1 observado, 1 falla (de 9)          |

La **evaluación de la Sección 5** del informe técnico (experimentos A a E) está en `evaluacion/`:
`comun.py` y `expA.py` … `expE.py` miden contra una API aislada (puerto 8011, base
`dataflow_bench_048`, `DATAFLOW_AI_PROVIDER=fake`), escriben su JSON en `resultados/` (API 0.48.2;
`resultados_045/` guarda la corrida de la 0.45.0) y `build_seccion5.py` regenera las tablas y las
figuras. Los pasos están en el Anexo D del informe.

Las ejecuciones anteriores se conservan (`*_pasada1`, `*_pasada2`, `resultados-antes.json`,
`ejecucion2_falla_guion.log`) para que se vea qué falló y cómo se corrigió. Los `build_*.py` vuelven
a generar el documento de cada prueba a partir de sus resultados.

### Cómo repetirlas

Requisitos: el entorno del `README.md` raíz (Python 3.12 en `apps/api/.venv`, Node con Playwright y
Docker Desktop) y la aplicación levantada con Docker Compose (`infrastructure/compose`, web en
`http://localhost:3002`, API en `http://localhost:8000`).

- **Unitarias e integración**: `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests -q`
  (con `-p clasificar` y la variable `CLASIFICAR_OUT` para separar las que no usan base de datos);
  además `integracion/integ.py` cruza módulos sobre la aplicación en marcha.
- **Caja blanca (anexo)**: `coverage run --branch caja-blanca/caminos-0.48.2/casos.py` desde
  `apps/api`.
- **Caja negra, funcionales y humo**: `node escenarios.cjs`, `node funcional2.js` y `node humo.js`.
- **Carga**: `python carga/preparar.py` y después `python carga/cargar.py`.

Cada script crea su propia cuenta de prueba (correo `@example.com` y contraseña aleatoria) y la guarda
en un `cuenta.txt` local que no se sube al repositorio. Los scripts se escribieron en una carpeta de
trabajo: antes de repetirlos hay que ajustar las rutas absolutas que contienen (carpeta de salida y de
entradas). No se suben los archivos grandes que el propio script vuelve a crear: `grande.csv` (50 MB +
1 byte, caja negra) y `pedidos_100k.csv` (carga).

## Pruebas de calidad CN y CB (API 0.47.0)

Conjunto de pruebas de caja negra y de caja blanca sobre la versión `d903270` (API 0.47.0, rama
`develop`, igual en contenido a `main`). CN-13 a CN-18, CB-12 y CB-13 se añadieron el 22/12/2026 sobre la API 0.48.2. Cada prueba vive en su propia carpeta con todo lo necesario
para **repetirla** (scripts), **verificarla** (evidencias) y **medirla** (métricas). El plan, con la
matriz y una hoja por prueba, está en [`plan-de-pruebas.xlsx`](plan-de-pruebas.xlsx).

### Estructura

```text
test/
├── README.md                 este documento
├── plan-de-pruebas.xlsx      matriz de pruebas y una hoja por prueba
├── requirements.txt          herramientas sólo de calidad (no son dependencias de la aplicación)
├── comun/                    entorno, servidores de prueba, cliente HTTP y utilidades compartidas
├── caja-negra/CN-NN-…/       pruebas desde fuera (interfaz pública), sin mirar el código
└── caja-blanca/CB-NN-…/      pruebas con conocimiento del código
```

Cada carpeta de prueba contiene:

| Archivo                   | Contenido                                                                                                                                                            |
| ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `README.md`               | objetivo, técnica, criterios de aceptación, casos, procedimiento, resultados, hallazgos y conclusión                                                                 |
| `ejecutar.ps1`            | el único comando necesario para repetir la prueba                                                                                                                    |
| `prueba.py`, `test_*.py`… | el código de la prueba                                                                                                                                               |
| `resultados.csv`          | un renglón por caso o por cifra comparada, con lo esperado, lo obtenido y PASA/FALLA                                                                                 |
| `metricas.json`           | el resumen numérico y el veredicto                                                                                                                                   |
| `evidencias/`             | salidas completas de las herramientas, entradas generadas, respuestas de la API y `entorno.json` (fecha, commit, rama, si había cambios locales, equipo y versiones) |

**Veredictos**: **PASA** (se cumplen todos los criterios), **OBSERVADO** (la prueba se ejecutó bien
pero encontró algo que mejorar o un criterio no alcanzado) y **FALLA** (un comportamiento contradice la
especificación).

### Catálogo y resultados

### Caja negra

| ID    | Prueba                                          | Técnica                                                        | Resultado                            |
| ----- | ----------------------------------------------- | -------------------------------------------------------------- | ------------------------------------ |
| CN-01 | Límites de carga                                | Partición de equivalencia y valores límite                     | PASA (15/15)                         |
| CN-02 | Acceso y cuentas                                | Valores límite y transición de estados                         | PASA (32/32)                         |
| CN-03 | Tabla de decisión de relaciones                 | Tabla de decisión                                              | PASA (9/9)                           |
| CN-04 | E2E en navegador (Playwright)                   | Pruebas de extremo a extremo                                   | PASA (23/23)                         |
| CN-05 | Contrato OpenAPI                                | Pruebas de contrato                                            | OBSERVADO (79/80; 74/74 operaciones) |
| CN-06 | Rendimiento                                     | Carga, concurrencia y escalabilidad                            | PASA (5/5)                           |
| CN-07 | Seguridad                                       | Pruebas basadas en riesgos (OWASP)                             | OBSERVADO (30/31, 0 fallan)          |
| CN-08 | CSV regionales y codificaciones                 | Partición de equivalencia                                      | PASA (12/12)                         |
| CN-09 | Excel: selección de hoja                        | Partición y tabla de decisión                                  | PASA (10/10)                         |
| CN-10 | Métricas del Dataset contra oráculo             | Oráculo independiente                                          | PASA (52/52)                         |
| CN-11 | Integridad de descargas                         | Huellas SHA-256 e ida y vuelta                                 | PASA (13/13)                         |
| CN-12 | Estadística contra SciPy                        | Oráculo de referencia                                          | PASA (133/133)                       |
| CN-13 | Determinismo: mismo archivo, mismo resultado    | Repetición desde cero y comparación con una referencia         | PASA (4/4)                           |
| CN-14 | Relaciones entre tablas en bases públicas       | Oráculo externo (claves foráneas publicadas de cada base)      | OBSERVADO (10/12)                    |
| CN-15 | Hallazgos falsos y efectos reales               | Datos sintéticos con respuesta conocida e intervalos de Wilson | OBSERVADO (5/6)                      |
| CN-16 | Recuperación ante caídas a mitad de un análisis | Inyección de fallos (corte brusco de procesos)                 | OBSERVADO (11/14)                    |
| CN-17 | Copia de seguridad y restauración               | Ida y vuelta completa en un servidor desechable                | PASA (7/7)                           |
| CN-18 | Peticiones simultáneas e idempotencia           | Pruebas de condiciones de carrera                              | PASA (9/9)                           |

### Caja blanca

| ID    | Prueba                                           | Técnica                                              | Resultado                   |
| ----- | ------------------------------------------------ | ---------------------------------------------------- | --------------------------- |
| CB-01 | Cobertura del backend                            | Cobertura de sentencias y ramas                      | PASA (92,73 % / 81,10 %)    |
| CB-02 | Caminos básicos                                  | McCabe, V(G) y caminos independientes                | PASA (21/21, 100 %)         |
| CB-03 | MC/DC de destinos de bases                       | Cobertura de condición/decisión modificada           | PASA (28/28)                |
| CB-04 | Bucles y flujo de datos                          | Pruebas de bucles y def-uso                          | PASA (18/18)                |
| CB-05 | Análisis estático                                | ruff, mypy, eslint, tsc y complejidad                | PASA (0 incidencias)        |
| CB-06 | Reglas de arquitectura                           | Análisis de dependencias (AST)                       | PASA (17/17, 0 ciclos)      |
| CB-07 | Pruebas de mutación                              | Mutación (operadores AST propios)                    | PASA (100 % efectivo)       |
| CB-08 | Pruebas basadas en propiedades                   | Hypothesis (3 600 ejemplos)                          | PASA (12/12)                |
| CB-09 | Cobertura de códigos de error                    | Cobertura de condiciones de error                    | OBSERVADO (46,9 % / 56,6 %) |
| CB-10 | Migraciones de base de datos                     | Ida y vuelta e inmutabilidad                         | PASA                        |
| CB-11 | Seguridad estática y dependencias                | bandit, pip-audit, npm audit                         | OBSERVADO                   |
| CB-12 | Exactitud del motor de consultas                 | Oráculo independiente (fracciones exactas de Python) | PASA (36/36)                |
| CB-13 | La IA inventa cifras: verificación de sus textos | Respuestas hostiles de un proveedor de IA simulado   | OBSERVADO (27/30)           |

### Preparación (una sola vez)

Requisitos: Windows con PowerShell 7, Python 3.12, Node 24, Docker Desktop y el repositorio con
`npm install` hecho y el entorno del backend (`apps/api/.venv`) creado como indica el README raíz.

```powershell
docker compose -f infrastructure/compose/compose.yaml up -d postgres
py -3.12 -m venv test/.venv
test/.venv/Scripts/python.exe -m pip install -c apps/api/requirements.lock -e "apps/api[dev]"
test/.venv/Scripts/python.exe -m pip install -r test/requirements.txt
```

El entorno de calidad es aparte del de la aplicación: las herramientas de `requirements.txt`
(coverage, hypothesis, scipy, bandit, pip-audit, openpyxl) no se añaden a las dependencias del
proyecto. `test/.venv/` está excluido de git.

### Cómo ejecutar

**Caja blanca**: cada prueba se ejecuta sola, sin servidores (usa la base de PostgreSQL de Docker con
esquemas temporales, como la batería del proyecto):

```powershell
.\test\caja-blanca\CB-01-cobertura-backend\ejecutar.ps1
```

CB-09 usa la cobertura de CB-01 (ejecutar CB-01 antes).

**Caja negra**: primero se arrancan los servidores de prueba (API y worker en el puerto 8020 y web de
producción en el 3020, contra la base aparte `dataflow_calidad`, con IA determinista y correo a un
buzón en disco); después, cada prueba:

```powershell
. .\test\comun\servidores.ps1
Iniciar-Servidores
.\test\caja-negra\CN-01-limites-de-carga\ejecutar.ps1
Detener-Servidores
```

CN-04 levanta sus propios servidores (8001/3100, base `dataflow_e2e`) con la configuración de
Playwright del proyecto. CN-06 mide tiempos: ejecutarlo sin otra carga en el equipo.

### Decisiones del entorno de prueba

- **Límites documentados**: el `apps/api/.env` local de desarrollo rebaja los límites (5 MiB, 100 000
  filas, 45 s). `comun/entorno.ps1` fija en los servidores de prueba los valores de `.env.example`
  (50 MiB, 1 000 000 de filas, 300 s); las variables de entorno tienen prioridad sobre el `.env`.
- **Variables de la batería**: la batería del proyecto (CB-01 y las demás de caja blanca) se ejecuta
  sin `DATAFLOW_AI_PROVIDER` ni `DATAFLOW_EMAIL_PROVIDER` definidas, como en la integración continua;
  sólo los servidores de caja negra usan la IA falsa y el buzón en disco.
- **Límite de intentos**: la API admite 100 intentos de acceso (registro, inicio de sesión,
  restablecimiento) por IP cada 15 minutos, y todas las pruebas salen de 127.0.0.1. Cada
  `ejecutar.ps1` de caja negra espera, antes de empezar, a que quede margen suficiente
  (`Esperar-Intentos`, consulta de sólo lectura).
- **Sin datos reales ni dependencias nuevas**: todas las entradas se generan con semilla fija dentro de
  cada prueba; ninguna prueba modifica el código de la aplicación, borra datos o migraciones existentes,
  ni usa simulaciones dentro de la aplicación (la IA falsa es el proveedor determinista que el propio
  proyecto usa en sus pruebas).

### Hallazgos principales

1. **Códigos de error sin probar (CB-09)**: 84 de 228 códigos de error no los comprueba ni los
   provoca ninguna prueba; se concentran en los errores del proveedor de IA, de los lectores (PDF,
   Excel, bases) y en los estados «aún no está listo» de las pestañas.
2. **Cabeceras de seguridad delegadas al proxy (CN-07)**: la web sola no envía
   `X-Content-Type-Options`, `X-Frame-Options` ni `Referrer-Policy`; en producción las pone Caddy.
3. **Dependencias con avisos (CB-11)**: `opentelemetry-api` 1.45.1 y `dnspython` 2.9.0 tienen
   versiones corregidas (1.45.2 y 2.9.2); en npm, avisos sólo en dependencias de desarrollo.
4. **Variables derivadas de identificadores (CN-12)**: la investigación crea «cuartil de cliente» a
   partir de un identificador correlativo.
5. **Respuesta vacía declarada como JSON (CN-05)**: `POST /auth/password-reset` responde 202 sin
   cuerpo ni `Content-Type`, pero el contrato declara `application/json`.
6. **Codificación informada (CN-08)**: un CSV UTF-8 sin BOM se informa como `utf-8-sig`.
