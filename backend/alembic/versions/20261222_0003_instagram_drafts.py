"""Add local Instagram drafts and publication state."""
from alembic import op
import sqlalchemy as sa

revision = "20261222_0003"
down_revision = "20261127_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Revision 0001 uses current metadata on new databases.
    if sa.inspect(op.get_bind()).has_table("instagram_drafts"):
        return
    op.create_table(
        "instagram_drafts",
        sa.Column("clip_id", sa.String(36), sa.ForeignKey("clips.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("revision", sa.String(36), nullable=False),
        sa.Column("caption", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("account_id", sa.String(40)),
        sa.Column("username", sa.String(100)),
        sa.Column("container_id", sa.String(40)),
        sa.Column("media_id", sa.String(40)),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("instagram_drafts")
