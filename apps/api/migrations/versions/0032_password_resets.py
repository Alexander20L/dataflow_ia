"""identity: cambio de contraseña con un código por correo (Fase 36, ADR-055)"""

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Aditiva y sin datos. Una petición por cuenta; del código sólo se guarda su huella y la
    # fila se borra al cambiar la contraseña.
    op.create_table(
        "identity_password_resets",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["identity_users.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade() -> None:
    # Las peticiones caducan en minutos: bajar sólo invalida los códigos en curso.
    op.drop_table("identity_password_resets")
