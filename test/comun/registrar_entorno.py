"""Registra el entorno exacto de una ejecución: commit, versiones y equipo.

Uso: python registrar_entorno.py <ruta/entorno.json>
"""

import json
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def run(*cmd: str) -> str:
    try:
        out = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, timeout=30)
        return (out.stdout or out.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return "no disponible"


def main() -> None:
    destino = Path(sys.argv[1])
    destino.parent.mkdir(parents=True, exist_ok=True)
    cambios = run("git", "status", "--porcelain", "--untracked-files=no", "--", "apps", "packages", "contracts")
    datos = {
        "fecha_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": run("git", "rev-parse", "HEAD"),
        "rama": run("git", "rev-parse", "--abbrev-ref", "HEAD"),
        "codigo_sin_cambios_locales": cambios == "",
        "sistema": f"{platform.system()} {platform.release()} ({platform.version()})",
        "procesador": platform.processor(),
        "cpus_logicas": os.cpu_count(),
        "python": sys.version.split()[0],
        "node": run("node", "--version"),
        "postgresql": run(
            "docker", "exec", "dataflow-postgres-1", "postgres", "--version"
        ),
        "base_de_datos": os.environ.get("DATAFLOW_DATABASE_URL", "").rsplit("/", 1)[-1],
        # Caja negra: los servidores de prueba usan la IA determinista (comun/entorno.ps1, EnvServidor);
        # caja blanca: la batería del proyecto, que la deja desactivada (conftest).
        "proveedor_ia": "fake (servidores de prueba)" if "caja-negra" in str(destino)
        else os.environ.get("DATAFLOW_AI_PROVIDER") or "disabled (conftest del proyecto)",
    }
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"entorno registrado en {destino}")


if __name__ == "__main__":
    main()
