"""Un paso del experimento E: cronometra perfil, calidad y hallazgos con el código de `src`."""
import json, sys, tempfile, time
from pathlib import Path
src, parquet = sys.argv[1], Path(sys.argv[2])
sys.path.insert(0, src)
import polars as pl
import dataflow
assert str(Path(dataflow.__file__).resolve()).startswith(str(Path(src).resolve())), dataflow.__file__
from uuid import UUID
from dataflow.modules.ingestion import processor as p
from dataflow.modules.analytics import processor as ap
from dataflow.modules.analytics.contracts import AutomaticScope
from dataflow.platform.tabular import frame_types
out = Path(tempfile.mkdtemp())
frame = pl.read_parquet(parquet); types = frame_types(frame)
scope = AutomaticScope(execution_id=UUID(int=1), step_id="s", version_id=UUID(int=2), table_sha256="a" * 64)
t = {}
s = time.perf_counter(); p.profile(parquet, out, ",", "a" * 64, 1_000_000, 128, include_analysis=True); t["profile"] = time.perf_counter() - s
s = time.perf_counter(); p.analytical_quality(parquet, out, 1_000_000, 128); t["quality"] = time.perf_counter() - s
s = time.perf_counter(); ap.automatic(frame, types, scope, out); t["automatic"] = time.perf_counter() - s
import hashlib
t["huellas"] = {f: hashlib.sha256((out / f).read_bytes()).hexdigest()[:16] for f in ("profile.json", "quality.json", "automatic.json")}
print(json.dumps(t))
