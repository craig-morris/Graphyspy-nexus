"""Add account roles and active status."""
from alembic import op
import sqlalchemy as sa

revision = "0003_user_roles"
down_revision = "0002_background_tasks"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), nullable=False, server_default="operator"),
    )
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    # Preserve access for the original bootstrap account while making any
    # additional pre-existing accounts non-admin by default.
    op.execute(
        "UPDATE users SET role = 'admin' WHERE id = (SELECT MIN(id) FROM users)"
    )


def downgrade():
    op.drop_column("users", "is_active")
    op.drop_column("users", "role")
