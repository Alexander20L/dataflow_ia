"""Fase 39: los datos de cada proyecto en la lista (la última versión y cuántas hay).

`projects` no conoce `datasets` ni `executions`: la presentación de proyectos recibe este
resumen como dependencia. Antes, la lista mostraba el nombre del archivo que se dio al crear el
proyecto («Sin dataset» si se subió después) y nunca los registros.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from dataflow.bootstrap.services import make_datasets, make_executions


@dataclass(frozen=True)
class LatestVersion:
    file_name: str
    state: str
    row_count: int | None
    column_count: int | None
    versions: int


class ProjectData:
    def __init__(self, db: Session) -> None:
        self.datasets, self.executions = make_datasets(db), make_executions(db)

    def latest(self, owner: UUID, project: UUID) -> LatestVersion | None:
        versions, total = self.datasets.versions(owner, project, 1, 0)
        if not versions:
            return None
        version = versions[0]
        run = self.executions.get(owner, self.datasets.binding(owner, version.id).execution_id)
        return LatestVersion(
            file_name=version.file_name,
            state=run.state,
            row_count=run.row_count,
            column_count=run.column_count,
            versions=total,
        )
