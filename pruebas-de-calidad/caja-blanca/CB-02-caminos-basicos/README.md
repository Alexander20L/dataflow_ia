# CB-02 — Pruebas de caminos básicos

| Campo              | Valor                                                                                                              |
| ------------------ | ------------------------------------------------------------------------------------------------------------------ |
| Tipo               | Caja blanca (dinámica)                                                                                             |
| Técnica            | Prueba del camino básico (McCabe): grafo de flujo, complejidad ciclomática V(G) y un caso por camino independiente |
| Objeto de prueba   | 4 funciones críticas del backend (ver tabla)                                                                       |
| Fecha de ejecución | 2026-12-07 (ver `evidencias/entorno.json`)                                                                         |
| Versión probada    | commit `d903270` (`develop`, igual en contenido a `main`)                                                          |
| Resultado          | **PASA** — 21/21 casos; 100 % de sentencias y de ramas en las 4 funciones                                          |

## Objetivo

Recorrer, al menos una vez, cada camino independiente de funciones de las que depende la fiabilidad
del producto: la verificación de las cifras que escribe la IA, el hash canónico que identifica cada
resultado y la detección de relaciones entre tablas.

| Función              | Archivo                          | Por qué es crítica                                                                                      | V(G) |
| -------------------- | -------------------------------- | ------------------------------------------------------------------------------------------------------- | ---- |
| `verify_explanation` | `modules/copilot/domain.py`      | Sustituye las referencias `{{evidence:id}}` por cifras del motor y retira los números que escribe la IA | 6    |
| `canonical`          | `platform/canonical.py`          | Serialización canónica de la que salen los hashes (`effect_sha256`)                                     | 6    |
| `affinity`           | `modules/ingestion/relations.py` | Decide si una columna puede apuntar a la clave de otra tabla por su nombre                              | 4    |
| `containment`        | `modules/ingestion/relations.py` | Exige que todos los valores existan en la clave antes de unir tablas                                    | 3    |

## Método

1. Se dibuja el grafo de flujo de cada función (nodo = bloque de sentencias, arista = transferencia
   de control; las salidas `return`/`raise` van a un nodo final común).
2. Se calcula V(G) por dos vías que deben coincidir: **V(G) = E − N + 2** (aristas − nodos + 2) y
   **V(G) = P + 1** (P = decisiones). El valor coincide además con el de ruff C901 (ver CB-05).
3. Se elige un conjunto de caminos independientes (cada uno añade al menos una arista nueva) y se
   diseña un caso de prueba para cada uno, con su resultado esperado calculado a mano.
4. Se ejecutan los casos con `coverage.py` en modo ramas y se comprueba que cubren el 100 % de las
   sentencias y ramas de cada función.

## 1. `verify_explanation` — V(G) = 6

```mermaid
flowchart TD
    N1[1 invalid = vacío] --> N2{2 D1: for bloque en llaves}
    N2 -->|siguiente| N3{3 D2: mal formado o id inexistente}
    N3 -->|sí| N4[4 invalid.append]
    N3 -->|no| N2
    N4 --> N2
    N2 -->|fin| N5{5 D3: hay inválidas}
    N5 -->|sí| N6[6 return vacío, 0, invalid]
    N5 -->|no| N7[7 segments, removed, position]
    N7 --> N8{8 D4: for referencia}
    N8 -->|siguiente| N9{9 D5: tipo label}
    N9 -->|sí| N10[10 añade etiqueta]
    N9 -->|no| N11[11 añade evidencia]
    N10 --> N12[12 position = fin]
    N11 --> N12
    N12 --> N8
    N8 -->|fin| N13[13 último tramo y return]
    N6 --> F((fin))
    N13 --> F
```

E = 18, N = 14 → V(G) = 18 − 14 + 2 = **6**; P = 5 (D1–D5) → V(G) = 5 + 1 = **6**.

| Camino | Recorrido                        | Caso                         | Entrada                                      | Resultado esperado                                               | Obtenido |
| ------ | -------------------------------- | ---------------------------- | -------------------------------------------- | ---------------------------------------------------------------- | -------- |
| C1     | 1-2-5-7-8-13-F                   | `C1_sin_referencias…`        | `Las ventas suben 12 % en enero`             | 1 número retirado; texto con `[cifra no verificada]` en su lugar | PASA     |
| C2     | 1-2-3-4-2-5-6-F (id inexistente) | `C2_referencia_inexistente…` | `Total {{evidence:zz}}`                      | `([], 0, ["{{evidence:zz}}"])`: se descarta                      | PASA     |
| C3     | 1-2-3-4-2-5-6-F (mal formada)    | `C3_llaves_mal_formadas…`    | `Total {{cifra: 5}}`                         | `([], 0, ["{{cifra: 5}}"])`                                      | PASA     |
| C4     | 1-2-3-2-5-7-8-9-11-12-8-13-F     | `C4_evidencia_valida…`       | `Total: {{evidence:e1}}.` (e1 = 1234.5)      | segmento `evidence` «1.234,5» con su id                          | PASA     |
| C5     | 1-2-3-2-5-7-8-9-10-12-8-13-F     | `C5_etiqueta_valida…`        | `En {{label:e2}}`                            | `En Norte, 2026-01`                                              | PASA     |
| C6     | dos vueltas en D1 y en D4        | `C6_varias_referencias…`     | `{{evidence:e1}} frente a 3 en {{label:e2}}` | cifra, número retirado y etiqueta                                | PASA     |

C2 y C3 recorren las mismas aristas por las dos condiciones de D2 (`match is None` / id ausente).

## 2. `canonical` — V(G) = 6

```mermaid
flowchart TD
    N1{1 D1: None, str o bool} -->|sí| N2{2 D2: es str}
    N1 -->|no| N5{5 D3: int seguro ±2^53−1}
    N2 -->|sí| N3[3 encode UTF-8 estricto]
    N2 -->|no| N4[4 return JSON]
    N3 --> N4
    N5 -->|sí| N6[6 return str]
    N5 -->|no| N7{7 D4: lista}
    N7 -->|sí| N8[8 return lista recursiva]
    N7 -->|no| N9{9 D5: dict con claves válidas}
    N9 -->|sí| N10[10 return dict ordenado]
    N9 -->|no| N11[11 raise ValueError]
    N4 --> F((fin))
    N6 --> F
    N8 --> F
    N10 --> F
    N11 --> F
```

E = 16, N = 12 → V(G) = **6**; P = 5 → V(G) = **6**.

| Camino | Recorrido    | Caso                                    | Entrada                             | Resultado esperado                              | Obtenido |
| ------ | ------------ | --------------------------------------- | ----------------------------------- | ----------------------------------------------- | -------- |
| C1     | 1-2-4        | `C1_none`                               | `None`                              | `null`                                          | PASA     |
| C2     | 1-2-3-4      | `C2_texto_utf8…`, `C2b_…no_codificable` | `"año"`; `"\ud800"`                 | `"año"` sin escapar; `UnicodeEncodeError`       | PASA     |
| C3     | 1-2-4 (bool) | `C3_booleano`                           | `True`                              | `true`                                          | PASA     |
| C4     | 1-5-6        | `C4_entero_seguro_y_limite`             | 2⁵³−1; 2⁵³                          | `9007199254740991`; `ValueError` (valor límite) | PASA     |
| C5     | 1-5-7-8      | `C5_lista_recursiva`                    | `[1, "a", None]`                    | `[1,"a",null]`                                  | PASA     |
| C6     | 1-5-7-9-10   | `C6_diccionario…`                       | `{"b": 1, "a": [True]}`             | `{"a":[true],"b":1}` (claves ordenadas)         | PASA     |
| C7     | 1-5-7-9-11   | `C7_tipos_no_admitidos`                 | `1.5`, `{"Clave": 1}`, `{"a b": 1}` | `ValueError`                                    | PASA     |

## 3. `affinity` — V(G) = 4

```mermaid
flowchart TD
    N1{1 D1: nombre vacío} -->|sí| N2[2 return False]
    N1 -->|no| N3{3 D2: mismo nombre que la clave}
    N3 -->|sí| N4[4 return clave no genérica]
    N3 -->|no| N5{5 D3: sin clave genérica + raíz}
    N5 -->|sí| N6[6 return False]
    N5 -->|no| N7[7 return coincide la referencia]
    N2 --> F((fin))
    N4 --> F
    N6 --> F
    N7 --> F
```

E = 10, N = 8 → V(G) = **4**; P = 3 → V(G) = **4**.

| Camino | Caso                           | Entrada (columna → clave de `clientes.csv`) | Esperado                                     | Obtenido |
| ------ | ------------------------------ | ------------------------------------------- | -------------------------------------------- | -------- |
| C1     | `C1_nombre_vacio…`             | `__` → `id`                                 | `False`                                      | PASA     |
| C2     | `C2_mismo_nombre…`             | `carrera_id` → `carrera_id`; `id` → `id`    | `True`; `False` (`id` contra `id` no cuenta) | PASA     |
| C3     | `C3_nombre_sin_clave_generica` | `comprador` → `id`                          | `False`                                      | PASA     |
| C4     | `C4_clave_generica…`           | `id_cliente` → `id`; `IdCliente` → `codigo` | `True`; `False`                              | PASA     |

## 4. `containment` — V(G) = 3

```mermaid
flowchart TD
    N1{1 D1: menos de 2 valores} -->|sí| N2[2 return motivo]
    N1 -->|no| N3{3 D2: hay valores sin pareja}
    N3 -->|sí| N4[4 return motivo con el número]
    N3 -->|no| N5[5 return None]
    N2 --> F((fin))
    N4 --> F
    N5 --> F
```

E = 7, N = 6 → V(G) = **3**; P = 2 → V(G) = **3**.

| Camino | Caso                           | Entrada (`pedidos.id_cliente` → `clientes.id`) | Esperado                               | Obtenido |
| ------ | ------------------------------ | ---------------------------------------------- | -------------------------------------- | -------- |
| C1     | `C1_menos_de_dos_valores`      | `1, 1, vacío`                                  | «tiene menos de dos valores distintos» | PASA     |
| C2     | `C2_valores_sin_pareja`        | `1, 9, 8`                                      | «2 valor(es) … no están en…»           | PASA     |
| C3     | `C3_todos_los_valores_existen` | `1, 2, 1, vacío`                               | `None` (los vacíos no cuentan)         | PASA     |

## Procedimiento (replicar)

```powershell
.\pruebas-de-calidad\caja-blanca\CB-02-caminos-basicos\ejecutar.ps1
```

## Resultados y métricas

| Función              | Caminos (V(G)) | Casos  | Sentencias    | Ramas         |
| -------------------- | -------------- | ------ | ------------- | ------------- |
| `verify_explanation` | 6              | 6      | 22/22 (100 %) | 10/10 (100 %) |
| `canonical`          | 6              | 8      | 11/11 (100 %) | 10/10 (100 %) |
| `affinity`           | 4              | 4      | 10/10 (100 %) | 6/6 (100 %)   |
| `containment`        | 3              | 3      | 8/8 (100 %)   | 4/4 (100 %)   |
| **Total**            | **19**         | **21** | **51/51**     | **30/30**     |

## Conclusión

Cada camino independiente de las cuatro funciones se recorrió con un caso cuyo resultado esperado se
calculó a mano, y todos coinciden. La cobertura de sentencias y de ramas de esas funciones es completa.

## Evidencias

| Archivo                              | Contenido                                         |
| ------------------------------------ | ------------------------------------------------- |
| `test_caminos.py`                    | Los 21 casos, cada uno con su camino en el nombre |
| `evidencias/entorno.json`            | Commit, versiones, equipo y fecha                 |
| `evidencias/pytest.txt`, `junit.xml` | Salida de la ejecución caso por caso              |
| `evidencias/coverage.json`           | Cobertura completa de la ejecución (coverage.py)  |
| `evidencias/cobertura-funciones.txt` | Cobertura de las 4 funciones                      |
| `cobertura-funciones.csv`            | Sentencias y ramas cubiertas por función          |
| `metricas.json`                      | Resumen y veredicto                               |
