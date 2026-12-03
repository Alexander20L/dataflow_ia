# ADR-057 — Banco de aciertos del analista

Estado: aceptado e implementado en la Fase 38 (API 0.47.0, sin migración). Documentación:
[Fase 38](../architecture/phase-38.md).

## Contexto

Las pruebas de cada fase comprueban su propia regla por separado. Nada medía, de punta a punta, si
el analista automático encuentra lo que hay en un archivo y si se calla cuando no hay nada. En la
Fase 37 eso se notó: con todas las pruebas en verde, el factor más fuerte de un archivo de personal
no se probaba.

## Decisión

1. **Doce casos sintéticos con efectos conocidos** (`apps/api/tests/analyst_benchmark.py`), cada uno
   generado con una semilla fija:

   | Caso                       | Lo sembrado                                       |
   | -------------------------- | ------------------------------------------------- |
   | Factor categórico fuerte   | Un área con 40 % de renuncias frente a 10 %       |
   | Escala de 1 a 5            | Satisfacción 1–2: 45 % de renuncias frente a 6 %  |
   | Factor numérico continuo   | La renuncia baja con el salario                   |
   | Ningún efecto              | Todo independiente del objetivo                   |
   | Grupos pequeños            | 80 oficinas de 6 ventas, sin efecto               |
   | Confusión                  | La región sólo refleja el producto                |
   | Serie con un cambio brusco | +50 % en el último trimestre                      |
   | Atípicos sembrados         | 5 importes extremos en filas conocidas            |
   | Dos fechas                 | Pedido en 2025, alta del cliente en 2020–2024     |
   | Clave y referencia         | Clave con 3 repetidos; referencias que se repiten |
   | Columna calculada          | total = cantidad × precio                         |
   | Datos personales           | Nombre, correo y teléfono; 10 % «sin dato»        |

2. **Dos clases de comprobación.** Un **efecto** debe encontrarse; una **ausencia** no debe
   afirmarse (si se afirma, es una falsa alarma). El marcador da los efectos encontrados sobre el
   total y las falsas alarmas sobre las ausencias.
3. **Las comprobaciones leen sólo lo que publica la API** (inspección, comprensión e
   investigación). Así sirven en dos sitios:
   - `tests/test_analyst_benchmark.py`: sin IA, en la batería normal. Deciden las reglas
     deterministas; cualquier comprobación que falle hace fallar la batería.
   - `scripts/analyst_benchmark.py`: con la IA real contra una API en marcha. Escribe un informe
     en Markdown y JSON con el marcador, el tiempo y el coste de cada caso. Se ejecuta a mano.
4. **No se rebaja una expectativa para que pase.** Si el sistema falla, se corrige con una regla
   versionada o se documenta como límite. Un caso sólo se cambia si el caso estaba mal planteado, y
   se explica aquí.

## Fallos hallados y corregidos

La primera pasada sin IA dio 28 de 35 comprobaciones: tres fallos eran del propio banco y dos del
sistema. La primera pasada con la IA real encontró un tercer fallo del sistema que sin IA no se
ve.

**Del sistema:**

1. **Una comparación de periodos con más de un año de datos nunca era relevante.**
   - La comparación usa por diseño sólo los registros de los últimos 3 meses y de los 3
     anteriores.
   - La regla de calidad la rebajaba porque «se consideraron menos de la mitad de los registros», y
     añadía la limitación falsa «se excluyeron N registros sin valor».
   - Con un salto del 50 % en el último trimestre, la comparación quedaba como «secundaria».
   - **Corrección (`investigation-v6`, `exploration.explore@6`):** la calidad de una comparación de
     periodos se mide sobre sus dos ventanas. Las demás consultas no cambian.
2. **«devuelto» no se reconocía como resultado.**
   - Sin la IA (o si su propuesta no es válida), el objetivo por reglas busca una columna de dos
     valores con nombre de resultado. La lista no tenía devoluciones ni reembolsos, así que el
     objetivo pasaba a ser el importe y el caso de confusión no se analizaba.
   - **Corrección (`business-comprehension-v8`):** se añaden «devuelto», «devuelta»,
     «devolución», «devolvió», «reembolso», «reembolsado» y «reembolsada».
   - Con el objetivo correcto, el control ya funcionaba sin IA: el efecto de la región queda
     «explicado» por el producto y no aparece como relevante.
3. **Con la IA, la comprobación que descubre la confusión no se calculaba.**
   - La IA propuso al principio «región × producto», pero esa propuesta dependía de otra suya
     rechazada por repetida, así que no se calculó.
   - Su clave quedó igualmente como «ya explorada». Cuando la región resultó relevante, la regla
     quiso abrir esa comprobación y la descartó por repetida, y la propuesta de la IA en el segundo
     nivel también.
   - Resultado: la región quedaba como factor relevante, cuando sólo reflejaba el producto.
   - **Corrección (`investigation-v6`):** sólo cuentan como exploradas las preguntas calculadas o
     pendientes. Una propuesta rechazada antes de calcular ya no bloquea la misma pregunta.

**Del banco (casos mal planteados, corregidos):**

- **Atípicos:** la inspección numera las filas desde 1 y el caso las comparaba desde 0.
- **Datos personales:** el caso usaba 48 combinaciones de nombre y apellido para 300 clientes. Un
  nombre que se repite tanto es una dimensión del negocio, no un dato personal (regla de la Fase
  23). Ahora cada cliente tiene nombre y dos apellidos, casi todos distintos, como en un archivo
  real.
- **Cambio brusco:** el salto estaba 6 meses antes del final. La comparación de periodos mide los
  últimos 3 meses frente a los 3 anteriores, así que las dos ventanas caían después del salto.
  Ahora el salto está en el último trimestre, que es lo que la comparación promete medir. El caso
  anterior queda como límite.

## Decisiones tomadas sin consulta

- **Versión de la API 0.47.0** (la propuesta decía 0.46.0): las dos versiones de reglas nuevas
  amplían los valores posibles de `rules_version` y `operation` en el contrato.
- **Las comprensiones e investigaciones ya publicadas conservan su versión.** Las dos correcciones
  de la investigación sólo se aplican a las ejecuciones `explore@6` (en el código, `version` del
  `Investigator`): una ejecución `explore@5` que se reanude se comporta como antes.
- **Las comprobaciones del script con IA son las mismas que sin IA.** Así se ve si la IA mejora o
  empeora lo que deciden las reglas.

## Límites conocidos

- **Un cambio de nivel a mitad de la serie no se localiza.** Se ve como una evolución de principio
  a fin («la serie cambia un 50 %»), no como un salto en un mes concreto. Detectar puntos de cambio
  sería una operación nueva.
- **El banco usa datos sintéticos limpios.** Mide si las reglas hacen lo que prometen, no la calidad
  frente a archivos reales con todos sus defectos.
- **Un solo tamaño de muestra por caso** (300 a 1 462 filas). No mide cómo cambia la potencia de
  las pruebas con archivos pequeños.

## Alternativas descartadas

- **Usar archivos reales** con efectos «conocidos»: no se sabe con certeza qué contienen, y
  publicarlos en el repositorio expondría datos.
- **Puntuar con la IA** la calidad de los textos: no es reproducible. El banco mide hechos
  verificables (qué se encontró y qué no).
