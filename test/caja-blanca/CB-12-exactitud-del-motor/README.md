# CB-12 — Exactitud del motor de consultas

| Campo              | Valor                                                |
| ------------------ | ---------------------------------------------------- |
| Tipo               | Caja blanca                                          |
| Técnica            | Oráculo independiente (fracciones exactas de Python) |
| Objeto de prueba   | `exploration.engine.compute`                         |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)           |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`            |
| Resultado          | **PASA** (36/36)                                     |

## Objetivo

Comprobar que las cifras del motor son exactas.

## Procedimiento (replicar)

```powershell
.\test\caja-blanca\CB-12-exactitud-del-motor\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso     | Qué se comprueba                                                                       | Esperado           | Obtenido   | Resultado |
| -------- | -------------------------------------------------------------------------------------- | ------------------ | ---------- | --------- |
| p01-50   | ¿Cuántas ventas (filas) hay? (50 filas)                                                | 50.0               | 50         | PASA      |
| p02-50   | ¿Cuál es la suma de total? (50 filas)                                                  | 18230.32           | 18230.32   | PASA      |
| p03-50   | ¿Cuál es el promedio de total? (50 filas)                                              | 364.6064           | 364.606400 | PASA      |
| p04-50   | ¿Cuál es la mediana de total? (50 filas)                                               | 212.15             | 212.15     | PASA      |
| p05-50   | ¿Cuál es la suma de total de la región Arequipa? (50 filas)                            | 2410.61            | 2410.61    | PASA      |
| p06-50   | ¿Cuál es el promedio de total del canal Web? (50 filas)                                | 464.042            | 464.042000 | PASA      |
| p07-50   | ¿Cuántas ventas hay de la categoría Hogar? (50 filas)                                  | 8.0                | 8          | PASA      |
| p08-50   | ¿Cuántas unidades (suma de cantidad) vendió el producto con más unidades? (50 filas)   | 22.0               | 22         | PASA      |
| p09-50   | ¿Cuál es la suma de total de marzo de 2025? (50 filas)                                 | 1332.68            | 1332.68    | PASA      |
| p10-50   | ¿Cuál es la mediana de total de la categoría Hogar? (50 filas)                         | 234.195            | 234.195    | PASA      |
| p11-50   | ¿Cuál es la suma de total de la región Arequipa en el canal Tienda? (50 filas)         | 1591.13            | 1591.13    | PASA      |
| p12-50   | ¿Cuál es la suma de total dividida entre la suma de cantidad? (50 filas)               | 130.21657142857143 | 130.216571 | PASA      |
| p01-200  | ¿Cuántas ventas (filas) hay? (200 filas)                                               | 200.0              | 200        | PASA      |
| p02-200  | ¿Cuál es la suma de total? (200 filas)                                                 | 68631.27           | 68631.27   | PASA      |
| p03-200  | ¿Cuál es el promedio de total? (200 filas)                                             | 343.15635          | 343.156350 | PASA      |
| p04-200  | ¿Cuál es la mediana de total? (200 filas)                                              | 226.88             | 226.88     | PASA      |
| p05-200  | ¿Cuál es la suma de total de la región Arequipa? (200 filas)                           | 11789.71           | 11789.71   | PASA      |
| p06-200  | ¿Cuál es el promedio de total del canal Web? (200 filas)                               | 434.87728813559323 | 434.877288 | PASA      |
| p07-200  | ¿Cuántas ventas hay de la categoría Hogar? (200 filas)                                 | 50.0               | 50         | PASA      |
| p08-200  | ¿Cuántas unidades (suma de cantidad) vendió el producto con más unidades? (200 filas)  | 55.0               | 55         | PASA      |
| p09-200  | ¿Cuál es la suma de total de marzo de 2025? (200 filas)                                | 3408.46            | 3408.46    | PASA      |
| p10-200  | ¿Cuál es la mediana de total de la categoría Hogar? (200 filas)                        | 239.57             | 239.57     | PASA      |
| p11-200  | ¿Cuál es la suma de total de la región Arequipa en el canal Tienda? (200 filas)        | 4898.83            | 4898.83    | PASA      |
| p12-200  | ¿Cuál es la suma de total dividida entre la suma de cantidad? (200 filas)              | 119.77534031413613 | 119.775340 | PASA      |
| p01-1000 | ¿Cuántas ventas (filas) hay? (1000 filas)                                              | 1000.0             | 1000       | PASA      |
| p02-1000 | ¿Cuál es la suma de total? (1000 filas)                                                | 363487.44          | 363487.44  | PASA      |
| p03-1000 | ¿Cuál es el promedio de total? (1000 filas)                                            | 363.48744          | 363.487440 | PASA      |
| p04-1000 | ¿Cuál es la mediana de total? (1000 filas)                                             | 219.34             | 219.34     | PASA      |
| p05-1000 | ¿Cuál es la suma de total de la región Arequipa? (1000 filas)                          | 68499.04           | 68499.04   | PASA      |
| p06-1000 | ¿Cuál es el promedio de total del canal Web? (1000 filas)                              | 443.93308243727597 | 443.933082 | PASA      |
| p07-1000 | ¿Cuántas ventas hay de la categoría Hogar? (1000 filas)                                | 253.0              | 253        | PASA      |
| p08-1000 | ¿Cuántas unidades (suma de cantidad) vendió el producto con más unidades? (1000 filas) | 216.0              | 216        | PASA      |
| p09-1000 | ¿Cuál es la suma de total de marzo de 2025? (1000 filas)                               | 22442.69           | 22442.69   | PASA      |
| p10-1000 | ¿Cuál es la mediana de total de la categoría Hogar? (1000 filas)                       | 281.01             | 281.01     | PASA      |
| p11-1000 | ¿Cuál es la suma de total de la región Arequipa en el canal Tienda? (1000 filas)       | 38025.55           | 38025.55   | PASA      |
| p12-1000 | ¿Cuál es la suma de total dividida entre la suma de cantidad? (1000 filas)             | 128.48619300106046 | 128.486193 | PASA      |

## Hallazgos

- Ninguno.

## Conclusión

Las 36 cifras coinciden con el cálculo independiente. La prueba queda como **PASA**.
