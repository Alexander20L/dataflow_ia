"""Plugin de pytest (CB-07): antes de que se importe nada, registra el módulo mutado en sys.modules.

`MUTANTE_MODULO` es el nombre del módulo (p. ej. dataflow.platform.destinations) y
`MUTANTE_ARCHIVO` el archivo con su código mutado. Las pruebas que hacen
`from dataflow.platform.destinations import …` reciben así la versión mutada.
"""

import importlib
import importlib.util
import os
import sys

_modulo = os.environ.get("MUTANTE_MODULO")
_archivo = os.environ.get("MUTANTE_ARCHIVO")
if _modulo and _archivo:
    paquete = _modulo.rsplit(".", 1)[0]
    importlib.import_module(paquete)
    spec = importlib.util.spec_from_file_location(_modulo, _archivo)
    assert spec is not None and spec.loader is not None
    mutante = importlib.util.module_from_spec(spec)
    mutante.__package__ = paquete
    sys.modules[_modulo] = mutante
    spec.loader.exec_module(mutante)
    setattr(sys.modules[paquete], _modulo.rsplit(".", 1)[1], mutante)
