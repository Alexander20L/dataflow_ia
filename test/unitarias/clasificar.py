"""Plugin de pytest: clasifica cada prueba en unitaria o de integración por sus fixtures."""
import json, os
INTEGRATION = {"db", "client", "objects", "committed_engine", "test_engine"}
OUT = os.environ["CLASIFICAR_OUT"]
def pytest_collection_modifyitems(session, config, items):
    rows = []
    for it in items:
        names = set(getattr(it, "fixturenames", ()))
        rows.append({"id": it.nodeid, "file": it.nodeid.split("::")[0], "unit": not (names & INTEGRATION),
                     "fixtures": sorted(names & INTEGRATION)})
    json.dump(rows, open(OUT, "w", encoding="utf-8"), indent=0)
