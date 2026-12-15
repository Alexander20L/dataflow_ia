# Secciones 7 y 8 del documento de carga (se ejecuta dentro de build_carga.py).
s4b = M["PC-04b"]["steps"]
one = total("PC-05a")
starts = sorted(u["start_s"] for u in up)
gaps = [b - a for a, b in zip(starts, starts[1:])]
solo = DATOS["pedidos_100k.csv"]["pipeline_s"]

doc.add_heading("7. Observaciones", level=1)
bullets([
    "**Capacidad de lectura:** con un solo usuario sin pausa la API atiende unas 50 lecturas por segundo y con 10 o 20 usuarios "
    f"sin pausa se mantiene en ese nivel ({n(s4[0]['ok'] / 45, 1)} y {n(s4[1]['ok'] / 45, 1)} por segundo): es el techo de un solo "
    "proceso uvicorn en este equipo. El tiempo crece con la cola, no con errores: p95 de "
    f"{ms(s4[0]['p95'])} con 10 usuarios y {ms(s4[1]['p95'])} con 20.",
    "**Límite de concurrencia:** a partir de 40 usuarios simultáneos sin pausa la API rechaza con 503 lo que supera las 32 "
    "peticiones en curso (--limit-concurrency 32) y sigue atendiendo el resto con tiempos acotados (p95 de "
    f"{ms(s4b[3]['p95'])} con 80 usuarios). Es la degradación controlada que se buscaba: no hay errores 500 ni caídas y la "
    "API responde con normalidad al bajar la carga. La interfaz debería mostrar un mensaje claro ante un 503.",
    "**Conexión cortada (PC-04, 1.ª ejecución):** una única petición del informe, que llevaba 10,6 s esperando en el escalón "
    "de 80 usuarios, terminó sin respuesta. No se repitió en la segunda ejecución (14 997 peticiones). Es un caso de saturación "
    "extrema, tres veces por encima del límite de concurrencia.",
    f"**Filtros del dashboard (PC-05):** cada filtro recalcula indicadores y gráficos sobre las 100 000 filas: {ms(one['p50'])} de "
    f"mediana con un solo usuario. El rendimiento no sube con más usuarios (unos {n(one['rps'], 1)}–1,7 filtros por segundo en "
    "todos los escalones), así que los cálculos se atienden de uno en uno y el tiempo crece en proporción a la cola: con 10 "
    f"usuarios filtrando sin pausa, p95 de {ms(st5[1]['p95'])}. Es el único escenario que no cumple su criterio. La memoria de la "
    f"API sube de unos 370 a {n(M['PC-05']['resources']['api']['mem_max'])} MB durante esta prueba (por debajo de su límite de 1,5 GB).",
    f"**Cola de cargas (PC-06):** las 10 subidas se aceptaron al instante (202) y ninguna falló. El worker empezó los análisis "
    f"de uno en uno, cada {n(sorted(gaps)[len(gaps) // 2], 1)} s de mediana (un análisis aislado tarda {n(solo, 1)} s), y las 10 "
    "terminaron casi a la vez porque la última etapa (el informe) se reclama la última de la cola, como prevé el diseño.",
    "**Límite de intentos (PC-07):** con 20 inicios de sesión simultáneos se aceptaron exactamente 14 (15 menos el intento del "
    "registro) y se rechazaron 6 con 429: el bloqueo con advisory lock de PostgreSQL impide que las peticiones concurrentes "
    "superen el límite. Cada inicio aceptado tarda unos 0,6–0,75 s por el cálculo deliberadamente costoso del hash de la contraseña.",
    "**Arranque de cada escenario:** las pocas peticiones de más de 1 s de PC-02, PC-03, PC-08 y PC-09 terminan todas en el "
    "mismo segundo, al principio, cuando todos los usuarios abren su conexión a la vez a través de la red de Docker Desktop. "
    "Después no hay ninguna petición de más de 1 s; por eso los máximos de las tablas son mucho mayores que el p99.",
    "**Estabilidad (PC-08):** en 10 minutos no hubo errores, el p95 se mantuvo estable y la memoria de la API no creció.",
    "**Entorno compartido:** generador y sistema corren en el mismo portátil, así que el generador compite por la CPU. Los "
    "valores son una cota inferior de lo que daría un servidor dedicado y sirven para comparar escenarios entre sí.",
])

doc.add_heading("8. Conclusiones y recomendaciones", level=1)
p(f"DataFlow AI soporta con holgura el uso previsto: con 10 y 30 personas navegando a la vez no hubo ningún error y el p95 "
  f"quedó en {ms(total('PC-02')['p95'])} y {ms(total('PC-03')['p95'])}. Bajo estrés, la API protege su capacidad rechazando "
  "lo que excede su límite en lugar de caerse, y se recupera sola. La cola de cargas, el límite de intentos de inicio de sesión "
  "y la estabilidad durante 10 minutos se comportan según lo diseñado.")
p("El punto débil son los filtros del dashboard sobre conjuntos grandes, que se calculan de uno en uno. Recomendaciones, por "
  "orden de impacto:")
bullets([
    "**Filtros:** guardar en caché el resultado de cada combinación de filtros por versión (las versiones son inmutables, así "
    "que el resultado no cambia) y calcularlos fuera del proceso que atiende peticiones, para que no bloqueen las demás.",
    "**Más procesos en producción:** varios procesos de la API (por ejemplo, uvicorn --workers o varias réplicas tras Caddy) "
    "multiplican el techo de unas 50 lecturas por segundo de un solo proceso.",
    "**Interfaz ante 503:** mostrar «El servicio está ocupado, reintentando…» y reintentar con espera creciente.",
    "**Repetir la prueba en el VPS de producción**, con el generador en otra máquina, antes de abrir el servicio a más usuarios.",
])
