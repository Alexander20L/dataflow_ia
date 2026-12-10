# CN-10 — Métricas de la pestaña Dataset contra un oráculo independiente

| Campo              | Valor                                                                                       |
| ------------------ | ------------------------------------------------------------------------------------------- |
| Tipo               | Caja negra                                                                                  |
| Técnica            | Prueba con oráculo: se recalculan las cifras con una implementación independiente           |
| Objeto de prueba   | Inspección del conjunto de datos: `GET /versions/{id}/inspection` (`dataset-inspection-v4`) |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                  |
| Versión probada    | commit `d903270`                                                                            |
| Resultado          | **PASA** (52/52 cifras coinciden)                                                           |

## Objetivo

Comprobar que cada cifra que la pestaña Dataset muestra a la persona (conteos, nulos, repetidos,
estadísticos, histogramas, frecuencias y fechas) es exacta, comparándola con un cálculo hecho fuera
del sistema sobre el mismo archivo.

## Datos y oráculo

- **Archivo**: CSV generado con semilla fija (`20261207`): 2 000 pedidos más 25 filas repetidas
  (2 025 filas), con un importe decimal (lognormal), unidades enteras de 1 a 60, cinco regiones con
  pesos distintos y una fecha de 2025; con nulos al azar en cada columna (4 %, 2 %, 3 % y 1 %). Se
  guarda en `evidencias/entradas/ventas-semilla.csv`.
- **Oráculo**: sólo la biblioteca estándar de Python (`statistics`, `math`, `collections`), sin Polars
  ni el código del proyecto. Sigue los métodos que la propia respuesta declara: desviación estándar
  muestral (n − 1), cuartiles por interpolación lineal (`statistics.quantiles(…, method="inclusive")`),
  histograma de igual ancho con k = ⌈log₂ n + 1⌉ (máximo 20) y atípicos de Tukey (1,5 × RIC).
- **Tolerancia**: media unidad del último decimal publicado (la API redondea al mostrar, nunca el
  cálculo: ADR-042).

## Procedimiento (replicar)

```powershell
. .\pruebas-de-calidad\comun\servidores.ps1; Iniciar-Servidores
.\pruebas-de-calidad\caja-negra\CN-10-metricas-del-dataset-vs-oraculo\ejecutar.ps1
```

La respuesta completa de la API queda en `evidencias/inspeccion.json` y cada comparación (publicado,
oráculo, diferencia) en `resultados.csv`.

## Resultados

| Grupo de cifras                                                  | Comparadas | Coinciden | Ejemplo (API = oráculo)                                      |
| ---------------------------------------------------------------- | ---------- | --------- | ------------------------------------------------------------ |
| Resumen (filas, celdas, vacías, completitud, repetidas)          | 6          | 6         | 216 celdas vacías; 25 filas repetidas; 97,87 %               |
| Nulos y distintos por columna                                    | 10         | 10        | importe: 74 nulos, 1 763 distintos                           |
| Medida decimal `importe` (8 estadísticos, histograma y atípicos) | 11         | 11        | media 63,268047; desv. 40,088133; 12 intervalos; 68 atípicos |
| Medida entera `unidades` (ídem)                                  | 11         | 11        | mediana 31; Q3 46; 0 atípicos                                |
| Categoría `region` (recuentos, %, orden)                         | 11         | 11        | Norte 667 (32,94 %)                                          |
| Fecha (mínimo, máximo, días)                                     | 3          | 3         | 2025-01-01 a 2025-12-31, 364 días                            |
| **Total**                                                        | **52**     | **52**    |                                                              |

## Hallazgos

- Los porcentajes de cada categoría se calculan sobre **todas** las filas (incluidas las que no tienen
  valor): Norte = 667 / 2 025 = 32,94 %, no 667 / 1 940. Es coherente en toda la respuesta, pero
  conviene que la interfaz lo diga para que la suma de las categorías (menos del 100 %) no extrañe.
- Las 25 filas repetidas (copias exactas, identificador incluido) se cuentan como repetidas y no
  cambian ningún otro conteo: el original no se altera.

## Conclusión

Las 52 cifras de la pestaña Dataset coinciden con el oráculo independiente dentro de la precisión
publicada. La prueba **pasa**.
