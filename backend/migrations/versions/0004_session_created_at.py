"""Add session creation timestamps for session management."""
from alembic import op
import sqlalchemy as sa

revision = "0004_session_created_at"
down_revision = "0003_user_roles"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "sessions",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade():
    op.drop_column("sessions", "created_at")
