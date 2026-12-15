"""Validador mínimo de JSON Schema 2020-12 para el subconjunto que usa contracts/openapi/dataflow.json.

Se escribe aquí para no añadir una dependencia (jsonschema) sólo por esta prueba. Cubre las palabras
clave presentes en el contrato (contadas al preparar CN-05): $ref, type (también en lista), anyOf,
properties, required, additionalProperties (booleano o esquema), items, prefixItems, minItems,
maxItems, enum, const, minLength, maxLength, pattern, minimum, maximum, propertyNames y format
(date-time, uuid y date; el resto se acepta). Las anotaciones (title, description, default,
writeOnly) no validan. Devuelve la lista de errores con la ruta JSON de cada uno.
"""

import re
import uuid
from datetime import date, datetime
from typing import Any

TIPOS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _formato(valor: str, formato: str) -> bool:
    try:
        if formato == "date-time":
            datetime.fromisoformat(valor.replace("Z", "+00:00"))
        elif formato == "date":
            date.fromisoformat(valor)
        elif formato == "uuid":
            uuid.UUID(valor)
    except ValueError:
        return False
    return True


class Validador:
    def __init__(self, contrato: dict[str, Any]) -> None:
        self.esquemas = contrato["components"]["schemas"]

    def resolver(self, esquema: dict[str, Any]) -> dict[str, Any]:
        while "$ref" in esquema:
            esquema = self.esquemas[esquema["$ref"].split("/")[-1]]
        return esquema

    def validar(self, valor: Any, esquema: dict[str, Any], ruta: str = "$") -> list[str]:
        esquema = self.resolver(esquema)
        errores: list[str] = []
        if "anyOf" in esquema:
            if not any(not self.validar(valor, alt, ruta) for alt in esquema["anyOf"]):
                opciones = [self.validar(valor, alt, ruta) for alt in esquema["anyOf"]]
                errores.append(f"{ruta}: no cumple ninguna alternativa de anyOf ({min(opciones, key=len)[:2]})")
            return errores
        tipo = esquema.get("type")
        if tipo is not None:
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if not any(TIPOS[t](valor) for t in tipos):
                return [f"{ruta}: se esperaba {tipo}, llegó {type(valor).__name__}"]
        if "const" in esquema and valor != esquema["const"]:
            errores.append(f"{ruta}: se esperaba la constante {esquema['const']!r}")
        if "enum" in esquema and valor not in esquema["enum"]:
            errores.append(f"{ruta}: {valor!r} no está en {esquema['enum']}")
        if isinstance(valor, str):
            if len(valor) < esquema.get("minLength", 0):
                errores.append(f"{ruta}: longitud {len(valor)} < minLength")
            if "maxLength" in esquema and len(valor) > esquema["maxLength"]:
                errores.append(f"{ruta}: longitud {len(valor)} > maxLength")
            if "pattern" in esquema and not re.search(esquema["pattern"], valor):
                errores.append(f"{ruta}: no cumple el patrón {esquema['pattern']}")
            if "format" in esquema and not _formato(valor, esquema["format"]):
                errores.append(f"{ruta}: formato {esquema['format']} inválido ({valor[:30]!r})")
        if TIPOS["number"](valor):
            if "minimum" in esquema and valor < esquema["minimum"]:
                errores.append(f"{ruta}: {valor} < minimum {esquema['minimum']}")
            if "maximum" in esquema and valor > esquema["maximum"]:
                errores.append(f"{ruta}: {valor} > maximum {esquema['maximum']}")
        if isinstance(valor, list):
            if len(valor) < esquema.get("minItems", 0):
                errores.append(f"{ruta}: {len(valor)} elementos < minItems")
            if "maxItems" in esquema and len(valor) > esquema["maxItems"]:
                errores.append(f"{ruta}: {len(valor)} elementos > maxItems")
            prefijo = esquema.get("prefixItems", [])
            for i, item in enumerate(valor):
                sub = prefijo[i] if i < len(prefijo) else esquema.get("items")
                if isinstance(sub, dict):
                    errores += self.validar(item, sub, f"{ruta}[{i}]")
        if isinstance(valor, dict):
            props = esquema.get("properties", {})
            for clave in esquema.get("required", []):
                if clave not in valor:
                    errores.append(f"{ruta}: falta la propiedad obligatoria «{clave}»")
            extra = esquema.get("additionalProperties", True)
            for clave, sub in valor.items():
                if "propertyNames" in esquema:
                    errores += self.validar(clave, esquema["propertyNames"], f"{ruta}.<clave {clave}>")
                if clave in props:
                    errores += self.validar(sub, props[clave], f"{ruta}.{clave}")
                elif extra is False:
                    errores.append(f"{ruta}: propiedad no documentada «{clave}»")
                elif isinstance(extra, dict):
                    errores += self.validar(sub, extra, f"{ruta}.{clave}")
        return errores
