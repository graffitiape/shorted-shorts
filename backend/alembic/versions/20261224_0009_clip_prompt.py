"""Save the editor's clip selection prompt on the source video."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_0009"
down_revision = "20261224_0008"
branch_labels = None
depends_on = None


def upgrade():
    # The initial migration already creates current metadata on fresh installs.
    columns = sa.inspect(op.get_bind()).get_columns("videos")
    if not any(column["name"] == "clip_prompt" for column in columns):
        op.add_column("videos", sa.Column("clip_prompt", sa.Text(), nullable=False, server_default=""))


def downgrade():
    op.drop_column("videos", "clip_prompt")
