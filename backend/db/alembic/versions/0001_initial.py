"""Initial schema scaffold from db/schema.sql — applied in Phase 5."""

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Phase 1 ships schema.sql as the source of truth.
    # Full Alembic autogen arrives when persistence is wired (Phase 5).
    op.execute("-- see backend/db/schema.sql")


def downgrade() -> None:
    pass
