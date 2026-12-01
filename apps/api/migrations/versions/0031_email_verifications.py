"""identity: verificación del correo con un código (Fase 35, ADR-054)"""

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Aditiva y sin datos: una cuenta sin fila (todas las anteriores) cuenta como verificada.
    # Del código sólo se guarda su huella.
    op.create_table(
        "identity_email_verifications",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["identity_users.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade() -> None:
    # Sólo mientras no haya cuentas pendientes de verificar: bajar la versión las daría por
    # verificadas sin que lo estén.
    pending = (
        op.get_bind()
        .execute(
            sa.text("SELECT count(*) FROM identity_email_verifications WHERE verified_at IS NULL")
        )
        .scalar()
    )
    if pending:
        raise RuntimeError(
            "No se puede bajar de 0031: hay cuentas sin verificar que quedarían verificadas."
        )
    op.drop_table("identity_email_verifications")
