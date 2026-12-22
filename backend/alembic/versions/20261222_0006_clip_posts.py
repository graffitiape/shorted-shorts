"""Remember which shorts already have a feed post, including deleted drafts."""
from alembic import op
import sqlalchemy as sa

revision = "20261222_0006"
down_revision = "20261222_0005"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("clip_posts"):
        op.create_table(
            "clip_posts",
            sa.Column("clip_id", sa.String(36), sa.ForeignKey("clips.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("post_id", sa.String(36), sa.ForeignKey("posts.id", ondelete="SET NULL"), nullable=True),
        )


def downgrade():
    op.drop_table("clip_posts")
