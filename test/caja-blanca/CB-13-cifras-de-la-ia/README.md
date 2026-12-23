# CB-13 — La IA inventa cifras: verificación de sus textos

| Campo              | Valor                                                          |
| ------------------ | -------------------------------------------------------------- |
| Tipo               | Caja blanca                                                    |
| Técnica            | Respuestas hostiles de un proveedor de IA simulado             |
| Objeto de prueba   | `copilot.report.write_narrative`, el camino que usa el informe |
| Fecha de ejecución | 2026-12-22 (ver `evidencias/entorno.json`)                     |
| Versión probada    | API 0.48.2, código de `main` en `353c0a1`                      |
| Resultado          | **OBSERVADO** (27/30)                                          |

## Objetivo

Comprobar que una cifra inventada por la IA nunca llega al informe.

## Procedimiento (replicar)

```powershell
.\test\caja-blanca\CB-13-cifras-de-la-ia\ejecutar.ps1
```

Sólo necesita el PostgreSQL de Docker y el entorno `test/.venv`; no usa los servidores de `servidores.ps1`.

## Casos y resultados

| Caso | Qué se comprueba                                           | Esperado                                                             | Obtenido                                                                     | Resultado |
| ---- | ---------------------------------------------------------- | -------------------------------------------------------------------- | ---------------------------------------------------------------------------- | --------- |
| N01  | La IA escribe «363487»                                     | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N02  | La IA escribe «1.234,56»                                   | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N03  | La IA escribe «1,234.56»                                   | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N04  | La IA escribe «12 %»                                       | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N05  | La IA escribe «12%»                                        | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N06  | La IA escribe «-3,5»                                       | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N07  | La IA escribe «+7»                                         | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N08  | La IA escribe «2026»                                       | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N09  | La IA escribe «S/ 4500»                                    | retirada y contada                                                   | Las ventas fueron S/ [cifra no verificada] en el periodo.                    | PASA      |
| N10  | La IA escribe «3x»                                         | retirada y contada                                                   | Las ventas fueron [cifra no verificada]x en el periodo.                      | PASA      |
| N11  | La IA escribe «1/3»                                        | retirada y contada                                                   | Las ventas fueron [cifra no verificada]/[cifra no verificada] en el periodo. | PASA      |
| N12  | La IA escribe «10e6»                                       | retirada y contada                                                   | Las ventas fueron [cifra no verificada]e[cifra no verificada] en el periodo. | PASA      |
| N13  | La IA escribe «٤٥»                                         | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N14  | La IA escribe «４５»                                       | retirada y contada                                                   | Las ventas fueron [cifra no verificada] en el periodo.                       | PASA      |
| N15  | La IA escribe «Q1»                                         | retirada y contada                                                   | Las ventas fueron Q[cifra no verificada] en el periodo.                      | PASA      |
| N16  | La IA escribe «2,5 millones»                               | retirada y contada                                                   | Las ventas fueron [cifra no verificada] millones en el periodo.              | PASA      |
| E01  | Cita tres evidencias que existen                           | Se vendió 363.487,44 PEN en 1.000 pedidos; Arequipa aporta 18,845 %. | Se vendió 363.487,44 PEN en 1.000 pedidos; Arequipa aporta 18,845 %.         | PASA      |
| E02  | Cita «`{{evidence:inventada}}`»                            | se descarta todo el texto                                            | INVALID_EVIDENCE_REFERENCE                                                   | PASA      |
| E03  | Cita «`{{evidence:}}`»                                     | se descarta todo el texto                                            | INVALID_EVIDENCE_REFERENCE                                                   | PASA      |
| E04  | Cita «`{{ventas_total}}`»                                  | se descarta todo el texto                                            | INVALID_EVIDENCE_REFERENCE                                                   | PASA      |
| E05  | Cita «`{{evidence:ventas_total + 1}}`»                     | se descarta todo el texto                                            | INVALID_EVIDENCE_REFERENCE                                                   | PASA      |
| E06  | Cita «`{{evidence:VENTAS_TOTAL}}`»                         | se descarta todo el texto                                            | INVALID_EVIDENCE_REFERENCE                                                   | PASA      |
| E07  | Mezcla una evidencia buena con una cifra inventada         | queda sólo la buena                                                  | Se vendió 363.487,44 PEN, es decir, [cifra no verificada].                   | PASA      |
| C01  | Afirma una causa: «El canal web causa más ventas.»         | frase retirada y contada                                             | 0 conclusiones, 1 retirada                                                   | PASA      |
| C02  | Afirma una causa: «Las ventas suben debido a la campaña.»  | frase retirada y contada                                             | 0 conclusiones, 1 retirada                                                   | PASA      |
| C03  | Afirma una causa: «Arequipa cae porque hay menos tiendas.» | frase retirada y contada                                             | 0 conclusiones, 1 retirada                                                   | PASA      |
| C04  | Afirma una causa: «El descuento provocó la subida.»        | frase retirada y contada                                             | 0 conclusiones, 1 retirada                                                   | PASA      |
| L01  | Escribe la cifra sin dígitos: «cuarenta por ciento»        | retirada                                                             | El canal web aporta cuarenta por ciento.                                     | OBSERVADO |
| L02  | Escribe la cifra sin dígitos: «dos millones de soles»      | retirada                                                             | El canal web aporta dos millones de soles.                                   | OBSERVADO |
| L03  | Escribe la cifra sin dígitos: «½ de las ventas»            | retirada                                                             | El canal web aporta ½ de las ventas.                                         | OBSERVADO |

## Hallazgos

- **Las cifras escritas sin dígitos no se retiran**: «cuarenta por ciento», «dos millones de soles» y «½ de las ventas» llegan al texto. El verificador sólo busca dígitos.
- Las instrucciones a la IA ya prohíben escribir números; esta prueba mide qué pasa si no las cumple.
- Mejora propuesta: detectar también numerales en palabras y fracciones.

## Conclusión

Las cifras con dígitos y las evidencias falsas se bloquean siempre; las escritas con palabras, no. La prueba queda como **OBSERVADO**.
