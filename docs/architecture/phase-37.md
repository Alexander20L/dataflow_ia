# Fase 37 — Correcciones del análisis con archivos de ejemplo

Estado: **implementada** (API 0.46.0, sin migración). Decisión:
[ADR-056](../adr/056-analysis-fixes-from-sample-files.md).

## Objetivo

Corregir lo que falló al probar los cuatro tipos de carga con archivos de efectos conocidos:

- un factor fuerte (una escala de 1 a 5) que no se probaba;
- un texto de la IA que contradecía la clase del resultado;
- el periodo tomado de la fecha equivocada;
- avisos de identificadores repetidos en claves que apuntan a otra tabla.

## Cambios

| Regla                            | Antes                                               | Ahora                                                                                               |
| -------------------------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `business-comprehension-v7`      | Periodo: la última columna de fecha                 | La primera fecha que es una línea de tiempo; las demás, atributos fechados si describen al registro |
|                                  | Cuartiles de las 2 primeras medidas                 | Hasta 4 medidas; las de 2 a 7 valores enteros (escalas, conteos) agrupan por sus valores            |
| `investigation-v5` (`explore@5`) | 6 factores, 20 nodos                                | 10 factores (escalas incluidas), 30 nodos                                                           |
|                                  | Texto de la IA aunque las reglas no le den la razón | Texto de las reglas y un criterio que lo explica                                                    |
| `dataset-inspection-v4`          | Aviso en cualquier identificador con repeticiones   | Sólo si ≥ 90 % de sus valores son distintos (la clave de la tabla)                                  |

## Implementación

- **Comprensión:**
  - `comprehension/measures.py`: `integer_levels`.
  - `comprehension/domain.py`: `level_infos`, `month_span` y `derived_variables`, que recibe
    `levels` y `limit`.
  - `bootstrap/comprehension_job.py` (`understand`, con `v7`): la fecha del periodo y los niveles.
- **Investigación:**
  - `exploration/domain.py`: `Catalog` añade los niveles a las dimensiones; `validate` rechaza
    agrupar una medida por sí misma.
  - `exploration/plan.py`: `MAX_FACTORS = 10`.
  - `exploration/contracts.py`: `max_nodes` por defecto 30, `RULES_V5` y `OPERATION_V5`.
  - `exploration/investigator.py`: la IA no deja su texto si las reglas no le dan la razón.
  - `bootstrap/exploration_job.py` y `bootstrap/services.py`: `exploration.explore@5`.
- **Inspección:** `inspection/engine.py` (`KEY_SHARE = 0.9`) y `inspection/contracts.py`.

## Pruebas

`tests/test_phase37_analysis_fixes.py`:

- **Reglas puras:**
  - niveles enteros;
  - meses vacíos del periodo;
  - cuartiles sin niveles y hasta cuatro medidas;
  - una medida no se agrupa por sí misma;
  - el texto de la IA se retira cuando las reglas no coinciden.
- **De extremo a extremo:**
  - una escala de satisfacción (la quinta medida) se prueba como factor y resulta relevante;
  - con dos fechas, el periodo es el de la primera línea de tiempo;
  - sólo la clave de la tabla avisa de repeticiones, no la referencia a clientes.

Las pruebas de fases anteriores sólo cambian la versión vigente que comprueban.

## Verificación con archivos reales de ejemplo

Se repitió la prueba de la carpeta «CSV de prueba - DataFlow AI» con la IA real (Docker, Claude
Opus). Las cinco etapas terminaron en los cuatro casos y el PDF del informe se descarga en todos.

| Carga                                     | Antes (0.45.0)                                                                                            | Después (0.46.0)                                                                                            |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Excel de personal (1 500 filas)           | La satisfacción nunca se comparaba con la renuncia                                                        | «Tasa de renuncia por satisfacción»: relevante (p < 0,001), 40,7 puntos que se mantienen con edad y salario |
| Cuatro CSV relacionados (vista de 12 787) | Periodo 2022-01 a 2024-12 (alta del cliente); avisos de repetición en id_cliente, id_pedido e id_producto | Periodo 2025-01 a 2025-12 (fecha del pedido); sin avisos de repetición                                      |
| CSV de ventas y PDF de inventario         | Correctos                                                                                                 | Igual de correctos; el descuento y la cantidad también se prueban como factores                             |

## Límites

La pestaña Dataset (inspección) sigue describiendo el eje temporal del perfil (`profile@4`, la
última fecha). Con varias fechas, puede mostrar el papel de una fecha distinta de la que usa la
comprensión para el periodo.
