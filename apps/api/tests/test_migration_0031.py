"""Migración 0031 (Fase 35): verificación del correo, aditiva, con ida y vuelta, y bajada
bloqueada si hay cuentas sin verificar (quedarían verificadas)."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from migration_support import modelled_at_0031
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from dataflow.bootstrap.cutover import cutover
from dataflow.modules.datasets.objects import LocalObjects
from dataflow.modules.identity.contracts import User
from dataflow.modules.identity.infrastructure import EmailVerificationRecord, SQLIdentityRepository
from dataflow.platform.config import get_settings
from dataflow.platform.database import Base


def test_0031_is_additive_and_blocks_downgrade_with_pending_accounts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_url = get_settings().database_url
    admin = create_engine(original_url, connect_args={"connect_timeout": 5})
    schema = "email_verification_migration_" + uuid4().hex
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = make_url(original_url).update_query_dict({"options": f"-csearch_path={schema}"})
    monkeypatch.setattr(get_settings(), "database_url", url.render_as_string(hide_password=False))
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    objects = LocalObjects(tmp_path / "migration_objects")
    try:
        command.upgrade(config, "0003")
        with Session(engine, expire_on_commit=False) as db:
            cutover(db, objects, apply=True)
        command.upgrade(config, "0030")
        # Una cuenta anterior a 0031.
        legacy = User(uuid4(), "antigua@example.com", "Cuenta antigua")
        with Session(engine, expire_on_commit=False) as db:
            SQLIdentityRepository(db).create_user(legacy, "hash")
            db.commit()
        command.upgrade(config, "0031")
        command.downgrade(config, "0030")
        assert "identity_email_verifications" not in inspect(engine).get_table_names()
        command.upgrade(config, "0031")

        with Session(engine, expire_on_commit=False) as db:
            with engine.connect() as connection:
                context = MigrationContext.configure(
                    connection, opts={"include_object": modelled_at_0031}
                )
                diff = compare_metadata(context, Base.metadata)
            assert diff == [], diff
            # Sin datos: la cuenta antigua no tiene fila y cuenta como verificada.
            assert db.get(EmailVerificationRecord, legacy.id) is None

            pending = User(uuid4(), "nueva@example.com", "Cuenta nueva")
            repository = SQLIdentityRepository(db)
            repository.create_user(pending, "hash")
            db.add(
                EmailVerificationRecord(
                    user_id=pending.id, attempts=0, created_at=datetime.now(UTC)
                )
            )
            db.commit()
        with pytest.raises(RuntimeError, match="sin verificar"):
            command.downgrade(config, "0030")
        with Session(engine) as db:
            db.execute(text("UPDATE identity_email_verifications SET verified_at = now()"))
            db.commit()
        command.downgrade(config, "0030")
        assert "identity_email_verifications" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
