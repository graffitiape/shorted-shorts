"""Remember the editorial style for each video."""
from alembic import op
import sqlalchemy as sa

revision = "20261224_0008"
down_revision = "20261224_0007"
branch_labels = None
depends_on = None


def upgrade():
    # New installations already include current metadata.
    columns = sa.inspect(op.get_bind()).get_columns("videos")
    if not any(column["name"] == "editorial_style" for column in columns):
        op.add_column("videos", sa.Column("editorial_style", sa.String(24), nullable=False, server_default="curiosity"))


def downgrade():
    op.drop_column("videos", "editorial_style")
