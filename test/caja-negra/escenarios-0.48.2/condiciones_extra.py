"""Precondiciones y estado final de las variables de cada escenario (pedido del asesor)."""

PRE = {
    "E1": ["No hay sesión abierta y se está en la pantalla «Crea tu cuenta» (/register).",
           "El registro de cuentas está habilitado (DATAFLOW_REGISTRATION_ENABLED=true).",
           "El correo de las condiciones 1 a 4 y 6 no existe en identity_users; el de la condición 5 sí existe."],
    "E2": ["Existe la cuenta del escenario 1 con el correo sin verificar (identity_email_verifications.verified_at vacío y attempts = 0).",
           "Existe además una cuenta con el correo verificado para las condiciones 9 a 12.",
           "Para las condiciones 8 a 11 no hay sesión abierta."],
    "E3": ["No hay sesión abierta y se está en «¿Olvidaste tu contraseña?».",
           "Existe una cuenta verificada con contraseña conocida y el envío de correo (SMTP) está configurado."],
    "E4": ["Hay una sesión abierta con una cuenta verificada y se está en «Nuevo análisis».",
           "Los archivos válidos son los de la carpeta «CSV de prueba - DataFlow AI»; los inválidos (.txt, .xls, vacío y de 50 MB + 1 byte) se prepararon para la prueba."],
    "E5": ["Hay una sesión abierta con una cuenta verificada y se eligió «Cargar varios archivos relacionados».",
           "Los cuatro CSV de la tienda online comparten claves (cliente, producto, pedido)."],
    "E6": ["Hay una sesión abierta y el proyecto «Banco de aciertos - Confusión» (800 registros) ya está procesado.",
           "La columna «region» no tiene correcciones previas en el diccionario."],
    "E7": ["Hay una sesión abierta y el proyecto «Banco de aciertos - Serie con un cambio brusco» (1.462 registros, 24 meses) tiene su dashboard publicado.",
           "No hay filtros aplicados al empezar."],
    "E8": ["Hay una sesión abierta y el proyecto tiene el informe generado y hallazgos de la investigación."],
    "E9": ["Hay una sesión abierta y la cuenta tiene al menos un proyecto en borrador y uno archivado."],
    "E10": ["Hay una sesión abierta con una cuenta de prueba; la API está disponible y el worker en marcha.",
            "Se usan los mismos archivos del escenario 4 y se calcula su huella SHA-256 antes de subirlos."],
}

FIN = {
    "E1": "Condiciones 1 a 5: identity_users no cambia (no se crea ninguna cuenta). Condición 6: se crea una fila en identity_users (correo, nombre y password_hash con Argon2), una sesión en identity_sessions y un código pendiente en identity_email_verifications (attempts = 0, verified_at vacío); la web pasa a «Verifica tu correo».",
    "E2": "Tras los códigos incorrectos, identity_email_verifications.attempts llega a 5 y el código queda agotado; verified_at sigue vacío y las rutas de datos siguen respondiendo 403 EMAIL_NOT_VERIFIED. Las condiciones 8 a 10 no crean sesión. La 11 crea una sesión válida en identity_sessions y la 12 la invalida y borra la cookie; la dirección vuelve a /login.",
    "E3": "Con un correo sin cuenta no se crea ningún código (la respuesta es la misma para no revelar si existe). Con la cuenta existente queda un código en identity_password_resets; la contraseña de 10 caracteres y el código incorrecto no cambian password_hash.",
    "E4": "Los archivos rechazados no crean proyecto, dataset ni ejecución. Los válidos quedan aceptados en el formulario con el nombre de proyecto sugerido; el nombre de 2 caracteres no se envía. La base de datos no cambia en este escenario (la carga completa se prueba en el escenario 10 y en las pruebas funcionales).",
    "E5": "«Ver esquema» no guarda nada: muestra las tablas, sus relaciones y las vistas calculadas al momento. Las selecciones inválidas (1, 6 archivos o un PDF) no se envían. No se crean proyectos ni versiones.",
    "E6": "La búsqueda sólo lee registros (/preview) y no cambia nada. El diálogo de corrección se abrió sin guardar, por lo que column_annotations no cambia y no se encola ningún recálculo.",
    "E7": "Los filtros se calculan al momento y no se guardan: dashboard_customizations y el dashboard automático no cambian. El periodo invertido no se aplica; el filtro válido muestra el subconjunto con su número de registros.",
    "E8": "Sólo se consultó el informe, la revisión y el historial: finding_feedback y las versiones del informe no cambian.",
    "E9": "La búsqueda y el filtro no cambian nada. El nombre de 2 caracteres no se envía, así que projects.revision no aumenta. El proyecto archivado conserva status = archivado y su edición queda desactivada.",
}
