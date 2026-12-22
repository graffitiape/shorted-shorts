"""Store editable feed posts and their still images in the local library."""
from alembic import op
import sqlalchemy as sa

revision = "20261222_0004"
down_revision = "20261222_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The first revision already creates the current metadata for a fresh library.
    if not sa.inspect(op.get_bind()).has_table("posts"):
        op.create_table(
            "posts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("design", sa.JSON(), nullable=False),
            sa.Column("source", sa.JSON(), nullable=False),
            sa.Column("image", sa.LargeBinary()),
            sa.Column("revision", sa.String(36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("posts")
