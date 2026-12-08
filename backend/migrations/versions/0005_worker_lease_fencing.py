"""Add fencing token for background task leases."""
from alembic import op
import sqlalchemy as sa

revision = "0005_worker_lease_fencing"
down_revision = "0004_session_created_at"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "background_tasks",
        sa.Column("lease_token", sa.String(length=36), nullable=True),
    )


def downgrade():
    op.drop_column("background_tasks", "lease_token")
