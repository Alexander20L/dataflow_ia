# ADR-056 — Correcciones del análisis halladas con archivos de ejemplo

Estado: aceptado e implementado en la Fase 37 (API 0.46.0, sin migración). Documentación:
[Fase 37](../architecture/phase-37.md).

## Contexto

Se probaron los cuatro tipos de carga (CSV, Excel, PDF y archivos relacionados) con archivos de
ejemplo con efectos conocidos y la IA real. Los cuatro terminaron, pero aparecieron tres fallos:

1. **No se probó el factor más fuerte.**
   - En un archivo de personal, renunciaba el 37 % de quienes tenían satisfacción 1 o 2, frente al
     13 % del resto, y la investigación nunca lo comparó.
   - Los cuartiles se derivaban sólo de las dos primeras medidas, por orden de columna.
   - Una escala de 1 a 5 se trataba como una medida de razón, no como grupos.
   - El plan probaba como mucho 6 factores.
2. **Texto contradictorio.** Cuando la IA consideraba relevante un resultado que las reglas
   descartaban, la clase quedaba «descartada» (la IA sólo rebaja), pero se mostraba el texto de la
   IA, que decía lo contrario.
3. **Periodo equivocado con dos fechas.**
   - El eje temporal se quedaba con la última columna de fecha.
   - En la vista unida de la tienda online, la evolución y el dashboard usaban la fecha de alta del
     cliente (2022–2024) en lugar de la del pedido (2025).
4. **Falsas alarmas.** «Identificadores repetidos» aparecía en las claves que apuntan a otra tabla,
   que se repiten por diseño (id_cliente en pedidos, todas las claves en una vista unida).

## Decisión

1. **`business-comprehension-v7`**:
   - **Fecha del periodo:** con varias fechas, se recorren en el orden del archivo. La primera
     que es una línea de tiempo (regla `date-role-v1`) da el periodo; las que describen al
     registro pasan a ser atributos fechados. En una vista unida la primera es la de la tabla de
     hechos.
   - **Niveles:** una medida con 2 a 7 valores, todos enteros (una escala de 1 a 5, un conteo
     pequeño), sigue siendo medida y además es una dimensión agrupable por sus valores. No se
     divide en cuartiles.
   - **Cuartiles** de hasta 4 medidas (antes 2), sin contar los niveles.
2. **`investigation-v5`** (`exploration.explore@5`):
   - Los niveles son factores del objetivo.
   - Hasta 10 factores (antes 6) y 30 nodos por investigación (antes 20).
   - Una medida no se agrupa por sí misma.
   - Si la IA considera relevante un resultado que las reglas no, se muestra el texto de las
     reglas y un criterio que lo dice. El texto de la IA sólo se usa cuando su juicio coincide con
     la clase final o la rebaja.
3. **`dataset-inspection-v4`**: el aviso de identificadores repetidos sólo aparece cuando al menos
   el 90 % de los valores son distintos (la clave de la tabla). Con menos, la columna es una
   referencia a otra tabla y repetirse es lo normal.

Las comprensiones, investigaciones e inspecciones ya publicadas conservan su versión. Las cargas
nuevas usan las nuevas.

## Decisiones tomadas sin consulta

- **La fecha se elige en la comprensión, no en el perfil.** La propuesta inicial era una operación
  nueva `understanding.profile@5`. Se descartó al implementar, por tres razones:
  - La investigación, el dashboard y el informe leen el periodo de la comprensión, así que basta
    con corregirlo ahí.
  - `profile@5` obligaba a un catálogo nuevo y a cambiar `analytics.automatic@1`, sin efecto en
    lo que ve la persona.
  - El eje del perfil (y de la inspección) sigue siendo el de siempre: la pestaña Dataset puede
    describir otra fecha distinta de la que usa la comprensión. Es un límite conocido.
- **Umbral de 7 valores** para los niveles: cubre las escalas habituales (1–5, 1–7) y los conteos
  pequeños. Con más valores, los cuartiles agrupan mejor.
- **Umbral del 90 %** para la clave: una clave con un 10 % de repeticiones ya es un problema que
  merece aviso. Una referencia típica repite mucho más.

## Alternativas descartadas

- **Elegir los factores por su asociación con el objetivo** antes de probarlos: sesga los
  valores p. Se prueban todos los candidatos y Benjamini-Hochberg corrige por todos.
- **Convertir las escalas en ordinales** (sólo dimensión): se perdería su promedio, que el
  dashboard y la investigación usan.
- **Detectar las referencias sólo por las relaciones de la vista**: no cubre un archivo suelto
  como `pedidos.csv`.

## Consecuencias

- Investigaciones algo más largas (hasta 30 nodos), dentro del mismo plazo y presupuesto de IA.
- Con más pruebas, la corrección por comparaciones múltiples es algo más exigente.
- El aviso de identificadores repetidos desaparece en las referencias. Una clave con pocas
  repeticiones se sigue avisando.
