"""Store the optional clip selection focus on each source video."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_0007"
down_revision = "20261222_0006"
branch_labels = None
depends_on = None


def upgrade():
    # Fresh installations create the current metadata in the first migration.
    columns = sa.inspect(op.get_bind()).get_columns("videos")
    if not any(column["name"] == "clickbait_focus" for column in columns):
        op.add_column("videos", sa.Column("clickbait_focus", sa.Boolean(), nullable=False, server_default="0"))


def downgrade():
    op.drop_column("videos", "clickbait_focus")
