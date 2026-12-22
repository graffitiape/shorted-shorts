"""Keep independently replaceable carousel images with the local post."""
from alembic import op
import sqlalchemy as sa

revision = "20261222_0005"
down_revision = "20261222_0004"
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("post_images"):
        return
    op.create_table(
        "post_images",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("post_id", sa.String(36), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_post_images_post_id", "post_images", ["post_id"])


def downgrade():
    op.drop_table("post_images")
