# Pruebas deterministas

Demuestran que DataFlow AI da **siempre el mismo resultado con los mismos datos**. Un solo comando
ejecuta todo varias veces desde cero, compara las ejecuciones entre sí y con una referencia guardada
en el repositorio, y termina con `PASA` o `FALLA`.

## Cómo ejecutarlas

Requisitos: Python 3.12 con el entorno de `apps/api/.venv` (ver el `README.md` raíz) y Docker.

```powershell
docker compose -f infrastructure/compose/compose.yaml up -d postgres

# Análisis completos, caja negra y caja blanca, dos veces (unos 5 minutos)
apps/api/.venv/Scripts/python.exe test/determinismo/ejecutar.py

# Lo anterior más la batería completa de pytest y las pruebas de navegador, dos veces (una hora)
npm install
npx playwright install chromium
npm run build
apps/api/.venv/Scripts/python.exe apps/api/scripts/prepare_e2e_db.py
apps/api/.venv/Scripts/python.exe test/determinismo/ejecutar.py --todo
```

No hace falta clave de IA, ni cuenta, ni conexión a servicios externos. Con `--pasadas 3` se repite
más veces. En Linux y macOS el intérprete está en `apps/api/.venv/bin/python`.

## Qué se comprueba

| Parte                    | Qué hace                                                                                            | Cuántos     |
| ------------------------ | --------------------------------------------------------------------------------------------------- | ----------- |
| Análisis sin IA          | 12 archivos con efectos sembrados (semilla fija): carga → inspección → … → informe y PDF            | 12 análisis |
| Comprobaciones           | Se encuentra cada efecto sembrado y no hay falsas alarmas donde no hay efecto                       | 21 + 14     |
| Análisis con IA simulada | CSV, Excel y PDF del anexo de caja negra y dos casos más, con el recorrido completo de la IA        | 5 análisis  |
| Caja negra               | Condiciones del anexo por la API pública: esperado frente a obtenido, texto por texto               | 54 casos    |
| Caja blanca              | Caminos independientes del anexo (la parte en Python)                                               | 59 casos    |
| Batería (`--todo`)       | Todas las pruebas de `apps/api/tests`, resultado por resultado (se omite la que llama a la IA real) | 842         |
| Navegador (`--todo`)     | Pruebas de extremo a extremo con Playwright                                                         | 23          |

La prueba sólo pasa si **todos** los casos pasan, **todas** las pasadas son idénticas y además
coinciden con `referencia/`.

**Última ejecución completa** (22/12/2026, Windows 11, Python 3.12, API 0.48.2): `PASA`, 0 diferencias
y 0 fallos en dos pasadas. El detalle está en [`evidencias/resumen.json`](evidencias/resumen.json) y
[`evidencias/ejecucion.log`](evidencias/ejecucion.log).

## Por qué es determinista

- **Todo se crea de cero** en cada pasada: base de datos, almacén de archivos, buzón de correo, API y
  worker. No se usa ni se toca la base de desarrollo.
- **La configuración es explícita**: se ignoran las variables `DATAFLOW_*` y el `.env` del equipo.
- **Los datos son fijos**: están en `datos/` o los genera `apps/api/tests/analyst_benchmark.py` con
  semilla fija.
- **Nunca se llama a la IA real.** Sin IA (`disabled`) deciden las reglas y la estadística; la IA
  simulada (`fake`) da respuestas fijas y sirve para probar el recorrido, no para medir su criterio.

## Qué no se compara

Lo que cambia por diseño en cada ejecución se sustituye por una etiqueta (`normalizar.py`):
identificadores aleatorios y las huellas calculadas con ellos, la fecha y hora de la ejecución, las
duraciones y el tiempo que le quedaba al trabajo. Las etiquetas van por orden de aparición, así que
una referencia que apunte a otro elemento **sí** se detecta. Cifras, textos, clases y orden se
comparan carácter por carácter. Del PDF se comparan sus palabras y cifras, no sus saltos de línea.

`prueba_del_detector.py` comprueba la propia comparación: altera un análisis guardado (una cifra, una
clase, el orden, una referencia…) y verifica que cada cambio se detecta.

## Límites

- La respuesta de la **IA real** (Claude) no es determinista y queda fuera: puede proponer o redactar
  distinto en cada ejecución. Lo que sí garantiza el sistema es que las cifras las calcula el motor.
- Las pruebas de caja negra, funcionales y de humo de los anexos se ejecutaron con la IA real y con
  proyectos de la base local; aquí se repiten las condiciones de caja negra que responde el sistema.
  Los avisos que muestra el navegador antes de enviar los cubren las pruebas de extremo a extremo.
- Las pruebas de carga miden tiempos, que dependen del equipo: no pueden ser deterministas.
- La referencia se generó en Windows con las versiones de `apps/api/requirements.lock`.

## Archivos

```text
ejecutar.py              ejecuta, compara y da el veredicto
entorno.py               servidor aislado y cliente HTTP
analisis.py              análisis completos de punta a punta
caja_negra.py            condiciones del anexo de caja negra
normalizar.py            qué se neutraliza y cómo se compara
prueba_del_detector.py   prueba de la propia comparación
datos/                   archivos de entrada fijos
referencia/              resultados esperados
evidencias/              última ejecución: resumen, casos y log
```

Tras un cambio **querido** del análisis, `--actualizar-referencia` guarda la nueva referencia; la
diferencia queda a la vista en el pull request. No debe usarse para que una prueba pase.
